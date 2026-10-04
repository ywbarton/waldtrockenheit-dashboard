"""
Calcule les 6 indices FWI (+ parametres meteo) HEURE PAR HEURE a partir
du cache KENDA, sur un historique glissant de 3 jours -- destine a etre
superpose a la prevision (ICON) sur le graphique horaire, pour comparer
visuellement prevision et observation reelle (et donc estimer l'erreur
de prevision).

Reutilise EXACTEMENT la meme fonction que la prevision elle-meme
(compute_window_indices_grid, compute_fwi_national.py) -- meme cascade
FFMC horaire / DMC-DC quotidien / ISI-BUI-FWI derives -- appliquee JOUR
PAR JOUR (chainage ffmc0/dmc0/dc0 entre journees, memes bornes
midi-a-midi LST que le reste du projet), plutot qu'en un seul bloc de
plusieurs jours : la fonction ne recalcule DMC/DC qu'UNE fois par appel
(pensee a l'origine pour une fenetre de 24h exactement, cf. le run
quotidien de la prevision), pas pour plusieurs jours d'affilee.

Retention : 3 jours d'historique glissant -- decide explicitement comme
alternative a une archive climatologique complete (jugee trop lourde en
stockage pour l'instant, cf. discussion). La retention existante des
fichiers de spin-up quotidiens (compute_kenda_archive.py, marge de 3
jours) couvre deja exactement ce qu'il faut pour chainer 3 jours de
calcul horaire -- aucune modification necessaire de ce cote.

Sortie : hourly_by_region_kenda.json, meme structure que
hourly_by_region_control_J{n}.json (deja utilise par le frontend) --
{indicateur: {region_id: [valeurs concatenees sur les 3 jours, dans
l'ordre chronologique]}} -- directement compatible avec le graphique
horaire existant, moyennant l'ajout d'une trace supplementaire cote JS.
"""

import datetime as dt
import json
from pathlib import Path

import numpy as np
import rasterio

from compute_fwi_national import (
    ENSEMBLE_HOURLY_INDICATOR_ORDER,
    LST_OFFSET,
    OUTPUT_DIR,
    compute_window_indices_grid,
    local_noon_utc,
    log,
    sanitize_for_json,
)
from compute_kenda_archive import load_kenda_window_from_cache, load_or_bootstrap_spinup
from regrid_icon import CH_BOUNDS_LV95, DEFAULT_RESOLUTION_M, build_target_grid, grid_cell_latlon

HISTORY_DAYS = 3  # jours glissants a conserver/afficher -- decide explicitement, cf. docstring
OUTPUT_FILENAME = "hourly_by_region_kenda.json"


def main():
    try:
        log("=" * 70)
        log("FWI HORAIRE KENDA (historique glissant, comparaison prevision/observe) -- demarrage")
        log("=" * 70)

        now_utc = dt.datetime.now(dt.timezone.utc)
        today = now_utc.astimezone(LST_OFFSET).date()

        grid_x, grid_y, _, _ = build_target_grid(CH_BOUNDS_LV95, DEFAULT_RESOLUTION_M)
        lat_grid, _ = grid_cell_latlon(grid_x, grid_y)

        alert_region_tif = OUTPUT_DIR / "alert_region_id.tif"
        if not alert_region_tif.exists():
            raise FileNotFoundError(
                f"Grille des regions d'alerte introuvable : {alert_region_tif} -- "
                f"necessaire pour l'agregation par region (build_alert_region_mapping.py)."
            )
        with rasterio.open(alert_region_tif) as src:
            alert_region_grid = src.read(1)
        alert_region_ids = np.unique(alert_region_grid)
        alert_region_ids = alert_region_ids[alert_region_ids != 0]
        log(f"  Regions d'alerte chargees : {len(alert_region_ids)} regions.")

        # Traite les jours du PLUS ANCIEN au PLUS RECENT -- necessaire
        # pour que le chainage ffmc0/dmc0/dc0 (via le spin-up de la veille
        # de CHAQUE jour) suive l'ordre chronologique naturel.
        combined_hourly = {}  # {indicateur: {region_id: [valeurs concatenees, ordre chronologique]}}
        included_days = []  # dates ISO des jours REELLEMENT inclus, dans l'ordre -- necessaire cote frontend pour etiqueter chaque heure correctement si un jour a ete saute (fenetre incomplete), auquel cas les jours restants ne sont PLUS consecutifs par rapport a aujourd'hui (signale en pratique : un saut de jour affichait un mauvais intitule, ex. "samedi" directement suivi de "lundi" sans que le graphique ne le signale)
        pixel_grids_by_indicator = {"ffmc": [], "isi": [], "fwi": []}  # {indicateur: [grille (24,H,W) jour1, grille jour2, ...]} -- concatene en (nb_jours*24,H,W) a la fin

        for day_back in range(HISTORY_DAYS - 1, -1, -1):
            day_date = today - dt.timedelta(days=day_back)
            window_start = local_noon_utc(day_date - dt.timedelta(days=1))
            window_end = local_noon_utc(day_date)

            try:
                window_data = load_kenda_window_from_cache(window_start, window_end)
            except RuntimeError as err:
                log(f"  Jour {day_date} : fenetre incomplete, ignore -- {err}")
                continue

            spinup = load_or_bootstrap_spinup(day_date - dt.timedelta(days=1), grid_shape=lat_grid.shape)
            result = compute_window_indices_grid(
                window_data, day_date.month, lat_grid,
                spinup["ffmc"], spinup["dmc"], spinup["dc"],
                alert_region_grid=alert_region_grid, region_ids=alert_region_ids,
                export_pixel_grids=True,
            )

            for key, by_region in result["hourly_by_region"].items():
                combined_hourly.setdefault(key, {})
                for rid, values in by_region.items():
                    combined_hourly[key].setdefault(str(rid), [])
                    combined_hourly[key][str(rid)].extend(values)

            for key, grid_24hw in result["pixel_grids"].items():
                pixel_grids_by_indicator[key].append(grid_24hw)

            included_days.append(day_date.isoformat())
            log(f"  Jour {day_date} : 24h ajoutees.")

        if not included_days:
            log("ATTENTION : aucun jour complet disponible dans le cache -- fichier de sortie non genere.")
            return

        out_path = OUTPUT_DIR / OUTPUT_FILENAME
        with open(out_path, "w") as f:
            json.dump({"data": sanitize_for_json(combined_hourly), "included_days": included_days}, f)
        log(f"Sauvegarde : {out_path} ({len(included_days)}/{HISTORY_DAYS} jour(s) inclus : {included_days}).")

        # Export PAR PIXEL (binaire compact) -- pour le graphique pixel,
        # separement du JSON par region ci-dessus. UN SEUL fichier (pas
        # 3) -- ordre fixe (ffmc, isi, fwi), meme raisonnement que pour
        # l'ensemble (reduit le nombre de requetes reseau cote API,
        # cause confirmee de timeouts intermittents sur Vercel Hobby).
        # OUTPUT_DIR (data/fwi_intermediate/, PAS public/) -- uploade
        # vers la Release par le workflow. Concatene sur les jours
        # REELLEMENT inclus uniquement (peut etre < HISTORY_DAYS si un
        # jour a ete saute) -- coherent avec combined_hourly/
        # included_days ci-dessus.
        if any(pixel_grids_by_indicator[key] for key in ENSEMBLE_HOURLY_INDICATOR_ORDER):
            export_path = OUTPUT_DIR / "pixel_kenda_hourly.bin"
            with open(export_path, "wb") as f:
                for key in ENSEMBLE_HOURLY_INDICATOR_ORDER:
                    day_grids = pixel_grids_by_indicator[key]
                    if not day_grids:
                        continue
                    concatenated = np.concatenate(day_grids, axis=0)  # (nb_jours_inclus*24, H, W)
                    f.write(concatenated.astype(np.float32).tobytes())
            log(f"  Export prototype pixel (KENDA horaire, groupe) : {export_path} "
                f"({export_path.stat().st_size / 1e6:.1f} Mo).")

        log("Termine.")

    except Exception as err:
        log(f"ERREUR : {err}")
        raise


if __name__ == "__main__":
    main()