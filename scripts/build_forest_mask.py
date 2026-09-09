"""
Construit un masque "presence de foret" aligne sur la grille de calcul FWI
(1km, LV95) -- utilise pour permettre de masquer les pixels ICON qui ne
touchent aucune foret sur la page fwi_national.html.

Regle : un pixel de sortie (1km) est marque "foret" si AU MOINS UN pixel
de la source (waldmischungsgrad, resolution 10m) a l'interieur de son
empreinte a une valeur VALIDE (differente de NoData). D'ou l'usage de
Resampling.max (pas nearest, qui pourrait rater une petite parcelle
forestiere au sein d'une case 1km).

IMPORTANT (corrige apres inspection reelle du fichier) : le critere de
foret n'est PAS "valeur > 0" mais "valeur differente de NoData". Verifie
empiriquement : les valeurs vont de 0 a 100 (pourcentage de melange
d'essences), et 0 est une valeur VALIDE (foret monospecifique -- 100% une
seule essence, 0% l'autre) -- PAS un indicateur d'absence de foret.
Utiliser un seuil ">0" aurait exclu a tort ces pixels de foret pure.
NoData (verifie = -128 sur le fichier reel) est le vrai indicateur
d'absence de foret.

ATTENTION -- hypothese encore non verifiee :
- Chemin du fichier source : data/raw/waldmischungsgrad.tif -- CONFIRME
  (telecharge depuis data.geo.admin.ch, CRS EPSG:2056 confirme, NoData
  -128 confirme, resolution 10m confirmee).
"""

from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

from regrid_icon import CH_BOUNDS_LV95, DEFAULT_RESOLUTION_M

SOURCE_TIF = Path("data/raw/waldmischungsgrad.tif")
OUTPUT_TIF = Path("data/fwi_intermediate/forest_mask.tif")


def build_forest_mask():
    if not SOURCE_TIF.exists():
        raise FileNotFoundError(f"Fichier source introuvable : {SOURCE_TIF}.")

    bounds = CH_BOUNDS_LV95
    dst_width = int((bounds["xmax"] - bounds["xmin"]) / DEFAULT_RESOLUTION_M)
    dst_height = int((bounds["ymax"] - bounds["ymin"]) / DEFAULT_RESOLUTION_M)
    dst_transform = from_origin(bounds["xmin"], bounds["ymax"], DEFAULT_RESOLUTION_M, DEFAULT_RESOLUTION_M)
    dst_array = np.full((dst_height, dst_width), np.nan, dtype=np.float32)

    with rasterio.open(SOURCE_TIF) as src:
        print(f"Source : CRS={src.crs}, shape={src.shape}, resolution={src.res}, nodata={src.nodata}")
        reproject(
            source=rasterio.band(src, 1),
            destination=dst_array,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=dst_transform,
            dst_crs="EPSG:2056",
            src_nodata=src.nodata,
            dst_nodata=np.nan,
            resampling=Resampling.max,  # cle : capture toute foret touchant la case 1km, pas juste le centre
        )

    # Foret = donnee valide (pas NaN apres reprojection), PAS "valeur > 0"
    # -- cf. explication en tete de fichier (mixite=0 est un pixel foret
    # valide, monospecifique).
    forest_mask = (~np.isnan(dst_array)).astype(np.float32)
    n_forest = int(forest_mask.sum())
    print(f"{n_forest}/{forest_mask.size} pixels (1km) marques foret ({100 * n_forest / forest_mask.size:.1f}%)")

    OUTPUT_TIF.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(OUTPUT_TIF, "w", driver="GTiff", height=dst_height, width=dst_width,
                        count=1, dtype=np.float32, crs="EPSG:2056", transform=dst_transform) as dst:
        dst.write(forest_mask, 1)
    print(f"Masque sauvegarde : {OUTPUT_TIF}")


if __name__ == "__main__":
    build_forest_mask()