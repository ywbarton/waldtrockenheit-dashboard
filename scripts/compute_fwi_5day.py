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
from zoneinfo import ZoneInfo

import earthkit.data as ekd
import numpy as np
from cffdrs import cffwis

SION_LAT = 46.23
SION_LON = 7.36
LOCAL_TZ = ZoneInfo("Europe/Zurich")

# Run CH1-EPS de reference : 00h UTC, alignement avec la convention
# operationnelle actuelle du systeme IDW (carte prete ~06h locale) --
# permet en plus une comparaison equitable (meme instant d'initialisation)
# et couvre exactement la premiere fenetre d'alerte (midi-a-midi tombe sur
# les echeances 10h-33h en ete/CEST, pile la limite de CH1).
CH1_RUN_HOUR_UTC = 0

FFMC0_START = 85.0
DMC0_START = 6.0
DC0_START = 15.0


def local_noon_utc(date: dt.date) -> dt.datetime:
    """Midi heure locale (Europe/Zurich, gere automatiquement CET/CEST)
    pour une date donnee, converti en UTC."""
    local_noon = dt.datetime(date.year, date.month, date.day, 12, 0, tzinfo=LOCAL_TZ)
    return local_noon.astimezone(dt.timezone.utc)


def window_lead_hours(ref_time: dt.datetime, window_start_date: dt.date) -> list:
    """Echeances (heures depuis ref_time) couvrant la fenetre d'alerte
    midi-a-midi [midi local de window_start_date, midi local du lendemain)."""
    start = local_noon_utc(window_start_date)
    end = local_noon_utc(window_start_date + dt.timedelta(days=1))
    start_h = round((start - ref_time).total_seconds() / 3600)
    end_h = round((end - ref_time).total_seconds() / 3600)
    return list(range(start_h, end_h))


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
        "precip_window_total": float(precip_cumul[-1] - precip_cumul[0]),
        "lat": float(ds_t["latitude"].values[idx]),
        "lon": float(ds_t["longitude"].values[idx]),
    }


def compute_window_indices(window_data: dict, month: int, lat: float, ffmc0: float, dmc0: float, dc0: float) -> dict:
    """
    Calcule les 6 indices pour UNE fenetre d'alerte (midi a midi) :
    - DC/DMC/BUI : une seule valeur (pas de variante horaire dans le
      module -- convention : temp/RH de midi (premiere heure de la
      fenetre), precip = cumul total de la fenetre).
    - FFMC/ISI/FWI : serie horaire complete sur la fenetre, on retient le
      MAX (objectif : capter le pic, pas une valeur lissee) + l'heure a
      laquelle il survient (heures depuis le debut de la fenetre).
    """
    # DC/DMC/BUI : valeurs de "midi" = premiere heure de la fenetre, precip = cumul de toute la fenetre
    dmc = float(cffwis.dailyDMC(dmc0=dmc0, temp=window_data["temp_c"][0], rh=window_data["rh"][0],
                                 precip=window_data["precip_window_total"], month=month, lat=lat, lat_adjust=True))
    dc = float(cffwis.dailyDC(dc0=dc0, temp=window_data["temp_c"][0],
                               precip=window_data["precip_window_total"], month=month, lat=lat, lat_adjust=True))
    bui = float(cffwis.dailyBUI(dmc=dmc, dc=dc))

    # FFMC/ISI/FWI horaires sur toute la fenetre
    n_hours = len(window_data["temp_c"])
    ffmc_prev = ffmc0
    wind_prev = window_data["wind_kmh"][0]
    ffmc_series, isi_series, fwi_series = [], [], []
    for h in range(n_hours):
        ffmc_h = float(cffwis.hourlyFFMC(ffmc0=ffmc_prev, temp=window_data["temp_c"][h], rh=window_data["rh"][h],
                                          wind=window_data["wind_kmh"][h], precip=window_data["precip_hourly"][h]))
        isi_h = float(cffwis.dailyISI(wind=wind_prev, ffmc=ffmc_prev))
        fwi_h = float(cffwis.dailyFWI(isi=isi_h, bui=bui))
        ffmc_series.append(ffmc_h)
        isi_series.append(isi_h)
        fwi_series.append(fwi_h)
        ffmc_prev = ffmc_h
        wind_prev = window_data["wind_kmh"][h]

    fwi_peak_idx = int(np.argmax(fwi_series))

    return {
        "dc": dc, "dmc": dmc, "bui": bui,
        "ffmc_max": max(ffmc_series), "ffmc_max_hour": int(np.argmax(ffmc_series)),
        "isi_max": max(isi_series), "isi_max_hour": int(np.argmax(isi_series)),
        "fwi_max": fwi_series[fwi_peak_idx], "fwi_max_hour": fwi_peak_idx,
        "ffmc_end_of_window": ffmc_series[-1],  # pour chainer sur la fenetre suivante
    }


CH1_MAX_LEAD_HOURS = 33  # horizon reel du run CH1-EPS choisi (hors run 03h, non utilise ici)


def main():
    today = dt.date.today()
    ffmc0, dmc0, dc0 = FFMC0_START, DMC0_START, DC0_START

    # Reference CH1 : run le plus recent avant midi local aujourd'hui
    ch1_ref = dt.datetime.combine(today, dt.time(CH1_RUN_HOUR_UTC, 0), tzinfo=dt.timezone.utc)
    # Reference CH2 : run 00h UTC du jour meme (suffisant, horizon 5 jours larges)
    ch2_ref = dt.datetime.combine(today, dt.time(0, 0), tzinfo=dt.timezone.utc)

    print("=" * 70)
    print("PREVISION FWI A 5 JOURS -- Sion (VS) -- fenetres midi-a-midi (heure locale)")
    print(f"Run CH1 de reference : {ch1_ref.isoformat()}  (horizon considere : {CH1_MAX_LEAD_HOURS}h)")
    print(f"Run CH2 de reference : {ch2_ref.isoformat()}")
    print("=" * 70)

    # 4 fenetres completes (pas 5) : demarrer a midi (plutot qu'a minuit)
    # decale tout de ~10h, et 5 fenetres de 24h depasseraient l'horizon
    # reel de CH2-EPS (120h) de 10h. Mieux vaut une prevision honnete de
    # ~4.5 jours que de deborder silencieusement du modele.
    for day_offset in range(4):
        window_start_date = today + dt.timedelta(days=day_offset)
        month = window_start_date.month

        ch1_hours = window_lead_hours(ch1_ref, window_start_date)
        if max(ch1_hours) <= CH1_MAX_LEAD_HOURS:
            collection, ref_time, hours, source_label = "ogd-forecasting-icon-ch1", ch1_ref, ch1_hours, "CH1-EPS (1km)"
        else:
            hours = window_lead_hours(ch2_ref, window_start_date)
            collection, ref_time, source_label = "ogd-forecasting-icon-ch2", ch2_ref, "CH2-EPS (2.1km)"

        print(f"\n--- Fenetre {window_start_date} 12h00 -> {window_start_date + dt.timedelta(days=1)} 12h00 (locale) "
              f"-- source : {source_label} (echeances {hours[0]}-{hours[-1]}h) ---")

        window_data = fetch_day_data(collection, ref_time, hours, SION_LAT, SION_LON)
        print(f"Point de grille : ({window_data['lat']:.3f}, {window_data['lon']:.3f})")

        indices = compute_window_indices(window_data, month, SION_LAT, ffmc0, dmc0, dc0)

        print(f"DC={indices['dc']:.1f}  DMC={indices['dmc']:.1f}  BUI={indices['bui']:.1f}  "
              f"(valeur unique par fenetre, pas de pic horaire)")
        print(f"FFMC max={indices['ffmc_max']:.1f} (a h+{indices['ffmc_max_hour']})  "
              f"ISI max={indices['isi_max']:.1f} (a h+{indices['isi_max_hour']})  "
              f"FWI max={indices['fwi_max']:.1f} (a h+{indices['fwi_max_hour']})")

        # Chainage vers la fenetre suivante
        ffmc0 = indices["ffmc_end_of_window"]
        dmc0, dc0 = indices["dmc"], indices["dc"]

    print("\n" + "=" * 70)
    print("Termine. Rappel : verifier le choix de CH1_RUN_HOUR_UTC contre la convention operationnelle reelle.")


if __name__ == "__main__":
    main()


if __name__ == "__main__":
    main()