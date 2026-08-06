"""
A executer UNE FOIS (et a chaque mise a jour de gefahrenregionen.json).
Reprojette les regions d'alerte de EPSG:2056 (source) vers EPSG:4326 (WGS84),
requis par Leaflet. Ne garde que les proprietes utiles au frontend.
"""

import json

import geopandas as gpd

INPUT_PATH = "data/raw/gefahrenregionen.json"
OUTPUT_PATH = "public/data/processed/gefahrenregionen_wgs84.json"

KEEP_PROPERTIES = ["ID", "name_de", "name_en", "name_fr", "name_it"]


def main():
    gdf = gpd.read_file(INPUT_PATH)
    gdf = gdf.set_crs("EPSG:2056", allow_override=True) if gdf.crs is None else gdf
    gdf_wgs84 = gdf.to_crs("EPSG:4326")

    gdf_wgs84 = gdf_wgs84[KEEP_PROPERTIES + ["geometry"]]

    # Simplification legere : reduit le poids du fichier sans deformer
    # visiblement les formes a l'echelle Suisse (tolerance en degres)
    gdf_wgs84["geometry"] = gdf_wgs84["geometry"].simplify(0.0005, preserve_topology=True)

    gdf_wgs84.to_file(OUTPUT_PATH, driver="GeoJSON")

    with open(OUTPUT_PATH) as f:
        size_kb = len(f.read()) / 1024
    print(f"Exporte : {OUTPUT_PATH} ({size_kb:.0f} Ko, {len(gdf_wgs84)} regions)")


if __name__ == "__main__":
    main()