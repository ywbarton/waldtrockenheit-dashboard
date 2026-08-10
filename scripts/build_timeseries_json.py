"""
Transforme le CSV quotidien en JSON pret pour le frontend.

v7 : source basculee sur vhi_stratified_daily.csv (notre propre calcul
raster, colonne mean_vhi_global) au lieu de vhi_csv_timeseries.csv (CSV
officiel swisstopo). Raison : bug identifie et confirme cote swisstopo --
missing_data (valeur 110) fuite dans leur calcul de moyenne au lieu d'etre
exclu, biaisant leur vhi_mean a la hausse. Notre propre pipeline filtre
correctement (vhi <= 100), donc plus fiable en attendant leur correction
(delai annonce : jours a semaines). A rebasculer sur le CSV officiel une
fois leur fix confirme et republie.

Reste limite a la periode vegetative (avril-octobre) : l'indice VHI garde
peu de sens en hiver (neige), independamment du probleme ci-dessus.
"""

import json
import os

import pandas as pd

DAILY_CSV = "data/processed/vhi_stratified_daily.csv"
OUTPUT_JSON = "public/data/processed/vhi_timeseries_by_region.json"

DEFICIT_THRESHOLD = 40
ISOLATION_GAP_DAYS = 10
CUTOFF_DATE = pd.Timestamp("2017-04-01")

VEGETATION_START_MONTH = 4
VEGETATION_END_MONTH = 10
VEGETATION_START_DOY = pd.Timestamp(year=2001, month=VEGETATION_START_MONTH, day=1).dayofyear
VEGETATION_END_DOY = pd.Timestamp(year=2001, month=VEGETATION_END_MONTH, day=31).dayofyear

# Reference "fixe" mais provisoire -- a elargir au fil des annees futures.
# Volontairement courte (8 ans) car limitee aux donnees quotidiennes fiables.
REFERENCE_START_YEAR = 2018
REFERENCE_END_YEAR = 2025

RECENT_YEARS_START = 2018  # annees individuelles affichees a partir de


def in_vegetation_period(date_series: pd.Series) -> pd.Series:
    return date_series.dt.month.between(VEGETATION_START_MONTH, VEGETATION_END_MONTH)


def filter_isolated_points(region_df: pd.DataFrame) -> pd.DataFrame:
    region_df = region_df.sort_values("date").reset_index(drop=True)
    dates = region_df["date"]
    gap_before = dates.diff().dt.days
    gap_after = dates.diff(-1).dt.days.abs()
    isolated = (gap_before.isna() | (gap_before > ISOLATION_GAP_DAYS)) & \
               (gap_after.isna() | (gap_after > ISOLATION_GAP_DAYS))
    return region_df[~isolated]


def day_of_year_noleap(date: pd.Timestamp):
    if date.month == 2 and date.day == 29:
        return None
    return pd.Timestamp(year=2001, month=date.month, day=date.day).dayofyear


def compute_region_series(region_df: pd.DataFrame) -> pd.DataFrame:
    region_df = region_df.sort_values("date").reset_index(drop=True)
    region_df = region_df[in_vegetation_period(region_df["date"])].copy()
    region_df["year"] = region_df["date"].dt.year
    region_df["day_of_year"] = region_df["date"].apply(day_of_year_noleap)
    region_df["daily_deficit"] = (DEFICIT_THRESHOLD - region_df["vhi_mean"]).clip(lower=0)
    region_df["deficit_cum"] = region_df.groupby("year")["daily_deficit"].cumsum()
    return region_df


def fill_climatology_grid(ref: pd.DataFrame) -> pd.DataFrame:
    """Reindexe chaque annee de reference sur la grille complete
    jour-de-l'annee (91-304) et reporte la derniere valeur connue dans les
    trous (report en avant -- legitime pour une somme cumulee : on ne sait
    pas de combien le deficit a progresse ce jour-la, mais il n'a pas
    diminue). Sans ca, le jeu d'annees contribuant a la mediane change d'un
    jour a l'autre au gre des trous, ce qui peut faire "descendre"
    artificiellement une mediane qui ne devrait jamais pouvoir baisser."""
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


def build_climatology(region_df: pd.DataFrame) -> dict:
    ref = region_df[
        (region_df["year"] >= REFERENCE_START_YEAR) &
        (region_df["year"] <= REFERENCE_END_YEAR) &
        (region_df["day_of_year"].notna())
    ]
    ref = fill_climatology_grid(ref)
    if ref.empty:
        return None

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

    # Lissage de la mediane (moyenne mobile 7 jours) -- la mediane brute
    # peut presenter de petits "coudes" quand l'annee mediane change d'un
    # jour a l'autre ; c'est un artefact de calcul, pas un vrai signal.
    median_series = pd.Series([r["median"] for r in rows])
    median_smoothed = median_series.rolling(21, center=True, min_periods=1).mean().round(1)

    return {
        "reference_period": f"{REFERENCE_START_YEAR}-{REFERENCE_END_YEAR}",
        "day_of_year": [r["day_of_year"] for r in rows],
        "min": [r["min"] for r in rows],
        "min_year": [r["min_year"] for r in rows],
        "p10": [r["p10"] for r in rows],
        "median": median_smoothed.tolist(),
        "p90": [r["p90"] for r in rows],
        "max": [r["max"] for r in rows],
        "max_year": [r["max_year"] for r in rows],
    }


def build_recent_years(region_df: pd.DataFrame) -> dict:
    today = pd.Timestamp.today().normalize()
    recent = region_df[(region_df["year"] >= RECENT_YEARS_START) & region_df["day_of_year"].notna()]

    years_out = {}
    for year, year_df in recent.groupby("year"):
        year_df = year_df.sort_values("date")
        veg_start = pd.Timestamp(year=year, month=VEGETATION_START_MONTH, day=1)
        veg_end = pd.Timestamp(year=year, month=VEGETATION_END_MONTH, day=31)
        days_elapsed = (min(veg_end, today) - veg_start).days + 1
        n_real = len(year_df)  # tout est reel maintenant (plus d'interpolation)
        coverage_pct = round(100 * n_real / days_elapsed, 1) if days_elapsed > 0 else 0

        years_out[str(int(year))] = {
            "dates": year_df["date"].dt.strftime("%Y-%m-%d").tolist(),
            "day_of_year": [int(d) for d in year_df["day_of_year"].tolist()],
            "vhi_mean": year_df["vhi_mean"].round(1).tolist(),
            "deficit_cum": year_df["deficit_cum"].round(1).tolist(),
            "availability_pct": [None] * len(year_df),  # non fourni par notre pipeline raster
            "coverage_pct": coverage_pct,
        }
    return years_out


def main():
    daily_df = pd.read_csv(DAILY_CSV, parse_dates=["date"])
    daily_df = daily_df.rename(columns={"region_id": "REGION_NR", "mean_vhi_global": "vhi_mean"})
    daily_df["vhi_mean"] = pd.to_numeric(daily_df["vhi_mean"], errors="coerce")
    daily_df = daily_df.dropna(subset=["vhi_mean"])
    daily_df = daily_df[daily_df["date"] >= CUTOFF_DATE]

    all_region_ids = sorted(daily_df["REGION_NR"].unique())

    output = {}
    for region_id in all_region_ids:
        region_key = str(int(region_id))

        region_part = daily_df[daily_df["REGION_NR"] == region_id][["date", "vhi_mean"]]
        region_part = filter_isolated_points(region_part)
        if region_part.empty:
            continue

        region_series = compute_region_series(region_part)

        output[region_key] = {
            "climatology": build_climatology(region_series),
            "years": build_recent_years(region_series),
        }

    os.makedirs(os.path.dirname(OUTPUT_JSON), exist_ok=True)
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False)

    print(f"Exporte : {OUTPUT_JSON}")
    print(f"{len(output)} regions. Climatologie sur {REFERENCE_START_YEAR}-{REFERENCE_END_YEAR} (donnees reelles uniquement).")

    if output:
        sample_id, sample = next(iter(output.items()))
        clim = sample["climatology"]
        max_val = max(clim["max"])
        max_val_idx = clim["max"].index(max_val)
        print(f"\nRegion {sample_id} : deficit max = {max_val} "
              f"(en {clim['max_year'][max_val_idx]}, jour {clim['day_of_year'][max_val_idx]})")
        print(f"Annees individuelles : {sorted(sample['years'].keys())}")


if __name__ == "__main__":
    main()