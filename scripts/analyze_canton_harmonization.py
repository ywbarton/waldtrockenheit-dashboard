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

ANALYSES DE FUSION (COMBINATIONS ci-dessous) : une liste de combinaisons
de cantons, traitees comme UN SEUL canton virtuel (ex. BS + BL, chacun
n'ayant qu'une region). Meme regle que pour un canton : jour actif = jour de
publication effective (observe=True) ET toutes les regions de la combinaison
ont une valeur ce jour-la. Comme deux cantons publient independamment, cela
revient a l'INTERSECTION de leurs jours de publication ; en controle, on
fournit aussi la concordance sur l'UNION des jours (niveau en vigueur,
repli week-end inclus). Resultats dans output["combinations"] : indicateurs,
groupes proposes, matrice d'accord/confusion et serie temporelle des niveaux
(pour la bande temporelle de la page).

Sortie : api/_protected/canton_harmonization.json
"""

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import shape

INPUT_CSV = Path("public/data/processed/waldbrand_niveaux_history.csv")
METADATA_CSV = Path("public/data/processed/waldbrand_regions_metadata.csv")
INTERNAL_CSV = Path("data/processed/waldbrand_niveaux_history_internal.csv")
# api/_protected/, PAS public/data/processed/ -- donnee CONFIDENTIELLE,
# servie uniquement apres authentification par harmonisation-data.js
# (cf. son propre avertissement explicite a ce sujet). Ecrire dans
# public/ la rendrait accessible sans authentification, contournant
# entierement la protection mise en place.
OUTPUT_JSON = Path("api/_protected/canton_harmonization.json")
REGIONS_GEOJSON = Path("public/data/processed/waldbrand_regions.geojson")

MIN_REGIONS_PER_CANTON = 2  # cantons a une seule region exclus (rien a harmoniser)
# Combinaisons de cantons a analyser comme un seul canton virtuel (demandes
# cantonales de fusion de regions d'alerte). Ajouter une entree suffit :
# "id" (cle technique), "label" (affichage : texte, ou dict {"de":..,"fr":..,"it":..,"en":..} pour un libelle plurilingue) et SOIT "cantons" (codes : tous les
# regions de ces cantons sont reunies), SOIT "region_ids" (liste d'identifiants
# de regions d'alerte, pour une fusion de regions au sein d'un meme canton ou
# entre cantons). Exemple : {"id": "VS_1", "label": "Valais 3+7", "region_ids": [101, 107]}
COMBINATIONS = [
    {"id": "BS_BL", "label": "BS + BL", "cantons": ["BS", "BL"]},
]
# Un canton entier analyse seul (ses regions d'alerte comparees entre elles) :
# permet a chaque canton de consulter directement son resultat dans l'analyse
# de fusion. Les cantons avec moins de 2 regions sont ignores automatiquement
# (message "ignoree" dans les logs, rien n'est ecrit dans le JSON).
ALL_CANTON_CODES = [
    "AG", "AI", "AR", "BE", "BL", "BS", "FL", "FR", "GE", "GL", "GR", "JU", "LU",
    "NE", "NW", "OW", "SG", "SH", "SO", "SZ", "TG", "TI", "UR", "VD", "VS", "ZG", "ZH",
]
COMBINATIONS += [{"id": f"CANTON_{c}", "label": c, "cantons": [c]} for c in ALL_CANTON_CODES]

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

        # Denominateur : jours ouvres de toute la periode couverte (avant filtrage).
        total_weekdays = count_weekdays(list(wide_complete.index))
        connectivity = build_connectivity(list(wide_complete.columns), geometries)

        # Jours ACTIFS = jours de changement : au moins une region du canton change
        # de niveau ce jour-la (colonne changement_niveau). observe est vrai tous les
        # jours (validite des propositions etalee jour par jour), il ne les distingue pas.
        if "changement_niveau" in canton_df.columns:
            chg_flag = canton_df["changement_niveau"].astype(str).str.strip().str.lower().isin(["true", "1", "1.0"])
            changed = (
                canton_df.assign(_c=chg_flag)
                .pivot_table(index="day", columns="region_id", values="_c", aggfunc="max")
                .reindex(wide_complete.index)
                .fillna(False)
                .astype(bool)
                .any(axis=1)
            )
            wide_active = wide_complete[changed]
        else:
            wide_active = wide_complete

        strata = {
            "all_levels": wide_active,
            "high_levels": wide_active[(wide_active >= HIGH_LEVEL_MIN).any(axis=1)],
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


def _stratum_combination_stats(wide_active: pd.DataFrame, total_weekdays: int, connectivity: np.ndarray):
    """Statistiques d'une categorie pour une combinaison : meme base que
    compute_stratum_stats (concordance, groupes proposes) + details utiles pour
    comparer quelques regions (accord a +-1 degre, accord par paire, matrice
    de confusion pour 2 regions, ecart moyen signe)."""
    base = compute_stratum_stats(wide_active, total_weekdays, connectivity)
    if base is None:
        return None
    labels = base.pop("_cluster_labels")
    base.pop("_cluster_sizes")
    cols = list(wide_active.columns)
    spread = wide_active.max(axis=1) - wide_active.min(axis=1)
    base["within1_pct"] = round(float((spread <= 1).mean() * 100), 1)

    groups = {}
    for rid, cid in labels.items():
        groups.setdefault(int(cid), []).append(int(rid))
    base["groups"] = [{"cluster_id": cid, "region_ids": sorted(rids)} for cid, rids in sorted(groups.items())]
    base["verdict"] = "merge" if len(groups) == 1 else ("separate" if len(groups) == len(cols) else "partial")
    base["agreement_threshold_pct"] = round(AGREEMENT_THRESHOLD * 100)

    pairs = []
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            agree = float((wide_active[cols[i]] == wide_active[cols[j]]).mean() * 100)
            pairs.append({"a": int(cols[i]), "b": int(cols[j]), "agreement_pct": round(agree, 1)})
    base["pairwise_agreement"] = pairs

    if len(cols) == 2:
        a, b = wide_active[cols[0]].astype(int), wide_active[cols[1]].astype(int)
        matrix = [[int(((a == la) & (b == lb)).sum()) for lb in range(1, 6)] for la in range(1, 6)]
        base["confusion"] = {"region_a": int(cols[0]), "region_b": int(cols[1]), "levels": [1, 2, 3, 4, 5], "counts": matrix}
        base["mean_signed_diff_b_minus_a"] = round(float((b - a).mean()), 2)
    return base


def compute_combination_stats(df_obs: pd.DataFrame, df_all: pd.DataFrame, combo: dict, geometries: dict):
    """Analyse d'une combinaison de cantons traitee comme un canton unique."""
    # Le CSV contient les noms allemands complets (BASEL-STADT...), pas les codes.
    code_to_name = {
        "BS": "BASEL-STADT", "BL": "BASEL-LANDSCHAFT", "AG": "AARGAU", "AR": "APPENZELL AUSSERRHODEN",
        "AI": "APPENZELL INNERRHODEN", "BE": "BERN", "FR": "FREIBURG", "GE": "GENF", "GL": "GLARUS",
        "GR": "GRAUBÜNDEN", "JU": "JURA", "LU": "LUZERN", "NE": "NEUENBURG", "NW": "NIDWALDEN",
        "OW": "OBWALDEN", "SH": "SCHAFFHAUSEN", "SZ": "SCHWYZ", "SO": "SOLOTHURN", "SG": "ST. GALLEN",
        "TI": "TESSIN", "TG": "THURGAU", "UR": "URI", "VD": "WAADT", "VS": "WALLIS", "ZG": "ZUG",
        "ZH": "ZÜRICH", "FL": "FÜRSTENTUM LIECHTENSTEIN",
    }
    name_to_code = {v: k for k, v in code_to_name.items()}
    region_filter = [int(r) for r in combo.get("region_ids", [])]
    cantons = [code_to_name.get(str(c).strip().upper(), str(c).strip().upper()) for c in combo.get("cantons", [])]

    def _norm(s):
        return s.astype(str).str.strip().str.upper()

    df_obs = df_obs.assign(canton=_norm(df_obs["canton"]))
    df_all = df_all.assign(canton=_norm(df_all["canton"]))

    # Diagnostic : lignes presentes par canton demande (toutes lignes / observe=True)
    for c in cantons:
        n_all = int((df_all["canton"] == c).sum())
        n_obs = int((df_obs["canton"] == c).sum())
        n_nan = int(((df_obs["canton"] == c) & df_obs["region_id"].isna()).sum())
        print(f"  [diag] {c}: {n_all} ligne(s) au total, {n_obs} avec observe=True, {n_nan} sans region_id")

    if region_filter:
        sub = df_obs[df_obs["region_id"].isin(region_filter)].copy()
        cantons = sorted(sub["canton"].unique())
    else:
        sub = df_obs[df_obs["canton"].isin(cantons)].copy()

    # Canton sans region_id (canton a region unique) : cle synthetique negative par canton.
    if sub["region_id"].isna().any():
        synthetic = {c: -(i + 1) for i, c in enumerate(cantons)}
        mask = sub["region_id"].isna()
        sub.loc[mask, "region_id"] = sub.loc[mask, "canton"].map(synthetic)
        print(f"  [diag] region_id manquant -> cle synthetique utilisee: {synthetic}")

    region_ids = sorted(sub["region_id"].dropna().unique())
    if len(region_ids) < 2:
        known = sorted(df_all["canton"].unique())
        print(f"  Combinaison {combo['id']}: {len(region_ids)} region(s) trouvee(s) pour {cantons} -> ignoree")
        print(f"  [diag] cantons presents dans le CSV: {known}")
        return None

    wide = sub.pivot_table(index="day", columns="region_id", values="level")
    wide_complete = wide.dropna()
    if wide_complete.empty:
        print(f"  Combinaison {combo['id']}: aucun jour de publication commun -> ignoree")
        return None

    total_weekdays = count_weekdays(list(wide_complete.index))
    connectivity = build_connectivity(list(wide_complete.columns), geometries)
    # Jours de changement : au moins une region du groupe change de niveau ce jour-la
    # (colonne changement_niveau du CSV ; observe est vrai tous les jours, il ne
    # distingue donc pas les changements).
    if "changement_niveau" in sub.columns:
        chg_flag = sub["changement_niveau"].astype(str).str.strip().str.lower().isin(["true", "1", "1.0"])
        chg_wide = (
            sub.assign(_c=chg_flag)
            .pivot_table(index="day", columns="region_id", values="_c", aggfunc="max")
            .reindex(wide_complete.index)
            .fillna(False)
            .astype(bool)
        )
        changed = chg_wide.any(axis=1)
    else:
        changed = pd.Series(True, index=wide_complete.index)
    wide_changes = wide_complete[changed]
    strata = {
        "all_levels": wide_complete,
        "high_levels": wide_complete[(wide_complete >= HIGH_LEVEL_MIN).any(axis=1)],
        "change_all_levels": wide_changes,
        "change_high_levels": wide_changes[(wide_changes >= HIGH_LEVEL_MIN).any(axis=1)],
    }
    entry = {
        "id": combo["id"],
        "label": combo["label"],
        "cantons": [name_to_code.get(c, c) for c in cantons],
        "kind": "regions" if region_filter else "cantons",
        "regions": [],
    }
    for rid in wide_complete.columns:
        row = sub[sub["region_id"] == rid].iloc[0]
        cname = str(row["canton"])
        reg = {"region_id": int(rid), "canton": name_to_code.get(cname, cname)}
        for lang in ("de", "fr", "it", "en"):
            v = row.get(f"name_{lang}")
            if isinstance(v, str) and v.strip():
                reg[f"name_{lang}"] = v.strip()
        entry["regions"].append(reg)
    for name, wide_stratum in strata.items():
        entry[name] = _stratum_combination_stats(wide_stratum, total_weekdays, connectivity)

    # Serie temporelle (jours actifs communs) pour la bande temporelle.
    entry["timeline"] = {
        "days": [str(d) for d in wide_complete.index],
        "changed": [int(bool(v)) for v in changed.reindex(wide_complete.index)],
        "levels": {str(int(rid)): [int(v) for v in wide_complete[rid]] for rid in wide_complete.columns},
    }

    # Controle : UNION des jours de publication, niveau en vigueur (repli inclus).
    sub_all = df_all[df_all["region_id"].isin(region_filter)] if region_filter else df_all[df_all["canton"].isin(cantons)]
    pub_days = set(sub["day"].astype(str))
    wide_all = sub_all.assign(day=sub_all["day"].astype(str)).pivot_table(index="day", columns="region_id", values="level")
    wide_union = wide_all[wide_all.index.isin(pub_days)].dropna()
    if len(wide_union) > 0:
        entry["union_control"] = {
            "n_days": int(len(wide_union)),
            "concordance_pct": round(float((wide_union.max(axis=1) == wide_union.min(axis=1)).mean() * 100), 1),
        }
    return entry


def load_history() -> pd.DataFrame:
    """Historique observe (IGNIS) avec canton, noms et colonnes derivees.

    Le CSV public est allege (region_id, day, level, reconstruit) : les colonnes
    descriptives viennent du fichier de metadonnees, et `changement_niveau`
    (niveau different de celui de la veille, premier jour exclu) est recalcule ici.
    `observe` (jour de vraie publication, par opposition a un comblement de
    week-end) est reconstitue a partir de l'historique interne brut, qui ne
    contient que les jours publies. Les jours RECONSTRUITS (2014-2022) sont
    exclus : cette analyse porte sur de vraies decisions cantonales.
    """
    df = pd.read_csv(INPUT_CSV)
    if "reconstruit" in df.columns:
        df = df[df["reconstruit"] == 0].drop(columns=["reconstruit"])
    meta = pd.read_csv(METADATA_CSV).drop(
        columns=["legacy_region_nr", "part_region_couverte"], errors="ignore")
    df = df.merge(meta, on="region_id", how="left")
    df = df.sort_values(["region_id", "day"]).reset_index(drop=True)
    prev = df.groupby("region_id")["level"].shift(1)
    df["changement_niveau"] = prev.notna() & (df["level"] != prev)
    if INTERNAL_CSV.exists():
        raw = pd.read_csv(INTERNAL_CSV, usecols=["region", "day"])
        published = set(zip(raw["region"], raw["day"].astype(str)))
        df["observe"] = [(r, str(d)) in published for r, d in zip(df["region_source"], df["day"])]
    else:
        df["observe"] = True
    return df


def main():
    if not INPUT_CSV.exists():
        raise FileNotFoundError(
            f"Fichier introuvable : {INPUT_CSV}. "
            "Lancer d'abord update_waldbrand_pipeline.py pour generer l'historique."
        )

    df = load_history()
    df = df[df["observe"] == True]  # noqa: E712 -- jours ACTIFS (vraie publication), pas de repli week-end ; comparaison explicite plus lisible ici

    data_as_of = str(df["day"].max()) if not df.empty else None

    canton_stats, region_stats = compute_canton_stats(df)

    combinations = {}
    if COMBINATIONS:
        geometries = load_region_geometries()
        df_all = load_history()
        for combo in COMBINATIONS:
            res = compute_combination_stats(df, df_all, combo, geometries)
            if res is not None:
                combinations[combo["id"]] = res
    output = {
        "meta": {
            "data_as_of": data_as_of,
            "n_cantons_analyzed": len(canton_stats),
            "high_level_min": HIGH_LEVEL_MIN,
        },
        "cantons": canton_stats,
        "regions": region_stats,
        "combinations": combinations,
    }

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, separators=(",", ":"))  # compact : limite Vercel 4,5 Mo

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

    for cid, c in combinations.items():
        for stratum in ("all_levels", "high_levels", "change_all_levels", "change_high_levels"):
            st = c.get(stratum)
            if st:
                print(f"  Fusion {c['label']} ({stratum}): identique={st['concordance_pct']}% a +-1={st['within1_pct']}% ({st['n_active_days']} j actifs) -> {st['verdict']}")
            else:
                print(f"  Fusion {c['label']} ({stratum}): pas assez de jours actifs communs")
        uc = c.get("union_control")
        if uc:
            print(f"    controle union : {uc['concordance_pct']}% sur {uc['n_days']} jours")

    print(f"Resultats sauvegardes : {OUTPUT_JSON}")


if __name__ == "__main__":
    main()