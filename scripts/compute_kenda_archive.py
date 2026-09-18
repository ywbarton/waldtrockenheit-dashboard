"""
Calcul de l'archive journaliere FWI (FFMC/DMC/DC) a partir du cache
horaire KENDA-CH1 accumule localement par fetch_kenda_hourly.py -- PAS
d'appel direct a l'API ici.

Pourquoi lire un cache local plutot que d'interroger l'API directement
pour toute la fenetre : confirme concretement en pratique -- l'API OGD
MeteoSwiss ne conserve que 24h d'historique, et une fenetre midi-a-midi
demandee APRES COUP a son point le plus ancien (hier midi) qui a deja
depasse cette limite au moment de la requete ("No assets matched the
request"). fetch_kenda_hourly.py contourne ce probleme en accumulant
chaque cycle horaire DES SA PUBLICATION (execution prevue chaque heure,
pas une fois par jour) ; ce script-ci n'a plus qu'a LIRE ce qui est deja
en local, jamais besoin de redemander une donnee ancienne a l'API.

Pourquoi KENDA (plutot que l'etat projete par la prevision elle-meme,
ancien mecanisme "auto-suffisant" desactive dans compute_fwi_national.py) :
c'est le produit d'assimilation de donnees que MeteoSwiss utilise
elle-meme comme condition initiale pour ICON-CH1/2-EPS -- la meilleure
estimation disponible de l'etat REEL de l'atmosphere (observations +
courte prevision), mise a jour toutes les heures.

Convention temporelle : IDENTIQUE a compute_fwi_national.py -- "midi"
signifie LST (UTC+1 fixe, jamais ajuste pour l'heure d'ete), pas l'heure
civile suisse. Necessaire pour rester coherent avec les seuils de
classification (Wheatley & Jurko 2022), calibres sur des observations a
1200 LST.

Prerequis : fetch_kenda_hourly.py doit tourner CHAQUE HEURE (cron
separe) pour que le cache contienne les 24 heures necessaires au moment
ou ce script s'execute.

Installation : memes dependances que compute_fwi_national.py
(cffdrs, rasterio, numpy) -- PAS besoin d'earthkit ici (aucun appel API).
"""

import datetime as dt
from pathlib import Path

import numpy as np
from cffdrs import cffwis

from compute_fwi_national import (
    ARCHIVE_DIR,
    DC0_START,
    DMC0_START,
    FFMC0_START,
    LST_OFFSET,
    SPINUP_FILENAME_TEMPLATE,
    local_noon_utc,
    log,
    resample_raster_to_target_grid,
    save_grid_geotiff,
)
from fetch_kenda_hourly import CACHE_DIR, cache_path_for_hour
from regrid_icon import CH_BOUNDS_LV95, DEFAULT_RESOLUTION_M, build_target_grid, grid_cell_latlon


def load_or_bootstrap_spinup(spinup_date: dt.date, grid_shape: tuple, max_lookback_days: int = 7) -> dict:
    """
    Charge le spin-up le plus RECENT disponible, en remontant jusqu'a
    max_lookback_days en arriere si necessaire -- PAS uniquement la
    date demandee (hier). Sans ce recul, un seul jour d'echec en amont
    (ex. archive KENDA manquante pour UNE journee, quelle qu'en soit la
    cause) effacait silencieusement toute la memoire accumulee de
    FFMC/DMC/DC, en repartant du bootstrap generique -- confirme en
    pratique (trou d'un jour cause par l'indisponibilite ICON, DC/DMC
    repartis a zero au lieu de continuer depuis l'avant-veille).

    Ne retombe sur les valeurs de depart standard QUE si AUCUN jour
    valide n'est trouve dans toute la fenetre de recul -- log un
    avertissement bien visible dans les deux cas (reprise decalee ET
    repli complet), pour qu'aucune des deux situations ne passe
    inapercue.
    """
    starting_values = {"ffmc": FFMC0_START, "dmc": DMC0_START, "dc": DC0_START}

    for days_back in range(max_lookback_days + 1):
        candidate_date = spinup_date - dt.timedelta(days=days_back)
        candidate_date_str = candidate_date.strftime("%Y%m%d")
        paths = {index: ARCHIVE_DIR / SPINUP_FILENAME_TEMPLATE.format(index=index, date=candidate_date_str)
                 for index in starting_values}
        if all(p.exists() for p in paths.values()):
            if days_back > 0:
                log(f"ATTENTION : spin-up de {spinup_date.strftime('%Y%m%d')} introuvable -- "
                    f"reprise depuis {candidate_date_str} ({days_back} jour(s) en arriere) plutot que "
                    f"de reinitialiser au bootstrap generique. Verifier pourquoi l'archive de "
                    f"{spinup_date.strftime('%Y%m%d')} manque (cf. logs de compute_kenda_archive.py "
                    f"de ce jour-la).")
            return {index: resample_raster_to_target_grid(p) for index, p in paths.items()}

    log(f"ATTENTION : aucun spin-up valide trouve dans les {max_lookback_days} derniers jours "
        f"(jusqu'a {spinup_date.strftime('%Y%m%d')} inclus) -- repli sur les valeurs de depart standard. "
        f"Normal UNIQUEMENT au tout premier lancement de ce mecanisme ; sinon, une panne "
        f"prolongee est probable, a investiguer en priorite (perte de {max_lookback_days}+ jours "
        f"d'accumulation reelle FFMC/DMC/DC).")
    return {index: np.full(grid_shape, start_value, dtype=np.float32) for index, start_value in starting_values.items()}


def load_kenda_window_from_cache(window_start: dt.datetime, window_end: dt.datetime) -> dict:
    """Lit les fichiers de cache horaire (deja regrides par
    fetch_kenda_hourly.py) pour toute la fenetre [window_start, window_end).
    Leve une erreur explicite listant les heures manquantes plutot que
    d'echouer silencieusement ou de planter sur un fichier absent -- une
    fenetre incomplete fausserait le cumul de precipitation."""
    n_hours = round((window_end - window_start).total_seconds() / 3600)
    hours = [window_start + dt.timedelta(hours=h) for h in range(n_hours)]

    missing = [h for h in hours if not cache_path_for_hour(h).exists()]
    if missing:
        missing_str = ", ".join(h.strftime("%Y-%m-%d %Hh") for h in missing)
        raise RuntimeError(
            f"{len(missing)}/{n_hours} heure(s) manquante(s) dans le cache KENDA local "
            f"({CACHE_DIR}) : {missing_str}. Verifier que fetch_kenda_hourly.py tourne bien "
            f"chaque heure sans interruption -- ce script ne peut pas calculer une archive "
            f"fiable a partir d'une fenetre incomplete."
        )

    first = np.load(cache_path_for_hour(hours[0]))
    grid_shape = first["temp_c"].shape
    temp_c = np.empty((n_hours, *grid_shape), dtype=np.float32)
    rh = np.empty((n_hours, *grid_shape), dtype=np.float32)
    wind_kmh = np.empty((n_hours, *grid_shape), dtype=np.float32)
    precip_hourly = np.empty((n_hours, *grid_shape), dtype=np.float32)

    for h_idx, hour in enumerate(hours):
        cached = np.load(cache_path_for_hour(hour))
        temp_c[h_idx] = cached["temp_c"]
        rh[h_idx] = cached["rh"]
        wind_kmh[h_idx] = cached["wind_kmh"]
        precip_hourly[h_idx] = cached["precip_hourly"]

    precip_window_total = precip_hourly.sum(axis=0)  # simple somme -- deja des increments horaires, pas un cumul a differencier

    return {"temp_c": temp_c, "rh": rh, "wind_kmh": wind_kmh,
            "precip_hourly": precip_hourly, "precip_window_total": precip_window_total}


def compute_daily_archive(window_data: dict, month: int, lat_grid: np.ndarray,
                           ffmc0: np.ndarray, dmc0: np.ndarray, dc0: np.ndarray) -> dict:
    """Mise a jour journaliere FFMC/DMC/DC (PAS de serie horaire ici --
    l'archive n'a besoin que d'un seul nouveau triplet d'etat pour amorcer
    le prochain calcul, pas des indices horaires eux-memes). Utilise les
    valeurs de MIDI (indice [0] -- premiere heure de la fenetre) pour
    temp/rh/vent, et le cumul de precipitation sur toute la fenetre."""
    log("Calcul de l'archive journaliere (FFMC/DMC/DC) depuis le cache KENDA...")
    dmc = cffwis.dailyDMC(dmc0=dmc0, temp=window_data["temp_c"][0], rh=window_data["rh"][0],
                           precip=window_data["precip_window_total"], month=month, lat=lat_grid, lat_adjust=True)
    dc = cffwis.dailyDC(dc0=dc0, temp=window_data["temp_c"][0],
                         precip=window_data["precip_window_total"], month=month, lat=lat_grid, lat_adjust=True)
    ffmc = cffwis.dailyFFMC(ffmc0=ffmc0, temp=window_data["temp_c"][0], rh=window_data["rh"][0],
                             wind=window_data["wind_kmh"][0], precip=window_data["precip_window_total"])
    return {"ffmc": np.asarray(ffmc, dtype=np.float32),
            "dmc": np.asarray(dmc, dtype=np.float32),
            "dc": np.asarray(dc, dtype=np.float32)}


def main():
    try:
        log("=" * 70)
        log("ARCHIVE FWI JOURNALIERE (KENDA, depuis cache local) -- demarrage")
        log("=" * 70)

        now_utc = dt.datetime.now(dt.timezone.utc)
        today = now_utc.astimezone(LST_OFFSET).date()
        window_end = local_noon_utc(today)  # cloture de la fenetre : midi LST aujourd'hui
        window_start = local_noon_utc(today - dt.timedelta(days=1))  # ouverture : midi LST hier

        log(f"Fenetre : {window_start.isoformat()} -> {window_end.isoformat()} (24 cycles KENDA attendus)")

        # Grille cible -- calculee directement depuis les bornes/resolution,
        # AUCUN appel API necessaire ici (contrairement a la version
        # precedente) : le mapping natif->cible a deja ete fait une fois
        # par fetch_kenda_hourly.py au moment de peupler le cache, les
        # donnees y sont deja regridees.
        grid_x, grid_y, _, _ = build_target_grid(CH_BOUNDS_LV95, DEFAULT_RESOLUTION_M)
        lat_grid, _ = grid_cell_latlon(grid_x, grid_y)

        window_data = load_kenda_window_from_cache(window_start, window_end)

        log("Chargement du spin-up d'hier (etat de depart)...")
        spinup_date = today - dt.timedelta(days=1)
        spinup = load_or_bootstrap_spinup(spinup_date, grid_shape=lat_grid.shape)
        ffmc0, dmc0, dc0 = spinup["ffmc"], spinup["dmc"], spinup["dc"]

        archive = compute_daily_archive(window_data, today.month, lat_grid, ffmc0, dmc0, dc0)

        today_str = today.strftime("%Y%m%d")
        for index, grid in archive.items():
            out_path = ARCHIVE_DIR / SPINUP_FILENAME_TEMPLATE.format(index=index, date=today_str)
            save_grid_geotiff(grid, out_path, nodata=np.nan)
            log(f"  Sauvegarde : {out_path}")

        # Nettoyage -- seul le spin-up d'HIER est jamais necessaire
        # (cf. spinup_date = today - 1 jour dans compute_fwi_national.py).
        # Sans ca, data/raw/ accumule indefiniment un fichier par jour --
        # petite marge de securite (3 jours) plutot que juste "hier",
        # au cas ou une execution serait retardée.
        cutoff_date = today - dt.timedelta(days=3)
        for f in ARCHIVE_DIR.glob("*.tif"):
            for index in ("ffmc", "dmc", "dc"):
                if f.name.startswith(index) and len(f.stem) == len(index) + 8:
                    try:
                        file_date = dt.datetime.strptime(f.stem[len(index):], "%Y%m%d").date()
                        if file_date < cutoff_date:
                            f.unlink()
                            log(f"  Nettoyage : {f.name} supprime (plus vieux que {cutoff_date}).")
                    except ValueError:
                        continue

        log("Archive journaliere terminee -- utilisable comme spin-up par le prochain run de prevision.")

    except Exception as err:
        log(f"ERREUR : {err}")
        raise


if __name__ == "__main__":
    main()