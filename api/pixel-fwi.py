"""
PROTOTYPE -- calcule le systeme FWI (FFMC horaire, ISI/FWI derives,
DMC/DC quotidiens) pour UN SEUL PIXEL, a la demande (au clic), plutot
que de precalculer/stocker pour toute la grille -- cf. discussion sur
l'impact de stockage (bien trop lourd pour tous les pixels x tous les
indices x tous les jours).

Reutilise directement la bibliotheque cffdrs (deja validee, utilisee
par le pipeline principal compute_fwi_national.py) plutot que de
reimplementer les formules de Van Wagner en JavaScript -- evite le
risque d'erreur subtile dans une reimplementation non testee d'une
formule complexe.

Reproduit EXACTEMENT la meme recurrence que
compute_window_indices_grid() (compute_fwi_national.py) : wind_prev
demarre a l'heure 0 elle-meme (pas decalee), ffmc_prev demarre au
spin-up -- l'ISI de chaque heure utilise le vent et le FFMC d'AVANT la
mise a jour de cette heure-la, pas la valeur fraichement calculee.

Portee actuelle du prototype : J0 uniquement (cf. l'export cote Python,
compute_fwi_national.py) -- les fichiers sources n'existent que pour
aujourd'hui, pas pour J1-J3.

Parametres attendus (query string) : ?row=<int>&col=<int>
"""

from http.server import BaseHTTPRequestHandler
import json
import urllib.request
from urllib.parse import urlparse, parse_qs

import numpy as np
from cffdrs import cffwis

DATA_BASE_URL = "https://waldtrockenheit-dashboard.vercel.app/data/processed/fwi"
N_HOURS = 24
N_WEATHER_VARS = 4  # ordre fixe, doit correspondre exactement a l'export Python : temp_c, rh, wind_kmh, precip_hourly


def fetch_binary(url):
    with urllib.request.urlopen(url, timeout=10) as resp:
        return resp.read()


def fetch_json(url):
    with urllib.request.urlopen(url, timeout=10) as resp:
        return json.loads(resp.read())


def compute_pixel_fwi(row, col, metadata):
    h, w = metadata["height"], metadata["width"]
    if not (0 <= row < h and 0 <= col < w):
        raise ValueError(f"Pixel ({row},{col}) hors de la grille ({h}x{w})")

    weather_bytes = fetch_binary(f"{DATA_BASE_URL}/pixel_weather_hourly_J0.bin")
    spinup_bytes = fetch_binary(f"{DATA_BASE_URL}/pixel_spinup.bin")

    weather_flat = np.frombuffer(weather_bytes, dtype=np.float32)
    weather = weather_flat.reshape(N_WEATHER_VARS, N_HOURS, h, w)
    temp_series = weather[0, :, row, col]
    rh_series = weather[1, :, row, col]
    wind_series = weather[2, :, row, col]
    precip_series = weather[3, :, row, col]

    spinup_flat = np.frombuffer(spinup_bytes, dtype=np.float32)
    spinup = spinup_flat.reshape(3, h, w)  # ordre fixe : ffmc0, dmc0, dc0
    ffmc0_px = float(spinup[0, row, col])
    dmc0_px = float(spinup[1, row, col])
    dc0_px = float(spinup[2, row, col])

    lat_px = metadata["lat_by_row"][row]
    month = metadata["month"]
    precip_total = float(precip_series.sum())

    # DMC/DC : mise a jour QUOTIDIENNE unique (pas horaire), valeurs de
    # MIDI (indice 0) -- meme convention que compute_window_indices_grid.
    dmc = float(cffwis.dailyDMC(dmc0=dmc0_px, temp=float(temp_series[0]), rh=float(rh_series[0]),
                                 precip=precip_total, month=month, lat=lat_px, lat_adjust=True))
    dc = float(cffwis.dailyDC(dc0=dc0_px, temp=float(temp_series[0]),
                               precip=precip_total, month=month, lat=lat_px, lat_adjust=True))
    bui = float(cffwis.dailyBUI(dmc=dmc, dc=dc))

    # FFMC horaire (cascade) + ISI/FWI derives -- recurrence IDENTIQUE a
    # compute_window_indices_grid : wind_prev demarre a l'heure 0
    # elle-meme, ffmc_prev demarre au spin-up (PAS a la valeur
    # fraichement calculee de la meme heure).
    ffmc_prev = ffmc0_px
    wind_prev = float(wind_series[0])
    ffmc_series, isi_series, fwi_series = [], [], []
    for hh in range(N_HOURS):
        ffmc_h = float(cffwis.hourlyFFMC(ffmc0=ffmc_prev, temp=float(temp_series[hh]), rh=float(rh_series[hh]),
                                          wind=float(wind_series[hh]), precip=float(precip_series[hh])))
        isi_h = float(cffwis.dailyISI(wind=wind_prev, ffmc=ffmc_prev))
        fwi_h = float(cffwis.dailyFWI(isi=isi_h, bui=bui))
        ffmc_series.append(round(ffmc_h, 2))
        isi_series.append(round(isi_h, 2))
        fwi_series.append(round(fwi_h, 2))
        ffmc_prev = ffmc_h
        wind_prev = float(wind_series[hh])

    return {
        "ffmc": ffmc_series, "isi": isi_series, "fwi": fwi_series,
        "temp": [round(float(v), 1) for v in temp_series],
        "rh": [round(float(v), 1) for v in rh_series],
        "wind": [round(float(v), 1) for v in wind_series],
        "precip": [round(float(v), 2) for v in precip_series],
        "dmc": round(dmc, 2), "dc": round(dc, 2),
    }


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