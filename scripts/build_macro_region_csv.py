"""
Regroupe les 38 regions d'alerte existantes en 5 grandes zones forestieres
(type IFN : Jura, Plateau, Prealpes/Alpes du Nord, Alpes, Sud des Alpes),
par moyenne ponderee par nombre de pixels -- sans retoucher aux rasters ni
a la logique de calcul deja validee.

*** A VERIFIER AVANT UTILISATION *** : la table REGION_TO_MACRO ci-dessous
est une premiere attribution basee sur la geographie generale, pas une
analyse geometrique precise. Cas ou j'hesite le plus (a corriger si besoin) :
- Bas-Emmental (33) et Haut-Emmental (38) -> mis en Prealpes, pourraient
  etre Plateau selon la limite exacte
- Gruyere (36) -> mis en Prealpes, coherent normalement
- Chablais (57) -> mis en Alpes, zone de transition Prealpes/Alpes
- Haute-Engadine (67) / Basse-Engadine (68) -> mis en Alpes (bassin du
  Danube/Inn), pas en Sud des Alpes malgre leur position a l'est
- Suisse centrale partie ouest/est (40, 44) -> mis en Alpes, zone de
  transition Prealpes/Alpes selon les communes exactes

Sortie : reutilise directement les fonctions de build_timeseries_json.py
(climatologie, annees recentes) -- meme logique deja testee, juste appliquee
a des groupes differents. Les 5 zones recoivent des ID numeriques 901-905
pour rester compatibles avec le code existant (qui caste les ID en entier),
et sont ajoutees a cote des 38 regions dans le JSON final, pas a la place.
"""

import json
import os

import pandas as pd

import build_timeseries_json as base  # reutilise la logique deja validee

DAILY_CSV = "data/processed/vhi_stratified_daily.csv"  # a colonnes region_id/mean_vhi_global/pixel_count_global
OUTPUT_JSON = "public/data/processed/vhi_timeseries_by_region.json"  # meme fichier, on y AJOUTE les macro-regions

# *** A VERIFIER / CORRIGER ***
REGION_TO_MACRO = {
    31: "Jura", 54: "Jura", 53: "Jura",
    34: "Plateau", 37: "Plateau", 39: "Plateau", 42: "Plateau", 43: "Plateau",
    55: "Plateau", 56: "Plateau", 32: "Plateau",
    33: "Prealpes", 38: "Prealpes", 36: "Prealpes",
    35: "Alpes", 41: "Alpes", 40: "Alpes", 44: "Alpes", 45: "Alpes",
    46: "Alpes", 47: "Alpes", 48: "Alpes", 49: "Alpes", 50: "Alpes",
    51: "Alpes", 52: "Alpes", 57: "Alpes", 58: "Alpes", 59: "Alpes",
    60: "Alpes", 61: "Alpes", 67: "Alpes", 68: "Alpes",
    62: "Sud des Alpes", 63: "Sud des Alpes", 64: "Sud des Alpes",
    65: "Sud des Alpes", 66: "Sud des Alpes",
}

MACRO_PSEUDO_ID = {
    "Jura": 901, "Plateau": 902, "Prealpes": 903, "Alpes": 904, "Sud des Alpes": 905,
}


def aggregate_to_macro(daily_df: pd.DataFrame) -> pd.DataFrame:
    daily_df = daily_df.copy()
    daily_df["macro"] = daily_df["region_id"].map(REGION_TO_MACRO)
    daily_df = daily_df.dropna(subset=["macro", "mean_vhi_global"])

    def weighted_mean(g):
        w = g["pixel_count_global"]
        return pd.Series({
            "vhi_mean": (g["mean_vhi_global"] * w).sum() / w.sum() if w.sum() > 0 else g["mean_vhi_global"].mean(),
        })

    agg = daily_df.groupby(["date", "macro"]).apply(weighted_mean, include_groups=False).reset_index()
    agg["REGION_NR"] = agg["macro"].map(MACRO_PSEUDO_ID)
    return agg[["date", "REGION_NR", "vhi_mean"]]


def main():
    daily_df = pd.read_csv(DAILY_CSV, parse_dates=["date"])
    macro_df = aggregate_to_macro(daily_df)
    macro_df = macro_df[macro_df["date"] >= base.CUTOFF_DATE]

    # Charge le JSON existant (38 regions) pour y AJOUTER les macro-regions,
    # sans les ecraser
    output = {}
    if os.path.exists(OUTPUT_JSON):
        with open(OUTPUT_JSON, encoding="utf-8") as f:
            output = json.load(f)

    for macro_name, pseudo_id in MACRO_PSEUDO_ID.items():
        region_part = macro_df[macro_df["REGION_NR"] == pseudo_id][["date", "vhi_mean"]]
        region_part = base.filter_isolated_points(region_part)
        if region_part.empty:
            print(f"Pas de donnees pour {macro_name}, ignore.")
            continue

        region_series = base.compute_region_series(region_part)
        output[str(pseudo_id)] = {
            "climatology": base.build_climatology(region_series),
            "years": base.build_recent_years(region_series),
        }
        print(f"{macro_name} (ID {pseudo_id}) : OK")

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False)

    print(f"\nExporte (mis a jour) : {OUTPUT_JSON}")
    print("Noms a ajouter manuellement dans regionNamesByLang (app.js) :")
    for macro_name, pseudo_id in MACRO_PSEUDO_ID.items():
        print(f"  {pseudo_id}: \"{macro_name}\"")


if __name__ == "__main__":
    main()