"""
Transforme data/processed/vhi_stratified_daily.csv (sortie de
process_daily_stratified.py) en JSON pret pour le frontend, par region et
par type de foret (feuillus / resineux -- mixte volontairement ecarte,
cf. discussion sur la pertinence scientifique).

Meme structure que build_timeseries_json.py (climatology + years), mais
sans interpolation -- ce sont de vraies mesures quotidiennes issues du
raster, les trous restent des trous (pas de fabrication de donnees).
"""

import json
import os

import pandas as pd

INPUT_CSV = "data/processed/vhi_stratified_daily.csv"
OUTPUT_JSON = "public/data/processed/vhi_stratified_timeseries_by_region.json"

DEFICIT_THRESHOLD = 40
FOREST_TYPES = ["feuillus", "resineux"]  # mixte ecarte, cf. discussion

REFERENCE_START_YEAR = 2018
REFERENCE_END_YEAR = 2025
VEGETATION_START_DOY = pd.Timestamp(year=2001, month=4, day=1).dayofyear
VEGETATION_END_DOY = pd.Timestamp(year=2001, month=10, day=31).dayofyear
RECENT_YEARS_START = 2018


def day_of_year_noleap(date: pd.Timestamp):
    if date.month == 2 and date.day == 29:
        return None
    return pd.Timestamp(year=2001, month=date.month, day=date.day).dayofyear


def compute_type_series(df_type: pd.DataFrame) -> pd.DataFrame:
    df_type = df_type.sort_values("date").reset_index(drop=True)
    df_type["year"] = df_type["date"].dt.year
    df_type["day_of_year"] = df_type["date"].apply(day_of_year_noleap)
    df_type = df_type[df_type["day_of_year"].notna()]
    df_type["daily_deficit"] = (DEFICIT_THRESHOLD - df_type["vhi_mean"]).clip(lower=0)
    df_type["deficit_cum"] = df_type.groupby("year")["daily_deficit"].cumsum()
    return df_type


def fill_climatology_grid(ref: pd.DataFrame) -> pd.DataFrame:
    """Meme correctif que build_timeseries_json.py : reindexe chaque annee
    sur la grille complete jour-de-l'annee et reporte en avant dans les
    trous, pour garantir un jeu d'annees constant a chaque jour (sinon la
    mediane peut sembler baisser artificiellement quand une annee "haute"
    manque un jour donne)."""
    full_doy = range(VEGETATION_START_DOY, VEGETATION_END_DOY + 1)
    filled_parts = []
    for year, year_df in ref.groupby("year"):
        year_df = year_df.set_index("day_of_year").sort_index()
        year_df = year_df.reindex(full_doy)
        year_df["deficit_cum"] = year_df["deficit_cum"].ffill()
        year_df["year"] = year
        year_df = year_df.dropna(subset=["deficit_cum"]).reset_index().rename(columns={"index": "day_of_year"})
        filled_parts.append(year_df[["year", "day_of_year", "deficit_cum"]])
    return pd.concat(filled_parts, ignore_index=True)


def build_climatology(df_type: pd.DataFrame) -> dict:
    ref = df_type[
        (df_type["year"] >= REFERENCE_START_YEAR) &
        (df_type["year"] <= REFERENCE_END_YEAR)
    ]
    if ref.empty:
        return None
    ref = fill_climatology_grid(ref)

    def year_at_extreme(s, which):
        idx = s.idxmax() if which == "max" else s.idxmin()
        return int(ref.loc[idx, "year"])

    rows = []
    for doy, s in ref.groupby("day_of_year")["deficit_cum"]:
        rows.append({
            "day_of_year": int(doy),
            "min": round(float(s.min()), 1),
            "min_year": year_at_extreme(s, "min"),
            "p10": round(float(s.quantile(0.10)), 1),
            "median": round(float(s.median()), 1),
            "p90": round(float(s.quantile(0.90)), 1),
            "max": round(float(s.max()), 1),
            "max_year": year_at_extreme(s, "max"),
        })
    rows.sort(key=lambda r: r["day_of_year"])

    median_series = pd.Series([r["median"] for r in rows])
    median_smoothed = median_series.rolling(21, center=True, min_periods=1).mean().round(1)

    return {
        "reference_period": f"{REFERENCE_START_YEAR}-{REFERENCE_END_YEAR}",
        "day_of_year": [r["day_of_year"] for r in rows],
        "median": median_smoothed.tolist(),
        "min": [r["min"] for r in rows],
        "min_year": [r["min_year"] for r in rows],
        "p90": [r["p90"] for r in rows],
        "max": [r["max"] for r in rows],
        "max_year": [r["max_year"] for r in rows],
    }


def build_recent_years(df_type: pd.DataFrame) -> dict:
    today = pd.Timestamp.today().normalize()
    recent = df_type[df_type["year"] >= RECENT_YEARS_START]

    years_out = {}
    for year, year_df in recent.groupby("year"):
        year_df = year_df.sort_values("date")
        veg_start = pd.Timestamp(year=year, month=4, day=1)
        veg_end = pd.Timestamp(year=year, month=10, day=31)
        days_elapsed = (min(veg_end, today) - veg_start).days + 1
        coverage_pct = round(100 * len(year_df) / days_elapsed, 1) if days_elapsed > 0 else 0

        years_out[str(int(year))] = {
            "dates": year_df["date"].dt.strftime("%Y-%m-%d").tolist(),
            "day_of_year": [int(d) for d in year_df["day_of_year"].tolist()],
            "vhi_mean": year_df["vhi_mean"].round(1).tolist(),
            "deficit_cum": year_df["deficit_cum"].round(1).tolist(),
            "pixel_count": year_df["pixel_count"].tolist(),
            "coverage_pct": coverage_pct,
        }
    return years_out


def main():
    if not os.path.exists(INPUT_CSV):
        print(f"ATTENTION : {INPUT_CSV} introuvable. Lancez process_daily_stratified.py d'abord.")
        return

    df = pd.read_csv(INPUT_CSV, parse_dates=["date"])

    output = {}
    for region_id, region_df in df.groupby("region_id"):
        region_key = str(int(region_id))
        output[region_key] = {}

        for forest_type in FOREST_TYPES:
            df_type = region_df[["date", f"mean_vhi_{forest_type}", f"pixel_count_{forest_type}"]].copy()
            df_type = df_type.rename(columns={
                f"mean_vhi_{forest_type}": "vhi_mean",
                f"pixel_count_{forest_type}": "pixel_count",
            })
            df_type = df_type.dropna(subset=["vhi_mean"])
            if df_type.empty:
                continue

            series = compute_type_series(df_type)
            output[region_key][forest_type] = {
                "climatology": build_climatology(series),
                "years": build_recent_years(series),
            }

    os.makedirs(os.path.dirname(OUTPUT_JSON), exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False)

    print(f"Exporte : {OUTPUT_JSON}")
    print(f"{len(output)} regions.")

    if output:
        sample_id = next(iter(output))
        for forest_type in FOREST_TYPES:
            if forest_type in output[sample_id]:
                years = sorted(output[sample_id][forest_type]["years"].keys())
                print(f"Region {sample_id} / {forest_type} : annees disponibles {years}")


if __name__ == "__main__":
    main()