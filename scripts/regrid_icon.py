"""
Regridding : convertit le maillage natif non structure d'ICON (liste de
points lat/lon, comme retourne par earthkit-data-meteoswiss-opendata) en
grille reguliere LV95, par plus-proche-voisin.

Choix methodologiques :
- Plus proche voisin (pas d'interpolation bilineaire) : preserve les
  valeurs reelles du modele sans lissage articiel. Defensible pour une
  premiere version -- l'interpolation lineaire sur le maillage
  triangulaire natif serait plus rigoureuse mais plus complexe a
  implementer correctement (necessite de respecter la triangulation
  reelle, pas juste une grille de points).
- Resolution cible : 1km -- alignee sur la resolution native de CH1-EPS,
  pas de fausse precision (cf. discussion sur le 500m vs 1km).
- Calcul de l'index de plus-proche-voisin UNE SEULE FOIS (purement
  geometrique, independant de la variable/l'heure) -- reutilisable
  ensuite pour n'importe quelle variable via simple indexation, cout
  quasi nul apres le calcul initial.

Installation eventuelle :
    pip install scipy pyproj numpy
"""

import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree

# Emprise standard des produits geodonnees federaux suisses (LV95),
# couvre la Suisse avec une marge raisonnable.
CH_BOUNDS_LV95 = {"xmin": 2485000, "xmax": 2835000, "ymin": 1075000, "ymax": 1296000}
DEFAULT_RESOLUTION_M = 1000


def build_target_grid(bounds: dict = CH_BOUNDS_LV95, resolution_m: float = DEFAULT_RESOLUTION_M):
    """Genere les coordonnees des centres de cellules d'une grille reguliere LV95.
    Convention RASTER standard : ligne 0 = nord (y max), coherent avec
    GeoTIFF/rasterio -- indispensable pour aligner cette grille avec les
    rasters de l'archive historique (spin-up) sans decalage vertical."""
    x_coords = np.arange(bounds["xmin"] + resolution_m / 2, bounds["xmax"], resolution_m)
    y_coords = np.arange(bounds["ymax"] - resolution_m / 2, bounds["ymin"], -resolution_m)  # decroissant : nord -> sud
    grid_x, grid_y = np.meshgrid(x_coords, y_coords)
    return grid_x, grid_y, x_coords, y_coords


def grid_cell_latlon(grid_x: np.ndarray, grid_y: np.ndarray):
    """Latitude/longitude (WGS84) de chaque cellule de la grille cible --
    necessaire pour lat_adjust dans dailyDMC/dailyDC, qui varie maintenant
    par pixel plutot qu'une latitude unique (Sion)."""
    transformer = Transformer.from_crs("EPSG:2056", "EPSG:4326", always_xy=True)
    lon, lat = transformer.transform(grid_x, grid_y)
    return lat, lon


def build_nearest_index_mapping(native_lat: np.ndarray, native_lon: np.ndarray,
                                 bounds: dict = CH_BOUNDS_LV95, resolution_m: float = DEFAULT_RESOLUTION_M):
    """
    Calcule, pour chaque cellule de la grille cible, l'indice du point
    natif ICON le plus proche (dans l'espace LV95, distances planes
    correctes). A appeler UNE SEULE FOIS par domaine/grille -- le
    resultat (nearest_idx) se reutilise ensuite pour n'importe quelle
    variable/heure via values_1d[nearest_idx].

    Retourne : (nearest_idx 2D, grid_x 2D, grid_y 2D, x_coords 1D, y_coords 1D)
    """
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:2056", always_xy=True)
    native_x, native_y = transformer.transform(native_lon, native_lat)

    tree = cKDTree(np.column_stack([native_x, native_y]))

    grid_x, grid_y, x_coords, y_coords = build_target_grid(bounds, resolution_m)
    grid_points = np.column_stack([grid_x.ravel(), grid_y.ravel()])

    _, nearest_idx_flat = tree.query(grid_points)
    nearest_idx = nearest_idx_flat.reshape(grid_x.shape)

    return nearest_idx, grid_x, grid_y, x_coords, y_coords


def regrid_values(values_native: np.ndarray, nearest_idx: np.ndarray) -> np.ndarray:
    """Applique le mapping deja calcule a une variable donnee. Cout quasi
    nul -- simple indexation.

    Gere deux cas :
    - values_native shape (n_native,) -> retourne (grid_h, grid_w)
    - values_native shape (n_members, n_native) -> retourne (n_members, grid_h, grid_w)

    ATTENTION : values_native[nearest_idx] directement serait FAUX dans le
    cas multi-membres (indexerait l'axe membre au lieu de l'axe points
    natifs, sans lever d'erreur -- verifie empiriquement). D'ou la
    distinction explicite ci-dessous plutot qu'une indexation generique.
    """
    if values_native.ndim == 1:
        return values_native[nearest_idx]
    return values_native[:, nearest_idx]


if __name__ == "__main__":
    # Test synthetique : verifie que le mapping produit des resultats
    # coherents avant de l'utiliser sur de vraies donnees ICON.
    np.random.seed(0)
    n_native_points = 5000

    # Points natifs repartis sur un domaine plus large que la Suisse
    # (comme le fait vraiment ICON-CH), avec des valeurs de test faciles
    # a verifier visuellement (gradient est-ouest simple).
    native_lon = np.random.uniform(4.0, 12.0, n_native_points)
    native_lat = np.random.uniform(44.0, 49.0, n_native_points)
    fake_values = (native_lon - 4.0) * 10  # gradient croissant vers l'est

    print("Calcul du mapping (une seule fois)...")
    nearest_idx, grid_x, grid_y, x_coords, y_coords = build_nearest_index_mapping(native_lat, native_lon)
    print(f"Grille cible : {grid_x.shape} cellules ({len(x_coords)} x {len(y_coords)}), resolution {DEFAULT_RESOLUTION_M}m")

    regridded = regrid_values(fake_values, nearest_idx)
    print(f"Grille regriddee : shape={regridded.shape}, min={regridded.min():.1f}, max={regridded.max():.1f}")

    # Verification de coherence : le gradient est-ouest doit se retrouver
    # dans la grille regriddee (colonnes de gauche = valeurs plus basses)
    print(f"Valeur moyenne colonne la plus a l'ouest  : {regridded[:, 0].mean():.1f}")
    print(f"Valeur moyenne colonne la plus a l'est     : {regridded[:, -1].mean():.1f}")
    print("(la 2eme valeur doit etre nettement plus elevee que la 1ere si le mapping est correct)")