"""
Calcule le systeme FWI (FFMC horaire, ISI/FWI derives, DMC/DC
quotidiens) pour UN SEUL PIXEL, a la demande (au clic), sur les 4 jours
de prevision (J0-J3) -- plutot que de precalculer/stocker pour toute la
grille (bien trop lourd en stockage pour tous les pixels x tous les
indices x tous les jours).

Reutilise directement la bibliotheque cffdrs (deja validee, utilisee
par le pipeline principal compute_fwi_national.py) plutot que de
reimplementer les formules de Van Wagner en JavaScript -- evite le
risque d'erreur subtile dans une reimplementation non testee d'une
formule complexe.

Reproduit EXACTEMENT la meme recurrence que
compute_window_indices_grid() (compute_fwi_national.py), JOUR PAR JOUR :
- FFMC horaire : wind_prev demarre a l'heure 0 elle-meme (pas decalee),
  ffmc_prev demarre au spin-up du jour -- l'ISI de chaque heure utilise
  le vent et le FFMC d'AVANT la mise a jour de cette heure-la.
- DMC/DC : mise a jour UNE FOIS par jour (pas horaire), CHAINEE entre
  jours -- le DMC/DC de fin de J0 sert de point de depart pour J1, etc.
  -- exactement comme le pipeline principal chaine les 4 fenetres.
- Le FFMC ENTRE deux jours n'est PAS reinitialise non plus -- reprend la
  DERNIERE valeur horaire calculee la veille (24eme heure de J{n-1}
  devient le ffmc0 de J{n}), coherent avec le pipeline principal.

CONTROLE calcule ICI, a la demande (une seule "membre", pas cher).
MEAN/MAX D'ENSEMBLE lus depuis des fichiers PRECALCULES par le pipeline
principal (compute_fwi_national.py, export_hourly_grids=True) -- calculer
mean/max a la demande necessiterait TOUS les membres d'ensemble en
entree pour CE pixel, bien trop lourd (des centaines de Mo de meteo brute
par membre). Les fichiers precalcules sont recuperes en PARALLELE (28
fichiers : 3 indices x 2 series x 4 jours horaires + 4 jours quotidiens
DC/DMC/BUI groupes) pour garder un temps de reponse raisonnable malgre
le nombre de fichiers.

Les binaires (spin-up, meteo horaire, mean/max ensemble) vivent sur la
Release GitHub "fwi-state" (PAS dans public/, ou ils contribuaient
significativement au depassement du quota Vercel "Deployment Storage" --
chaque commit/deploiement en gardait sa propre copie indefiniment). Le
depot etant PRIVE, telecharger un asset de Release necessite une
authentification -- GITHUB_TOKEN doit etre configure comme variable
d'environnement Vercel (Project Settings -> Environment Variables),
avec un Personal Access Token ayant l'acces en lecture au depot
(scope "repo" ou, pour un token fin, "Contents: Read-only" au minimum).
pixel_metadata.json et pixel_snap_mask.json restent eux dans public/
(petits, le frontend en a directement besoin aussi) -- inchanges.

Parametres attendus (query string) : ?row=<int>&col=<int>
"""

from http.server import BaseHTTPRequestHandler
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import urllib.request
from urllib.parse import urlparse, parse_qs

import numpy as np
from cffdrs import cffwis

DATA_BASE_URL = "https://waldtrockenheit-dashboard.vercel.app/data/processed/fwi"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")
GITHUB_REPO = "ywbarton/waldtrockenheit-dashboard"
RELEASE_TAG = "fwi-state"
N_HOURS = 24
N_DAYS = 4  # J0-J3
N_WEATHER_VARS = 4  # ordre fixe, doit correspondre exactement a l'export Python : temp_c, rh, wind_kmh, precip_hourly
ENSEMBLE_HOURLY_INDICATORS = ("ffmc", "isi", "fwi")
ENSEMBLE_DAILY_KEYS = ("dc_mean", "dc_max", "dmc_mean", "dmc_max", "bui_mean", "bui_max")  # ordre fixe, doit correspondre exactement a l'export Python

_release_assets_cache = None  # {nom_fichier: url_api_asset} -- rempli une fois par invocation (evite un appel a la liste de la Release par fichier)


def fetch_binary(url):
    with urllib.request.urlopen(url, timeout=10) as resp:
        return resp.read()


def fetch_json(url):
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read())


def get_release_assets():
    global _release_assets_cache
    if _release_assets_cache is not None:
        return _release_assets_cache
    if not GITHUB_TOKEN:
        raise RuntimeError("GITHUB_TOKEN non configure -- variable d'environnement Vercel requise pour lire la Release "
                            "GitHub (depot prive). Voir Project Settings -> Environment Variables.")
    req = urllib.request.Request(
        f"https://api.github.com/repos/{GITHUB_REPO}/releases/tags/{RELEASE_TAG}",
        headers={"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read())
    _release_assets_cache = {asset["name"]: asset["url"] for asset in data["assets"]}
    return _release_assets_cache


def fetch_binary_from_release(filename):
    assets = get_release_assets()
    asset_url = assets.get(filename)
    if not asset_url:
        raise ValueError(f"Fichier '{filename}' introuvable dans la Release '{RELEASE_TAG}' -- "
                          f"pipeline pas encore execute avec le nouveau mecanisme d'upload ?")
    req = urllib.request.Request(
        asset_url,
        headers={"Authorization": f"Bearer {GITHUB_TOKEN}", "Accept": "application/octet-stream"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read()


def fetch_ensemble_mean_max(row, col, h, w):
    """
    Recupere mean/max d'ensemble PRECALCULES pour ce pixel, sur les 4
    jours -- 8 fichiers au total (4 horaires groupes + 4 quotidiens
    groupes), recuperes EN PARALLELE. REDUIT de 28 a 8 fichiers (fichier
    horaire desormais UN SEUL par jour, regroupant les 3 indicateurs x 2
    series au lieu d'un fichier separe par combinaison) -- cause
    confirmee de timeouts intermittents sur Vercel (limite stricte de
    10s sur le plan Hobby), chaque fichier impliquant un aller-retour
    supplementaire via une URL signee GitHub (redirection).
    """
    hourly_tasks = {day: f"pixel_ensemble_hourly_J{day}.bin" for day in range(N_DAYS)}
    daily_tasks = {day: f"pixel_ensemble_daily_J{day}.bin" for day in range(N_DAYS)}
    all_tasks = {("hourly", day): fname for day, fname in hourly_tasks.items()}
    all_tasks.update({("daily", day): fname for day, fname in daily_tasks.items()})

    raw_bytes = {}
    with ThreadPoolExecutor(max_workers=8) as executor:
        future_to_key = {executor.submit(fetch_binary_from_release, fname): key for key, fname in all_tasks.items()}
        for future in as_completed(future_to_key):
            key = future_to_key[future]
            raw_bytes[key] = future.result()

    # Fichier horaire groupe : ordre fixe ENSEMBLE_HOURLY_INDICATORS x
    # (mean, max), chacun (24,H,W) -- doit correspondre exactement a
    # l'ordre d'ecriture cote compute_fwi_national.py.
    series_values = {f"{indicator}_{series}": [] for indicator in ENSEMBLE_HOURLY_INDICATORS for series in ("mean", "max")}
    n_per_grid = N_HOURS * h * w
    for day in range(N_DAYS):
        flat = np.frombuffer(raw_bytes[("hourly", day)], dtype=np.float32)
        offset = 0
        for indicator in ENSEMBLE_HOURLY_INDICATORS:
            for series in ("mean", "max"):
                grid_24hw = flat[offset:offset + n_per_grid].reshape(N_HOURS, h, w)
                offset += n_per_grid
                series_values[f"{indicator}_{series}"].extend(round(float(v), 2) for v in grid_24hw[:, row, col])

    daily_by_day = []
    for day in range(N_DAYS):
        flat = np.frombuffer(raw_bytes[("daily", day)], dtype=np.float32)
        grids = flat.reshape(len(ENSEMBLE_DAILY_KEYS), h, w)
        day_values = {key: round(float(grids[i, row, col]), 2) for i, key in enumerate(ENSEMBLE_DAILY_KEYS)}
        day_values["day"] = day
        daily_by_day.append(day_values)
    series_values["daily_ensemble"] = daily_by_day

    return series_values


def fetch_kenda_pixel_series(row, col, h, w):
    """
    Recupere l'historique KENDA (observe) PAR PIXEL -- UN SEUL fichier
    (pas 3), ordre fixe ENSEMBLE_HOURLY_INDICATORS (ffmc, isi, fwi),
    tous les jours REELLEMENT inclus concatenes -- cf.
    compute_kenda_hourly_fwi.py. Peut echouer/etre absent (ex. pipeline
    pas encore execute avec ce nouvel export, ou aucun jour KENDA
    disponible) -- gere par l'appelant (compute_pixel_fwi), qui degrade
    proprement sans casser le controle.
    """
    raw = fetch_binary_from_release("pixel_kenda_hourly.bin")
    flat = np.frombuffer(raw, dtype=np.float32)
    n_hours_total = flat.size // (len(ENSEMBLE_HOURLY_INDICATORS) * h * w)
    n_per_indicator = n_hours_total * h * w

    result = {}
    offset = 0
    for indicator in ENSEMBLE_HOURLY_INDICATORS:
        grid = flat[offset:offset + n_per_indicator].reshape(n_hours_total, h, w)
        offset += n_per_indicator
        result[indicator] = [round(float(v), 2) for v in grid[:, row, col]]
    return result


def compute_pixel_fwi(row, col, metadata):
    h, w = metadata["height"], metadata["width"]
    if not (0 <= row < h and 0 <= col < w):
        raise ValueError(f"Pixel ({row},{col}) hors de la grille ({h}x{w})")

    spinup_bytes = fetch_binary_from_release("pixel_spinup.bin")
    spinup_flat = np.frombuffer(spinup_bytes, dtype=np.float32)
    spinup = spinup_flat.reshape(3, h, w)  # ordre fixe : ffmc0, dmc0, dc0

    lat_px = metadata["lat_by_row"][row]
    base_month = metadata["month"]  # mois de J0 -- suffisant, un changement de mois en cours de fenetre 4 jours a un effet negligeable sur l'ajustement saisonnier DMC/DC

    # Chainage JOUR PAR JOUR -- J0 part du spin-up archive (veille),
    # chaque jour suivant part de l'etat (FFMC/DMC/DC) laisse par le jour
    # precedent -- exactement comme compute_window_indices_grid enchaine
    # les 4 fenetres dans le pipeline principal.
    ffmc_prev = float(spinup[0, row, col])
    dmc_prev = float(spinup[1, row, col])
    dc_prev = float(spinup[2, row, col])

    all_ffmc, all_isi, all_fwi = [], [], []
    all_temp, all_rh, all_wind, all_precip = [], [], [], []
    daily_dmc_dc = []  # {day, dmc, dc} -- valeur quotidienne unique, utile pour un eventuel affichage separe

    # Recupere les 4 fichiers meteo EN PARALLELE -- le CALCUL doit rester
    # SEQUENTIEL (chainage FFMC/DMC/DC entre jours), mais rien n'empeche
    # de TELECHARGER les 4 fichiers en meme temps avant de les traiter
    # dans l'ordre -- reduit le temps total (4 aller-retours reseau en
    # parallele plutot qu'en serie).
    weather_bytes_by_day = {}
    with ThreadPoolExecutor(max_workers=4) as executor:
        future_to_day = {executor.submit(fetch_binary_from_release, f"pixel_weather_hourly_J{day}.bin"): day
                          for day in range(N_DAYS)}
        for future in as_completed(future_to_day):
            weather_bytes_by_day[future_to_day[future]] = future.result()

    for day in range(N_DAYS):
        weather_flat = np.frombuffer(weather_bytes_by_day[day], dtype=np.float32)
        weather = weather_flat.reshape(N_WEATHER_VARS, N_HOURS, h, w)
        temp_series = weather[0, :, row, col]
        rh_series = weather[1, :, row, col]
        wind_series = weather[2, :, row, col]
        precip_series = weather[3, :, row, col]
        precip_total = float(precip_series.sum())

        dmc = float(cffwis.dailyDMC(dmc0=dmc_prev, temp=float(temp_series[0]), rh=float(rh_series[0]),
                                     precip=precip_total, month=base_month, lat=lat_px, lat_adjust=True))
        dc = float(cffwis.dailyDC(dc0=dc_prev, temp=float(temp_series[0]),
                                   precip=precip_total, month=base_month, lat=lat_px, lat_adjust=True))
        bui = float(cffwis.dailyBUI(dmc=dmc, dc=dc))
        daily_dmc_dc.append({"day": day, "dmc": round(dmc, 2), "dc": round(dc, 2)})

        wind_prev = float(wind_series[0])
        for hh in range(N_HOURS):
            ffmc_h = float(cffwis.hourlyFFMC(ffmc0=ffmc_prev, temp=float(temp_series[hh]), rh=float(rh_series[hh]),
                                              wind=float(wind_series[hh]), precip=float(precip_series[hh])))
            isi_h = float(cffwis.dailyISI(wind=wind_prev, ffmc=ffmc_prev))
            fwi_h = float(cffwis.dailyFWI(isi=isi_h, bui=bui))
            all_ffmc.append(round(ffmc_h, 2))
            all_isi.append(round(isi_h, 2))
            all_fwi.append(round(fwi_h, 2))
            ffmc_prev = ffmc_h
            wind_prev = float(wind_series[hh])

        all_temp.extend(round(float(v), 1) for v in temp_series)
        all_rh.extend(round(float(v), 1) for v in rh_series)
        all_wind.extend(round(float(v), 1) for v in wind_series)
        all_precip.extend(round(float(v), 2) for v in precip_series)

        # DMC/DC chainent vers le jour suivant -- FFMC chaine deja via
        # ffmc_prev, mis a jour a chaque heure dans la boucle ci-dessus.
        dmc_prev, dc_prev = dmc, dc

    result = {
        "ffmc": all_ffmc, "isi": all_isi, "fwi": all_fwi,
        "temp": all_temp, "rh": all_rh, "wind": all_wind, "precip": all_precip,
        "daily_dmc_dc": daily_dmc_dc,
    }
    # Degrade proprement si les fichiers mean/max ne sont pas encore
    # disponibles sur la Release (ex. pipeline pas encore execute avec le
    # nouvel export) -- le CONTROLE (deja calcule ci-dessus, fonctionnel)
    # ne doit jamais etre perdu a cause d'une fonctionnalite annexe qui
    # echoue. Sans ce garde-fou, une exception ici faisait echouer TOUTE
    # la requete (statut 500), cassant meme l'affichage du controle qui
    # marchait deja (confirme en pratique).
    try:
        result.update(fetch_ensemble_mean_max(row, col, h, w))
    except Exception as err:
        result["ensemble_error"] = str(err)

    # KENDA par pixel -- meme logique de degradation : un echec ici (ex.
    # pipeline pas encore execute avec ce nouvel export, ou aucun jour
    # KENDA disponible) ne doit jamais casser le controle/mean/max deja
    # calcules ci-dessus.
    try:
        result["kenda"] = fetch_kenda_pixel_series(row, col, h, w)
    except Exception as err:
        result["kenda_error"] = str(err)

    return result


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            query = parse_qs(urlparse(self.path).query)
            row = int(query.get("row", [None])[0])
            col = int(query.get("col", [None])[0])

            metadata = fetch_json(f"{DATA_BASE_URL}/pixel_metadata.json")
            result = compute_pixel_fwi(row, col, metadata)
            self._send_json(result)
        except Exception as err:
            self._send_json({"error": str(err)}, status=500)

    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)