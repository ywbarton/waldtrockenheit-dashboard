"""
Construit le raster de classification "region FWI" (aligne sur la grille
de calcul 1km LV95), en combinant :
- les 6 regions biogeographiques BAFU (Jura, Mittelland, Alpennordflanke,
  Zentralalpen Ouest+Est, Alpensudflanke)
- un seuil d'altitude a 1500m (DHM25) pour scinder la zone "Zentralalpen"
  fusionnee en "Alpes haute altitude" / "Alpes basse altitude", exactement
  la ou le document Wheatley & Jurko (2022) fait cette distinction.

Correspondance retenue (approximation geographique, PAS une
correspondance officielle -- a valider) :
    Jura                         -> Jura
    Mittelland                   -> Plateau central
    Alpennordflanke              -> Prealpes nord
    Alpensudflanke               -> Region sud
    Zentralalpen (Ouest+Est)
      + altitude >= 1500m        -> Alpes haute altitude
      + altitude <  1500m        -> Alpes basse altitude

Codes de sortie (raster "fwi_region_id", uint8, NoData=0) :
    1 = Jura
    2 = Plateau central
    3 = Prealpes nord
    4 = Alpes haute altitude
    5 = Alpes basse altitude
    6 = Region sud

ATTENTION -- hypotheses a verifier :
1. Seuil d'altitude 1500m applique au niveau du pixel DHM25 (25m) avant
   agregation a 1km (moyenne) -- alternative possible : agreger d'abord
   l'altitude a 1km puis seuiller le résultat moyen. Les deux se
   ressemblent mais peuvent differer legerement sur les cellules a cheval
   sur la limite. Choix actuel : altitude MOYENNE de la cellule 1km
   (methode la plus simple et defendable, mais pas testee contre une
   alternative).
2. CRS du DHM25 fixe manuellement a EPSG:21781 (LV03) -- confirme par
   inspection des bornes (479987...865012 / 73987...302012, coherent avec
   LV03), mais le fichier source ne l'encode pas lui-meme.

Installation :
    pip install geopandas rasterio numpy
"""

from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

from regrid_icon import CH_BOUNDS_LV95, DEFAULT_RESOLUTION_M

BIOGEO_SHP = Path("data/raw/biogeographische_regionen/N2020_Revision_BiogeoRegion.shp")
DHM25_ASC = Path("data/raw/dhm25/ASCII_GRID_1part/dhm25_grid_raster.asc")
DHM25_CRS = "EPSG:21781"  # LV03 -- non encode dans le fichier source, confirme par inspection des bornes

OUTPUT_TIF = Path("data/fwi_intermediate/fwi_region_id.tif")

ELEVATION_THRESHOLD_M = 1500

# Mapping DERegionNa (biogeographique) -> code region FWI, pour les
# regions qui ne necessitent PAS le seuil d'altitude.
BIOGEO_TO_FWI_DIRECT = {
    "Jura": 1,
    "Mittelland": 2,
    "Alpennordflanke": 3,
    "Alpensüdflanke": 6,
}
ZENTRALALPEN_NAMES = {"Westliche Zentralalpen", "Östliche Zentralalpen"}
FWI_REGION_HIGH_ALPINE = 4
FWI_REGION_LOW_ALPINE = 5

FWI_REGION_LABELS = {
    1: "Jura", 2: "Plateau central", 3: "Prealpes nord",
    4: "Alpes haute altitude", 5: "Alpes basse altitude", 6: "Region sud",
}


def build_target_grid_info(bounds: dict = CH_BOUNDS_LV95, resolution_m: float = DEFAULT_RESOLUTION_M):
    width = int((bounds["xmax"] - bounds["xmin"]) / resolution_m)
    height = int((bounds["ymax"] - bounds["ymin"]) / resolution_m)
    transform = from_origin(bounds["xmin"], bounds["ymax"], resolution_m, resolution_m)
    return width, height, transform


def rasterize_biogeo_regions(width: int, height: int, transform) -> np.ndarray:
    """Rasterise les polygones biogeographiques sur la grille cible, en
    codant directement les regions FWI pour Jura/Mittelland/Nordflanke/
    Sudflanke, et en regroupant les deux Zentralalpen sous un code
    provisoire commun (99) -- distingue plus tard par altitude."""
    gdf = gpd.read_file(BIOGEO_SHP)
    print(f"Shapefile charge : {len(gdf)} polygones, CRS={gdf.crs}")

    if str(gdf.crs).upper() not in ("EPSG:2056",):
        print(f"  Reprojection {gdf.crs} -> EPSG:2056...")
        gdf = gdf.to_crs("EPSG:2056")

    ZENTRALALPEN_CODE = 99
    shapes = []
    for _, row in gdf.iterrows():
        name = row["DERegionNa"]
        if name in ZENTRALALPEN_NAMES:
            code = ZENTRALALPEN_CODE
        elif name in BIOGEO_TO_FWI_DIRECT:
            code = BIOGEO_TO_FWI_DIRECT[name]
        else:
            print(f"  ATTENTION : region biogeographique non reconnue, ignoree : '{name}'")
            continue
        shapes.append((row.geometry, code))

    region_grid = rasterize(shapes, out_shape=(height, width), transform=transform,
                             fill=0, dtype=np.uint8)
    return region_grid, ZENTRALALPEN_CODE


def load_elevation_grid(width: int, height: int, transform) -> np.ndarray:
    """Reprojette/reechantillonne le DHM25 (25m, LV03) sur la grille
    cible (1km, LV95), par moyenne (altitude representative de la cellule).

    IMPORTANT : utilise src.read(1) (tableau explicite) plutot que
    rasterio.band(src, 1) -- verifie empiriquement que rasterio.band()
    ignore silencieusement le src_crs force ci-dessous et utilise a la
    place le CRS du fichier lui-meme (None, puisque le .asc source ne
    l'encode pas), ce qui faisait echouer TOUTE la reprojection sans le
    moindre message d'erreur (0% de pixels valides observe en pratique)."""
    dst_array = np.full((height, width), np.nan, dtype=np.float32)
    with rasterio.open(DHM25_ASC) as src:
        print(f"DHM25 charge : shape={src.shape}, resolution={src.res}, nodata={src.nodata}")
        source_array = src.read(1)
        reproject(
            source=source_array,
            destination=dst_array,
            src_transform=src.transform,
            src_crs=DHM25_CRS,  # force explicitement -- non encode dans le fichier source
            dst_transform=transform,
            dst_crs="EPSG:2056",
            src_nodata=src.nodata,
            dst_nodata=np.nan,
            resampling=Resampling.average,  # altitude moyenne de la cellule 1km, pas plus-proche-voisin
        )
    return dst_array


def main():
    width, height, transform = build_target_grid_info()
    print(f"Grille cible : {width}x{height} a {DEFAULT_RESOLUTION_M}m")

    region_grid, zentralalpen_code = rasterize_biogeo_regions(width, height, transform)
    elevation_grid = load_elevation_grid(width, height, transform)

    n_valid_elev = int(np.isfinite(elevation_grid).sum())
    print(f"\nDIAGNOSTIC elevation_grid : {n_valid_elev}/{elevation_grid.size} pixels valides "
          f"({100*n_valid_elev/elevation_grid.size:.1f}%)")
    if n_valid_elev > 0:
        print(f"  min={np.nanmin(elevation_grid):.0f}m, max={np.nanmax(elevation_grid):.0f}m")
    else:
        print("  AUCUN pixel valide -- la reprojection DHM25 a echoue completement (CRS/emprise a verifier).")

    zentralalpen_mask = region_grid == zentralalpen_code
    n_zentralalpen = int(zentralalpen_mask.sum())
    n_zentralalpen_with_elev = int((zentralalpen_mask & np.isfinite(elevation_grid)).sum())
    print(f"DIAGNOSTIC Zentralalpen : {n_zentralalpen} pixels au total, "
          f"{n_zentralalpen_with_elev} avec une altitude valide")

    fwi_region_id = region_grid.copy()
    zentralalpen_mask = region_grid == zentralalpen_code
    high_mask = zentralalpen_mask & (elevation_grid >= ELEVATION_THRESHOLD_M)
    low_mask = zentralalpen_mask & (elevation_grid < ELEVATION_THRESHOLD_M) & ~np.isnan(elevation_grid)

    fwi_region_id[high_mask] = FWI_REGION_HIGH_ALPINE
    fwi_region_id[low_mask] = FWI_REGION_LOW_ALPINE
    # Zentralalpen sans donnee d'altitude valide (NaN) : reste au code
    # provisoire 99, sera NoData=0 a l'export pour eviter un mauvais classement silencieux.
    fwi_region_id[zentralalpen_mask & np.isnan(elevation_grid)] = 0

    print("\nRepartition des pixels par region FWI :")
    for code, label in FWI_REGION_LABELS.items():
        n = int((fwi_region_id == code).sum())
        print(f"  {code} ({label}) : {n} pixels")
    n_unclassified = int((fwi_region_id == 0).sum())
    print(f"  0 (non classe / hors Suisse) : {n_unclassified} pixels")

    OUTPUT_TIF.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(OUTPUT_TIF, "w", driver="GTiff", height=height, width=width,
                        count=1, dtype=np.uint8, crs="EPSG:2056", transform=transform, nodata=0) as dst:
        dst.write(fwi_region_id, 1)
    print(f"\nRaster sauvegarde : {OUTPUT_TIF}")


if __name__ == "__main__":
    main()