"""
Exploration + backfill LEGER des donnees VHI anterieures a 2017 (swissEO VHI
v100, STAC swisstopo) -- a lancer EN LOCAL (le serveur de Claude n'a pas acces
a data.geo.admin.ch).

Ne telecharge AUCUN raster : seulement les CSV agreges "forest-warnregions"
(quelques ko chacun), comme fetch_csv_history.py.

Ce script fait trois choses :
1. Sauvegarde les metadonnees de la collection STAC (description, resume,
   etendue temporelle) dans data/processed/stac_collection_vhi.json -- pour
   trouver dans la doc COMMENT le VHI mensuel est agrege (moyenne, maximum,
   composite) et quelle resolution (10 m / 20 m) il utilise.
2. Liste toutes les dates d'items avant le 2017-01-01, affiche le nombre par
   annee et un exemple d'item (proprietes + assets).
3. Telecharge le CSV forest-warnregions de chaque item vers
   data/processed/vhi_csv_timeseries_pre2017.csv (meme format que
   vhi_csv_timeseries.csv : date, REGION_NR, vhi_mean, availability_percentage).
   Resumable : relancer saute les dates deja presentes.

Usage (depuis la racine du depot) :
    python scripts/fetch_vhi_pre2017.py
"""

import csv
import io
import json
import os
import sys
import time
from collections import Counter

import requests

sys.path.insert(0, os.path.dirname(__file__))
import fetch_stac  # noqa: E402

OUTPUT_CSV = "data/processed/vhi_csv_timeseries_pre2017.csv"
META_JSON = "data/processed/stac_collection_vhi.json"
END_ISO = "2016-12-31T23:59:59Z"
START_ISO = "1980-01-01T00:00:00Z"


def list_items(start_iso: str, end_iso: str) -> list:
    """Tous les items (dict complets) de l'intervalle, avec pagination."""
    url = f"{fetch_stac.STAC_BASE}/collections/{fetch_stac.COLLECTION}/items"
    params = {"datetime": f"{start_iso}/{end_iso}", "limit": 100}
    items, next_url, next_params = [], url, params
    while next_url:
        r = requests.get(next_url, params=next_params, timeout=60)
        r.raise_for_status()
        data = r.json()
        items.extend(data.get("features", []))
        nxt = next((l["href"] for l in data.get("links", []) if l.get("rel") == "next"), None)
        next_url, next_params = (nxt, None) if nxt else (None, None)
    return items


def main():
    os.makedirs("data/processed", exist_ok=True)

    # 1. Metadonnees de la collection
    r = requests.get(f"{fetch_stac.STAC_BASE}/collections/{fetch_stac.COLLECTION}", timeout=60)
    r.raise_for_status()
    coll = r.json()
    with open(META_JSON, "w", encoding="utf-8") as f:
        json.dump(coll, f, ensure_ascii=False, indent=1)
    print("=== Collection ===")
    print("title      :", coll.get("title"))
    print("extent     :", json.dumps(coll.get("extent", {}).get("temporal")))
    print("description:\n", coll.get("description"))
    print(f"(JSON complet enregistre : {META_JSON})\n")

    # 2. Items avant 2017
    items = list_items(START_ISO, END_ISO)
    print(f"=== {len(items)} items avant 2017 ===")
    if not items:
        print("Aucun item avant 2017 sur ce STAC -- rien a telecharger.")
        return
    items.sort(key=lambda it: it["properties"].get("datetime") or it["properties"].get("start_datetime", ""))
    years = Counter((it["properties"].get("datetime") or it["properties"].get("start_datetime", ""))[:4] for it in items)
    print("par annee :", dict(sorted(years.items())))
    first = items[0]
    print("\nExemple (premier item) :")
    print("  id        :", first.get("id"))
    print("  properties:", json.dumps(first.get("properties"), ensure_ascii=False))
    print("  assets    :", list(first.get("assets", {}).keys()))

    # 3. CSV forest-warnregions de chaque item
    existing = set()
    if os.path.exists(OUTPUT_CSV):
        with open(OUTPUT_CSV, newline="", encoding="utf-8") as f:
            existing = {row["date"] for row in csv.DictReader(f)}
    print(f"\n{len(existing)} dates deja presentes dans {OUTPUT_CSV}.")

    out = open(OUTPUT_CSV, "a", newline="", encoding="utf-8")
    writer, header_done = None, bool(existing)
    n_ok = n_err = 0
    for it in items:
        props = it["properties"]
        date_str = (props.get("datetime") or props.get("start_datetime", ""))[:10]
        if date_str in existing:
            continue
        try:
            href = fetch_stac.get_asset_href(it, "forest-warnregions.csv")
            resp = requests.get(href, timeout=60)
            resp.raise_for_status()
            reader = csv.DictReader(io.StringIO(resp.content.decode("utf-8")))
            rows = list(reader)
            if writer is None:
                writer = csv.DictWriter(out, fieldnames=["date"] + reader.fieldnames)
                if not header_done:
                    writer.writeheader()
                    header_done = True
            for row in rows:
                writer.writerow({"date": date_str, **row})
            out.flush()
            n_ok += 1
            print(f"[{date_str}] OK ({len(rows)} regions)", flush=True)
        except Exception as e:  # noqa: BLE001
            n_err += 1
            print(f"[{date_str}] ERREUR {type(e).__name__}: {e}", flush=True)
        time.sleep(0.2)
    out.close()
    print(f"\nTermine. OK: {n_ok}, erreurs: {n_err}. Sortie : {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
