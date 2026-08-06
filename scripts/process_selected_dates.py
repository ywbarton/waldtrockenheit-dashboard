"""
Traite une liste de dates choisies (raster complet + stratification foret)
et accumule les resultats dans un JSON indexe par date, pour alimenter la
partie "recente / selectionnee" du dashboard (comparaison feuillus/resineux/
mixte), en complement de la tendance longue basee sur le CSV agrege.

Prerequis : avoir lance build_region_raster.py une fois au prealable.
"""

import json
import os

import fetch_stac
import stats_core

OUTPUT_JSON = "public/data/processed/vhi_stats_by_region_timeseries.json"

# A adapter : dates recentes (hebdo depuis le debut de la saison de stress)
# + dates de comparaison sur les annees precedentes (ex. meme semaine)
DATES_TO_PROCESS = [
    "2026-07-14",
    "2026-07-21",
    "2026-07-28",
    "2026-07-30",
    # "2025-07-30",  # comparaison annee precedente, meme date
    # "2024-07-30",
]


def load_existing(path: str) -> dict:
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def main():
    os.makedirs(os.path.dirname(OUTPUT_JSON), exist_ok=True)
    results = load_existing(OUTPUT_JSON)

    for date_str in DATES_TO_PROCESS:
        if date_str in results:
            print(f"{date_str} deja present, on passe.")
            continue

        print(f"\n=== Traitement {date_str} ===")
        try:
            vhi_path, actual_date = fetch_stac.fetch_raster(date_str)
        except Exception as e:
            print(f"  Impossible de recuperer le raster pour {date_str}: {e}")
            continue

        stats = stats_core.compute_region_foresttype_stats(vhi_path)
        results[date_str] = stats

        with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"  {len(stats)} regions calculees, sauvegarde intermediaire OK.")

    print(f"\nTermine. Resultats dans {OUTPUT_JSON}")


if __name__ == "__main__":
    main()