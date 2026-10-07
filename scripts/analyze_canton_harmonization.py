"""
Analyse de l'harmonisation des niveaux d'alerte au sein de chaque canton :
un canton qui applique systematiquement le meme niveau a toutes ses regions
d'alerte ne tire pas vraiment parti d'un decoupage spatial fin -- ce script
quantifie ca a partir de l'historique quotidien deja produit par le
pipeline principal (update_waldbrand_pipeline.py).

DEFINITION "JOUR ACTIF" (revisee) : un jour ou le canton a REELLEMENT
PUBLIE une mise a jour (observe=True dans l'historique), meme si le
niveau resultant est identique a la veille -- PAS une notion de "niveau
eleve ce jour-la". Les jours combles le week-end (observe=False, simple
repetition de la derniere valeur connue) sont exclus : ils ne refletent
aucune decision cantonale, juste l'absence de nouvelle publication.

STRATIFICATION EN 2 CATEGORIES, calculees separement :
- "all_levels"  : tous les jours actifs (observe=True), quel que soit
                  le niveau atteint.
- "high_levels" : parmi les jours actifs, uniquement ceux ou AU MOINS
                  UNE region du canton atteint le niveau 3 ou plus --
                  permet de voir si l'harmonisation se comporte
                  differemment quand la situation devient serieuse.

Chaque categorie a sa PROPRE concordance et son PROPRE clustering
propose (les groupes de regions qui se ressemblent peuvent differer
entre "toutes situations confondues" et "uniquement les episodes
serieux").

POURCENTAGE DE JOURS OUVRES : pour chaque canton, le nombre de jours
actifs de chaque categorie est aussi exprime en % du nombre total de
jours ouvres (lundi-vendredi) sur la periode couverte par les donnees
de CE canton -- donne une idee de la completude des publications (la
plupart des jours ouvres devraient normalement avoir une publication)
et permet de comparer des cantons suivis sur des periodes differentes.

Regroupement objectif par region (dans regions{} de chaque canton) :
- cluster_id / cluster_size : groupe propose par clustering hierarchique
                          CONTRAINT SPATIALEMENT (methode moyenne), sur
                          une distance = 1 - taux d'accord (jours actifs
                          de la categorie consideree) entre paires de
                          regions -- MAIS deux regions ne peuvent etre
                          fusionnees que si elles sont effectivement
                          limitrophes (frontieres qui se touchent). Sans
                          cette contrainte, le clustering purement
                          statistique peut regrouper des regions
                          climatiquement et geographiquement tres
                          eloignees qui se ressemblent par coincidence
                          (signal meteo a grande echelle partage), ce qui
                          ne fait aucun sens pour proposer un decoupage
                          administratif alternatif.

COULEURS DE LA CARTE DES GROUPES : chaque region recoit aussi un indice
"color_idx" (par categorie) calcule par coloration de graphe -- deux groupes
limitrophes, meme de cantons differents, n'ont jamais le meme indice.

Sortie : api/_protected/canton_harmonization.json
"""

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import shape

INPUT_CSV = Path("public/data/processed/waldbrand_niveaux_history.csv")
# api/_protected/, PAS public/data/processed/ -- donnee CONFIDENTIELLE,
# servie uniquement apres authentification par harmonisation-data.js
# (cf. son propre avertissement explicite a ce sujet). Ecrire dans
# public/ la rendrait accessible sans authentification, contournant
# entierement la protection mise en place.
OUTPUT_JSON = Path("api/_protected/canton_harmonization.json")
REGIONS_GEOJSON = Path("public/data/processed/waldbrand_regions.geojson")

MIN_REGIONS_PER_CANTON = 2  # cantons a une seule region exclus (rien a harmoniser)
MIN_ACTIVE_DAYS = 5  # sous ce seuil, resultats juges trop peu fiables -> categorie exclue pour ce canton

# Seuil pour la categorie "high_levels" -- au moins une region du canton
# doit atteindre ce niveau ou plus ce jour-la pour que le jour soit inclus
# dans cette categorie (en plus d'etre deja un jour actif, cf. plus haut).
HIGH_LEVEL_MIN = 3

# Deux regions sont proposees dans le meme groupe si elles recoivent le
# meme niveau au moins ce pourcentage des jours actifs (de la categorie
# consideree) ET qu'elles sont limitrophes. Seuil ajustable : plus il est
# BAS, plus le clustering est permissif (propose PLUS de fusions, donc
# MOINS de groupes).
AGREEMENT_THRESHOLD = 0.70

# Marge de tolerance (en degres) pour considerer deux polygones comme
# limitrophes malgre de minuscules ecarts flottants introduits par la
# reprojection EPSG:2056 -> EPSG:4326 (~1e-4 degre ~= 10m, largement
# suffisant pour absorber l'imprecision sans faire se toucher des
# regions reellement distinctes).
ADJACENCY_BUFFER_DEG = 1e-4


def load_region_geometries() -> dict:
    """Charge les geometries des regions depuis le geojson deja genere
    par update_waldbrand_pipeline.py (reprojete en EPSG:4326)."""
    if not REGIONS_GEOJSON.exists():
        raise FileNotFoundError(
            f"Fichier introuvable : {REGIONS_GEOJSON}. "
            "Lancer d'abord update_waldbrand_pipeline.py pour generer les limites geographiques."
        )
    with open(REGIONS_GEOJSON, encoding="utf-8") as f:
        geo = json.load(f)
    return {str(feat["properties"]["region_id"]): shape(feat["geometry"]) for feat in geo["features"]}


def build_connectivity(region_ids: list, geometries: dict) -> np.ndarray:
    """Matrice d'adjacence (n x n, 0/1) : 1 si les deux regions partagent
    une frontiere (avec une petite marge de tolerance geometrique)."""
    n = len(region_ids)
    conn = np.eye(n, dtype=int)  # chaque region est "connectee" a elle-meme
    for i in range(n):
        gi = geometries.get(str(region_ids[i]))
        if gi is None:
            continue
        gi_buffered = gi.buffer(ADJACENCY_BUFFER_DEG)
        for j in range(i + 1, n):
            gj = geometries.get(str(region_ids[j]))
            if gj is None:
                continue
            if gi_buffered.intersects(gj):
                conn[i, j] = conn[j, i] = 1
    return conn


def build_region_clusters(active: pd.DataFrame, connectivity: np.ndarray, method: str = "complete") -> dict:
    """
    Clustering hierarchique CONTRAINT SPATIALEMENT, implemente
    manuellement.

    IMPORTANT : sklearn.AgglomerativeClustering(connectivity=...) a ete
    teste et ignore silencieusement la methode de linkage demandee des
    qu'une matrice de connectivite est fournie -- il se comporte comme un
    lien simple (single linkage) le long du graphe de voisinage, peu
    importe si on demande 'average' ou 'complete' (verifie empiriquement :
    les distances de fusion rapportees ne correspondent pas au linkage
    demande). D'ou cette implementation manuelle, qui recalcule
    correctement la distance entre groupes a CHAQUE etape de fusion.

    linkage='complete' (par defaut) : la distance entre deux groupes est
    la PIRE (plus grande) distance entre n'importe quelle paire de leurs
    membres respectifs. Plus strict que 'average' -- empeche qu'une
    chaine de paires voisines un peu similaires (A~B, B~C, C~D...) ne
    fasse fusionner tout un grand canton en un seul bloc, alors que les
    extremites de la chaine (A et D) peuvent etre tres differentes. C'est
    exactement le probleme observe empiriquement sur les grands cantons
    (ex. Berne) avec le linkage moyen.

    Retourne { region_id: cluster_id_local }, numerote a partir de 1.
    """
    cols = list(active.columns)
    n = len(cols)
    threshold = 1 - AGREEMENT_THRESHOLD

    dist = np.zeros((n, n))
    for i in range(n):
        for j in range(i + 1, n):
            agreement = (active[cols[i]] == active[cols[j]]).mean()
            dist[i, j] = dist[j, i] = 1 - agreement

    clusters = [[i] for i in range(n)]

    def cluster_distance(a, b):
        vals = [dist[i][j] for i in a for j in b]
        return max(vals) if method == "complete" else sum(vals) / len(vals)

    def are_connected(a, b):
        return any(connectivity[i][j] == 1 for i in a for j in b)

    changed = True
    while changed and len(clusters) > 1:
        changed = False
        best = None
        for a_idx in range(len(clusters)):
            for b_idx in range(a_idx + 1, len(clusters)):
                if are_connected(clusters[a_idx], clusters[b_idx]):
                    d = cluster_distance(clusters[a_idx], clusters[b_idx])
                    if d <= threshold and (best is None or d < best[0]):
                        best = (d, a_idx, b_idx)
        if best:
            _, a_idx, b_idx = best
            clusters[a_idx] = clusters[a_idx] + clusters[b_idx]
            del clusters[b_idx]
            changed = True

    result = {}
    for cid, members in enumerate(clusters, start=1):
        for m in members:
            result[cols[m]] = cid
    return result


def count_weekdays(day_strings) -> int:
    """Nombre de jours ouvres (lundi-vendredi) entre le premier et le
    dernier jour de la sequence donnee, bornes incluses -- utilise
    np.busday_count (jours feries suisses NON exclus : la notion de jour
    ferie varie par canton, une exclusion uniforme serait incorrecte pour
    certains cantons -- le pourcentage resultant est donc une
    approximation legerement basse pour les cantons ayant des jours
    feries cantonaux en semaine, mais coherente et simple)."""
    if len(day_strings) == 0:
        return 0
    first_day = min(day_strings)
    last_day = max(day_strings)
    # busday_count : borne de fin EXCLUSIVE -- ajoute un jour pour inclure le dernier jour de la periode
    end = (dt.date.fromisoformat(last_day) + dt.timedelta(days=1)).isoformat()
    return int(np.busday_count(first_day, end))


def compute_stratum_stats(wide_active: pd.DataFrame, total_weekdays: int, connectivity: np.ndarray):
    """Calcule concordance/clustering pour UNE categorie (all_levels ou
    high_levels) deja filtree sur ses propres jours actifs. Retourne None
    si le nombre de jours actifs de cette categorie est sous le seuil
    minimal fiable."""
    n_active_days = len(wide_active)
    if n_active_days < MIN_ACTIVE_DAYS:
        return None

    row_max = wide_active.max(axis=1)
    row_min = wide_active.min(axis=1)
    concordance_pct = float((row_max == row_min).mean() * 100)

    cluster_labels = build_region_clusters(wide_active, connectivity)
    n_clusters_proposed = len(set(cluster_labels.values()))
    cluster_sizes = pd.Series(list(cluster_labels.values())).value_counts().to_dict()

    return {
        "n_active_days": n_active_days,
        "active_days_pct_of_weekdays": round(100 * n_active_days / total_weekdays, 1) if total_weekdays > 0 else None,
        "concordance_pct": round(concordance_pct, 1),
        "n_clusters_proposed": n_clusters_proposed,
        "_cluster_labels": cluster_labels,  # prefixe _ -- usage interne (assemblage region_results), retire avant export
        "_cluster_sizes": cluster_sizes,
    }


def assign_group_colors(region_results: dict, geometries: dict) -> dict:
    """
    Attribue a chaque groupe propose (canton, cluster_id) un indice de couleur
    "color_idx", de sorte que DEUX GROUPES LIMITROPHES N'AIENT JAMAIS LA MEME
    COULEUR -- y compris de part et d'autre d'une frontiere cantonale (le
    clustering est independant par canton : sans cette etape, le groupe n°1
    de deux cantons voisins se retrouvait souvent de la meme couleur, ce qui
    donnait l'impression trompeuse d'un groupe commun).

    Probleme de coloration de graphe (noeuds = groupes, aretes = groupes dont
    au moins deux regions se touchent), resolu par l'heuristique DSATUR : tres
    efficace sur des graphes planaires comme celui-ci (4 a 5 couleurs en
    pratique). Les couleurs sont calculees separement pour chaque categorie
    (all_levels / high_levels), dont les regroupements different.

    Ecrit region_results[region_id][stratum]["color_idx"] (modifie en place).
    Retourne {stratum: nombre de couleurs utilisees}.
    """
    # Memes cles que region_results (str(int(region_id))) et meme tolerance
    # geometrique que build_connectivity (reprojection EPSG:2056 -> 4326).
    raw = {}
    for key, geom in geometries.items():
        try:
            raw[str(int(float(key)))] = geom
        except (TypeError, ValueError):
            continue
    buffered = {rid: geom.buffer(ADJACENCY_BUFFER_DEG) for rid, geom in raw.items()}

    colors_used = {}
    for stratum in ("all_levels", "high_levels"):
        region_group = {}
        for rid, entry in region_results.items():
            stats = entry.get(stratum)
            if stats is not None:
                region_group[rid] = (entry["canton"], stats["cluster_id"])
        if not region_group:
            continue

        groups = sorted(set(region_group.values()))
        neighbors = {g: set() for g in groups}
        rids = sorted(region_group)
        n_without_geometry = 0
        for i, rid_i in enumerate(rids):
            if rid_i not in buffered:
                n_without_geometry += 1
                continue
            for rid_j in rids[i + 1:]:
                gi, gj = region_group[rid_i], region_group[rid_j]
                if gi == gj or gj in neighbors[gi] or rid_j not in raw:
                    continue
                if buffered[rid_i].intersects(raw[rid_j]):
                    neighbors[gi].add(gj)
                    neighbors[gj].add(gi)
        if n_without_geometry:
            print(f"  ATTENTION ({stratum}) : {n_without_geometry} region(s) sans geometrie -- aucune contrainte de couleur pour elles.")

        # DSATUR : on colorie en priorite le groupe dont les voisins deja
        # coloris utilisent le plus de couleurs differentes (puis le plus de
        # voisins) ; ordre deterministe pour des resultats reproductibles.
        order = {g: n for n, g in enumerate(groups)}
        color_of = {}
        uncolored = set(groups)
        while uncolored:
            def priority(g):
                taken = {color_of[n] for n in neighbors[g] if n in color_of}
                return (len(taken), len(neighbors[g]), -order[g])
            chosen = max(uncolored, key=priority)
            taken = {color_of[n] for n in neighbors[chosen] if n in color_of}
            color = 0
            while color in taken:
                color += 1
            color_of[chosen] = color
            uncolored.remove(chosen)

        # Verification : aucune arete ne doit relier deux groupes de meme couleur.
        for g, ns in neighbors.items():
            for n in ns:
                assert color_of[g] != color_of[n], f"Conflit de couleur entre {g} et {n} ({stratum})"

        for rid, g in region_group.items():
            region_results[rid][stratum]["color_idx"] = color_of[g]
        colors_used[stratum] = max(color_of.values()) + 1
        n_edges = sum(len(ns) for ns in neighbors.values()) // 2
        print(f"  Coloration des groupes ({stratum}) : {len(groups)} groupes, {n_edges} paires limitrophes, {colors_used[stratum]} couleurs.")
    return colors_used


def compute_canton_stats(df: pd.DataFrame) -> tuple[dict, dict]:
    """Calcule les metriques par canton ET par region, stratifiees en 2
    categories (all_levels / high_levels). df doit contenir au minimum
    les colonnes : canton, region_id, day, level (deja filtre sur
    observe=True en amont -- cf. main()).

    Retourne (canton_stats, region_stats)."""
    canton_results = {}
    region_results = {}
    geometries = load_region_geometries()

    for canton, canton_df in df.groupby("canton"):
        region_ids = sorted(canton_df["region_id"].dropna().unique())
        if len(region_ids) < MIN_REGIONS_PER_CANTON:
            continue

        # Tableau large : une ligne par jour ACTIF (observe=True, deja
        # filtre en amont), une colonne par region_id.
        wide = canton_df.pivot_table(index="day", columns="region_id", values="level")
        wide_complete = wide.dropna()  # jours ou TOUTES les regions du canton ont une valeur publiee ce jour-la

        if wide_complete.empty:
            continue

        total_weekdays = count_weekdays(list(wide_complete.index))
        connectivity = build_connectivity(list(wide_complete.columns), geometries)

        strata = {
            "all_levels": wide_complete,
            "high_levels": wide_complete[(wide_complete >= HIGH_LEVEL_MIN).any(axis=1)],
        }

        canton_entry = {"n_regions": len(region_ids)}
        region_entries_by_stratum = {}

        for stratum_name, wide_stratum in strata.items():
            stats = compute_stratum_stats(wide_stratum, total_weekdays, connectivity)
            if stats is None:
                canton_entry[stratum_name] = None
                continue
            cluster_labels = stats.pop("_cluster_labels")
            cluster_sizes = stats.pop("_cluster_sizes")
            canton_entry[stratum_name] = stats
            region_entries_by_stratum[stratum_name] = (cluster_labels, cluster_sizes)

        if not region_entries_by_stratum:
            print(f"  {canton}: aucune categorie n'atteint le minimum de {MIN_ACTIVE_DAYS} jours actifs -> exclu")
            continue

        canton_results[canton] = canton_entry

        for region_id in wide_complete.columns:
            entry = {"canton": canton}
            for stratum_name, (cluster_labels, cluster_sizes) in region_entries_by_stratum.items():
                if region_id in cluster_labels:
                    cid = cluster_labels[region_id]
                    entry[stratum_name] = {"cluster_id": int(cid), "cluster_size": int(cluster_sizes[cid])}
                else:
                    entry[stratum_name] = None
            region_results[str(int(region_id))] = entry

    assign_group_colors(region_results, geometries)
    return canton_results, region_results


def main():
    if not INPUT_CSV.exists():
        raise FileNotFoundError(
            f"Fichier introuvable : {INPUT_CSV}. "
            "Lancer d'abord update_waldbrand_pipeline.py pour generer l'historique."
        )

    df = pd.read_csv(INPUT_CSV)
    df = df[df["observe"] == True]  # noqa: E712 -- jours ACTIFS (vraie publication), pas de repli week-end ; comparaison explicite plus lisible ici

    data_as_of = str(df["day"].max()) if not df.empty else None

    canton_stats, region_stats = compute_canton_stats(df)
    output = {
        "meta": {
            "data_as_of": data_as_of,
            "n_cantons_analyzed": len(canton_stats),
            "high_level_min": HIGH_LEVEL_MIN,
        },
        "cantons": canton_stats,
        "regions": region_stats,
    }

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Donnees a jour au : {data_as_of}")
    print(f"{len(canton_stats)} canton(s) analyse(s) (>= {MIN_REGIONS_PER_CANTON} regions).")
    for canton, s in sorted(canton_stats.items()):
        all_l = s.get("all_levels")
        high_l = s.get("high_levels")
        line = f"  {canton} ({s['n_regions']} regions): "
        if all_l:
            line += f"tous niveaux -- concordance={all_l['concordance_pct']}% ({all_l['n_active_days']} j actifs, {all_l['active_days_pct_of_weekdays']}% des jours ouvres), groupes={all_l['n_clusters_proposed']}"
        else:
            line += "tous niveaux -- pas assez de jours actifs"
        if high_l:
            line += f" | niveaux 3-5 -- concordance={high_l['concordance_pct']}% ({high_l['n_active_days']} j actifs), groupes={high_l['n_clusters_proposed']}"
        else:
            line += " | niveaux 3-5 -- pas assez de jours actifs"
        print(line)

    print(f"Resultats sauvegardes : {OUTPUT_JSON}")


if __name__ == "__main__":
    main()