"""
Convertit un raster DiscoCH brut (WSL) en Cloud-Optimized GeoTIFF (COG), et
l'envoie sur Cloudflare R2 -- l'hebergement direct dans public/ (tente
avant celui-ci) se heurte a la limite dure de 100 Mo de GitHub des que la
saison avance (mai : petits fichiers tres compressibles car peu de
decoloration ; juin-juillet : signal biologique plus variable, fichiers de
100-150 Mo qui depassent la limite).

Principe : un COG est un GeoTIFF organise pour permettre des lectures
PARTIELLES via HTTP Range requests -- le navigateur ne telecharge que les
octets necessaires a la vue actuelle (georaster-layer-for-leaflet gere ca
cote client). R2 est compatible S3, gratuit jusqu'a 10 Go, zero frais de
sortie, et surtout supporte une vraie configuration CORS -- contrairement
a GitHub Releases qui avait bloque la premiere tentative d'hebergement.

Etapes :
1. Reprojection vers EPSG:4326 avec rééchantillonnage plus-proche-voisin
   (jamais de melange de pixels -- important ici car le no-data (-32768)
   est tres eloigne de la vraie plage de valeurs, un rééchantillonnage
   bilineaire produirait des valeurs aberrantes aux frontieres).
2. Mise a l'echelle : les valeurs brutes sont des entiers 0-10000
   (probabilite x10000, technique de stockage compacte cote WSL) --
   converties ici en vrai flottant 0.0-1.0.
3. Conversion en COG avec overviews integrees (compression DEFLATE,
   predictor flottant puisque les donnees sont desormais en float32)
4. Upload vers R2 (bucket + credentials S3 a configurer au prealable dans
   le dashboard Cloudflare -- voir instructions fournies separement).

Prerequis :
    pip install rio-cogeo boto3 --break-system-packages
    Variables d'environnement :
        R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME

Usage :
    python scripts/build_discoch_cog.py --date 2026-07-24
    python scripts/build_discoch_cog.py --all
"""

import argparse
import json
import os
import re

import boto3
import numpy as np
import rasterio
from rasterio.warp import calculate_default_transform, reproject, Resampling
from rio_cogeo.cogeo import cog_translate
from rio_cogeo.profiles import cog_profiles

SRC_DIR = "data/raw/discoch"
SCRATCH_DIR = ".discoch_cog_scratch"  # zone de travail locale temporaire, jamais commitee
R2_PREFIX = "discoch"  # chemin des objets dans le bucket R2
DST_CRS = "EPSG:4326"  # la mieux supportee par georaster-layer-for-leaflet
SRC_SCALE_FACTOR = 10000.0  # valeurs brutes = probabilite x10000
FLOAT_NODATA = -32768.0  # meme sentinelle que la source, juste en float32


def get_r2_client():
    account_id = os.environ.get("R2_ACCOUNT_ID")
    access_key = os.environ.get("R2_ACCESS_KEY_ID")
    secret_key = os.environ.get("R2_SECRET_ACCESS_KEY")
    if not all([account_id, access_key, secret_key]):
        raise RuntimeError(
            "Variables d'environnement R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, "
            "R2_SECRET_ACCESS_KEY manquantes. Voir Cloudflare Dashboard -> "
            "R2 -> Manage R2 API Tokens."
        )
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


def reproject_to_intermediate(src_path: str, tmp_path: str):
    with rasterio.open(src_path) as src:
        print(f"Source : {src_path}")
        print(f"  CRS : {src.crs}, shape : {src.shape}, nodata : {src.nodata}, dtype : {src.dtypes}", flush=True)

        transform, width, height = calculate_default_transform(
            src.crs, DST_CRS, src.width, src.height, *src.bounds
        )
        profile = src.profile.copy()
        profile.update(crs=DST_CRS, transform=transform, width=width, height=height)

        print(f"Reprojection vers {DST_CRS} ({width}x{height}, plus-proche-voisin)...", flush=True)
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
                resampling=Resampling.nearest,  # jamais de melange entre pixels
            )


def rescale_to_probability(tmp_path: str, scaled_path: str):
    """Convertit les entiers bruts (0-10000) en vrai flottant 0.0-1.0."""
    print("Mise a l'echelle en probabilite reelle (0.0-1.0)...", flush=True)
    with rasterio.open(tmp_path) as src:
        raw = src.read(1)
        profile = src.profile.copy()
        profile.update(dtype="float32", nodata=FLOAT_NODATA)

        valid = raw != src.nodata
        scaled = np.full(raw.shape, FLOAT_NODATA, dtype=np.float32)
        scaled[valid] = raw[valid].astype(np.float32) / SRC_SCALE_FACTOR

        with rasterio.open(scaled_path, "w", **profile) as dst:
            dst.write(scaled, 1)


def convert_to_cog(scaled_path: str, cog_path: str):
    print(f"Conversion en COG (avec overviews)...", flush=True)
    dst_profile = cog_profiles.get("deflate")
    # Predictor flottant (3) -- correct puisque les donnees sont en float32
    # a ce stade (contrairement a une premiere tentative anterieure, sur
    # les entiers bruts, ou ce predictor produisait une erreur).
    dst_profile.update(predictor=3)
    cog_translate(
        scaled_path, cog_path, dst_profile,
        in_memory=False,
        quiet=False,
    )


def process_one_date(date_str: str) -> str:
    """Genere le COG localement (zone de travail temporaire) et retourne
    son chemin -- ne l'envoie pas encore sur R2, fait separement."""
    src_path = os.path.join(SRC_DIR, f"Disco_Proba_{date_str}.tif")
    if not os.path.exists(src_path):
        raise FileNotFoundError(f"Fichier source introuvable : {src_path}")

    os.makedirs(SCRATCH_DIR, exist_ok=True)
    tmp_path = os.path.join(SCRATCH_DIR, f"_tmp_{date_str}.tif")
    scaled_path = os.path.join(SCRATCH_DIR, f"_scaled_{date_str}.tif")
    cog_path = os.path.join(SCRATCH_DIR, f"Disco_Proba_{date_str}_cog.tif")

    reproject_to_intermediate(src_path, tmp_path)
    rescale_to_probability(tmp_path, scaled_path)
    convert_to_cog(scaled_path, cog_path)
    os.remove(tmp_path)
    os.remove(scaled_path)

    size_mb = os.path.getsize(cog_path) / (1024 * 1024)
    print(f"[{date_str}] COG genere : {cog_path} ({size_mb:.1f} Mo)\n", flush=True)
    return cog_path


def upload_to_r2(local_path: str, r2_key: str, content_type: str = "image/tiff"):
    client = get_r2_client()
    bucket = get_r2_bucket()
    print(f"  Envoi vers R2 : {r2_key}...", flush=True)
    client.upload_file(local_path, bucket, r2_key, ExtraArgs={"ContentType": content_type})
    print(f"  OK -- {r2_key} confirme sur R2.", flush=True)


def list_dates_on_r2() -> list:
    """Interroge R2 directement (source de verite) plutot que de se fier
    a ce qui a ete traite dans ce run seul -- le manifeste doit refleter
    TOUT ce qui existe reellement sur le bucket, meme d'un run precedent."""
    client = get_r2_client()
    bucket = get_r2_bucket()
    pattern = re.compile(rf"^{R2_PREFIX}/Disco_Proba_(\d{{4}}-\d{{2}}-\d{{2}})_cog\.tif$")
    dates = []
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=f"{R2_PREFIX}/"):
        for obj in page.get("Contents", []):
            m = pattern.match(obj["Key"])
            if m:
                dates.append(m.group(1))
    return sorted(dates)


def write_and_upload_manifest():
    dates = list_dates_on_r2()
    manifest_path = os.path.join(SCRATCH_DIR, "manifest.json")
    os.makedirs(SCRATCH_DIR, exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump({"dates": dates}, f)
    upload_to_r2(manifest_path, f"{R2_PREFIX}/manifest.json", content_type="application/json")
    os.remove(manifest_path)
    print(f"\nmanifest.json mis a jour sur R2 ({len(dates)} date(s)) : {', '.join(dates)}")


def main():
    parser = argparse.ArgumentParser(description="Convertit un ou plusieurs rasters DiscoCH en COG et les envoie sur R2.")
    parser.add_argument("--date", help="YYYY-MM-DD, doit correspondre au fichier Disco_Proba_<date>.tif")
    parser.add_argument("--all", action="store_true", help="Traite tous les fichiers Disco_Proba_*.tif trouves dans data/raw/discoch/")
    parser.add_argument("--keep-local", action="store_true", help="Ne pas supprimer la zone de travail locale apres l'upload (debug)")
    args = parser.parse_args()

    if not args.date and not args.all:
        parser.error("Precisez --date YYYY-MM-DD ou --all")

    if args.all:
        pattern = re.compile(r"^Disco_Proba_(\d{4}-\d{2}-\d{2})\.tif$")
        dates = sorted(
            m.group(1) for f in os.listdir(SRC_DIR)
            if (m := pattern.match(f))
        )
        if not dates:
            print(f"Aucun fichier Disco_Proba_*.tif trouve dans {SRC_DIR}")
            return
        print(f"{len(dates)} date(s) trouvee(s) : {', '.join(dates)}\n", flush=True)
    else:
        dates = [args.date]

    existing_on_r2 = set(list_dates_on_r2())
    uploaded_any = False

    for date_str in dates:
        if date_str in existing_on_r2:
            print(f"[{date_str}] deja present sur R2, saute.", flush=True)
            continue
        cog_path = process_one_date(date_str)
        upload_to_r2(cog_path, f"{R2_PREFIX}/Disco_Proba_{date_str}_cog.tif")
        if not args.keep_local:
            os.remove(cog_path)
        uploaded_any = True

    write_and_upload_manifest()

    if not args.keep_local and os.path.exists(SCRATCH_DIR) and not os.listdir(SCRATCH_DIR):
        os.rmdir(SCRATCH_DIR)

    print("\nTermine.")


if __name__ == "__main__":
    main()