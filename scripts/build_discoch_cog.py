"""
Convertit un raster DiscoCH (WSL) en pyramide de tuiles XYZ standard
(Web Mercator, EPSG:3857), et les envoie sur Cloudflare R2.

Approche revue par rapport a la premiere tentative (abandonnee sur Vercel
Blob, limite gratuite de 1 Go trop juste) : R2 offre 10 Go gratuits, et
surtout, des tuiles PNG statiques recuperees par simple GET n'ont pas le
probleme de fiabilite des requetes Range qui a bloque l'approche COG
(georaster-layer-for-leaflet, puis geotiff.js) sur R2.

Corrige aussi deux bugs decouverts apres l'ecriture de la toute premiere
version de ce script (jamais utilisee en production avec les vraies
donnees) :
- Mise a l'echelle manquante : les valeurs brutes DiscoCH sont des entiers
  0-10000 (probabilite x10000), pas directement des flottants 0-1.
- Rééchantillonnage bilineaire risque : le no-data (-32768) est tres
  eloigne de la plage valide, un rééchantillonnage bilineaire peut
  produire des valeurs aberrantes aux frontieres. Plus-proche-voisin
  choisi a la place (jamais de melange entre pixels).

Principe de la pyramide (standard, comme tous les generateurs de tuiles) :
1. Reprojection + reechantillonnage directement depuis la source
   UNIQUEMENT au niveau de zoom le plus detaille (MAX_ZOOM).
2. Chaque niveau moins zoome est construit en assemblant les 4 tuiles
   enfants deja generees (2x2) et en les reduisant a 256x256 -- pas de
   nouvel acces a la source, juste du redimensionnement d'image.
3. Tuiles generees dans une zone de travail LOCALE TEMPORAIRE
   (.discoch_tiles_scratch/, jamais commitee), envoyees vers R2 en
   parallele, puis la zone locale est supprimee.

Prerequis :
    pip install boto3 --break-system-packages
    Variables d'environnement : R2_ACCOUNT_ID, R2_ACCESS_KEY_ID,
    R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME

Usage :
    python scripts/build_discoch_tiles.py --date 2026-07-24
    python scripts/build_discoch_tiles.py --all
"""

import argparse
import concurrent.futures
import json
import os
import re
import shutil

import boto3
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_bounds
from PIL import Image

SRC_DIR = "data/raw/discoch"
SCRATCH_DIR = ".discoch_tiles_scratch"
R2_PREFIX = "discoch-tiles"  # chemin des tuiles dans le bucket R2 -- distinct de "discoch" (COG, abandonne)
DST_CRS = "EPSG:3857"
TILE_SIZE = 256
MIN_ZOOM = 6
MAX_ZOOM = 16  # ~1.6m/pixel a cette latitude -- pixels 10m bien visibles (legerement suréchantillonnes)
SRC_SCALE_FACTOR = 10000.0  # valeurs brutes = probabilite x10000

WORLD_EXTENT = 20037508.342789244  # demi-circonference Web Mercator, en metres

COLOR_STOPS = [
    (0.0, (46, 139, 87)),    # vert
    (0.5, (240, 200, 40)),   # jaune
    (1.0, (200, 40, 30)),    # rouge
]


def get_r2_client():
    account_id = os.environ.get("R2_ACCOUNT_ID")
    access_key = os.environ.get("R2_ACCESS_KEY_ID")
    secret_key = os.environ.get("R2_SECRET_ACCESS_KEY")
    if not all([account_id, access_key, secret_key]):
        raise RuntimeError("Variables d'environnement R2_ACCOUNT_ID / R2_ACCESS_KEY_ID / R2_SECRET_ACCESS_KEY manquantes.")
    return boto3.client(
        "s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="auto",
    )


def get_r2_bucket() -> str:
    bucket = os.environ.get("R2_BUCKET_NAME")
    if not bucket:
        raise RuntimeError("Variable d'environnement R2_BUCKET_NAME manquante.")
    return bucket


def probability_to_rgb(values: np.ndarray) -> np.ndarray:
    values = np.clip(values, 0, 1)
    rgb = np.zeros(values.shape + (3,), dtype=np.float32)
    for i in range(len(COLOR_STOPS) - 1):
        v0, c0 = COLOR_STOPS[i]
        v1, c1 = COLOR_STOPS[i + 1]
        mask = (values >= v0) & (values <= v1)
        span = (v1 - v0) or 1e-9
        t = ((values - v0) / span)[mask]
        for ch in range(3):
            rgb[..., ch][mask] = c0[ch] + t * (c1[ch] - c0[ch])
    return rgb.astype(np.uint8)


def tile_bounds_3857(z: int, x: int, y: int):
    n = 2 ** z
    tile_size_m = 2 * WORLD_EXTENT / n
    minx = -WORLD_EXTENT + x * tile_size_m
    maxx = -WORLD_EXTENT + (x + 1) * tile_size_m
    maxy = WORLD_EXTENT - y * tile_size_m
    miny = WORLD_EXTENT - (y + 1) * tile_size_m
    return minx, miny, maxx, maxy


def tile_range_for_bounds(z: int, bounds_3857):
    minx, miny, maxx, maxy = bounds_3857
    n = 2 ** z
    tile_size_m = 2 * WORLD_EXTENT / n

    x_min = int((minx + WORLD_EXTENT) / tile_size_m)
    x_max = int((maxx + WORLD_EXTENT) / tile_size_m)
    y_min = int((WORLD_EXTENT - maxy) / tile_size_m)
    y_max = int((WORLD_EXTENT - miny) / tile_size_m)

    x_min, x_max = max(0, x_min), min(n - 1, x_max)
    y_min, y_max = max(0, y_min), min(n - 1, y_max)
    return x_min, x_max, y_min, y_max


def tile_path(out_dir: str, z: int, x: int, y: int) -> str:
    return os.path.join(out_dir, str(z), str(x), f"{y}.png")


def build_finest_level(src, out_dir: str, z: int, bounds_3857) -> int:
    """Reprojette + met a l'echelle directement depuis la source, uniquement pour MAX_ZOOM."""
    x_min, x_max, y_min, y_max = tile_range_for_bounds(z, bounds_3857)
    n_written = 0
    n_attempted = 0
    n_total = (x_max - x_min + 1) * (y_max - y_min + 1)
    print(f"  {n_total} tuiles a tenter a ce niveau...", flush=True)

    for x in range(x_min, x_max + 1):
        for y in range(y_min, y_max + 1):
            n_attempted += 1

            path = tile_path(out_dir, z, x, y)
            if os.path.exists(path):
                n_written += 1
            else:
                minx, miny, maxx, maxy = tile_bounds_3857(z, x, y)
                dst_transform = from_bounds(minx, miny, maxx, maxy, TILE_SIZE, TILE_SIZE)

                # Reprojection en plus-proche-voisin, sur les valeurs BRUTES
                # (entiers 0-10000 + nodata -32768) -- jamais de melange
                # entre pixels, la mise a l'echelle vient apres.
                dst_array = np.full((TILE_SIZE, TILE_SIZE), src.nodata, dtype=np.float32)
                reproject(
                    source=rasterio.band(src, 1),
                    destination=dst_array,
                    src_transform=src.transform,
                    src_crs=src.crs,
                    src_nodata=src.nodata,
                    dst_transform=dst_transform,
                    dst_crs=DST_CRS,
                    dst_nodata=src.nodata,
                    resampling=Resampling.nearest,
                )

                valid_mask = dst_array != src.nodata
                if valid_mask.any():
                    probability = np.where(valid_mask, dst_array / SRC_SCALE_FACTOR, 0.0)
                    rgb = probability_to_rgb(probability)
                    alpha = np.where(valid_mask, 200, 0).astype(np.uint8)
                    rgba = np.dstack([rgb, alpha])

                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    Image.fromarray(rgba, mode="RGBA").save(path)
                    n_written += 1

            if n_attempted % 200 == 0:
                pct = 100 * n_attempted / n_total
                print(f"    {n_attempted}/{n_total} tentees ({pct:.0f}%), {n_written} ecrites...", flush=True)

    return n_written


def resize_rgba_premultiplied(img: Image.Image, size) -> Image.Image:
    """Redimensionne une image RGBA en premultipliant l'alpha avant, et en
    depremultipliant apres -- evite que le noir des pixels transparents
    (fond a (0,0,0,0)) ne contamine les pixels colores voisins pendant
    l'interpolation, qui produirait sinon un lisere gris/noir et dilue les
    couleurs (visible surtout aux niveaux agreges/eloignes, ou l'effet
    s'accumule a chaque reduction successive)."""
    r, g, b, a = img.split()
    rgb_arr = np.array(Image.merge("RGB", (r, g, b)), dtype=np.float32)
    a_arr = np.array(a, dtype=np.float32) / 255.0

    premultiplied = (rgb_arr * a_arr[..., None]).astype(np.uint8)
    premult_img = Image.fromarray(premultiplied, mode="RGB").resize(size, Image.LANCZOS)
    a_resized_img = a.resize(size, Image.LANCZOS)

    premult_resized_arr = np.array(premult_img, dtype=np.float32)
    a_resized_arr = np.array(a_resized_img, dtype=np.float32) / 255.0
    a_safe = np.where(a_resized_arr > 1e-6, a_resized_arr, 1.0)
    unpremultiplied = np.clip(premult_resized_arr / a_safe[..., None], 0, 255).astype(np.uint8)

    result = np.dstack([unpremultiplied, np.array(a_resized_img)])
    return Image.fromarray(result, mode="RGBA")


def build_overview_level(out_dir: str, z: int, bounds_3857) -> int:
    """Construit un niveau moins zoome en reduisant les 4 tuiles enfants deja generees."""
    x_min, x_max, y_min, y_max = tile_range_for_bounds(z, bounds_3857)
    n_written = 0
    n_attempted = 0
    n_total = (x_max - x_min + 1) * (y_max - y_min + 1)

    for x in range(x_min, x_max + 1):
        for y in range(y_min, y_max + 1):
            n_attempted += 1

            path = tile_path(out_dir, z, x, y)
            if os.path.exists(path):
                n_written += 1
            else:
                canvas = Image.new("RGBA", (TILE_SIZE * 2, TILE_SIZE * 2), (0, 0, 0, 0))
                any_child = False

                for dx in (0, 1):
                    for dy in (0, 1):
                        child_path = tile_path(out_dir, z + 1, 2 * x + dx, 2 * y + dy)
                        if os.path.exists(child_path):
                            child_img = Image.open(child_path)
                            canvas.paste(child_img, (dx * TILE_SIZE, dy * TILE_SIZE))
                            any_child = True

                if any_child:
                    tile_img = resize_rgba_premultiplied(canvas, (TILE_SIZE, TILE_SIZE))
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    tile_img.save(path)
                    n_written += 1

            if n_total > 500 and n_attempted % 500 == 0:
                pct = 100 * n_attempted / n_total
                print(f"    {n_attempted}/{n_total} ({pct:.0f}%)...", flush=True)

    return n_written


def build_tiles(src_path: str, out_dir: str):
    with rasterio.open(src_path) as src:
        print(f"Source : {src_path}")
        print(f"  CRS : {src.crs}, shape : {src.shape}, nodata : {src.nodata}, dtype : {src.dtypes}", flush=True)

        raster_bounds_3857 = transform_bounds(src.crs, DST_CRS, *src.bounds)
        print(f"  Etendue en EPSG:3857 : {raster_bounds_3857}", flush=True)

        print(f"\nNiveau {MAX_ZOOM} (le plus detaille, reprojection depuis la source)...", flush=True)
        n = build_finest_level(src, out_dir, MAX_ZOOM, raster_bounds_3857)
        print(f"  {n} tuiles ecrites", flush=True)
        total = n

        for z in range(MAX_ZOOM - 1, MIN_ZOOM - 1, -1):
            print(f"Niveau {z} (agrege depuis le niveau {z + 1})...", flush=True)
            n = build_overview_level(out_dir, z, raster_bounds_3857)
            print(f"  {n} tuiles ecrites", flush=True)
            total += n

        print(f"\nTermine. {total} tuiles au total dans {out_dir}", flush=True)
        return total


def upload_dir_to_r2(local_dir: str, date: str, max_workers: int = 24):
    client = get_r2_client()
    bucket = get_r2_bucket()

    png_files = []
    for root, _, files in os.walk(local_dir):
        for f in files:
            if f.endswith(".png"):
                png_files.append(os.path.join(root, f))

    print(f"\nEnvoi de {len(png_files)} tuiles vers R2...", flush=True)

    def upload_one(local_path):
        rel_path = os.path.relpath(local_path, local_dir).replace(os.sep, "/")
        key = f"{R2_PREFIX}/{date}/{rel_path}"
        client.upload_file(local_path, bucket, key, ExtraArgs={"ContentType": "image/png"})

    done, errors = 0, 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(upload_one, p): p for p in png_files}
        for future in concurrent.futures.as_completed(futures):
            try:
                future.result()
                done += 1
            except Exception as e:
                errors += 1
                print(f"  Erreur upload {futures[future]} : {e}", flush=True)
            if (done + errors) % 200 == 0:
                pct = 100 * (done + errors) / len(png_files)
                print(f"  {done + errors}/{len(png_files)} ({pct:.0f}%)...", flush=True)

    print(f"Upload termine : {done} reussis, {errors} erreurs.", flush=True)
    return errors == 0


def list_dates_on_r2() -> list:
    client = get_r2_client()
    bucket = get_r2_bucket()
    dates = set()
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=f"{R2_PREFIX}/", Delimiter="/"):
        for prefix in page.get("CommonPrefixes", []):
            # prefix['Prefix'] ressemble a "discoch-tiles/2026-07-24/"
            date_part = prefix["Prefix"].rstrip("/").split("/")[-1]
            if re.match(r"^\d{4}-\d{2}-\d{2}$", date_part):
                dates.add(date_part)
    return sorted(dates)


def write_and_upload_manifest():
    dates = list_dates_on_r2()
    client = get_r2_client()
    bucket = get_r2_bucket()
    manifest_bytes = json.dumps({"dates": dates}).encode("utf-8")
    client.put_object(Bucket=bucket, Key=f"{R2_PREFIX}/manifest.json", Body=manifest_bytes, ContentType="application/json")
    print(f"\nmanifest.json mis a jour sur R2 ({len(dates)} date(s)) : {', '.join(dates)}")


def process_one_date(date_str: str):
    src_path = os.path.join(SRC_DIR, f"Disco_Proba_{date_str}.tif")
    if not os.path.exists(src_path):
        raise FileNotFoundError(f"Fichier source introuvable : {src_path}")

    out_dir = os.path.join(SCRATCH_DIR, date_str)
    total = build_tiles(src_path, out_dir)
    size_mb = sum(
        os.path.getsize(os.path.join(root, f))
        for root, _, files in os.walk(out_dir) for f in files
    ) / (1024 * 1024)
    print(f"[{date_str}] Poids total local : {size_mb:.1f} Mo pour {total} tuiles.", flush=True)

    success = upload_dir_to_r2(out_dir, date_str)
    if success:
        shutil.rmtree(out_dir)
    return success, size_mb


def main():
    parser = argparse.ArgumentParser(description="Genere une pyramide de tuiles DiscoCH et l'envoie sur R2.")
    parser.add_argument("--date", help="YYYY-MM-DD, doit correspondre au fichier Disco_Proba_<date>.tif")
    parser.add_argument("--all", action="store_true", help="Traite tous les fichiers Disco_Proba_*.tif trouves dans data/raw/discoch/")
    args = parser.parse_args()

    if not args.date and not args.all:
        parser.error("Precisez --date YYYY-MM-DD ou --all")

    if args.all:
        pattern = re.compile(r"^Disco_Proba_(\d{4}-\d{2}-\d{2})\.tif$")
        dates = sorted(m.group(1) for f in os.listdir(SRC_DIR) if (m := pattern.match(f)))
        if not dates:
            print(f"Aucun fichier Disco_Proba_*.tif trouve dans {SRC_DIR}")
            return
        print(f"{len(dates)} date(s) trouvee(s) : {', '.join(dates)}\n", flush=True)
    else:
        dates = [args.date]

    existing = set(list_dates_on_r2())
    total_size_mb = 0.0
    for date_str in dates:
        if date_str in existing:
            print(f"[{date_str}] deja present sur R2, saute.", flush=True)
            continue
        _, size_mb = process_one_date(date_str)
        total_size_mb += size_mb

    write_and_upload_manifest()
    print(f"\nPoids total ajoute cette session : {total_size_mb:.1f} Mo ({total_size_mb/1024:.2f} Go).")


if __name__ == "__main__":
    main()