"""
Analyse de l'harmonisation des niveaux d'alerte au sein de chaque canton :
un canton qui applique systematiquement le meme niveau a toutes ses regions
d'alerte ne tire pas vraiment parti d'un decoupage spatial fin -- ce script
quantifie ca a partir de l'historique quotidien deja produit par le
pipeline principal (update_waldbrand_pipeline.py).

FILTRE "JOURS ACTIFS" (applique a TOUS les indicateurs ci-dessous) :
seuls les jours ou au moins une region du canton atteint le niveau
ACTIVE_DAY_MIN_LEVEL ou plus sont pris en compte. Les longues periodes
calmes ou tout le canton est au niveau 1 creent un accord/une concordance
triviale qui ne dit rien de la vraie similarite entre regions pendant les
episodes qui comptent reellement -- les exclure uniformement evite que
chaque indicateur ait sa propre notion (incoherente) de "jour pertinent".

Metriques calculees PAR CANTON (cantons a >=2 regions et >=5 jours actifs) :
- concordance_pct       : % de jours actifs ou toutes les regions du
                          canton ont exactement le meme niveau.
- n_clusters_proposed   : nombre de groupes proposes par le clustering
                          hierarchique CONTRAINT SPATIALEMENT (voir plus
                          bas).

Regroupement objectif par region (dans regions{} de chaque canton) :
- cluster_id / cluster_size : groupe propose par clustering hierarchique
                          CONTRAINT SPATIALEMENT (methode moyenne), sur
                          une distance = 1 - taux d'accord (jours actifs)
                          entre paires de regions -- MAIS deux regions ne
                          peuvent etre fusionnees que si elles sont
                          effectivement limitrophes (frontieres qui se
                          touchent). Sans cette contrainte, le clustering
                          purement statistique peut regrouper des regions
                          climatiquement et geographiquement tres
                          eloignees qui se ressemblent par coincidence
                          (signal meteo a grande echelle partage), ce qui
                          ne fait aucun sens pour proposer un decoupage
                          administratif alternatif.

Seules les lignes avec observe=True sont utilisees en amont (les jours
combles le weekend ne sont que des repetitions de la derniere valeur
connue, region par region independamment -- les inclure gonflerait
l'echantillon sans apporter de vraie decision cantonale supplementaire).

Sortie : public/data/processed/canton_harmonization.json
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import shape

INPUT_CSV = Path("public/data/processed/waldbrand_niveaux_history.csv")
OUTPUT_JSON = Path("public/data/processed/canton_harmonization.json")
REGIONS_GEOJSON = Path("public/data/processed/waldbrand_regions.geojson")

MIN_REGIONS_PER_CANTON = 2  # cantons a une seule region exclus (rien a harmoniser)
MIN_ACTIVE_DAYS = 5  # sous ce seuil, resultats juges trop peu fiables -> canton exclu

# Un jour n'est pris en compte pour TOUS les indicateurs que si au moins
# une region du canton atteint ce niveau ou plus ce jour-la -- exclut les
# longues periodes calmes ou tout le canton est au niveau 1, qui gonflent
# artificiellement l'accord/la concordance sans rien dire de la vraie
# similarite entre regions pendant les episodes qui comptent.
ACTIVE_DAY_MIN_LEVEL = 2

# Deux regions sont proposees dans le meme groupe si elles recoivent le
# meme niveau au moins ce pourcentage des jours actifs ET qu'elles sont
# limitrophes. Seuil ajustable : plus il est BAS, plus le clustering est
# permissif (propose PLUS de fusions, donc MOINS de groupes).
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


def compute_canton_stats(df: pd.DataFrame) -> tuple[dict, dict]:
    """Calcule les metriques par canton ET par region, sur les jours
    actifs uniquement. df doit contenir au minimum les colonnes :
    canton, region_id, day, level, observe.

    Retourne (canton_stats, region_stats)."""
    canton_results = {}
    region_results = {}
    geometries = load_region_geometries()

    for canton, canton_df in df.groupby("canton"):
        region_ids = sorted(canton_df["region_id"].dropna().unique())
        if len(region_ids) < MIN_REGIONS_PER_CANTON:
            continue

        # Tableau large : une ligne par jour, une colonne par region_id
        wide = canton_df.pivot_table(index="day", columns="region_id", values="level")
        wide_complete = wide.dropna()  # jours ou TOUTES les regions du canton ont une valeur

        if wide_complete.empty:
            continue

        # --- Filtre jours actifs, applique uniformement a tous les
        #     indicateurs ci-dessous ---
        active_mask = (wide_complete >= ACTIVE_DAY_MIN_LEVEL).any(axis=1)
        active = wide_complete[active_mask]

        if len(active) < MIN_ACTIVE_DAYS:
            print(f"  {canton}: seulement {len(active)} jour(s) actif(s) (< {MIN_ACTIVE_DAYS}) -> exclu")
            continue

        # --- Concordance ---
        row_max = active.max(axis=1)
        row_min = active.min(axis=1)
        concordance_pct = float((row_max == row_min).mean() * 100)

        # --- Regroupement objectif par clustering contraint spatialement ---
        connectivity = build_connectivity(list(active.columns), geometries)
        cluster_labels = build_region_clusters(active, connectivity)
        n_clusters_proposed = len(set(cluster_labels.values()))
        cluster_sizes = pd.Series(list(cluster_labels.values())).value_counts().to_dict()

        canton_results[canton] = {
            "n_regions": len(region_ids),
            "n_active_days": int(len(active)),
            "concordance_pct": round(concordance_pct, 1),
            "n_clusters_proposed": n_clusters_proposed,
        }

        for region_id in active.columns:
            cid = cluster_labels[region_id]
            region_results[str(int(region_id))] = {
                "canton": canton,
                "n_active_days": int(len(active)),
                "cluster_id": int(cid),
                "cluster_size": int(cluster_sizes[cid]),
            }

    return canton_results, region_results


def main():
    if not INPUT_CSV.exists():
        raise FileNotFoundError(
            f"Fichier introuvable : {INPUT_CSV}. "
            "Lancer d'abord update_waldbrand_pipeline.py pour generer l'historique."
        )

    df = pd.read_csv(INPUT_CSV)
    df = df[df["observe"] == True]  # noqa: E712 -- comparaison explicite plus lisible ici

    data_as_of = str(df["day"].max()) if not df.empty else None

    canton_stats, region_stats = compute_canton_stats(df)
    output = {
        "meta": {
            "data_as_of": data_as_of,
            "n_cantons_analyzed": len(canton_stats),
        },
        "cantons": canton_stats,
        "regions": region_stats,
    }

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Donnees a jour au : {data_as_of}")
    print(f"{len(canton_stats)} canton(s) analyse(s) (>= {MIN_REGIONS_PER_CANTON} regions).")
    for canton, s in sorted(canton_stats.items(), key=lambda kv: kv[1]["concordance_pct"]):
        print(f"  {canton}: concordance={s['concordance_pct']}% ({s['n_active_days']} jours actifs), "
              f"groupes proposes={s['n_clusters_proposed']}/{s['n_regions']} regions")

    most_grouped = sorted(canton_results_list := canton_stats.items(), key=lambda kv: kv[1]["n_clusters_proposed"] / kv[1]["n_regions"])
    print("Cantons les plus regroupables (peu de groupes par rapport au nombre de regions) :")
    for canton, s in most_grouped[:5]:
        print(f"  {canton}: {s['n_clusters_proposed']}/{s['n_regions']} groupes proposes")

    print(f"Resultats sauvegardes : {OUTPUT_JSON}")


if __name__ == "__main__":
    main()