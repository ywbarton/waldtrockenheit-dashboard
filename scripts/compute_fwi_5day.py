"""
Etape 3 : prevision FWI a 5 jours sur un point unique (Sion VS), en
enchainant ICON-CH1-EPS (jours 1-2, 1km, permet aussi le calcul horaire)
et ICON-CH2-EPS (jours 3-5, 2.1km, calcul journalier uniquement).

Regle stricte : jamais de melange des deux sources sur un meme jour --
chaque jour est integralement calcule a partir d'UNE SEULE source, la
continuite entre jours se faisant uniquement via les valeurs de sortie
(ffmc0/dmc0/dc0 du jour precedent, quelle que soit sa source).

Prealable : compute_fwi_test.py deja valide sur un point/un jour (CH1).

ATTENTION -- non teste en conditions reelles (limites identiques a
compute_fwi_test.py, cf. avertissements en tete de ce fichier-la) :
1. TOT_PREC cumule vs incremental -- toujours pas verifie (journee sans
   pluie lors du dernier test).
2. CH1-EPS ne va que jusqu'a 33h (45h pour le run 03h) -- avec un run 00h,
   J+1 complet (24h) est couvert, mais PAS J+2 en entier (33h = J+1 24h +
   J+2 9h seulement). Le script actuel ne recupere donc CH1 que pour J+1,
   et bascule sur CH2 des J+2 -- a ajuster si tu veux confirmer/etendre.
3. La grille CH2 (2.1km) est DIFFERENTE de la grille CH1 (1km) -- le point
   le plus proche de Sion n'aura pas exactement les memes coordonnees
   reelles d'une source a l'autre (ecart de quelques centaines de metres
   attendu, pas un bug).
"""

import datetime as dt

import earthkit.data as ekd
import numpy as np
from cffdrs import cffwis

SION_LAT = 46.23
SION_LON = 7.36
NOON_UTC_HOUR = 10  # 12h00 CEST = 10h00 UTC -- a ajuster hors saison estivale

FFMC0_START = 85.0
DMC0_START = 6.0
DC0_START = 15.0


def fetch_variable(collection: str, variable: str, ref_time: dt.datetime, hours: list):
    forecast = ekd.from_source(
        "meteoswiss-opendata",
        collection=collection,
        variable=variable,
        perturbed=False,
        ref_time=ref_time,
        lead_time=[dt.timedelta(hours=h) for h in hours],
    )
    return forecast.to_xarray(profile="grib")


def nearest_point_index(ds, target_lat: float, target_lon: float) -> int:
    lat = ds["latitude"].values
    lon = ds["longitude"].values
    dist2 = (lat - target_lat) ** 2 + (lon - target_lon) ** 2
    return int(np.argmin(dist2))


def relative_humidity_from_dewpoint(temp_c, dewpoint_c):
    a, b = 17.625, 243.04
    e_dewpoint = np.exp((a * dewpoint_c) / (b + dewpoint_c))
    e_sat = np.exp((a * temp_c) / (b + temp_c))
    return 100 * e_dewpoint / e_sat


def fetch_day_data(collection: str, ref_time: dt.datetime, hours: list, target_lat: float, target_lon: float) -> dict:
    """Recupere T/RH/vent/precip horaires pour une source+run+fenetre
    d'echeances donnee, au point le plus proche de la cible."""
    ds_t = fetch_variable(collection, "T_2M", ref_time, hours)
    ds_td = fetch_variable(collection, "TD_2M", ref_time, hours)
    ds_u = fetch_variable(collection, "U_10M", ref_time, hours)
    ds_v = fetch_variable(collection, "V_10M", ref_time, hours)
    ds_p = fetch_variable(collection, "TOT_PREC", ref_time, hours)

    idx = nearest_point_index(ds_t, target_lat, target_lon)

    var_t = list(ds_t.data_vars)[0]
    var_td = list(ds_td.data_vars)[0]
    var_u = list(ds_u.data_vars)[0]
    var_v = list(ds_v.data_vars)[0]
    var_p = list(ds_p.data_vars)[0]

    temp_c = ds_t[var_t].values[:, idx] - 273.15
    dewpoint_c = ds_td[var_td].values[:, idx] - 273.15
    u = ds_u[var_u].values[:, idx]
    v = ds_v[var_v].values[:, idx]
    precip_cumul = ds_p[var_p].values[:, idx]

    rh = relative_humidity_from_dewpoint(temp_c, dewpoint_c)
    wind_kmh = np.sqrt(u ** 2 + v ** 2) * 3.6
    precip_hourly = np.clip(np.diff(precip_cumul, prepend=0.0), 0, None)

    return {
        "temp_c": temp_c, "rh": rh, "wind_kmh": wind_kmh,
        "precip_hourly": precip_hourly,
        "precip_daily_total": float(precip_cumul[-1] - precip_cumul[0]),
        "lat": float(ds_t["latitude"].values[idx]),
        "lon": float(ds_t["longitude"].values[idx]),
    }


def compute_daily_indices(day_data: dict, month: int, lat: float, ffmc0: float, dmc0: float, dc0: float) -> dict:
    """Calcule les 6 indices journaliers (valeurs de midi) a partir d'un
    jour de donnees deja extraites, en partant des valeurs de la veille."""
    ffmc = float(cffwis.dailyFFMC(ffmc0=ffmc0, temp=day_data["temp_c"][NOON_UTC_HOUR],
                                   rh=day_data["rh"][NOON_UTC_HOUR], wind=day_data["wind_kmh"][NOON_UTC_HOUR],
                                   precip=day_data["precip_daily_total"]))
    dmc = float(cffwis.dailyDMC(dmc0=dmc0, temp=day_data["temp_c"][NOON_UTC_HOUR], rh=day_data["rh"][NOON_UTC_HOUR],
                                 precip=day_data["precip_daily_total"], month=month, lat=lat, lat_adjust=True))
    dc = float(cffwis.dailyDC(dc0=dc0, temp=day_data["temp_c"][NOON_UTC_HOUR],
                               precip=day_data["precip_daily_total"], month=month, lat=lat, lat_adjust=True))
    isi = float(cffwis.dailyISI(wind=day_data["wind_kmh"][NOON_UTC_HOUR], ffmc=ffmc))
    bui = float(cffwis.dailyBUI(dmc=dmc, dc=dc))
    fwi = float(cffwis.dailyFWI(isi=isi, bui=bui))
    return {"ffmc": ffmc, "dmc": dmc, "dc": dc, "isi": isi, "bui": bui, "fwi": fwi}


def compute_hourly_series(day_data: dict, ffmc0: float, bui_daily: float) -> list:
    """FFMC/ISI/FWI heure par heure pour un jour donne, DMC/DC/BUI restant
    fixes a la valeur journaliere. Retourne le FFMC de fin de journee
    (pour chainer sur le jour suivant si besoin), la liste des FWI
    horaires, et le pic quotidien."""
    ffmc_prev = ffmc0
    wind_prev = day_data["wind_kmh"][0]
    hourly_fwi = []
    for h in range(24):
        ffmc_h = float(cffwis.hourlyFFMC(ffmc0=ffmc_prev, temp=day_data["temp_c"][h], rh=day_data["rh"][h],
                                          wind=day_data["wind_kmh"][h], precip=day_data["precip_hourly"][h]))
        isi_h = float(cffwis.dailyISI(wind=wind_prev, ffmc=ffmc_prev))
        fwi_h = float(cffwis.dailyFWI(isi=isi_h, bui=bui_daily))
        hourly_fwi.append(fwi_h)
        ffmc_prev = ffmc_h
        wind_prev = day_data["wind_kmh"][h]
    return hourly_fwi


def main():
    today = dt.datetime.now(dt.timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    ffmc0, dmc0, dc0 = FFMC0_START, DMC0_START, DC0_START

    print("=" * 70)
    print("PREVISION FWI A 5 JOURS -- Sion (VS)")
    print("=" * 70)

    for day_offset in range(1, 6):
        target_day = today + dt.timedelta(days=day_offset)
        month = target_day.month

        if day_offset == 1:
            # J+1 : CH1-EPS, run du jour meme (00h UTC), echeances 0-23h
            collection = "ogd-forecasting-icon-ch1"
            ref_time = today
            hours = list(range(24))
            source_label = "CH1-EPS (1km)"
        else:
            # J+2 a J+5 : CH2-EPS -- meme run 00h UTC du jour courant,
            # echeance decalee de day_offset*24h a (day_offset*24+23)h
            collection = "ogd-forecasting-icon-ch2"
            ref_time = today
            hours = list(range(day_offset * 24, day_offset * 24 + 24))
            source_label = "CH2-EPS (2.1km)"

        print(f"\n--- J+{day_offset} ({target_day.date()}) -- source : {source_label} ---")
        day_data = fetch_day_data(collection, ref_time, hours, SION_LAT, SION_LON)
        print(f"Point de grille : ({day_data['lat']:.3f}, {day_data['lon']:.3f})")

        indices = compute_daily_indices(day_data, month, SION_LAT, ffmc0, dmc0, dc0)
        print(f"Journalier (midi) : FFMC={indices['ffmc']:.1f}  DMC={indices['dmc']:.1f}  "
              f"DC={indices['dc']:.1f}  ISI={indices['isi']:.1f}  BUI={indices['bui']:.1f}  FWI={indices['fwi']:.1f}")

        if day_offset == 1:
            # Horaire uniquement pour J+1 (source 1km, la plus fiable pour ce niveau de detail)
            hourly_fwi = compute_hourly_series(day_data, ffmc0, indices["bui"])
            print(f"FWI horaire (min/max/moyen) : {min(hourly_fwi):.1f} / {max(hourly_fwi):.1f} / {np.mean(hourly_fwi):.1f}")

        # Chainage vers le jour suivant : les indices d'AUJOURD'HUI deviennent le "0" de demain
        ffmc0, dmc0, dc0 = indices["ffmc"], indices["dmc"], indices["dc"]

    print("\n" + "=" * 70)
    print("Termine. Rappel : spin-up par defaut (85/6/15) -- DMC/DC pas encore fiables en valeur absolue.")


if __name__ == "__main__":
    main()