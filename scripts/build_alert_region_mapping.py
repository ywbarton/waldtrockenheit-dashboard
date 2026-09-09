"""
Construit deux choses, necessaires pour l'agregation p80 (carte 2) et le
graphique horaire par region d'alerte :

1. alert_region_id.tif : rasterisation des polygones de
   waldbrand_regions.geojson sur notre grille cible 1km LV95 -- chaque
   pixel porte l'ID de sa region d'alerte (meme schema que
   waldbrand.html : properties.region_id).

2. alert_region_dominant_climate.json : pour chaque region d'alerte,
   quelle region climatique (1-6, cf. build_fwi_regions.py) est
   DOMINANTE parmi les pixels qui la composent -- reutilise le raster
   fwi_region_id.tif deja construit, pas besoin de refaire une
   intersection geometrique from scratch (plus simple, plus rapide).

ATTENTION -- les IDs de region_id dans le GeoJSON pourraient etre de
grands nombres non-consecutifs (a verifier une fois execute) -- uint32
utilise par precaution plutot que uint8/16.
"""

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize

from regrid_icon import CH_BOUNDS_LV95, DEFAULT_RESOLUTION_M
from build_fwi_regions import build_target_grid_info

WALDBRAND_REGIONS_GEOJSON = Path("public/data/processed/waldbrand_regions.geojson")
FWI_REGION_ID_TIF = Path("data/fwi_intermediate/fwi_region_id.tif")

OUTPUT_ALERT_RASTER = Path("data/fwi_intermediate/alert_region_id.tif")
OUTPUT_DOMINANT_MAPPING = Path("data/fwi_intermediate/alert_region_dominant_climate.json")

FWI_REGION_LABELS = {1: "Jura", 2: "Plateau central", 3: "Prealpes nord",
                     4: "Alpes haute altitude", 5: "Alpes basse altitude", 6: "Region sud"}


def main():
    width, height, transform = build_target_grid_info()
    print(f"Grille cible : {width}x{height} a {DEFAULT_RESOLUTION_M}m")

    gdf = gpd.read_file(WALDBRAND_REGIONS_GEOJSON)
    print(f"Regions d'alerte chargees : {len(gdf)} polygones, CRS={gdf.crs}")
    if str(gdf.crs).upper() != "EPSG:2056":
        print(f"  Reprojection {gdf.crs} -> EPSG:2056...")
        gdf = gdf.to_crs("EPSG:2056")

    if "region_id" not in gdf.columns:
        raise ValueError(f"Colonne 'region_id' introuvable dans {WALDBRAND_REGIONS_GEOJSON} -- "
                          f"colonnes disponibles : {list(gdf.columns)}")

    # Rasterisation -- un ID par pixel, 0 = hors de toute region d'alerte
    shapes = [(row.geometry, int(row.region_id)) for _, row in gdf.iterrows()]
    alert_grid = rasterize(shapes, out_shape=(height, width), transform=transform, fill=0, dtype=np.uint32)

    OUTPUT_ALERT_RASTER.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(OUTPUT_ALERT_RASTER, "w", driver="GTiff", height=height, width=width,
                        count=1, dtype=np.uint32, crs="EPSG:2056", transform=transform, nodata=0) as dst:
        dst.write(alert_grid, 1)
    print(f"Raster des regions d'alerte sauvegarde : {OUTPUT_ALERT_RASTER}")

    # Region climatique DOMINANTE par region d'alerte -- reutilise le
    # raster climatique deja construit, simple mode statistique par groupe.
    if not FWI_REGION_ID_TIF.exists():
        print(f"ATTENTION : {FWI_REGION_ID_TIF} introuvable -- lance d'abord build_fwi_regions.py. "
              f"Le raster des regions d'alerte est sauvegarde, mais pas la correspondance dominante.")
        return

    with rasterio.open(FWI_REGION_ID_TIF) as src:
        climate_grid = src.read(1)
    if climate_grid.shape != alert_grid.shape:
        raise ValueError(f"Shapes incompatibles : alert_grid={alert_grid.shape}, climate_grid={climate_grid.shape} "
                          f"-- verifie que les deux rasters utilisent la meme grille cible (CH_BOUNDS_LV95/DEFAULT_RESOLUTION_M).")

    dominant_mapping = {}
    unique_alert_ids = np.unique(alert_grid)
    unique_alert_ids = unique_alert_ids[unique_alert_ids != 0]  # exclut le fond (hors Suisse/hors toute region)
    print(f"\nCalcul de la region climatique dominante pour {len(unique_alert_ids)} regions d'alerte...")

    for alert_id in unique_alert_ids:
        mask = (alert_grid == alert_id) & (climate_grid != 0)
        if not mask.any():
            print(f"  ATTENTION : region d'alerte {alert_id} n'a aucun pixel climatique valide -- ignoree.")
            continue
        values, counts = np.unique(climate_grid[mask], return_counts=True)
        dominant_code = int(values[np.argmax(counts)])
        dominant_mapping[str(int(alert_id))] = dominant_code

    OUTPUT_DOMINANT_MAPPING.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_DOMINANT_MAPPING, "w") as f:
        json.dump(dominant_mapping, f, indent=2)
    print(f"Correspondance region d'alerte -> region climatique dominante sauvegardee : {OUTPUT_DOMINANT_MAPPING}")

    print("\nRepartition (region d'alerte -> region climatique dominante, echantillon) :")
    for alert_id, climate_code in list(dominant_mapping.items())[:10]:
        print(f"  Region d'alerte {alert_id} -> {FWI_REGION_LABELS.get(climate_code, '?')}")
    if len(dominant_mapping) > 10:
        print(f"  ... et {len(dominant_mapping) - 10} de plus.")


if __name__ == "__main__":
    main()