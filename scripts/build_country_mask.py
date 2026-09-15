"""
Construit un masque "a l'interieur de la Suisse ou du Liechtenstein"
aligne sur la grille de calcul FWI (LV95) -- utilise pour masquer les
pixels ICON qui tombent dans les pays voisins (la grille rectangulaire
de calcul deborde legerement des frontieres reelles).

Source : swissBOUNDARIES3D (swisstopo), couche LANDESGEBIET (territoire
national) -- couvre EXPLICITEMENT la Suisse ET la Principaute du
Liechtenstein (perimetre officiel du jeu de donnees, cf.
swisstopo.admin.ch/fr/landscape-model-swissboundaries3d). Conversion
GeoJSON pratique (LV95) via labs.karavia.ch/swiss-boundaries-geojson/
(licence MIT pour la conversion, donnee source swisstopo -- source a
mentionner en cas de publication).

ATTENTION -- hypothese non verifiee cote fichier reel (a confirmer a la
premiere execution) :
- Chemin attendu : data/raw/swiss_boundaries_landesgebiet.geojson
  (fichier "swissBOUNDARIES3D_1_3_TLM_LANDESGEBIET.geojson" telecharge
  manuellement depuis labs.karavia.ch, version LV95 -- PAS WGS84).
- Structure GeoJSON attendue : une ou plusieurs features de type
  Polygon/MultiPolygon, une par pays (Suisse, Liechtenstein) -- toutes
  incluses dans le masque (pas de filtre par pays).
"""

from pathlib import Path

import numpy as np
import rasterio
import json
from rasterio.transform import from_origin
from rasterio.features import rasterize

from regrid_icon import CH_BOUNDS_LV95, DEFAULT_RESOLUTION_M

SOURCE_GEOJSON = Path("data/raw/swiss_boundaries_landesgebiet.geojson")
OUTPUT_TIF = Path("data/fwi_intermediate/country_mask.tif")


def build_country_mask():
    if not SOURCE_GEOJSON.exists():
        raise FileNotFoundError(
            f"Fichier source introuvable : {SOURCE_GEOJSON}. "
            f"Telecharger 'swissBOUNDARIES3D_1_3_TLM_LANDESGEBIET.geojson' "
            f"(version LV95) depuis https://labs.karavia.ch/swiss-boundaries-geojson/ "
            f"et le placer a cet emplacement."
        )

    with open(SOURCE_GEOJSON) as f:
        geojson = json.load(f)

    geometries = [feature["geometry"] for feature in geojson["features"]]
    print(f"Source : {len(geometries)} polygone(s) trouve(s) (Suisse + Liechtenstein attendus).")

    bounds = CH_BOUNDS_LV95
    dst_width = int((bounds["xmax"] - bounds["xmin"]) / DEFAULT_RESOLUTION_M)
    dst_height = int((bounds["ymax"] - bounds["ymin"]) / DEFAULT_RESOLUTION_M)
    dst_transform = from_origin(bounds["xmin"], bounds["ymax"], DEFAULT_RESOLUTION_M, DEFAULT_RESOLUTION_M)

    # Un pixel vaut 1 si son CENTRE tombe a l'interieur d'un des polygones
    # (Suisse ou Liechtenstein), 0 sinon -- all_touched=False (comportement
    # par defaut), coherent avec le principe "un pixel represente son
    # centre", deja utilise ailleurs dans le pipeline (grid_cell_latlon).
    country_mask = rasterize(
        geometries,
        out_shape=(dst_height, dst_width),
        transform=dst_transform,
        fill=0,
        default_value=1,
        dtype=np.float32,
    )

    n_inside = int(country_mask.sum())
    print(f"{n_inside}/{country_mask.size} pixels ({100 * n_inside / country_mask.size:.1f}%) "
          f"a l'interieur de la Suisse/Liechtenstein.")

    OUTPUT_TIF.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(OUTPUT_TIF, "w", driver="GTiff", height=dst_height, width=dst_width,
                        count=1, dtype=np.float32, crs="EPSG:2056", transform=dst_transform) as dst:
        dst.write(country_mask, 1)
    print(f"Masque sauvegarde : {OUTPUT_TIF}")


if __name__ == "__main__":
    build_country_mask()