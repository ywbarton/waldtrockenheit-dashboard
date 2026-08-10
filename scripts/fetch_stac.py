"""
Module de recuperation STAC pour swissEO VHI.
Reutilisable pour : le raster le plus recent (dashboard live), un raster a une
date precise (backfill selectif), ou le CSV agrege forest-warnregions (backfill
historique leger).
"""

import datetime
import os
import re

import requests

STAC_BASE = "https://data.geo.admin.ch/api/stac/v1"
COLLECTION = "ch.swisstopo.swisseo_vhi_v100"
RAW_DIR = "data/raw"


def _query_items(start_iso: str, end_iso: str = "..") -> list:
    url = f"{STAC_BASE}/collections/{COLLECTION}/items"
    resp = requests.get(url, params={"datetime": f"{start_iso}/{end_iso}"}, timeout=30)
    resp.raise_for_status()
    return resp.json().get("features", [])


def get_item(date_str: str = None, lookback_days: int = 21):
    """Retourne l'item STAC (dict) pour une date precise (YYYY-MM-DD), ou le
    plus recent si date_str est None."""
    if date_str:
        start = f"{date_str}T00:00:00Z"
        end = f"{date_str}T23:59:59Z"
        features = _query_items(start, end)
        if not features:
            raise RuntimeError(f"Aucun item trouve pour {date_str}")
        return features[0]

    start = (datetime.datetime.utcnow() - datetime.timedelta(days=lookback_days)).strftime(
        "%Y-%m-%dT00:00:00Z"
    )
    features = _query_items(start)
    if not features:
        raise RuntimeError(f"Aucun item dans les {lookback_days} derniers jours")
    features.sort(key=lambda it: it.get("properties", {}).get("datetime", ""), reverse=True)
    return features[0]


def get_asset_href(item: dict, key_substring: str) -> str:
    assets = item.get("assets", {})
    for key, asset in assets.items():
        if key_substring.lower() in key.lower():
            return asset.get("href")
    raise RuntimeError(
        f"Asset contenant '{key_substring}' introuvable. Disponibles : {list(assets.keys())}"
    )


def item_date(item: dict) -> str:
    dt = item.get("properties", {}).get("datetime", "")
    match = re.match(r"(\d{4}-\d{2}-\d{2})", dt)
    return match.group(1) if match else dt[:10]


def download(url: str, dest_path: str, chunk_size: int = 1 << 20, quiet: bool = False):
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(dest_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=chunk_size):
                f.write(chunk)
    if not quiet:
        print(f"  Enregistre : {dest_path}")


def fetch_raster(date_str: str = None) -> tuple:
    """Telecharge le raster forest-10m pour une date donnee (ou le plus
    recent). Retourne (chemin_local, date_str). Skip si deja present."""
    os.makedirs(RAW_DIR, exist_ok=True)
    item = get_item(date_str)
    day = item_date(item)
    dest = os.path.join(RAW_DIR, f"vhi_{day}.tif")
    if os.path.exists(dest):
        return dest, day
    href = get_asset_href(item, "forest-10m")
    print(f"Telechargement raster {day}...")
    download(href, dest)
    return dest, day


def list_item_dates_in_range(start_iso: str, end_iso: str) -> list:
    """Retourne la liste triee (ascendant) des dates 'YYYY-MM-DD' de tous les
    items dans l'intervalle donne, avec gestion de la pagination."""
    url = f"{STAC_BASE}/collections/{COLLECTION}/items"
    params = {"datetime": f"{start_iso}/{end_iso}", "limit": 100}

    all_dates = []
    next_url, next_params = url, params
    while next_url:
        resp = requests.get(next_url, params=next_params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        for feat in data.get("features", []):
            dt = feat.get("properties", {}).get("datetime", "")
            if dt:
                match = re.match(r"(\d{4}-\d{2}-\d{2})", dt)
                if match:
                    all_dates.append(match.group(1))

        next_link = next((l["href"] for l in data.get("links", []) if l.get("rel") == "next"), None)
        next_url, next_params = (next_link, None) if next_link else (None, None)

    return sorted(set(all_dates))


def find_earliest_available_date(probe_year: int = 2017) -> str:
    """Retourne la date du tout premier item disponible dans l'annee sondee."""
    dates = list_item_dates_in_range(f"{probe_year}-01-01T00:00:00Z", f"{probe_year}-12-31T23:59:59Z")
    if not dates:
        raise RuntimeError(f"Aucun item trouve en {probe_year}, essayez une autre annee de sonde.")
    return dates[0]


def find_daily_transition_date(probe_year: int = 2017, min_consecutive_daily: int = 5) -> str:
    """Trouve la premiere date a partir de laquelle les items s'enchainent
    quotidiennement (ecart de 1 jour) sur au moins `min_consecutive_daily`
    occurrences consecutives -- signale le passage du mensuel au quotidien."""
    dates = list_item_dates_in_range(f"{probe_year}-01-01T00:00:00Z", f"{probe_year}-12-31T23:59:59Z")
    if len(dates) < min_consecutive_daily + 1:
        raise RuntimeError(f"Pas assez d'items en {probe_year} pour detecter une transition.")

    parsed = [datetime.date.fromisoformat(d) for d in dates]

    for i in range(len(parsed) - min_consecutive_daily):
        window = parsed[i:i + min_consecutive_daily + 1]
        gaps = [(window[j + 1] - window[j]).days for j in range(len(window) - 1)]
        if all(g == 1 for g in gaps):
            return dates[i]

    raise RuntimeError(
        f"Aucune sequence quotidienne de {min_consecutive_daily}+ jours trouvee en {probe_year}. "
        "La transition a peut-etre lieu l'annee suivante -- relancez avec probe_year+1."
    )


def fetch_csv_bytes(date_str: str) -> bytes:
    """Recupere le contenu du CSV forest-warnregions pour une date donnee,
    sans l'ecrire sur disque (utilise pour le backfill leger)."""
    item = get_item(date_str)
    href = get_asset_href(item, "forest-warnregions.csv")
    resp = requests.get(href, timeout=30)
    resp.raise_for_status()
    return resp.content


if __name__ == "__main__":
    path, day = fetch_raster()
    print(f"Raster le plus recent ({day}) : {path}")