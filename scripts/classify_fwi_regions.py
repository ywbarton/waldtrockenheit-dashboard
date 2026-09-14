"""
Classification discrete par niveau de danger (Faible/Modere/Eleve/
Tres eleve/Extreme) -- seuil UNIQUE NATIONAL par indicateur (plus de
regionalisation par zone biogeographique/climatique, decide
explicitement : un seul jeu de seuils pour toute la Suisse, plus simple
a maintenir et a expliquer que les seuils regionaux de Wheatley & Jurko
2022 utilises precedemment).
"""

import numpy as np

# Seuils [Faible_max, Modere_max, Eleve_max, TresEleve_max] -- au-dela du
# dernier seuil = Extreme. Seuil national unique, fourni directement.
THRESHOLDS = {
    "ffmc_max": [80, 85, 90, 92],
    "dmc": [20, 30, 40, 60],
    "dc": [200, 300, 500, 600],
    "bui": [20, 30, 40, 60],
    "isi_max": [5, 10, 20, 30],
    "fwi_max": [5, 20, 30, 40],
}

CLASS_LABELS = {1: "Faible", 2: "Modere", 3: "Eleve", 4: "Tres eleve", 5: "Extreme"}

# Nomenclature et couleurs OFFICIELLES (waldbrandgefahr.ch/gefahrenstufen,
# recuperees directement du site + couleurs deja utilisees sur
# waldbrand.html, elles-memes calquees sur le rendu reel de
# map.geo.admin.ch). PAS les classes academiques "Low/Moderate/High/Very
# High/Extreme" du document Wheatley & Jurko -- l'operationnel suisse
# utilise une nomenclature numerotee 1-5 avec un vocabulaire different.
OFFICIAL_LEVEL_NAMES = {
    "de": {1: "geringe Gefahr", 2: "mässige Gefahr", 3: "erhebliche Gefahr", 4: "grosse Gefahr", 5: "sehr grosse Gefahr"},
    "fr": {1: "faible danger", 2: "danger limité", 3: "danger marqué", 4: "fort danger", 5: "très fort danger"},
    "it": {1: "pericolo debole", 2: "pericolo moderato", 3: "pericolo marcato", 4: "pericolo forte", 5: "pericolo molto forte"},
    "en": {1: "low danger", 2: "moderate danger", 3: "considerable danger", 4: "high danger", 5: "very high danger"},
}
OFFICIAL_LEVEL_COLORS = {1: "#ccff66", 2: "#ffff00", 3: "#ff9900", 4: "#ff0000", 5: "#800000"}


def classify_indicator(value_grid: np.ndarray, indicator: str) -> np.ndarray:
    """
    Classe chaque pixel de value_grid (1-5, cf. CLASS_LABELS) selon le
    seuil NATIONAL UNIQUE de cet indicateur -- plus besoin d'une grille
    de regions, le meme seuil s'applique partout en Suisse.

    Retourne un tableau uint8 (0 = non classifiable : valeur manquante/NaN).
    """
    if indicator not in THRESHOLDS:
        raise ValueError(f"Pas de seuils definis pour l'indicateur '{indicator}'. "
                          f"Disponibles : {list(THRESHOLDS.keys())}")

    low_max, mod_max, high_max, vhigh_max = THRESHOLDS[indicator]
    classes = np.select(
        [value_grid <= low_max, value_grid <= mod_max, value_grid <= high_max, value_grid <= vhigh_max],
        [1, 2, 3, 4],
        default=5,
    )
    classes = np.where(np.isnan(value_grid), 0, classes)
    return classes.astype(np.uint8)


def aggregate_p80_by_alert_region_dict(value_native: np.ndarray, alert_region_grid: np.ndarray,
                                        indicator: str) -> dict:
    """
    Agregation P80 par region d'alerte, classee selon le seuil NATIONAL
    UNIQUE de cet indicateur -- retourne {region_id: {"p80": valeur,
    "class": 1-5}} par region d'alerte, pour un rendu VECTORIEL (chaque
    polygone GeoJSON colore/etiquete individuellement cote JS).

    Plus besoin de dominant_climate_mapping (la correspondance region
    d'alerte -> region climatique dominante) -- le meme seuil s'applique
    a toutes les regions, quelle que soit leur zone climatique.
    """
    if indicator not in THRESHOLDS:
        raise ValueError(f"Pas de seuils definis pour l'indicateur '{indicator}'.")

    low_max, mod_max, high_max, vhigh_max = THRESHOLDS[indicator]
    result = {}
    unique_alert_ids = np.unique(alert_region_grid)
    unique_alert_ids = unique_alert_ids[unique_alert_ids != 0]

    for alert_id in unique_alert_ids:
        mask = alert_region_grid == alert_id
        pixel_values = value_native[mask]
        if np.all(np.isnan(pixel_values)):
            continue

        p80_value = float(np.nanpercentile(pixel_values, 80))
        if p80_value <= low_max:
            region_class = 1
        elif p80_value <= mod_max:
            region_class = 2
        elif p80_value <= high_max:
            region_class = 3
        elif p80_value <= vhigh_max:
            region_class = 4
        else:
            region_class = 5
        result[str(int(alert_id))] = {"p80": round(p80_value, 1), "class": region_class}

    return result


if __name__ == "__main__":
    value_grid = np.array([[1.0, 5.0, 2.0], [10.0, 20.0, 0.5]], dtype=np.float32)
    result = classify_indicator(value_grid, "fwi_max")
    print("Value grid (FWI):\n", value_grid)
    print("Classes resultantes (seuil national unique):\n", result)