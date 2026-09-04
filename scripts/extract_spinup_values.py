"""
Extraction des valeurs DC/DMC/FFMC (indices "memoire" du systeme FWI) au
point le plus proche de Sion, depuis l'archive operationnelle existante
(rasters GeoTIFF, systeme IDW actuel) -- sert a initialiser proprement
notre nouvelle chaine de calcul ICON, plutot que de repartir des valeurs
par defaut de debut de saison (85/6/15).

ATTENTION -- hypotheses non verifiees de mon cote (pas d'acces a ces
fichiers depuis mon environnement) :
1. Le CRS des rasters est suppose EPSG:2056 (LV95), coherent avec le
   reste de la chaine SFMS/IGNIS -- a confirmer si rasterio renvoie une
   erreur de projection ou des coordonnees visiblement fausses.
2. Convention de nommage : <INDICE><AAAAMMJJ>.tif (ex. dc20260902.tif),
   reprise du notebook main.ipynb d'origine -- ajuste FILENAME_TEMPLATE
   si la casse ou le format differe (DC vs dc, underscore, etc.).

Installation eventuelle si rasterio n'est pas deja installe :
    pip install rasterio pyproj
"""

import datetime as dt
from pathlib import Path

import rasterio
from pyproj import Transformer

ARCHIVE_DIR = Path(r"Z:\wald\archiv-fwi\sfms-current")
FILENAME_TEMPLATE = "{index}{date}.tif"  # ex. dc20260902.tif

SION_LAT = 46.23
SION_LON = 7.36

INDICES_NEEDED = ["ffmc", "dmc", "dc"]


def extract_value_at_point(tif_path: Path, lat: float, lon: float) -> float:
    """Echantillonne la valeur du raster au pixel contenant le point
    (lat, lon), en reprojetant WGS84 -> le CRS natif du raster."""
    with rasterio.open(tif_path) as src:
        transformer = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
        x, y = transformer.transform(lon, lat)
        row, col = src.index(x, y)
        window = ((row, row + 1), (col, col + 1))
        value = src.read(1, window=window)[0, 0]
        return float(value)


def get_spinup_values(target_date: dt.date, lat: float = SION_LAT, lon: float = SION_LON) -> dict:
    """Recupere FFMC/DMC/DC pour une date donnee (typiquement la veille du
    premier jour de la nouvelle chaine de calcul)."""
    date_str = target_date.strftime("%Y%m%d")
    values = {}
    for index in INDICES_NEEDED:
        fname = FILENAME_TEMPLATE.format(index=index, date=date_str)
        fpath = ARCHIVE_DIR / fname
        if not fpath.exists():
            print(f"ATTENTION : fichier introuvable : {fpath}")
            values[index] = None
            continue
        values[index] = extract_value_at_point(fpath, lat, lon)
    return values


if __name__ == "__main__":
    # Par defaut : hier (veille d'aujourd'hui) -- ajuste si le premier
    # jour de ta chaine de calcul n'est pas "demain".
    yesterday = dt.date.today() - dt.timedelta(days=1)

    print(f"Extraction au point Sion ({SION_LAT}, {SION_LON}), date : {yesterday}")
    values = get_spinup_values(yesterday)

    print("\n--- Valeurs de spin-up ---")
    for index, value in values.items():
        print(f"  {index.upper()}0 = {value}")

    if all(v is not None for v in values.values()):
        print(f"\nA utiliser dans compute_fwi_5day.py :")
        print(f"  FFMC0_START = {values['ffmc']}")
        print(f"  DMC0_START = {values['dmc']}")
        print(f"  DC0_START = {values['dc']}")