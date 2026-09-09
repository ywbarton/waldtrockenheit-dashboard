"""
Etape 0 : inspecte le shapefile des regions biogeographiques BAFU avant de
construire le raster de mapping region -> seuils FWI.

Telechargement (a faire manuellement, comme pour waldmischungsgrad.tif) :
    curl -o data/raw/biogeographische_regionen.zip \
        https://data.geo.admin.ch/ch.bafu.biogeographische_regionen/biogeographische_regionen/biogeographische_regionen_2056.shp.zip
    cd data/raw && unzip biogeographische_regionen.zip -d biogeographische_regionen

ATTENTION -- les 6 regions biogeographiques BAFU NE correspondent PAS
exactement aux 6 regions du document Wheatley & Jurko (2022) : celui-ci
distingue les Alpes par ALTITUDE (>=1500m / <1500m), pas par sous-region
biogeographique (Alpes du Nord/Centre/Sud). Il faudra combiner cette
couche avec un raster d'altitude pour la partie alpine -- ce script
n'inspecte que la structure du fichier pour l'instant.

Installation eventuelle :
    pip install geopandas
"""

import geopandas as gpd

SHP_PATH = "data/raw/biogeographische_regionen/N2020_Revision_BiogeoRegion.shp"


def main():
    gdf = gpd.read_file(SHP_PATH)
    print(f"CRS : {gdf.crs}")
    print(f"Nombre de polygones : {len(gdf)}")
    print(f"Colonnes disponibles : {list(gdf.columns)}")
    print()
    for col in gdf.columns:
        if gdf[col].dtype == object and gdf[col].nunique() <= 20:
            print(f"Valeurs uniques de '{col}' :")
            print(f"  {sorted(gdf[col].unique().tolist())}")
            print()


if __name__ == "__main__":
    main()