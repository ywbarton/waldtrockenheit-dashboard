"""
Serie MENSUELLE longue du VHI par region d'alerte (1991 -> aujourd'hui), pour
situer l'annee en cours par rapport a toute la serie.

Sources (deux produits DIFFERENTS, a ne pas confondre) :
- 1991-2016 : items MENSUELS de swissEO VHI v100 (composites Landsat 30 m + 
  temperature Meteosat), CSV agreges par region d'alerte
  (data/processed/vhi_csv_timeseries_pre2017.csv, produit par
  fetch_vhi_pre2017.py). Une valeur par mois.
- 2018 -> aujourd'hui : moyenne mensuelle des valeurs QUOTIDIENNES (Sentinel-2,
  10 m) de notre propre calcul raster (vhi_stratified_daily.csv, colonne
  mean_vhi_global). 2017 est laisse vide (pas de calcul propre ; le CSV officiel
  n'est volontairement pas melange).
Les deux produits sont calcules par rapport a la meme reference 1991-2020. Un
test d'homogeneite (moyennes mensuelles 1991-2016 vs 2018-2025) montre une bonne
coherence de juillet a septembre, mais des ecarts de +13 a +23 points en avril,
mai, juin et octobre : seuls les mois RANKED_MONTHS sont donc classes dans
l'interface.

Sortie : public/data/processed/vhi_monthly_longterm.json
"""
import calendar
import datetime
import json

import pandas as pd

PRE_CSV = "data/processed/vhi_csv_timeseries_pre2017.csv"
POST_CSV = "data/processed/vhi_stratified_daily.csv"
OUTPUT_JSON = "public/data/processed/vhi_monthly_longterm.json"

SEASON_MONTHS = [4, 5, 6, 7, 8, 9, 10]
RANKED_MONTHS = [7, 8, 9]          # mois comparables entre les deux produits
FIRST_DAILY_YEAR = 2018
MIN_COMPLETE_SHARE = 0.9           # part de jours presents pour un mois "complet"


def main():
    pre = pd.read_csv(PRE_CSV, parse_dates=["date"])
    pre = pre[pre["date"].dt.month.isin(SEASON_MONTHS)]
    pre = pre.assign(year=pre["date"].dt.year, month=pre["date"].dt.month)
    pre = pre.rename(columns={"REGION_NR": "region_id", "vhi_mean": "vhi"})
    pre_m = pre[["region_id", "year", "month", "vhi"]].copy()

    post = pd.read_csv(POST_CSV, parse_dates=["date"])
    post = post[(post["date"].dt.year >= FIRST_DAILY_YEAR) & post["date"].dt.month.isin(SEASON_MONTHS)]
    post = post.assign(year=post["date"].dt.year, month=post["date"].dt.month)
    post = post.dropna(subset=["mean_vhi_global"])
    g = post.groupby(["region_id", "year", "month"])
    post_m = g["mean_vhi_global"].mean().rename("vhi").reset_index()
    ndays = g["date"].nunique().rename("n_days").reset_index()

    # Mois "partiels" (saison en cours, donnees manquantes) : calcule sur la
    # region ayant le plus de jours, puis signale globalement.
    n_max = ndays.groupby(["year", "month"])["n_days"].max().reset_index()
    partial = []
    for _, r in n_max.iterrows():
        dim = calendar.monthrange(int(r["year"]), int(r["month"]))[1]
        if r["n_days"] < MIN_COMPLETE_SHARE * dim:
            partial.append([int(r["year"]), int(r["month"])])

    allm = pd.concat([pre_m, post_m], ignore_index=True)
    allm["region_id"] = allm["region_id"].astype(int)
    years = list(range(1991, int(allm["year"].max()) + 1))

    regions = {}
    for rid, sub in allm.groupby("region_id"):
        by = {(int(y), int(m)): float(v) for y, m, v in zip(sub["year"], sub["month"], sub["vhi"])}
        regions[str(rid)] = {
            str(m): [round(by[(y, m)], 1) if (y, m) in by else None for y in years]
            for m in SEASON_MONTHS
        }

    out = {
        "meta": {
            "generated": datetime.date.today().isoformat(),
            "years": years,
            "ranked_months": RANKED_MONTHS,
            "season_months": SEASON_MONTHS,
            "resolution_30m": [1991, 2016],
            "resolution_10m": [FIRST_DAILY_YEAR, years[-1]],
            "partial": partial,
        },
        "regions": regions,
    }
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"{len(regions)} regions, {len(years)} annees, mois partiels : {partial}")
    print(f"Sortie : {OUTPUT_JSON}")


if __name__ == "__main__":
    main()
