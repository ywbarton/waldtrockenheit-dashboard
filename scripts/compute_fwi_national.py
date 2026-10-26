"""
Prevision FWI a l'echelle nationale (grille 1km, LV95), fusion de :
- compute_fwi_5day.py (fenetres midi-a-midi, bascule CH1/CH2, calcul cffdrs)
- regrid_icon.py (maillage natif ICON -> grille reguliere)

Difference cle par rapport a compute_fwi_5day.py : tout devient une grille
2D (shape (221, 350) a 1km) plutot qu'un scalaire -- cffdrs est vectorise
numpy, donc le cout de calcul reste negligeable (~0.1s pour 77000 pixels,
teste separement).

Spin-up : necessite un CHAMP SPATIAL complet (pas une valeur ponctuelle
comme pour Sion), extrait des rasters GeoTIFF de l'archive historique et
reechantillonne sur la meme grille cible via rasterio (gere
automatiquement n'importe quelle resolution/emprise source).

Ces rasters d'archive (ffmc/dmc/dc{date}.tif dans data/raw/) sont
desormais produits par compute_kenda_archive.py, execute separement
juste apres la cloture de chaque fenetre midi-a-midi -- calcul a partir
des donnees REELLEMENT OBSERVEES/ASSIMILEES (KENDA-CH1), pas d'une
projection de la prevision elle-meme (ancien mecanisme "auto-suffisant",
desactive -- cf. historique git pour le detail si besoin de reference).

ATTENTION -- hypotheses non verifiees (identiques a extract_spinup_values.py) :
1. CRS de l'archive historique suppose EPSG:2056 (LV95) -- jamais confirme.
2. Toutes les limites deja notees dans compute_fwi_5day.py et
   compute_fwi_test.py restent valables ici (TOT_PREC cumule/incremental,
   CH1_RUN_HOUR_UTC, ambiguite dailyISI).

Installation :
    pip install -r requirements.txt -r requirements-fwi.txt
"""

import datetime as dt
import gc
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import earthkit.data as ekd
import numpy as np
import rasterio
from cffdrs import cffwis
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

from regrid_icon import (
    CH_BOUNDS_LV95,
    DEFAULT_RESOLUTION_M,
    build_nearest_index_mapping,
    grid_cell_latlon,
    regrid_values,
)


def log(msg: str):
    """Print horodate + flush immediat -- evite que la sortie semble
    'gelee' a cause du buffering du terminal/IDE."""
    print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def sanitize_for_json(obj):
    """
    Remplace recursivement NaN par None dans un dict/liste imbrique,
    avant json.dump(). Python ecrit NaN TEL QUEL par defaut (un nombre
    flottant special, PAS un token JSON valide) -- JSON.parse() cote
    JavaScript REJETTE ce token, provoquant une erreur de syntaxe pure
    et simple (confirme en pratique : messages "Daten nicht verfuegbar"
    sur fwi_national.html, traces jusqu'a des valeurs NaN -- issues de
    pixels/heures invalides suite aux trous ICON/KENDA recents --
    ecrites sans nettoyage dans les exports hourly_by_region).
    None est le choix correct : json.dump() le serialise en `null`,
    valide en JSON, et Plotly affiche naturellement un trou dans la
    courbe pour une valeur null (comportement deja voulu ailleurs dans
    le pipeline pour les donnees manquantes).
    """
    if isinstance(obj, float) and np.isnan(obj):
        return None
    if isinstance(obj, dict):
        return {k: sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_for_json(v) for v in obj]
    return obj


# "LST" (Local Standard Time) en meteorologie designe une heure FIXE,
# jamais ajustee pour l'heure d'ete -- contrairement a l'heure civile
# suisse (Europe/Zurich, qui bascule UTC+1/+2). Les seuils de classification
# FWI suisses (Wheatley & Jurko, 2022) sont calibres sur des observations a
# 1200 LST -- utiliser l'heure civile introduirait un decalage systematique
# d'1h en ete par rapport a cette reference.
LST_OFFSET = dt.timezone(dt.timedelta(hours=1))  # Suisse : UTC+1 fixe, LST
CH1_RUN_HOUR_UTC = 0
CH1_MAX_LEAD_HOURS = 33

ARCHIVE_DIR = Path("data/raw")
SPINUP_FILENAME_TEMPLATE = "{index}{date}.tif"

# Valeurs de depart standard -- utilisees UNIQUEMENT si le spin-up d'un
# jour donne est introuvable (repli de load_spinup_grids ci-dessous).
# Une foret ni exceptionnellement seche ni detrempee, point de depart
# neutre habituel pour amorcer le systeme FWI. Reutilisees telles
# quelles par compute_kenda_archive.py (importees depuis ce module,
# valeur unique -- pas de duplication).
FFMC0_START = 85.0
DMC0_START = 6.0
DC0_START = 15.0

OUTPUT_DIR = Path("data/fwi_intermediate")

# Ordre FIXE des indicateurs dans le fichier ensemble groupe par jour
# (pixel_ensemble_hourly_J{day}.bin) -- DOIT correspondre exactement a
# l'ordre attendu cote api/pixel-fwi.py lors de la lecture.
ENSEMBLE_HOURLY_INDICATOR_ORDER = ("ffmc", "isi", "fwi")


def local_noon_utc(date: dt.date) -> dt.datetime:
    """Midi LST (UTC+1 fixe pour la Suisse, PAS l'heure civile qui
    bascule avec l'heure d'ete), converti en UTC."""
    local_noon = dt.datetime(date.year, date.month, date.day, 12, 0, tzinfo=LST_OFFSET)
    return local_noon.astimezone(dt.timezone.utc)


def window_lead_hours(ref_time: dt.datetime, window_start_date: dt.date) -> list:
    start = local_noon_utc(window_start_date)
    end = local_noon_utc(window_start_date + dt.timedelta(days=1))
    start_h = round((start - ref_time).total_seconds() / 3600)
    end_h = round((end - ref_time).total_seconds() / 3600)
    return list(range(start_h, end_h))


def fetch_variable_full(collection: str, variable: str, ref_time: dt.datetime, hours: list, perturbed: bool = False):
    """Recupere une variable pour toute la fenetre, TOUT LE DOMAINE natif
    (pas d'extraction de point) -- retourne le dataset xarray complet.

    perturbed=True renvoie TOUS les membres perturbes en un seul appel
    (dimension supplementaire 'member' dans le xarray, confirme
    empiriquement : 10 membres pour CH1-EPS, PAS 11 -- le controle est
    separe, recupere via perturbed=False comme d'habitude)."""
    t0 = time.time()
    log(f"  -> fetch {variable} ({collection}, {len(hours)} echeances : {hours[0]}h a {hours[-1]}h, perturbed={perturbed})...")
    forecast = ekd.from_source(
        "meteoswiss-opendata",
        collection=collection,
        variable=variable,
        perturbed=perturbed,
        ref_time=ref_time,
        lead_time=[dt.timedelta(hours=h) for h in hours],
    )
    ds = forecast.to_xarray(profile="grib")
    log(f"     {variable} recupere en {time.time() - t0:.1f}s (shape={dict(ds.sizes)})")
    return ds


def resolve_available_ref(collection: str, preferred: dt.datetime, step_hours: int, max_back_hours: int = 24):
    """Renvoie le run MeteoSwiss a utiliser : le run prefere s'il est
    publie, sinon un run plus recent du jour (<= 09 UTC), sinon le run precedent (un run peut manquer chez
    MeteoSwiss -- incident ponctuel, ou pas encore publie au petit matin ;
    la source ne garde que ~24 h de runs). Verification legere : from_source
    interroge seulement l'API (liste des fichiers), sans telecharger de donnees.
    Retourne None si aucun run n'est disponible dans la fenetre."""
    # Ordre d'essai : run prefere, puis runs plus recents du meme jour (jusqu'a
    # 09 UTC, pour que la fenetre J0 -- qui debute a 11 UTC -- reste couverte),
    # puis runs precedents.
    step = dt.timedelta(hours=step_hours)
    candidates = [preferred]
    candidates += [preferred + k * step for k in range(1, 10 // step_hours + 1)]
    candidates += [preferred - k * step for k in range(1, max_back_hours // step_hours + 1)]
    for k, candidate in enumerate(candidates):
        try:
            ekd.from_source("meteoswiss-opendata", collection=collection, variable="T_2M",
                            perturbed=False, ref_time=candidate, lead_time=[dt.timedelta(hours=0)])
        except ValueError:
            continue
        if k > 0:
            log(f"ATTENTION : run {collection} {preferred.isoformat()} indisponible chez MeteoSwiss -- "
                f"repli sur le run {candidate.isoformat()}.")
        return candidate
    return None


def relative_humidity_from_dewpoint(temp_c, dewpoint_c):
    a, b = 17.625, 243.04
    e_dewpoint = np.exp((a * dewpoint_c) / (b + dewpoint_c))
    e_sat = np.exp((a * temp_c) / (b + temp_c))
    return 100 * e_dewpoint / e_sat


def fetch_window_grids(collection: str, ref_time: dt.datetime, hours: list, nearest_idx: np.ndarray) -> dict:
    """
    Recupere T/RH/vent/precip pour toute la fenetre et regrid chaque heure
    sur la grille cible. Retourne des tableaux 3D (heure, y, x).
    """
    log("Recuperation des 5 variables meteo pour cette fenetre...")
    # Recuperees EN PARALLELE (threads) -- les 5 variables sont
    # completement independantes les unes des autres, et chaque appel
    # est domine par de l'attente reseau (telechargement GRIB), qui
    # LIBERE le GIL Python -- le threading est donc reellement efficace
    # ici, contrairement a du calcul CPU pur. Reduit significativement
    # le temps total de l'etape (cause identifiee d'une consommation
    # excessive de minutes GitHub Actions : 34 min sur 40 min totales
    # d'une execution reussie, en grande partie des attentes reseau
    # sequentielles evitables).
    #
    # ATTENTION -- hypothese non verifiee en conditions reelles : risque
    # theorique que l'API MeteoSwiss applique une limitation de debit
    # aux requetes concurrentes. 5 requetes simultanees reste modeste,
    # mais si des erreurs de limitation apparaissent, revenir a une
    # recuperation sequentielle serait la premiere chose a essayer.
    precip_hours = ([hours[0] - 1] + list(hours)) if hours[0] > 0 else list(hours)
    with ThreadPoolExecutor(max_workers=5) as executor:
        future_t = executor.submit(fetch_variable_full, collection, "T_2M", ref_time, hours)
        future_td = executor.submit(fetch_variable_full, collection, "TD_2M", ref_time, hours)
        future_u = executor.submit(fetch_variable_full, collection, "U_10M", ref_time, hours)
        future_v = executor.submit(fetch_variable_full, collection, "V_10M", ref_time, hours)
        # TOT_PREC est CUMULATIF DEPUIS LE DEBUT DU RUN (pas depuis le
        # debut de CETTE fenetre) -- cf. commentaire original conserve :
        # toutes les fenetres partagent la MEME reference de run (ref_time
        # fixe), seules les heures d'echeance different. Pour les
        # fenetres qui demarrent a une echeance elevee (J+1, J+2, J+3),
        # le compteur cumule N'EST PAS a zero au debut -- prepend=0
        # attribuerait a tort tout le cumul depuis le debut du run a la
        # "premiere heure" de la fenetre (bug reel, confirme en
        # pratique). Fix : recupere UNE heure supplementaire AVANT le
        # debut officiel de la fenetre, sert de reference de diff
        # correcte (precip_hours deja calcule ci-dessus).
        future_p = executor.submit(fetch_variable_full, collection, "TOT_PREC", ref_time, precip_hours)

        ds_t = future_t.result()
        ds_td = future_td.result()
        ds_u = future_u.result()
        ds_v = future_v.result()
        ds_p = future_p.result()
    n_precip_hours = len(precip_hours)

    var_t, var_td = list(ds_t.data_vars)[0], list(ds_td.data_vars)[0]
    var_u, var_v, var_p = list(ds_u.data_vars)[0], list(ds_v.data_vars)[0], list(ds_p.data_vars)[0]

    n_hours = len(hours)
    grid_shape = nearest_idx.shape
    temp_c = np.empty((n_hours, *grid_shape), dtype=np.float32)
    dewpoint_c = np.empty((n_hours, *grid_shape), dtype=np.float32)
    u = np.empty((n_hours, *grid_shape), dtype=np.float32)
    v = np.empty((n_hours, *grid_shape), dtype=np.float32)
    precip_cumul_ext = np.empty((n_precip_hours, *grid_shape), dtype=np.float32)

    t0 = time.time()
    log(f"Regridding {n_hours} heures sur la grille cible {grid_shape}...")
    for h in range(n_hours):
        temp_c[h] = regrid_values(ds_t[var_t].values[h] - 273.15, nearest_idx)
        dewpoint_c[h] = regrid_values(ds_td[var_td].values[h] - 273.15, nearest_idx)
        u[h] = regrid_values(ds_u[var_u].values[h], nearest_idx)
        v[h] = regrid_values(ds_v[var_v].values[h], nearest_idx)
    for h in range(n_precip_hours):
        precip_cumul_ext[h] = regrid_values(ds_p[var_p].values[h], nearest_idx)
    log(f"Regridding termine en {time.time() - t0:.1f}s")

    rh = relative_humidity_from_dewpoint(temp_c, dewpoint_c)
    wind_kmh = np.sqrt(u ** 2 + v ** 2) * 3.6
    # diff() sur n_precip_hours valeurs donne n_precip_hours-1 = n_hours
    # differences exactement (que l'heure supplementaire ait ete
    # recuperee ou non, cf. cas hours[0]==0 ci-dessus ou elle est absente
    # et le prepend=0 reste correct -- l'heure 0 d'un run demarre bien a 0).
    if hours[0] > 0:
        precip_hourly = np.clip(np.diff(precip_cumul_ext, axis=0), 0, None)
        precip_cumul = precip_cumul_ext[1:]  # exclut l'heure supplementaire du reste des calculs (DC/DMC etc. utilisent la fenetre officielle uniquement)
    else:
        precip_hourly = np.clip(np.diff(precip_cumul_ext, axis=0, prepend=precip_cumul_ext[:1] * 0), 0, None)
        precip_cumul = precip_cumul_ext
    precip_window_total = precip_cumul[-1] - precip_cumul[0]

    return {"temp_c": temp_c, "rh": rh, "wind_kmh": wind_kmh,
            "precip_hourly": precip_hourly, "precip_window_total": precip_window_total}


def fetch_window_grids_ensemble(collection: str, ref_time: dt.datetime, hours: list, nearest_idx: np.ndarray) -> dict:
    """
    Version ensemble de fetch_window_grids : recupere TOUS les membres
    perturbes en un appel (perturbed=True), regride chacun. Memes
    tableaux qu'en control, avec une dimension membre supplementaire en
    tete : (membre, heure, y, x) au lieu de (heure, y, x).
    """
    log("Recuperation des 5 variables meteo pour cette fenetre (ENSEMBLE, tous membres)...")
    # Parallelisation EN THREADS -- meme raisonnement que
    # fetch_window_grids (cf. son commentaire pour le detail complet) :
    # 5 variables independantes, attente reseau dominante (GIL libere),
    # threading efficace. Charge de donnees PLUS LOURDE ici (tous les
    # membres perturbes, pas juste le controle) -- le gain de temps
    # devrait etre proportionnellement encore plus important.
    precip_hours = ([hours[0] - 1] + list(hours)) if hours[0] > 0 else list(hours)
    with ThreadPoolExecutor(max_workers=5) as executor:
        future_t = executor.submit(fetch_variable_full, collection, "T_2M", ref_time, hours, True)
        future_td = executor.submit(fetch_variable_full, collection, "TD_2M", ref_time, hours, True)
        future_u = executor.submit(fetch_variable_full, collection, "U_10M", ref_time, hours, True)
        future_v = executor.submit(fetch_variable_full, collection, "V_10M", ref_time, hours, True)
        # TOT_PREC cumulatif -- meme correctif que fetch_window_grids
        # (cf. son commentaire pour le detail complet).
        future_p = executor.submit(fetch_variable_full, collection, "TOT_PREC", ref_time, precip_hours, True)

        ds_t = future_t.result()
        ds_td = future_td.result()
        ds_u = future_u.result()
        ds_v = future_v.result()
        ds_p = future_p.result()
    n_precip_hours = len(precip_hours)

    var_t, var_td = list(ds_t.data_vars)[0], list(ds_td.data_vars)[0]
    var_u, var_v, var_p = list(ds_u.data_vars)[0], list(ds_v.data_vars)[0], list(ds_p.data_vars)[0]

    n_members = ds_t.sizes["member"]
    n_hours = len(hours)
    grid_shape = nearest_idx.shape
    temp_c = np.empty((n_members, n_hours, *grid_shape), dtype=np.float32)
    dewpoint_c = np.empty((n_members, n_hours, *grid_shape), dtype=np.float32)
    u = np.empty((n_members, n_hours, *grid_shape), dtype=np.float32)
    v = np.empty((n_members, n_hours, *grid_shape), dtype=np.float32)
    precip_cumul_ext = np.empty((n_members, n_precip_hours, *grid_shape), dtype=np.float32)

    t0 = time.time()
    log(f"Regridding {n_hours} heures x {n_members} membres sur la grille cible {grid_shape}...")
    for h in range(n_hours):
        temp_c[:, h] = regrid_values(ds_t[var_t].values[:, h] - 273.15, nearest_idx)
        dewpoint_c[:, h] = regrid_values(ds_td[var_td].values[:, h] - 273.15, nearest_idx)
        u[:, h] = regrid_values(ds_u[var_u].values[:, h], nearest_idx)
        v[:, h] = regrid_values(ds_v[var_v].values[:, h], nearest_idx)
    for h in range(n_precip_hours):
        precip_cumul_ext[:, h] = regrid_values(ds_p[var_p].values[:, h], nearest_idx)
    log(f"Regridding ensemble termine en {time.time() - t0:.1f}s")

    rh = relative_humidity_from_dewpoint(temp_c, dewpoint_c)
    wind_kmh = np.sqrt(u ** 2 + v ** 2) * 3.6
    if hours[0] > 0:
        precip_hourly = np.clip(np.diff(precip_cumul_ext, axis=1), 0, None)
        precip_cumul = precip_cumul_ext[:, 1:]
    else:
        precip_hourly = np.clip(np.diff(precip_cumul_ext, axis=1, prepend=precip_cumul_ext[:, :1] * 0), 0, None)
        precip_cumul = precip_cumul_ext
    precip_window_total = precip_cumul[:, -1] - precip_cumul[:, 0]

    return {"temp_c": temp_c, "rh": rh, "wind_kmh": wind_kmh,
            "precip_hourly": precip_hourly, "precip_window_total": precip_window_total,
            "n_members": n_members}


def compute_window_indices_grid_ensemble(window_data: dict, month: int, lat_grid: np.ndarray,
                                          ffmc0: np.ndarray, dmc0: np.ndarray, dc0: np.ndarray,
                                          alert_region_grid: np.ndarray = None, region_ids: np.ndarray = None,
                                          export_hourly_grids: bool = False) -> dict:
    """
    Version ensemble de compute_window_indices_grid -- meme logique,
    memes formules cffdrs (deja confirme : accepte nativement des
    tableaux 3D+ sans modification), simplement indexee pour la
    dimension membre supplementaire en tete.

    ffmc0/dmc0/dc0 peuvent etre soit (y,x) [1ere fenetre, spin-up commun a
    tous les membres] soit (membre,y,x) [fenetres suivantes, chainage
    propre a chaque membre -- numpy broadcast automatiquement le premier
    cas contre les entrees meteo (membre,y,x)].

    Si alert_region_grid est fourni, agrege AUSSI par region ET par heure
    pour le graphique d'evolution -- P80 calcule PAR MEMBRE dans chaque
    region (ffmc_h[:, mask_r] garde l'axe membre, aplati l'axe spatial),
    puis moyenne/max ENTRE MEMBRES de ce resultat -- coherent avec les
    cartes 3/4 (meme principe : agreger par pixel/region PUIS reduire
    entre membres, jamais l'inverse a cause des transformations non
    lineaires du systeme FWI).
    """
    log("Calcul DC/DMC/BUI (grille, ENSEMBLE)...")
    dmc = cffwis.dailyDMC(dmc0=dmc0, temp=window_data["temp_c"][:, 0], rh=window_data["rh"][:, 0],
                           precip=window_data["precip_window_total"], month=month, lat=lat_grid, lat_adjust=True)
    dc = cffwis.dailyDC(dc0=dc0, temp=window_data["temp_c"][:, 0],
                         precip=window_data["precip_window_total"], month=month, lat=lat_grid, lat_adjust=True)
    bui = cffwis.dailyBUI(dmc=dmc, dc=dc)

    n_hours = window_data["temp_c"].shape[1]
    log(f"Calcul FFMC/ISI/FWI horaires ({n_hours} heures, ENSEMBLE {window_data['n_members']} membres)...")
    ffmc_prev = ffmc0
    wind_prev = window_data["wind_kmh"][:, 0]
    # Maximum COURANT (cf. commentaire equivalent dans
    # compute_window_indices_grid) -- encore plus critique ici, la
    # dimension membre (10-21x) multiplie d'autant l'ancien gaspillage.
    ffmc_max_per_member = isi_max_per_member = fwi_max_per_member = None

    hourly_by_region = {} if alert_region_grid is not None else None
    region_masks = None
    if hourly_by_region is not None:
        region_masks = {int(rid): (alert_region_grid == rid) for rid in region_ids}
        region_masks = {rid: mask for rid, mask in region_masks.items() if mask.any()}
        for key in ("ffmc", "isi", "fwi"):
            hourly_by_region[key] = {"mean": {rid: [] for rid in region_masks}, "max": {rid: [] for rid in region_masks}}

    # Pour le graphique par pixel (extension mean/max) -- listes qui
    # accumulent, HEURE PAR HEURE, la reduction mean/max ENTRE MEMBRES
    # (2 grilles (H,W) par heure, pas les n_membres grilles individuelles)
    # -- exportees en binaire compact apres la boucle par le code
    # appelant (main()), meme principe que le controle.
    hourly_mean_max = {"ffmc": {"mean": [], "max": []}, "isi": {"mean": [], "max": []},
                        "fwi": {"mean": [], "max": []}} if export_hourly_grids else None

    for h in range(n_hours):
        ffmc_h = cffwis.hourlyFFMC(ffmc0=ffmc_prev, temp=window_data["temp_c"][:, h], rh=window_data["rh"][:, h],
                                    wind=window_data["wind_kmh"][:, h], precip=window_data["precip_hourly"][:, h])
        isi_h = cffwis.dailyISI(wind=wind_prev, ffmc=ffmc_prev)
        fwi_h = cffwis.dailyFWI(isi=isi_h, bui=bui)

        if h == 0:
            ffmc_max_per_member = ffmc_h.copy()
            isi_max_per_member = isi_h.copy()
            fwi_max_per_member = fwi_h.copy()
        else:
            ffmc_max_per_member = np.maximum(ffmc_max_per_member, ffmc_h)
            isi_max_per_member = np.maximum(isi_max_per_member, isi_h)
            fwi_max_per_member = np.maximum(fwi_max_per_member, fwi_h)

        # Reduction mean/max ENTRE MEMBRES a CETTE heure precise (pas de
        # retention par membre -- juste 2 grilles (H,W) par heure, pas
        # n_membres x24) -- pour le graphique par pixel (extension
        # mean/max), qui a besoin de la courbe horaire mean/max, pas
        # seulement du maximum journalier deja calcule ci-dessus.
        if hourly_mean_max is not None:
            for key, grid_h in (("ffmc", ffmc_h), ("isi", isi_h), ("fwi", fwi_h)):
                hourly_mean_max[key]["mean"].append(grid_h.mean(axis=0))
                hourly_mean_max[key]["max"].append(grid_h.max(axis=0))

        if hourly_by_region is not None:
            for rid, mask_r in region_masks.items():
                for key, grid_h in [("ffmc", ffmc_h), ("isi", isi_h), ("fwi", fwi_h)]:
                    p80_per_member = np.nanpercentile(grid_h[:, mask_r], 80, axis=1)  # (n_membres,)
                    hourly_by_region[key]["mean"][rid].append(float(p80_per_member.mean()))
                    hourly_by_region[key]["max"][rid].append(float(p80_per_member.max()))

        ffmc_end_of_window_per_member = ffmc_h
        ffmc_prev = ffmc_h
        wind_prev = window_data["wind_kmh"][:, h]
    log("Calcul horaire ensemble termine.")

    temp_stack, rh_stack, wind_stack = window_data["temp_c"], window_data["rh"], window_data["wind_kmh"]
    temp_max_per_member = temp_stack.max(axis=1)  # axis=1 = heure ici (forme membre,heure,y,x)
    rh_min_per_member = rh_stack.min(axis=1)
    wind_max_per_member = wind_stack.max(axis=1)
    precip_sum_per_member = window_data["precip_window_total"]

    if hourly_by_region is not None:
        # Meteo : deja disponible en entier dans window_data, pas besoin
        # de refaire la boucle horaire -- mais l'IQR (pas mean/max) est la
        # metrique d'incertitude retenue pour la meteo (cf. discussion),
        # donc on n'exporte PAS de courbe horaire meteo par region ici --
        # deja couverte par le controle (compute_window_indices_grid),
        # l'ensemble n'ajoute une info utile que pour les 3 indices FWI
        # horaires (mean/max, pas une notion pertinente pour l'IQR point
        # par point dans le temps).
        pass

    def iqr(arr_per_member):
        # IQR (P75-P25) plutot que l'ecart-type : ne suppose aucune forme
        # de distribution (important pour la precipitation, naturellement
        # non-normale -- masse concentree a zero), et robuste aux membres
        # aberrants (base sur des rangs, pas des ecarts au carre).
        p25, p75 = np.percentile(arr_per_member, [25, 75], axis=0)
        return p75 - p25

    # Agregation finale ACROSS MEMBRES (axis=0, sur des tableaux
    # (membre,y,x)) : moyenne + max pour les indices FWI (la moyenne
    # d'ensemble est plus stable que le controle seul a J+2/J+3, le
    # minimum a ete abandonne -- peu actionnable pour un outil de danger,
    # cf. discussion), IQR pour les parametres meteo bruts (incertitude).
    return {
        "dc_mean": dc.mean(axis=0), "dc_max": dc.max(axis=0),
        "dmc_mean": dmc.mean(axis=0), "dmc_max": dmc.max(axis=0),
        "bui_mean": bui.mean(axis=0), "bui_max": bui.max(axis=0),
        "ffmc_max_mean": ffmc_max_per_member.mean(axis=0), "ffmc_max_max": ffmc_max_per_member.max(axis=0),
        "isi_max_mean": isi_max_per_member.mean(axis=0), "isi_max_max": isi_max_per_member.max(axis=0),
        "fwi_max_mean": fwi_max_per_member.mean(axis=0), "fwi_max_max": fwi_max_per_member.max(axis=0),
        "temp_max_iqr": iqr(temp_max_per_member),
        "rh_min_iqr": iqr(rh_min_per_member),
        "wind_max_iqr": iqr(wind_max_per_member),
        "precip_sum_iqr": iqr(precip_sum_per_member),
        "hourly_by_region": hourly_by_region,
        # Grilles horaires mean/max (24,H,W) par indice, pour le
        # graphique par pixel -- None si export_hourly_grids=False
        # (comportement par defaut, cf. discussion sur le cout memoire).
        "hourly_mean_max_grids": {
            key: {"mean": np.stack(vals["mean"]), "max": np.stack(vals["max"])}
            for key, vals in hourly_mean_max.items()
        } if hourly_mean_max is not None else None,
        # Chainage vers la fenetre suivante : etat PROPRE A CHAQUE MEMBRE
        # (pas agrege) -- la divergence entre membres doit pouvoir
        # s'accumuler jour apres jour, pas etre remise a plat a chaque fenetre.
        "ffmc_end_of_window_per_member": ffmc_end_of_window_per_member,
        "dc_per_member": dc, "dmc_per_member": dmc,
    }


def resample_raster_to_target_grid(tif_path: Path, bounds: dict = CH_BOUNDS_LV95,
                                    resolution_m: float = DEFAULT_RESOLUTION_M) -> np.ndarray:
    """Reechantillonne un GeoTIFF source (n'importe quelle resolution/CRS)
    sur la meme grille cible que le regridding ICON -- alignement pixel a
    pixel garanti pour la suite du calcul.

    Gere explicitement le NoData source (converti en NaN dans la sortie)
    -- sans ca, rasterio remplit les zones hors emprise/NoData avec la
    valeur sentinelle float32 brute (~-3.4e38), qui empoisonne silencieusement
    tout calcul en aval."""
    log(f"  Reechantillonnage {tif_path.name}...")
    dst_width = int((bounds["xmax"] - bounds["xmin"]) / resolution_m)
    dst_height = int((bounds["ymax"] - bounds["ymin"]) / resolution_m)
    dst_transform = from_origin(bounds["xmin"], bounds["ymax"], resolution_m, resolution_m)
    dst_array = np.full((dst_height, dst_width), np.nan, dtype=np.float32)

    with rasterio.open(tif_path) as src:
        log(f"    source : CRS={src.crs}, shape={src.shape}, resolution={src.res}, nodata={src.nodata}")
        reproject(
            source=rasterio.band(src, 1),
            destination=dst_array,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=dst_transform,
            dst_crs="EPSG:2056",
            src_nodata=src.nodata,
            dst_nodata=np.nan,
            resampling=Resampling.nearest,
        )
    n_valid = np.isfinite(dst_array).sum()
    log(f"    -> OK, {n_valid}/{dst_array.size} pixels valides, "
        f"min={np.nanmin(dst_array):.1f}, max={np.nanmax(dst_array):.1f}")
    return dst_array


def load_spinup_grids(spinup_date: dt.date, max_lookback_days: int = 7) -> dict:
    """
    Charge le spin-up le plus RECENT disponible, en remontant jusqu'a
    max_lookback_days en arriere si necessaire -- PAS uniquement la
    date demandee (hier). Sans ce recul, un seul jour d'echec en amont
    (ex. archive KENDA manquante pour UNE journee) effacait
    silencieusement toute la memoire accumulee de FFMC/DMC/DC, en
    repartant du bootstrap generique -- confirme en pratique (trou d'un
    jour cause par l'indisponibilite ICON, DC/DMC repartis a zero au
    lieu de continuer depuis l'avant-veille).

    Ne retombe sur les valeurs de depart standard QUE si AUCUN jour
    valide n'est trouve dans toute la fenetre de recul (ex. tout premier
    lancement du mecanisme, ou panne prolongee) -- log un avertissement
    bien visible dans les deux cas, pour qu'aucune des deux situations
    ne passe inapercue.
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
        f"Normal UNIQUEMENT au tout premier lancement de ce mecanisme (ou pendant la transition vers "
        f"KENDA) ; sinon, une panne prolongee est probable, a investiguer en priorite (perte de "
        f"{max_lookback_days}+ jours d'accumulation reelle FFMC/DMC/DC).")
    from regrid_icon import CH_BOUNDS_LV95, DEFAULT_RESOLUTION_M
    known_shape = (int((CH_BOUNDS_LV95["ymax"] - CH_BOUNDS_LV95["ymin"]) / DEFAULT_RESOLUTION_M),
                   int((CH_BOUNDS_LV95["xmax"] - CH_BOUNDS_LV95["xmin"]) / DEFAULT_RESOLUTION_M))
    return {index: np.full(known_shape, start_value, dtype=np.float32) for index, start_value in starting_values.items()}


def compute_window_indices_grid(window_data: dict, month: int, lat_grid: np.ndarray,
                                 ffmc0: np.ndarray, dmc0: np.ndarray, dc0: np.ndarray,
                                 alert_region_grid: np.ndarray = None, region_ids: np.ndarray = None,
                                 export_pixel_grids: bool = False) -> dict:
    """Version grille de compute_window_indices (compute_fwi_5day.py) --
    meme logique, vectorisee sur des tableaux 2D/3D plutot que des scalaires.

    Si alert_region_grid est fourni (codes region d'alerte, memes
    conventions que build_alert_region_mapping.py), agrege AUSSI le P80
    par region A CHAQUE HEURE pour FFMC/ISI/FWI -- necessaire pour le
    graphique d'evolution horaire par region, calcule ICI (dans la boucle
    deja existante) plutot que de retenir les 24 grilles completes en
    memoire pour un post-traitement separe (aurait annule l'optimisation
    memoire deja en place, cf. commentaire plus bas).

    export_pixel_grids=True retient EN PLUS les 24 grilles horaires
    completes (ffmc/isi/fwi) -- necessaire pour l'export KENDA par pixel
    (compute_kenda_hourly_fwi.py), qui a besoin de la valeur PAR PIXEL
    (pas seulement l'agregat P80 par region). False par defaut : la
    boucle principale de PREVISION (compute_fwi_national.py, appelee 4x/
    jour pour J0-J3) n'en a PAS besoin et beneficie de l'optimisation
    memoire existante (maximum courant, pas de retention complete)."""
    log("Calcul DC/DMC/BUI (grille)...")
    dmc = cffwis.dailyDMC(dmc0=dmc0, temp=window_data["temp_c"][0], rh=window_data["rh"][0],
                           precip=window_data["precip_window_total"], month=month, lat=lat_grid, lat_adjust=True)
    dc = cffwis.dailyDC(dc0=dc0, temp=window_data["temp_c"][0],
                         precip=window_data["precip_window_total"], month=month, lat=lat_grid, lat_adjust=True)
    bui = cffwis.dailyBUI(dmc=dmc, dc=dc)

    n_hours = window_data["temp_c"].shape[0]
    log(f"Calcul FFMC/ISI/FWI horaires ({n_hours} heures, grille)...")
    ffmc_prev = ffmc0
    wind_prev = window_data["wind_kmh"][0]
    # Maximum COURANT plutot qu'accumulation puis reduction -- evite de
    # garder les 24 grilles horaires en memoire simultanement (l'ancienne
    # version accumulait une liste PUIS l'empilait en tableau, dupliquant
    # temporairement toute la memoire -- source majeure de la
    # consommation excessive observee en pratique).
    ffmc_max = ffmc_isi_fwi_max = None
    hourly_by_region = {} if alert_region_grid is not None else None  # {indicateur: {region_id: [valeur_h0, valeur_h1, ...]}}
    region_masks = None
    if hourly_by_region is not None:
        # Precalcule les masques UNE SEULE FOIS -- reutilise pour les 7
        # indicateurs (ffmc/isi/fwi/temp/rh/wind/precip) x 24 heures,
        # plutot que de refaire "alert_region_grid == rid" (une comparaison
        # sur toute la grille) des dizaines de fois par region pour rien.
        region_masks = {int(rid): (alert_region_grid == rid) for rid in region_ids}
        region_masks = {rid: mask for rid, mask in region_masks.items() if mask.any()}  # ignore les regions sans pixel valide
        for key in ("ffmc", "isi", "fwi"):
            hourly_by_region[key] = {rid: [] for rid in region_masks}

    pixel_grids = {"ffmc": [], "isi": [], "fwi": []} if export_pixel_grids else None

    for h in range(n_hours):
        ffmc_h = cffwis.hourlyFFMC(ffmc0=ffmc_prev, temp=window_data["temp_c"][h], rh=window_data["rh"][h],
                                    wind=window_data["wind_kmh"][h], precip=window_data["precip_hourly"][h])
        isi_h = cffwis.dailyISI(wind=wind_prev, ffmc=ffmc_prev)
        fwi_h = cffwis.dailyFWI(isi=isi_h, bui=bui)

        if h == 0:
            ffmc_max, ffmc_max_hour = ffmc_h.copy(), np.zeros_like(ffmc_h, dtype=np.int16)
            isi_max, isi_max_hour = isi_h.copy(), np.zeros_like(isi_h, dtype=np.int16)
            fwi_max, fwi_max_hour = fwi_h.copy(), np.zeros_like(fwi_h, dtype=np.int16)
        else:
            mask = ffmc_h > ffmc_max
            ffmc_max_hour = np.where(mask, h, ffmc_max_hour); ffmc_max = np.where(mask, ffmc_h, ffmc_max)
            mask = isi_h > isi_max
            isi_max_hour = np.where(mask, h, isi_max_hour); isi_max = np.where(mask, isi_h, isi_max)
            mask = fwi_h > fwi_max
            fwi_max_hour = np.where(mask, h, fwi_max_hour); fwi_max = np.where(mask, fwi_h, fwi_max)

        if hourly_by_region is not None:
            # P80 par region, CETTE heure uniquement -- les grilles ffmc_h/
            # isi_h/fwi_h sont deja en memoire pour ce pas de temps (rien
            # de plus a retenir), on ne garde que le scalaire resultant.
            for rid, mask_r in region_masks.items():
                hourly_by_region["ffmc"][rid].append(float(np.nanpercentile(ffmc_h[mask_r], 80)))
                hourly_by_region["isi"][rid].append(float(np.nanpercentile(isi_h[mask_r], 80)))
                hourly_by_region["fwi"][rid].append(float(np.nanpercentile(fwi_h[mask_r], 80)))

        if pixel_grids is not None:
            pixel_grids["ffmc"].append(ffmc_h.copy())
            pixel_grids["isi"].append(isi_h.copy())
            pixel_grids["fwi"].append(fwi_h.copy())

        ffmc_end_of_window = ffmc_h
        ffmc_prev = ffmc_h
        wind_prev = window_data["wind_kmh"][h]
    log("Calcul horaire termine.")

    # Parametres meteo agreges sur la fenetre (regle convenue : max pour
    # temp/vent, min pour RH, cumul pour precip -- pas de "pire heure"
    # pour precip, c'est un cumul, pas un pic instantane)
    temp_stack, rh_stack, wind_stack = window_data["temp_c"], window_data["rh"], window_data["wind_kmh"]

    if hourly_by_region is not None:
        # Meteo : les grilles horaires completes sont deja disponibles
        # dans window_data (pas de boucle a refaire, contrairement a
        # FFMC/ISI/FWI qui n'existent que via la recurrence ci-dessus).
        # Reutilise les memes masques precalcules que ci-dessus.
        for key, stack in [("temp", temp_stack), ("rh", rh_stack), ("wind", wind_stack)]:
            hourly_by_region[key] = {rid: [] for rid in region_masks}
            for h in range(n_hours):
                grid_h = stack[h]
                for rid, mask_r in region_masks.items():
                    hourly_by_region[key][rid].append(float(np.nanpercentile(grid_h[mask_r], 80)))
        # Precipitation : cumul horaire (pas de max), meme principe
        hourly_by_region["precip"] = {rid: [] for rid in region_masks}
        for h in range(n_hours):
            grid_h = window_data["precip_hourly"][h]
            for rid, mask_r in region_masks.items():
                hourly_by_region["precip"][rid].append(float(np.nanpercentile(grid_h[mask_r], 80)))

    return {
        "dc": dc, "dmc": dmc, "bui": bui,
        "ffmc_max": ffmc_max, "ffmc_max_hour": ffmc_max_hour,
        "isi_max": isi_max, "isi_max_hour": isi_max_hour,
        "fwi_max": fwi_max, "fwi_max_hour": fwi_max_hour,
        "ffmc_end_of_window": ffmc_end_of_window,
        "hourly_by_region": hourly_by_region,
        # Grilles horaires completes (24,H,W) par indice, pour l'export
        # KENDA par pixel -- None si export_pixel_grids=False (defaut,
        # cf. discussion sur le cout memoire pour la boucle de prevision
        # principale, qui n'en a pas besoin).
        "pixel_grids": {key: np.stack(vals) for key, vals in pixel_grids.items()} if pixel_grids is not None else None,
        "temp_max": temp_stack.max(axis=0), "temp_max_hour": temp_stack.argmax(axis=0),
        "rh_min": rh_stack.min(axis=0), "rh_min_hour": rh_stack.argmin(axis=0),
        "wind_max": wind_stack.max(axis=0), "wind_max_hour": wind_stack.argmax(axis=0),
        "precip_sum": window_data["precip_window_total"],
    }


def save_grid_geotiff(array: np.ndarray, path: Path, bounds: dict = CH_BOUNDS_LV95,
                       resolution_m: float = DEFAULT_RESOLUTION_M, nodata=None):
    transform = from_origin(bounds["xmin"], bounds["ymax"], resolution_m, resolution_m)
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", height=array.shape[0], width=array.shape[1],
                        count=1, dtype=array.dtype, crs="EPSG:2056", transform=transform, nodata=nodata) as dst:
        dst.write(array, 1)


def main():
    try:
        today = dt.date.today()
        spinup_date = today - dt.timedelta(days=1)

        log("=" * 70)
        log("PREVISION FWI NATIONALE -- demarrage")
        log("=" * 70)

        log("Etape 1/4 : calcul des mappings de regridding (CH1 et CH2 -- maillages natifs differents, necessite 2 appels reseau)...")
        ch1_ref_preferred = dt.datetime.combine(today, dt.time(CH1_RUN_HOUR_UTC, 0), tzinfo=dt.timezone.utc)
        ch2_ref_preferred = dt.datetime.combine(today, dt.time(0, 0), tzinfo=dt.timezone.utc)
        # Repli sur le run precedent si celui du jour manque chez MeteoSwiss
        # (ICON-CH1 : un run toutes les 3 h ; ICON-CH2 : toutes les 6 h).
        ch1_ref = resolve_available_ref("ogd-forecasting-icon-ch1", ch1_ref_preferred, 3)
        ch2_ref = resolve_available_ref("ogd-forecasting-icon-ch2", ch2_ref_preferred, 6)
        if ch1_ref is None or ch2_ref is None:
            raise RuntimeError(f"Aucun run MeteoSwiss disponible (CH1={ch1_ref}, CH2={ch2_ref}) -- "
                               f"la source ne garde que ~24 h de runs ; verifier le service Open Data.")

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        with open(OUTPUT_DIR / "run_metadata.json", "w") as f:
            json.dump({"today": today.isoformat(), "run_datetime_utc": ch1_ref.isoformat()}, f)

        # Regions d'alerte -- necessaire pour l'agregation horaire par
        # region (graphique d'evolution). IMPORTANT : ce fichier doit
        # desormais etre genere AVANT ce script (build_alert_region_mapping.py
        # en amont, pas en aval comme precedemment) -- reordonnancement du
        # pipeline necessaire, cf. discussion. Repli gracieux si absent
        # (compatible avec l'ancien ordre, mais sans le graphique horaire).
        alert_region_tif = OUTPUT_DIR / "alert_region_id.tif"
        alert_region_grid, alert_region_ids = None, None
        if alert_region_tif.exists():
            with rasterio.open(alert_region_tif) as src:
                alert_region_grid = src.read(1)
            alert_region_ids = np.unique(alert_region_grid)
            alert_region_ids = alert_region_ids[alert_region_ids != 0]
            log(f"  Regions d'alerte chargees : {len(alert_region_ids)} regions -- agregation horaire activee.")
        else:
            log(f"  ATTENTION : {alert_region_tif} introuvable -- pas de graphique d'evolution horaire par region pour ce run. "
                f"Lance build_alert_region_mapping.py AVANT ce script pour l'activer.")

        ds_ref_ch1 = fetch_variable_full("ogd-forecasting-icon-ch1", "T_2M", ch1_ref, [0])
        nearest_idx_ch1, grid_x, grid_y, x_coords, y_coords = build_nearest_index_mapping(
            ds_ref_ch1["latitude"].values, ds_ref_ch1["longitude"].values
        )
        log(f"  Mapping CH1 : {ds_ref_ch1.sizes.get('values', '?')} points natifs -> grille {nearest_idx_ch1.shape}")

        ds_ref_ch2 = fetch_variable_full("ogd-forecasting-icon-ch2", "T_2M", ch2_ref, [0])
        nearest_idx_ch2, _, _, _, _ = build_nearest_index_mapping(
            ds_ref_ch2["latitude"].values, ds_ref_ch2["longitude"].values
        )
        log(f"  Mapping CH2 : {ds_ref_ch2.sizes.get('values', '?')} points natifs -> grille {nearest_idx_ch2.shape}")

        lat_grid, _ = grid_cell_latlon(grid_x, grid_y)

        log(f"Etape 2/4 : chargement du spin-up (grille), date : {spinup_date}")
        spinup = load_spinup_grids(spinup_date)
        ffmc0, dmc0, dc0 = spinup["ffmc"], spinup["dmc"], spinup["dc"]
        # Etat ensemble : demarre identique au controle (spin-up = passe
        # historique, commun a tous les membres -- l'incertitude ne
        # s'applique qu'a la prevision, pas au passe). Divergera membre
        # par membre a partir de la 1ere fenetre (broadcast numpy
        # automatique : (y,x) contre entrees meteo (membre,y,x)).
        ffmc0_ens, dmc0_ens, dc0_ens = ffmc0, dmc0, dc0
        log("  Spin-up charge.")

        # PROTOTYPE graphique par pixel -- le spin-up est necessaire cote
        # fonction serverless pour amorcer la cascade FFMC/DMC/DC de CE
        # pixel precis. Meme format binaire compact, ordre fixe (ffmc0,
        # dmc0, dc0).
        #
        # data/fwi_intermediate/ (PAS public/) -- uploade vers la Release
        # GitHub par le workflow (meme mecanisme que le cache KENDA), pas
        # committe dans git. Ce fichier grossit avec l'extension J0-J3 et
        # contribuait significativement au depassement du quota
        # "Deployment Storage" de Vercel (chaque commit/deploiement
        # conservait sa propre copie complete indefiniment, cf.
        # discussion) -- la Release n'a pas ce probleme, un seul
        # exemplaire vit a la fois (remplace via --clobber).
        spinup_export_path = Path("data/fwi_intermediate/pixel_spinup.bin")
        spinup_export_path.parent.mkdir(parents=True, exist_ok=True)
        with open(spinup_export_path, "wb") as f:
            for grid in (ffmc0, dmc0, dc0):
                f.write(grid.astype(np.float32).tobytes())
        log(f"  Export prototype pixel (spin-up) : {spinup_export_path} "
            f"({spinup_export_path.stat().st_size / 1e6:.1f} Mo)")

        # Petites metadonnees -- dimensions de la grille (pour que la
        # fonction serverless sache comment decouper le tableau plat
        # binaire) + latitude PAR LIGNE (pas la grille complete -- une
        # seule valeur par ligne suffit pour dailyDMC/dailyDC, qui
        # n'utilisent la latitude que pour l'ajustement saisonnier, pas
        # une vraie variation par colonne) -- evite de reimplementer la
        # projection LV95->WGS84 complete en JavaScript, juste besoin de
        # cette petite table de correspondance.
        #
        # "bounds" ici = les limites LV95 BRUTES (metres), PAS une
        # approximation WGS84 -- la grille est UNIFORME en metres LV95
        # (1km x 1km par construction), PAS en degres de latitude/
        # longitude (un degre de longitude ne correspond pas a une
        # distance constante selon la latitude, et la projection LV95
        # elle-meme n'est pas une simple grille lat/lng). Une
        # interpolation lineaire en lat/lng produisait un decalage
        # systematique confirme en pratique (ex. NPA de Vevey place au
        # milieu du lac). La conversion lat/lng -> LV95 se fait
        # maintenant cote JavaScript via proj4js (bibliotheque etablie,
        # definition EPSG:2056 standard), PUIS l'interpolation lineaire
        # dans l'espace LV95 (metres, ou la grille est reellement
        # uniforme) donne la ligne/colonne correcte.
        import json as _json
        metadata_export_path = Path("public/data/processed/fwi/pixel_metadata.json")
        with open(metadata_export_path, "w") as f:
            _json.dump({
                "height": lat_grid.shape[0], "width": lat_grid.shape[1],
                "month": today.month,
                "lat_by_row": [round(float(lat_grid[row, 0]), 4) for row in range(lat_grid.shape[0])],
                "bounds_lv95": CH_BOUNDS_LV95,
                "resolution_m": DEFAULT_RESOLUTION_M,
            }, f)
        log(f"  Export prototype pixel (metadonnees) : {metadata_export_path}")

        log("Etape 3/4 : boucle sur les fenetres d'alerte (4 fenetres)")
        day_sources = {}  # {jour: "CH1-EPS (1km)" ou "CH2-EPS (2.1km)"} -- affiche cote page pour indiquer le modele actif
        for day_offset in range(4):
            window_start_date = today + dt.timedelta(days=day_offset)
            month = window_start_date.month

            ch1_hours = window_lead_hours(ch1_ref, window_start_date)
            # CH1 n'est utilise que si son run prevu (00 UTC) est disponible : un run de
            # repli (03 UTC...) ferait basculer J0 sur le jeu CH1-EPS, bien plus lourd
            # a telecharger (11 membres a 1 km) que le comportement normal (CH2).
            if ch1_ref == ch1_ref_preferred and max(ch1_hours) <= CH1_MAX_LEAD_HOURS:
                collection, ref_time, hours = "ogd-forecasting-icon-ch1", ch1_ref, ch1_hours
                nearest_idx = nearest_idx_ch1
                source_label = "CH1-EPS (1km)"
            else:
                hours = window_lead_hours(ch2_ref, window_start_date)
                collection, ref_time = "ogd-forecasting-icon-ch2", ch2_ref
                nearest_idx = nearest_idx_ch2
                source_label = "CH2-EPS (2.1km)"
            day_sources[str(day_offset)] = {"source": source_label, "n_members": None}  # n_members rempli apres le fetch ensemble ci-dessous

            log(f"\n--- Fenetre {day_offset + 1}/4 : {window_start_date} 12h -> "
                f"{window_start_date + dt.timedelta(days=1)} 12h -- {source_label} ---")

            window_data = fetch_window_grids(collection, ref_time, hours, nearest_idx)

            # PROTOTYPE -- graphique par pixel a la demande (calcul cote
            # serveur au clic, pas de precalcul pour tous les indices --
            # trop lourd en stockage, cf. discussion) pour le CONTROLE.
            # Exporte la meteo horaire BRUTE (pas les indices FWI
            # derives) pour CE jour : la fonction serverless calculera
            # elle-meme la cascade FFMC/ISI/FWI pour le SEUL pixel
            # clique, a partir de cette donnee + le spin-up (archive
            # quotidienne pour J0, ou le J0 lui-meme chaine pour J1-J3 --
            # cf. api/pixel-fwi.py).
            #
            # ETENDU a J0-J3 (initialement J0 seul) -- le controle reste
            # LEGER (un seul membre, ~7.4 Mo/jour), contrairement a
            # mean/max qui necessiteraient TOUS les membres d'ensemble
            # (des centaines de Mo), geres separement en precalcule (cf.
            # discussion).
            #
            # Format binaire compact BRUT (pas .npz -- illisible
            # facilement en JavaScript cote fonction serverless) :
            # 4 variables (temp_c, rh, wind_kmh, precip_hourly),
            # chacune (24, H, W) float32, concatenees dans cet ordre
            # fixe. La forme (H, W) est deductible des constantes
            # CH_BOUNDS_LV95/DEFAULT_RESOLUTION_M, identiques cote
            # JS (evite d'avoir a lire un en-tete de fichier).
            export_path = Path(f"data/fwi_intermediate/pixel_weather_hourly_J{day_offset}.bin")
            export_path.parent.mkdir(parents=True, exist_ok=True)
            with open(export_path, "wb") as f:
                for key in ("temp_c", "rh", "wind_kmh", "precip_hourly"):
                    f.write(window_data[key].astype(np.float32).tobytes())
            log(f"  Export prototype pixel (meteo horaire brute J{day_offset}) : {export_path} "
                f"({export_path.stat().st_size / 1e6:.1f} Mo)")

            indices = compute_window_indices_grid(window_data, month, lat_grid, ffmc0, dmc0, dc0,
                                                    alert_region_grid=alert_region_grid, region_ids=alert_region_ids)

            n_nan = np.isnan(indices['fwi_max']).sum()
            log(f"FWI max : min={np.nanmin(indices['fwi_max']):.1f}, max={np.nanmax(indices['fwi_max']):.1f}, "
                f"moyenne={np.nanmean(indices['fwi_max']):.1f} ({n_nan}/{indices['fwi_max'].size} pixels NaN)")

            log("  Sauvegarde des GeoTIFF (controle)...")
            keys_to_save = ["dc", "dmc", "bui", "ffmc_max", "ffmc_max_hour", "isi_max", "isi_max_hour",
                             "fwi_max", "fwi_max_hour", "temp_max", "temp_max_hour", "rh_min", "rh_min_hour",
                             "wind_max", "wind_max_hour", "precip_sum"]
            for key in keys_to_save:
                save_grid_geotiff(indices[key].astype(np.float32), OUTPUT_DIR / f"{key}_J{day_offset}.tif")

            if indices.get("hourly_by_region") is not None:
                hourly_path = OUTPUT_DIR / f"hourly_by_region_control_J{day_offset}.json"
                with open(hourly_path, "w") as f:
                    json.dump(sanitize_for_json(indices["hourly_by_region"]), f)
                log(f"  Evolution horaire par region sauvegardee : {hourly_path.name}")

            # --- Ensemble : meme fenetre, tous les membres perturbes ---
            log(f"  Calcul ensemble pour cette fenetre...")
            window_data_ens = fetch_window_grids_ensemble(collection, ref_time, hours, nearest_idx)
            indices_ens = compute_window_indices_grid_ensemble(window_data_ens, month, lat_grid,
                                                                 ffmc0_ens, dmc0_ens, dc0_ens,
                                                                 alert_region_grid=alert_region_grid, region_ids=alert_region_ids,
                                                                 export_hourly_grids=True)

            log(f"  FWI ensemble : moyenne={np.nanmean(indices_ens['fwi_max_mean']):.1f}, "
                f"max={np.nanmax(indices_ens['fwi_max_max']):.1f} "
                f"(sur {window_data_ens['n_members']} membres perturbes)")
            day_sources[str(day_offset)]["n_members"] = window_data_ens["n_members"]

            if indices_ens.get("hourly_by_region") is not None:
                hourly_ens_path = OUTPUT_DIR / f"hourly_by_region_ensemble_J{day_offset}.json"
                with open(hourly_ens_path, "w") as f:
                    json.dump(sanitize_for_json(indices_ens["hourly_by_region"]), f)
                log(f"  Evolution horaire ensemble (moyenne/max) sauvegardee : {hourly_ens_path.name}")

            # PROTOTYPE graphique par pixel -- extension mean/max. Fichiers
            # SEPARES par jour/indicateur/serie pour FFMC/ISI/FWI (grilles
            # HORAIRES, ~1.85 Mo chacune) -- l'API ne telecharge QUE le(s)
            # fichier(s) necessaires a la demande, pas tout d'un coup.
            # Staging dans data/fwi_intermediate/ (PAS public/) -- uploade
            # vers la Release par le workflow, meme mecanisme que le
            # controle (evite de recreer le probleme de quota Vercel
            # "Deployment Storage" deja rencontre).
            # PROTOTYPE graphique par pixel -- extension mean/max. UN SEUL
            # fichier PAR JOUR (pas 6 -- 3 indicateurs x 2 series), ordre
            # fixe (ffmc_mean, ffmc_max, isi_mean, isi_max, fwi_mean,
            # fwi_max) -- reduit le nombre de requetes reseau necessaires
            # cote API (24 fichiers -> 4, cause confirmee de timeouts
            # intermittents sur Vercel Hobby, limite stricte de 10s).
            hourly_grids = indices_ens.get("hourly_mean_max_grids")
            if hourly_grids is not None:
                export_path = Path(f"data/fwi_intermediate/pixel_ensemble_hourly_J{day_offset}.bin")
                export_path.parent.mkdir(parents=True, exist_ok=True)
                with open(export_path, "wb") as f:
                    for indicator_key in ENSEMBLE_HOURLY_INDICATOR_ORDER:
                        for series_key in ("mean", "max"):
                            f.write(hourly_grids[indicator_key][series_key].astype(np.float32).tobytes())
                log(f"  Export prototype pixel (mean/max horaires FFMC/ISI/FWI, J{day_offset}) : {export_path} "
                    f"({export_path.stat().st_size / 1e6:.1f} Mo).")

            # DC/DMC/BUI : une SEULE grille par jour (pas horaire) --
            # bien plus petites (~77 Ko chacune), regroupees en UN SEUL
            # fichier par jour plutot que 6 fichiers separes (moins de
            # requetes a la Release pour l'API, pas de gain a les separer
            # vu leur taille deja negligeable).
            daily_export_path = Path(f"data/fwi_intermediate/pixel_ensemble_daily_J{day_offset}.bin")
            with open(daily_export_path, "wb") as f:
                for key in ("dc_mean", "dc_max", "dmc_mean", "dmc_max", "bui_mean", "bui_max"):
                    f.write(indices_ens[key].astype(np.float32).tobytes())
            log(f"  Export prototype pixel (mean/max quotidiens DC/DMC/BUI, J{day_offset}) : {daily_export_path}")

            log("  Sauvegarde des GeoTIFF (ensemble)...")
            ens_keys_to_save = ["dc_mean", "dc_max", "dmc_mean", "dmc_max", "bui_mean", "bui_max",
                                 "ffmc_max_mean", "ffmc_max_max", "isi_max_mean", "isi_max_max",
                                 "fwi_max_mean", "fwi_max_max",
                                 "temp_max_iqr", "rh_min_iqr", "wind_max_iqr", "precip_sum_iqr"]
            for key in ens_keys_to_save:
                save_grid_geotiff(indices_ens[key].astype(np.float32), OUTPUT_DIR / f"{key}_J{day_offset}.tif")

            log(f"  Fenetre {day_offset + 1}/4 terminee.")

            # ANCIEN mecanisme "auto-suffisant" (sauvegarde de l'etat
            # PREVU de fin de jour 0 comme spin-up de demain) -- DESACTIVE.
            # Remplace par compute_kenda_archive.py, execute separement
            # juste apres la cloture de chaque fenetre midi-a-midi : il
            # calcule l'archive a partir des donnees REELLEMENT
            # OBSERVEES/ASSIMILEES (KENDA), pas d'une projection de la
            # prevision elle-meme -- plus fidele a la convention du
            # systeme FWI (etat initial = observation, pas prevision).
            # Le chainage ci-dessous (ffmc0/dmc0/dc0) reste necessaire :
            # il sert UNIQUEMENT a enchainer les 4 fenetres DE CETTE
            # PREVISION entre elles (jour 0 -> jour 1 -> ...), sans rapport
            # avec la persistance inter-jours geree par KENDA.

            ffmc0, dmc0, dc0 = indices["ffmc_end_of_window"], indices["dmc"], indices["dc"]
            # Chainage ensemble : etat PROPRE A CHAQUE MEMBRE (pas agrege)
            # -- la divergence entre membres doit continuer a s'accumuler
            # d'une fenetre a l'autre, pas etre remise a plat.
            ffmc0_ens = indices_ens["ffmc_end_of_window_per_member"].copy()
            dmc0_ens, dc0_ens = indices_ens["dmc_per_member"].copy(), indices_ens["dc_per_member"].copy()

            # Nettoyage explicite -- les plus gros objets (donnees meteo
            # horaires brutes, surtout la version ensemble avec sa
            # dimension membre) ne servent plus une fois les indices
            # calcules et sauvegardes. Sans ca, ils restent references
            # jusqu'a la prochaine iteration de la boucle, cumulant
            # inutilement la memoire au fil des 4 fenetres.
            del window_data, indices, window_data_ens, indices_ens
            gc.collect()

        log("Etape 4/4 : termine.")

        # Mise a jour finale (pas juste au debut) -- ajoute le modele
        # utilise par jour, connu seulement une fois la boucle terminee.
        with open(OUTPUT_DIR / "run_metadata.json", "w") as f:
            json.dump({"today": today.isoformat(), "run_datetime_utc": ch1_ref.isoformat(),
                       "day_sources": day_sources}, f)

        log(f"Rasters sauvegardes dans {OUTPUT_DIR}/")

    except Exception:
        import traceback
        log("ERREUR -- le script s'est arrete sur l'exception suivante :")
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()