"""
Analyse de l'harmonisation des niveaux d'alerte au sein de chaque canton :
un canton qui applique systematiquement le meme niveau a toutes ses regions
d'alerte ne tire pas vraiment parti d'un decoupage spatial fin -- ce script
quantifie ca a partir de l'historique quotidien deja produit par le
pipeline principal (update_waldbrand_pipeline.py).

Metriques calculees par canton (cantons a >=2 regions uniquement) :
- concordance_pct     : % de jours ou toutes les regions du canton ont
                        exactement le meme niveau (candidat direct a la
                        question "le decoupage fin sert-il a quelque chose").
- mean_spearman       : correlation de Spearman moyenne entre paires de
                        regions du canton (detecte un decalage systematique
                        coherent, ex. toujours +1, meme si jamais identique).
- n_distinct_combos   : nombre de combinaisons de niveaux distinctes
                        observees parmi les regions du canton (peu de
                        combinaisons = sous-utilisation du decoupage).
- misrepresentation_pct : si on fusionnait les regions en une seule valeur
                        (mediane arrondie), % de jours ou au moins une
                        region aurait ete mal representee -- traduit
                        l'enjeu concret d'une fusion.

Seules les lignes avec observe=True sont utilisees (les jours combles le
weekend ne sont que des repetitions de la derniere valeur connue, region
par region independamment -- les inclure gonflerait l'echantillon sans
apporter de vraie decision cantonale supplementaire).

Sortie : public/data/processed/canton_harmonization.json
"""

import json
from itertools import combinations
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr

INPUT_CSV = Path("public/data/processed/waldbrand_niveaux_history.csv")
OUTPUT_JSON = Path("public/data/processed/canton_harmonization.json")

MIN_REGIONS_PER_CANTON = 2  # cantons a une seule region exclus (rien a harmoniser)


def compute_canton_stats(df: pd.DataFrame) -> dict:
    """Calcule les 4 metriques par canton. df doit contenir au minimum les
    colonnes : canton, region_id, day, level, observe."""
    results = {}

    for canton, canton_df in df.groupby("canton"):
        region_ids = sorted(canton_df["region_id"].dropna().unique())
        if len(region_ids) < MIN_REGIONS_PER_CANTON:
            continue

        # Tableau large : une ligne par jour, une colonne par region_id
        wide = canton_df.pivot_table(index="day", columns="region_id", values="level")
        wide_complete = wide.dropna()  # jours ou TOUTES les regions du canton ont une valeur

        if wide_complete.empty:
            continue

        # --- 1. Concordance ---
        row_max = wide_complete.max(axis=1)
        row_min = wide_complete.min(axis=1)
        concordance_pct = float((row_max == row_min).mean() * 100)

        # --- 2. Spearman moyen entre paires de regions ---
        pair_corrs = []
        for col_a, col_b in combinations(wide_complete.columns, 2):
            series_a = wide_complete[col_a]
            series_b = wide_complete[col_b]
            if series_a.nunique() < 2 or series_b.nunique() < 2:
                continue  # correlation non definie si une serie est constante
            corr, _ = spearmanr(series_a, series_b)
            if pd.notna(corr):
                pair_corrs.append(corr)
        mean_spearman = float(sum(pair_corrs) / len(pair_corrs)) if pair_corrs else None

        # --- 3. Nombre de combinaisons distinctes ---
        n_distinct_combos = int(wide_complete.drop_duplicates().shape[0])

        # --- 4. Taux de mauvaise representation si fusion (mediane arrondie) ---
        canton_median = wide_complete.median(axis=1).round()
        misrepresented = wide_complete.ne(canton_median, axis=0).any(axis=1)
        misrepresentation_pct = float(misrepresented.mean() * 100)

        results[canton] = {
            "n_regions": len(region_ids),
            "n_days_analyzed": int(len(wide_complete)),
            "concordance_pct": round(concordance_pct, 1),
            "mean_spearman": round(mean_spearman, 3) if mean_spearman is not None else None,
            "n_distinct_combos": n_distinct_combos,
            "misrepresentation_pct": round(misrepresentation_pct, 1),
        }

    return results


def main():
    if not INPUT_CSV.exists():
        raise FileNotFoundError(
            f"Fichier introuvable : {INPUT_CSV}. "
            "Lancer d'abord update_waldbrand_pipeline.py pour generer l'historique."
        )

    df = pd.read_csv(INPUT_CSV)
    df = df[df["observe"] == True]  # noqa: E712 -- comparaison explicite plus lisible ici

    stats = compute_canton_stats(df)

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    print(f"{len(stats)} canton(s) analyse(s) (>= {MIN_REGIONS_PER_CANTON} regions).")
    for canton, s in sorted(stats.items(), key=lambda kv: kv[1]["concordance_pct"]):
        print(f"  {canton}: concordance={s['concordance_pct']}%, "
              f"spearman={s['mean_spearman']}, combos={s['n_distinct_combos']}, "
              f"mauvaise repr. si fusion={s['misrepresentation_pct']}%")
    print(f"Resultats sauvegardes : {OUTPUT_JSON}")


if __name__ == "__main__":
    main()