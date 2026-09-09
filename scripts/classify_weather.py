"""
Classification discrete des 4 parametres meteo (temperature, precipitation,
vent, humidite relative), selon des classes UNIVERSELLES (pas de seuils
regionaux comme pour les indices FWI -- une temperature de 25 degres a le
meme sens partout en Suisse, contrairement a un FWI qui depend du climat
local).

Nombre de classes reduit et couleurs choisies a la main (conventions
meteorologiques standards, ex. ColorBrewer diverging/sequential) --
version precedente avait beaucoup trop de classes (jusqu'a 26 pour la
temperature) et des couleurs generees algorithmiquement, signalees comme
difficiles a distinguer/lire.
"""

import numpy as np


def _bookend_labels(bounds: list, unit: str = "") -> list:
    """Genere automatiquement les etiquettes -- UNE catégorie 'en dessous
    de la premiere borne', UNE par intervalle entre deux bornes
    consecutives, UNE 'au-dessus de la derniere borne' -- toujours
    len(bounds)+1 etiquettes au total, alignees exactement sur ce que
    digitize()+decalage produit. Elimine le risque de compter a la main
    (deja source de deux bugs distincts -- categories de bord manquantes
    pour la precipitation/le vent, categorie '>40' absente pour la
    temperature)."""
    labels = [f"< {bounds[0]}{unit}"]
    labels += [f"{bounds[i]} - {bounds[i+1]}{unit}" for i in range(len(bounds) - 1)]
    labels += [f"> {bounds[-1]}{unit}"]
    return labels


# --- Temperature (degres C) -------------------------------------------
# Etendu de 10 a 13 bornes pour couvrir les extremes (<-30, >45).
# Degrade SPECTRAL (violet froid -> bleu -> vert -> jaune -> orange ->
# rouge chaud -> bordeaux fonce -> blanc pour la chaleur extreme,
# convention frequente pour signaler un danger de canicule).
TEMPERATURE_BOUNDS = [-30, -10, -5, 0, 5, 10, 15, 20, 25, 30, 35, 40]
TEMPERATURE_LABELS = _bookend_labels(TEMPERATURE_BOUNDS)
TEMPERATURE_COLORS = [
    "#ff4da6", "#54278f", "#2166ac", "#4393c3",
    "#1b7837", "#66bd63", "#d9ef8b", "#ffee32", "#ffd60a", "#fdae61",
    "#f46d43", "#4d0000", "#ffffff",
]

# --- Precipitation (mm, cumul de la fenetre) ----------------------------
# Etendu de 6 a 9 bornes pour couvrir les cumuls extremes (>100, >200mm)
# -- sequentiel blanc/bleu clair (peu de pluie) vers bleu fonce puis
# violet/rose pour les cumuls extremes (signal visuel fort, distinct du
# reste de la gamme bleue).
PRECIP_BOUNDS = [0.2, 2, 6, 10, 20, 30, 40, 60, 100, 150, 200]
PRECIP_LABELS = _bookend_labels(PRECIP_BOUNDS)
PRECIP_COLORS = ["#ffffff", "#eff3ff", "#c6dbef", "#9ecae1", "#6baed6", "#4292c6",
                 "#2171b5", "#08519c", "#08306b", "#88419d", "#c51b8a", "#fbb4ae"]

# --- Vitesse du vent (km/h) ---------------------------------------------
# Reduit de 18 a 8 classes -- sequentiel vert (calme) -> jaune -> orange
# -> rouge (fort), meme logique de lecture que les degres de danger deja
# utilises ailleurs sur le site (coherence visuelle).
WIND_BOUNDS = [10, 20, 30, 40, 60, 80, 100]
WIND_LABELS = _bookend_labels(WIND_BOUNDS)
WIND_COLORS = ["#1a9850", "#91cf60", "#d9ef8b", "#fee08b", "#fc8d59", "#d73027", "#7f0000", "#4d004b"]

# --- Humidite relative (%) ----------------------------------------------
# Reduit de 12 a 6 classes -- sequentiel brun/orange (sec) -> vert
# (humide), convention meteo frequente pour l'humidite.
RH_BOUNDS = [20, 40, 60, 80, 95]
RH_LABELS = _bookend_labels(RH_BOUNDS)
RH_COLORS = ["#8c510a", "#d8b365", "#f6e8c3", "#c7eae5", "#5ab4ac", "#01665e"]

WEATHER_CLASSIFICATIONS = {
    "temp_max": {"bounds": TEMPERATURE_BOUNDS, "labels": TEMPERATURE_LABELS, "colors": TEMPERATURE_COLORS, "unit": "°C"},
    "precip_sum": {"bounds": PRECIP_BOUNDS, "labels": PRECIP_LABELS, "colors": PRECIP_COLORS, "unit": "mm"},
    "wind_max": {"bounds": WIND_BOUNDS, "labels": WIND_LABELS, "colors": WIND_COLORS, "unit": "km/h"},
    "rh_min": {"bounds": RH_BOUNDS, "labels": RH_LABELS, "colors": RH_COLORS, "unit": "%"},
}

# Verification de coherence au chargement du module -- si jamais une
# future modification des bornes/couleurs desynchronise a nouveau les
# longueurs (exactement le bug rencontre et corrige ici), on le sait
# IMMEDIATEMENT au chargement plutot que silencieusement au premier
# indice hors limites en production.
for _indicator, _spec in WEATHER_CLASSIFICATIONS.items():
    _expected_len = len(_spec["bounds"]) + 1
    assert len(_spec["labels"]) == _expected_len, \
        f"{_indicator} : {len(_spec['labels'])} etiquettes, {_expected_len} attendues (len(bounds)+1)"
    assert len(_spec["colors"]) == _expected_len, \
        f"{_indicator} : {len(_spec['colors'])} couleurs, {_expected_len} attendues (len(bounds)+1)"


def classify_weather(value_grid: np.ndarray, indicator: str) -> np.ndarray:
    """
    Classe une grille de valeurs meteo continues en classes discretes
    universelles (1-indexed, 0 = non classifiable/NaN). Retourne un
    tableau uint8.
    """
    if indicator not in WEATHER_CLASSIFICATIONS:
        raise ValueError(f"Pas de classification meteo definie pour '{indicator}'. "
                          f"Disponibles : {list(WEATHER_CLASSIFICATIONS.keys())}")
    bounds = WEATHER_CLASSIFICATIONS[indicator]["bounds"]
    class_grid = np.zeros(value_grid.shape, dtype=np.uint8)
    valid = ~np.isnan(value_grid)

    # digitize (right=False) retourne l'index NATUREL correspondant
    # directement a la position dans bounds/labels (0 = en dessous de la
    # premiere borne, 1 = premiere tranche, etc.) -- on decale UNIFORMEMENT
    # de +1 pour reserver exclusivement 0 aux valeurs invalides (NaN),
    # sans jamais ecraser deux classes distinctes ensemble (une version
    # precedente utilisait np.clip(indices, 1, ...), qui fusionnait a tort
    # toutes les valeurs sous la premiere borne avec la premiere tranche
    # elle-meme -- corrige et teste).
    indices = np.digitize(value_grid, bounds, right=False)
    class_grid[valid] = (indices[valid] + 1).astype(np.uint8)
    class_grid[~valid] = 0
    return class_grid


if __name__ == "__main__":
    for indicator, spec in WEATHER_CLASSIFICATIONS.items():
        print(f"\n{indicator} ({spec['unit']}) -- {len(spec['labels'])} classes :")
        for label, color in zip(spec["labels"], spec["colors"]):
            print(f"  {label:>15} : {color}")

    print("\n--- Test classify_weather ---")
    test_temp = np.array([-15.0, 5.0, 25.0, np.nan], dtype=np.float32)
    print("Temperatures test:", test_temp)
    print("Classes:", classify_weather(test_temp, "temp_max"))