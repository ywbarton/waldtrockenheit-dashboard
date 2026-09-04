"""
Etape 2 : calcul complet des 6 indices FWI sur un point unique (Sion VS,
vallee alpine seche deja mentionnee comme cas d'usage), a partir des
donnees ICON-CH1-EPS horaires du run 00h UTC.

Prealable : avoir execute fetch_icon_data.py une premiere fois pour
confirmer que la recuperation fonctionne (voir noms de variables
confirmes : T_2M, TD_2M, U_10M, V_10M, TOT_PREC).

Installation :
    pip install "git+https://github.com/gagreene/cffdrs.git"
    pip install earthkit-data-meteoswiss-opendata

ATTENTION -- points a verifier empiriquement une fois que tu as de vraies
donnees (je n'ai pas d'acces reseau a data.geo.admin.ch pour les valider
moi-meme) :
1. TOT_PREC est-il cumule depuis le debut du run, ou deja increment par
   pas de temps ? Le script suppose CUMULE (convention ICON standard) et
   fait un diff() -- verifie que ca donne des valeurs positives et
   raisonnables (pas de saut geant a minuit).
2. La docstring de dailyISI (gagreene/cffdrs) mentionne utiliser le FFMC
   de la VEILLE pour l'ISI journalier -- phrasing ambigu par rapport a la
   methode Van Wagner standard (qui utilise normalement le FFMC du jour
   meme, fraichement calcule). Le script ci-dessous utilise le FFMC du
   jour (interpretation standard) -- a confirmer avant tout usage
   operationnel.
3. Le pas de temps choisi pour "midi local" (heure UTC) suppose l'heure
   d'ete (CEST, UTC+2) -- a ajuster selon la saison reelle du test.
"""

import datetime as dt

import earthkit.data as ekd
import numpy as np
from cffdrs import cffwis

# --- Point de test : Sion (VS) ---
SION_LAT = 46.23
SION_LON = 7.36

# Heure locale approximative de midi en UTC -- CEST (UTC+2) en ete,
# CET (UTC+1) en hiver. A ajuster selon la date reelle du test.
NOON_UTC_HOUR = 10  # 12h00 CEST = 10h00 UTC

# Valeurs de demarrage standard (debut de saison), en l'absence
# d'historique reel pour l'instant (cf. discussion sur le spin-up du DC).
FFMC0_START = 85.0
DMC0_START = 6.0
DC0_START = 15.0


def fetch_variable(variable: str, ref_time: dt.datetime, hours: list):
    forecast = ekd.from_source(
        "meteoswiss-opendata",
        collection="ogd-forecasting-icon-ch1",
        variable=variable,
        perturbed=False,
        ref_time=ref_time,
        lead_time=[dt.timedelta(hours=h) for h in hours],
    )
    return forecast.to_xarray(profile="grib")


def nearest_point_index(ds, target_lat: float, target_lon: float) -> int:
    """Trouve l'indice du point de grille le plus proche (grille native
    ICON non structuree -- simple recherche du minimum de distance, pas
    besoin d'un KD-tree pour un seul point)."""
    lat = ds["latitude"].values
    lon = ds["longitude"].values
    dist2 = (lat - target_lat) ** 2 + (lon - target_lon) ** 2
    return int(np.argmin(dist2))


def relative_humidity_from_dewpoint(temp_c: np.ndarray, dewpoint_c: np.ndarray) -> np.ndarray:
    """Humidite relative (%) via la formule de Magnus, a partir de la
    temperature et du point de rosee (les deux en Celsius)."""
    a, b = 17.625, 243.04
    e_dewpoint = np.exp((a * dewpoint_c) / (b + dewpoint_c))
    e_sat = np.exp((a * temp_c) / (b + temp_c))
    return 100 * e_dewpoint / e_sat


def main():
    ref = dt.datetime.now(dt.timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    hours = list(range(24))
    month = ref.month

    print(f"Recuperation ICON-CH1-EPS, run {ref.isoformat()}, point le plus proche de Sion ({SION_LAT}, {SION_LON})...")

    ds_t = fetch_variable("T_2M", ref, hours)
    ds_td = fetch_variable("TD_2M", ref, hours)
    ds_u = fetch_variable("U_10M", ref, hours)
    ds_v = fetch_variable("V_10M", ref, hours)
    ds_precip = fetch_variable("TOT_PREC", ref, hours)

    idx = nearest_point_index(ds_t, SION_LAT, SION_LON)
    actual_lat = float(ds_t["latitude"].values[idx])
    actual_lon = float(ds_t["longitude"].values[idx])
    print(f"Point de grille retenu : ({actual_lat:.3f}, {actual_lon:.3f})")

    # --- Extraction + conversion d'unites ---
    # Verifie le nom exact de la variable de donnees dans chaque dataset
    # (souvent nomme d'apres le shortName GRIB, ex. 't2m'/'2t' -- ajuste
    # si le nom differe une fois execute reellement).
    data_var_t = list(ds_t.data_vars)[0]
    data_var_td = list(ds_td.data_vars)[0]
    data_var_u = list(ds_u.data_vars)[0]
    data_var_v = list(ds_v.data_vars)[0]
    data_var_p = list(ds_precip.data_vars)[0]

    temp_k = ds_t[data_var_t].values[:, idx]
    dewpoint_k = ds_td[data_var_td].values[:, idx]
    u = ds_u[data_var_u].values[:, idx]
    v = ds_v[data_var_v].values[:, idx]
    precip_cumul = ds_precip[data_var_p].values[:, idx]

    temp_c = temp_k - 273.15
    dewpoint_c = dewpoint_k - 273.15
    rh = relative_humidity_from_dewpoint(temp_c, dewpoint_c)
    wind_kmh = np.sqrt(u ** 2 + v ** 2) * 3.6  # m/s -> km/h

    # Precipitations horaires = diff du cumul (verifie que c'est bien
    # cumule -- cf. avertissement en tete de fichier)
    precip_hourly = np.diff(precip_cumul, prepend=0.0)
    precip_hourly = np.clip(precip_hourly, 0, None)  # garde-fou anti-bruit numerique negatif
    precip_daily_total = float(precip_cumul[-1] - precip_cumul[0])

    print("\n--- Donnees horaires extraites (point Sion) ---")
    for h in hours:
        print(f"  h={h:02d}  T={temp_c[h]:5.1f}C  RH={rh[h]:5.1f}%  vent={wind_kmh[h]:5.1f}km/h  precip={precip_hourly[h]:.2f}mm")

    # --- Calcul journalier (valeurs de midi + cumul de precip du jour) ---
    noon = NOON_UTC_HOUR
    ffmc_daily = cffwis.dailyFFMC(ffmc0=FFMC0_START, temp=temp_c[noon], rh=rh[noon], wind=wind_kmh[noon], precip=precip_daily_total)
    dmc_daily = cffwis.dailyDMC(dmc0=DMC0_START, temp=temp_c[noon], rh=rh[noon], precip=precip_daily_total, month=month, lat=SION_LAT, lat_adjust=True)
    dc_daily = cffwis.dailyDC(dc0=DC0_START, temp=temp_c[noon], precip=precip_daily_total, month=month, lat=SION_LAT, lat_adjust=True)
    isi_daily = cffwis.dailyISI(wind=wind_kmh[noon], ffmc=ffmc_daily)
    bui_daily = cffwis.dailyBUI(dmc=dmc_daily, dc=dc_daily)
    fwi_daily = cffwis.dailyFWI(isi=isi_daily, bui=bui_daily)

    print("\n--- Indices journaliers (valeurs de midi, spin-up par defaut) ---")
    print(f"  FFMC={ffmc_daily:.1f}  DMC={dmc_daily:.1f}  DC={dc_daily:.1f}  ISI={isi_daily:.1f}  BUI={bui_daily:.1f}  FWI={fwi_daily:.1f}")

    # --- Extension horaire : FFMC/ISI/FWI heure par heure, DMC/DC/BUI
    #     restent fixes a la valeur journaliere calculee ci-dessus ---
    print("\n--- FFMC / ISI / FWI horaires ---")
    ffmc_prev = FFMC0_START
    wind_prev = wind_kmh[0]
    for h in hours:
        ffmc_h = cffwis.hourlyFFMC(ffmc0=ffmc_prev, temp=temp_c[h], rh=rh[h], wind=wind_kmh[h], precip=precip_hourly[h])
        # ISI horaire : vent et FFMC de l'heure PRECEDENTE (cf. docstring dailyISI)
        isi_h = cffwis.dailyISI(wind=wind_prev, ffmc=ffmc_prev)
        fwi_h = cffwis.dailyFWI(isi=isi_h, bui=bui_daily)
        print(f"  h={h:02d}  FFMC={float(ffmc_h):5.1f}  ISI={float(isi_h):5.1f}  FWI={float(fwi_h):5.1f}")
        ffmc_prev = float(ffmc_h)
        wind_prev = wind_kmh[h]

    max_hourly_fwi = None  # a completer : garder le max de fwi_h ci-dessus pour la metrique "pic quotidien"


if __name__ == "__main__":
    main()