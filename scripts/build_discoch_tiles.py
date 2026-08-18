"""
Convertit un raster DiscoCH (probabilite 0-1, WSL) en pyramide de tuiles
XYZ standard (Web Mercator, EPSG:3857) consommable directement par Leaflet
-- sans dependance a gdal2tiles.py (non installe), uniquement rasterio +
Pillow (deja presents dans le projet).

Principe : pour chaque tuile {z}/{x}/{y} qui intersecte l'etendue du
raster source, reprojette directement la portion correspondante en
EPSG:3857 (256x256 px), applique une rampe de couleur verte->rouge selon
la probabilite, exporte en PNG avec transparence sur les pixels no-data.

Usage :
    python scripts/build_discoch_tiles.py --date 2026-07-24
"""

import argparse
import math
import os

import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_bounds
from PIL import Image

SRC_DIR = "data/raw/discoch"
OUT_DIR = "public/data/processed/discoch"
DST_CRS = "EPSG:3857"
TILE_SIZE = 256
MIN_ZOOM = 6
MAX_ZOOM = 13  # ~10m/pixel a cette latitude, proche de la resolution native

WORLD_EXTENT = 20037508.342789244  # demi-circonference Web Mercator, en metres

# Rampe de couleur : vert (sain, proba basse) -> jaune -> rouge (risque, proba haute)
COLOR_STOPS = [
    (0.0, (46, 139, 87)),    # vert
    (0.5, (240, 200, 40)),   # jaune
    (1.0, (200, 40, 30)),    # rouge
]


def probability_to_rgb(values: np.ndarray) -> np.ndarray:
    """Interpole les valeurs 0-1 le long de COLOR_STOPS. Renvoie un array (H,W,3) uint8."""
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


def build_tiles(src_path: str, out_dir: str):
    with rasterio.open(src_path) as src:
        print(f"Source : {src_path}")
        print(f"  CRS : {src.crs}, shape : {src.shape}, nodata : {src.nodata}", flush=True)

        raster_bounds_3857 = transform_bounds(src.crs, DST_CRS, *src.bounds)
        print(f"  Etendue en EPSG:3857 : {raster_bounds_3857}", flush=True)

        n_tiles_total = 0
        for z in range(MIN_ZOOM, MAX_ZOOM + 1):
            x_min, x_max, y_min, y_max = tile_range_for_bounds(z, raster_bounds_3857)
            n_tiles_zoom = (x_max - x_min + 1) * (y_max - y_min + 1)
            print(f"Zoom {z} : {n_tiles_zoom} tuiles ({x_min}-{x_max}, {y_min}-{y_max})", flush=True)

            for x in range(x_min, x_max + 1):
                for y in range(y_min, y_max + 1):
                    minx, miny, maxx, maxy = tile_bounds_3857(z, x, y)
                    dst_transform = from_bounds(minx, miny, maxx, maxy, TILE_SIZE, TILE_SIZE)

                    dst_array = np.full((TILE_SIZE, TILE_SIZE), np.nan, dtype=np.float32)
                    reproject(
                        source=rasterio.band(src, 1),
                        destination=dst_array,
                        src_transform=src.transform,
                        src_crs=src.crs,
                        src_nodata=src.nodata,
                        dst_transform=dst_transform,
                        dst_crs=DST_CRS,
                        dst_nodata=np.nan,
                        resampling=Resampling.bilinear,
                    )

                    valid_mask = ~np.isnan(dst_array)
                    if not valid_mask.any():
                        continue  # tuile entierement vide, on ne l'ecrit pas

                    rgb = probability_to_rgb(np.nan_to_num(dst_array, nan=0.0))
                    alpha = np.where(valid_mask, 200, 0).astype(np.uint8)  # 200/255 : legerement transparent
                    rgba = np.dstack([rgb, alpha])

                    tile_dir = os.path.join(out_dir, str(z), str(x))
                    os.makedirs(tile_dir, exist_ok=True)
                    Image.fromarray(rgba, mode="RGBA").save(os.path.join(tile_dir, f"{y}.png"))
                    n_tiles_total += 1

        print(f"\nTermine. {n_tiles_total} tuiles ecrites dans {out_dir}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Genere une pyramide de tuiles XYZ depuis un raster DiscoCH.")
    parser.add_argument("--date", required=True, help="YYYY-MM-DD, doit correspondre au fichier Disco_Proba_<date>.tif")
    args = parser.parse_args()

    src_path = os.path.join(SRC_DIR, f"Disco_Proba_{args.date}.tif")
    out_dir = os.path.join(OUT_DIR, args.date)

    if not os.path.exists(src_path):
        raise FileNotFoundError(f"Fichier source introuvable : {src_path}")

    build_tiles(src_path, out_dir)


if __name__ == "__main__":
    main()