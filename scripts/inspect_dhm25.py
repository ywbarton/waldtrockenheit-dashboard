"""
Inspecte le contenu extrait de DHM25_MM_ASCII_GRID.zip avant d'ecrire le
code de chargement -- structure interne (nom de fichier, resolution
reelle, CRS) inconnue de mon cote.
"""

from pathlib import Path

import rasterio

DHM25_DIR = Path("data/raw/dhm25")


def main():
    print(f"Contenu de {DHM25_DIR} :")
    all_files = sorted(DHM25_DIR.rglob("*"))
    for f in all_files:
        if f.is_file():
            print(f"  {f.relative_to(DHM25_DIR)} ({f.stat().st_size / 1024:.0f} Ko)")

    # Cherche les fichiers grille lisibles (.asc, .grd, ou toute extension GDAL reconnait)
    candidates = [f for f in all_files if f.suffix.lower() in (".asc", ".grd", ".tif")]
    print(f"\n{len(candidates)} fichier(s) grille candidat(s) trouve(s).")

    for f in candidates[:3]:  # inspecte les 3 premiers seulement, pour ne pas noyer la sortie
        print(f"\n--- {f.name} ---")
        try:
            with rasterio.open(f) as src:
                print(f"  CRS : {src.crs}")
                print(f"  Shape : {src.shape}")
                print(f"  Resolution : {src.res}")
                print(f"  Bounds : {src.bounds}")
                print(f"  NoData : {src.nodata}")
        except Exception as e:
            print(f"  Erreur a l'ouverture : {e}")


if __name__ == "__main__":
    main()