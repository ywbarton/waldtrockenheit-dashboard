"""
Convertit un raster DiscoCH brut (WSL) en Cloud-Optimized GeoTIFF (COG) --
approche radicalement plus legere que la pyramide de tuiles PNG qu'on avait
construite (et abandonnee suite aux limites de stockage Vercel Blob).

Principe : un COG est un GeoTIFF organise pour permettre des lectures
PARTIELLES via HTTP Range requests -- le navigateur ne telecharge que les
octets necessaires a la vue actuelle (georaster-layer-for-leaflet gere ca
cote client). Pas de pre-generation de millions de tuiles, pas de gros
volume a heberger : juste UN fichier compact par date (<100 Mo typiquement
pour ce genre de raster, largement sous la limite GitHub Releases de 2 Go).

Etapes :
1. Reprojection vers EPSG:4326 (projection la mieux supportee par
   georaster-layer-for-leaflet, cf. leur FAQ)
2. Conversion en COG avec overviews integrees (compression DEFLATE)
3. A vous de charger le resultat sur une GitHub Release (meme pattern que
   waldmischungsgrad.tif) -- ce script ne fait que la conversion locale.

Prerequis :
    pip install rio-cogeo --break-system-packages

Usage :
    python scripts/build_discoch_cog.py --date 2026-07-24
"""

import argparse
import os

import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rio_cogeo.cogeo import cog_translate
from rio_cogeo.profiles import cog_profiles

SRC_DIR = "data/raw/discoch"
OUT_DIR = "data/processed/discoch_cog"
DST_CRS = "EPSG:4326"  # la mieux supportee par georaster-layer-for-leaflet


def reproject_to_intermediate(src_path: str, tmp_path: str):
    with rasterio.open(src_path) as src:
        print(f"Source : {src_path}")
        print(f"  CRS : {src.crs}, shape : {src.shape}, nodata : {src.nodata}", flush=True)

        transform, width, height = calculate_default_transform(
            src.crs, DST_CRS, src.width, src.height, *src.bounds
        )
        profile = src.profile.copy()
        profile.update(crs=DST_CRS, transform=transform, width=width, height=height)

        print(f"Reprojection vers {DST_CRS} ({width}x{height})...", flush=True)
        with rasterio.open(tmp_path, "w", **profile) as dst:
            reproject(
                source=rasterio.band(src, 1),
                destination=rasterio.band(dst, 1),
                src_transform=src.transform,
                src_crs=src.crs,
                src_nodata=src.nodata,
                dst_transform=transform,
                dst_crs=DST_CRS,
                dst_nodata=src.nodata,
                resampling=Resampling.bilinear,
            )


def convert_to_cog(tmp_path: str, cog_path: str):
    print(f"Conversion en COG (avec overviews)...", flush=True)
    dst_profile = cog_profiles.get("deflate")
    cog_translate(
        tmp_path, cog_path, dst_profile,
        in_memory=False,
        quiet=False,
    )


def main():
    parser = argparse.ArgumentParser(description="Convertit un raster DiscoCH en COG (Cloud-Optimized GeoTIFF).")
    parser.add_argument("--date", required=True, help="YYYY-MM-DD, doit correspondre au fichier Disco_Proba_<date>.tif")
    args = parser.parse_args()

    src_path = os.path.join(SRC_DIR, f"Disco_Proba_{args.date}.tif")
    if not os.path.exists(src_path):
        raise FileNotFoundError(f"Fichier source introuvable : {src_path}")

    os.makedirs(OUT_DIR, exist_ok=True)
    tmp_path = os.path.join(OUT_DIR, f"_tmp_{args.date}.tif")
    cog_path = os.path.join(OUT_DIR, f"Disco_Proba_{args.date}_cog.tif")

    reproject_to_intermediate(src_path, tmp_path)
    convert_to_cog(tmp_path, cog_path)
    os.remove(tmp_path)

    size_mb = os.path.getsize(cog_path) / (1024 * 1024)
    print(f"\nTermine : {cog_path} ({size_mb:.1f} Mo)")
    print("Prochaine etape : uploader ce fichier sur une GitHub Release "
          "(meme pattern que waldmischungsgrad.tif), puis mettre a jour "
          "DISCOCH_COG_URL dans app.js avec l'URL de la release.")


if __name__ == "__main__":
    main()