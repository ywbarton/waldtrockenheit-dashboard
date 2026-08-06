"""
A executer UNE SEULE FOIS. Rasterise gefahrenregionen.json sur la meme grille
que waldmischungsgrad.tif (10m, EPSG:2056), pour eviter de refaire un
geometry_mask par region par bloc a chaque traitement (c'etait le point le
plus couteux du script precedent, et ca aurait ete demultiplie par le nombre
de dates dans le backfill).

Une fois ce fichier genere, stats_core.py le lit comme un troisieme raster
aligne (comme mixity et vhi), avec une simple lecture de fenetre -- plus
aucune geometrie a traiter au moment du calcul des stats.
"""

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize

MIXITY_PATH = "data/raw/waldmischungsgrad.tif"
REGIONS_PATH = "data/raw/gefahrenregionen.json"
OUTPUT_PATH = "data/processed/region_id.tif"


def main():
    regions_gdf = gpd.read_file(REGIONS_PATH)
    if regions_gdf.crs is None or regions_gdf.crs.to_string() != "EPSG:2056":
        regions_gdf = regions_gdf.set_crs("EPSG:2056", allow_override=True)

    with rasterio.open(MIXITY_PATH) as ref:
        profile = ref.profile.copy()
        transform = ref.transform
        shape = (ref.height, ref.width)

    id_col = "id" if "id" in regions_gdf.columns else "ID"
    shapes = [
        (geom, int(region_id))
        for geom, region_id in zip(regions_gdf.geometry, regions_gdf[id_col])
    ]

    print(f"Rasterisation de {len(shapes)} regions sur une grille {shape}...")
    region_array = rasterize(
        shapes,
        out_shape=shape,
        transform=transform,
        fill=0,  # 0 = hors de toute region d'alerte
        dtype="uint8",
    )

    profile.update(dtype="uint8", nodata=0, compress="deflate", tiled=True,
                    blockxsize=512, blockysize=512)

    with rasterio.open(OUTPUT_PATH, "w", **profile) as dst:
        dst.write(region_array, 1)

    print(f"Enregistre : {OUTPUT_PATH}")
    unique_ids = np.unique(region_array)
    print(f"IDs presents ({len(unique_ids)}): {unique_ids.tolist()}")


if __name__ == "__main__":
    main()