"""
Classification discrete par niveau de danger (Faible/Modere/Eleve/
Tres eleve/Extreme), selon les seuils REGIONAUX de Wheatley & Jurko
(2022) -- pas un seuil unique national.

Utilise fwi_region_id.tif (genere par build_fwi_regions.py) pour savoir
quel jeu de seuils appliquer a chaque pixel.

ATTENTION -- limites connues :
1. Seuils ISI pour les 2 regions alpines (Alpes haute/basse altitude)
   manquants dans le document source (tableau visiblement corrompu a
   l'extraction). Marque explicitement comme non disponible ci-dessous
   -- PAS invente. A corriger des qu'une source propre est disponible.
2. Ces seuils ont ete calibres sur des donnees historiques 1981-2020,
   avec agregation MINUIT-MINUIT (pas midi-midi comme notre pipeline) --
   le document lui-meme signale une sous-estimation probable de ses
   propres seuils pour cette raison. Nos valeurs FWI (calculees
   correctement en midi-midi LST) pourraient donc systematiquement
   apparaitre "plus dangereuses" que ce que ces seuils historiques
   suggereraient -- a garder en tete lors de l'interpretation.
3. Seuils "periode de vegetation" uniquement (pas la version hiver/
   non-vegetation, qui ne couvre que FFMC/GFMC de toute facon).
"""

import numpy as np

# Codes region (coherents avec build_fwi_regions.py)
JURA, PLATEAU, PREALPES_NORD, ALPES_HAUTE, ALPES_BASSE, SUD = 1, 2, 3, 4, 5, 6

# Seuils [Faible_max, Modere_max, Eleve_max, TresEleve_max] -- au-dela du
# dernier seuil = Extreme. None = donnee manquante/corrompue dans la
# source (cf. limite 1 ci-dessus).
THRESHOLDS = {
    "ffmc_max": {
        JURA: [81, 87, 89, 90], PLATEAU: [82, 87, 89, 91], PREALPES_NORD: [76, 85, 87, 89],
        ALPES_HAUTE: [72, 82, 84, 86], ALPES_BASSE: [84, 88, 89, 91], SUD: [84, 87, 88, 90],
    },
    "dmc": {
        JURA: [11, 21, 29, 50], PLATEAU: [14, 23, 33, 56], PREALPES_NORD: [7, 12, 18, 31],
        ALPES_HAUTE: [4, 7, 9, 16], ALPES_BASSE: [16, 26, 35, 57], SUD: [13, 22, 31, 52],
    },
    "dc": {
        JURA: [95, 170, 230, 330], PLATEAU: [115, 185, 240, 360], PREALPES_NORD: [30, 60, 90, 160],
        ALPES_HAUTE: [50, 80, 110, 165], ALPES_BASSE: [140, 215, 280, 390], SUD: [50, 100, 160, 255],
    },
    "bui": {
        JURA: [16, 28, 39, 63], PLATEAU: [19, 32, 44, 70], PREALPES_NORD: [8, 15, 22, 36],
        ALPES_HAUTE: [6, 10, 13, 22], ALPES_BASSE: [22, 35, 46, 71], SUD: [16, 27, 37, 60],
    },
    "fwi_max": {
        JURA: [2, 7, 11, 17], PLATEAU: [3, 8, 12, 18], PREALPES_NORD: [1, 3, 6, 11],
        ALPES_HAUTE: [1, 3, 5, 9], ALPES_BASSE: [4, 9, 13, 19], SUD: [3, 7, 10, 16],
    },
    "isi_max": {
        JURA: [1.9, 4.0, 5.3, 7.2], PLATEAU: [2.0, 4.1, 5.4, 7.4], PREALPES_NORD: [1.5, 3.3, 4.5, 6.8],
        # ALPES_HAUTE/ALPES_BASSE : le tableau source (Wheatley & Jurko
        # 2022, Table 18) etait corrompu ici -- "High Elevation Alps"
        # indiquait Low<=2.8 puis Moderate>1.7-3.0 (chevauchement), et "Low
        # Elevation Alps" indiquait Low<=1.7 puis Moderate>2.8-4.5 (trou).
        # Hypothese : le seuil "Low" a ete intervertit entre les deux
        # lignes lors de l'extraction du PDF. En echangeant UNIQUEMENT ce
        # seuil entre les deux lignes, les deux incoherences disparaissent
        # SIMULTANEMENT (continuite parfaite, sans chevauchement ni trou) :
        #   Alpes haute : Low<=1.7, Moderate>1.7-3.0, High>3.0-4.2, TresEleve>4.2-6.5, Extreme>6.5
        #   Alpes basse : Low<=2.8, Moderate>2.8-4.5, High>4.5-5.7, TresEleve>5.7-7.6, Extreme>7.6
        # Confirme independamment par la coherence avec TOUS les autres
        # indices (FFMC/DMC/DC/BUI/FWI) : Alpes basse altitude a
        # systematiquement des seuils plus eleves qu'Alpes haute altitude
        # (logique climatique -- basse altitude = plus chaud/sec en
        # moyenne) -- exactement le sens obtenu apres cet echange, jamais
        # l'inverse. Deux preuves independantes (continuite + coherence
        # climatique) pointant vers la meme correction -- reconstruction
        # jugee fiable, mais reste une INFERENCE, pas la valeur officielle
        # confirmee -- a remplacer si une source propre est trouvee.
        ALPES_HAUTE: [1.7, 3.0, 4.2, 6.5], ALPES_BASSE: [2.8, 4.5, 5.7, 7.6],
        SUD: [2.5, 4.1, 5.1, 7.8],
    },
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


def classify_by_region(value_grid: np.ndarray, region_grid: np.ndarray, indicator: str) -> np.ndarray:
    """
    Classe chaque pixel de value_grid (1-5, cf. CLASS_LABELS) selon les
    seuils propres a sa region (region_grid, codes 1-6 cf. build_fwi_regions.py).

    Retourne un tableau uint8 (0 = non classifiable : hors Suisse, region
    inconnue, ou seuils manquants pour cette region+indicateur -- cf.
    limite 1 pour ISI/Alpes).
    """
    if indicator not in THRESHOLDS:
        raise ValueError(f"Pas de seuils definis pour l'indicateur '{indicator}'. "
                          f"Disponibles : {list(THRESHOLDS.keys())}")

    class_grid = np.zeros_like(value_grid, dtype=np.uint8)
    region_thresholds = THRESHOLDS[indicator]

    for region_code, thresholds in region_thresholds.items():
        region_mask = region_grid == region_code
        if not region_mask.any():
            continue
        if thresholds is None:
            # Seuils manquants pour cette region+indicateur (cf. limite 1) --
            # reste a 0 (non classifiable), PAS invente/approxime silencieusement.
            continue

        low_max, mod_max, high_max, vhigh_max = thresholds
        vals = value_grid[region_mask]
        classes = np.select(
            [vals <= low_max, vals <= mod_max, vals <= high_max, vals <= vhigh_max],
            [1, 2, 3, 4],
            default=5,
        )
        classes = np.where(np.isnan(vals), 0, classes)
        class_grid[region_mask] = classes.astype(np.uint8)

    return class_grid


def compute_exceedance_probability(control_value_native: np.ndarray, member_values: np.ndarray,
                                    region_grid_native: np.ndarray, indicator: str) -> np.ndarray:
    """
    Solution A : pour chaque pixel, calcule la fraction des membres
    d'ensemble qui depassent le seuil de la classe SUIVANTE par rapport a
    la classe ACTUELLE DU CONTROLE -- pas un seuil fixe identique partout.

    Exemple : si le controle est en classe 2 (Modere) sur un pixel, on
    calcule "% de membres qui depassent vers la classe 3 (Eleve)" pour CE
    pixel precis. Le seuil concret varie donc d'un pixel a l'autre selon
    la classe du controle a cet endroit.

    control_value_native : (h, w) -- valeur continue du controle (deterministe)
    member_values : (n_membres, h, w) -- valeur de CHAQUE membre d'ensemble
    region_grid_native : (h, w) -- codes region (1-6), memes conventions que build_fwi_regions.py

    Retourne un tableau (h, w) de probabilites [0, 1], NaN si non calculable
    (hors Suisse, seuils manquants pour cette region+indicateur, ou
    controle deja au niveau Extreme -- pas de "classe suivante" a depasser).
    """
    if indicator not in THRESHOLDS:
        raise ValueError(f"Pas de seuils definis pour l'indicateur '{indicator}'.")

    prob = np.full(control_value_native.shape, np.nan, dtype=np.float32)
    region_thresholds = THRESHOLDS[indicator]

    for region_code, thresholds in region_thresholds.items():
        region_mask = region_grid_native == region_code
        if not region_mask.any() or thresholds is None:
            continue  # region absente de la grille, ou seuils manquants (cf. limite ISI/Alpes)

        control_vals = control_value_native[region_mask]
        low_max, mod_max, high_max, vhigh_max = thresholds

        # Seuil de la classe SUIVANTE par rapport a la classe actuelle du
        # controle -- np.inf si deja en classe 5 (Extreme), aucune classe
        # au-dessus a depasser, la probabilite restera NaN pour ces pixels.
        next_threshold = np.select(
            [control_vals <= low_max, control_vals <= mod_max, control_vals <= high_max, control_vals <= vhigh_max],
            [low_max, mod_max, high_max, vhigh_max],
            default=np.inf,
        )

        member_vals_region = member_values[:, region_mask]  # (n_membres, n_pixels_region)
        exceeds = member_vals_region > next_threshold[np.newaxis, :]
        region_prob = np.where(np.isinf(next_threshold), np.nan, exceeds.mean(axis=0))
        prob[region_mask] = region_prob

    return prob


PROBABILITY_CLASS_COLORS = {1: "#fff5eb", 2: "#fdbe85", 3: "#fd8d3c", 4: "#e6550d", 5: "#a63603"}
PROBABILITY_CLASS_BOUNDS = [0.20, 0.40, 0.60, 0.80]  # 5 classes egales de 20% -- convention par defaut, ajustable


def classify_probability(prob_grid: np.ndarray) -> np.ndarray:
    """
    Classification discrete de la probabilite de depassement (5 classes de
    20%), plus simple a lire qu'un degrade continu. NaN (deja en classe
    Extreme, aucune classe superieure a depasser) reste a 0 (transparent).
    """
    class_grid = np.zeros_like(prob_grid, dtype=np.uint8)
    valid = ~np.isnan(prob_grid)
    b0, b1, b2, b3 = PROBABILITY_CLASS_BOUNDS
    classes = np.select(
        [prob_grid <= b0, prob_grid <= b1, prob_grid <= b2, prob_grid <= b3],
        [1, 2, 3, 4],
        default=5,
    )
    class_grid[valid] = classes[valid].astype(np.uint8)
    return class_grid


def aggregate_p80_by_alert_region(value_native: np.ndarray, alert_region_grid: np.ndarray,
                                   dominant_climate_mapping: dict, indicator: str) -> np.ndarray:
    """
    Pour chaque region d'alerte, calcule le P80 des pixels (deja masques
    foret en amont -- les pixels non-forestiers sont NaN et exclus
    naturellement par nanpercentile), classe cette valeur unique selon les
    seuils de la region CLIMATIQUE DOMINANTE de cette region d'alerte, et
    peint TOUT le contour de la region d'alerte avec cette classe unique
    -- produit un raster a blocs pleins (une couleur par region d'alerte),
    pas une classification pixel par pixel.

    alert_region_grid : codes region d'alerte (0 = hors de toute region)
    dominant_climate_mapping : {str(alert_region_id): code_region_climatique}
    """
    if indicator not in THRESHOLDS:
        raise ValueError(f"Pas de seuils definis pour l'indicateur '{indicator}'.")

    class_grid = np.zeros(value_native.shape, dtype=np.uint8)
    unique_alert_ids = np.unique(alert_region_grid)
    unique_alert_ids = unique_alert_ids[unique_alert_ids != 0]

    for alert_id in unique_alert_ids:
        mask = alert_region_grid == alert_id
        pixel_values = value_native[mask]
        if np.all(np.isnan(pixel_values)):
            continue  # region entierement hors foret (ou hors donnees valides) -- reste a 0/transparent

        climate_code = dominant_climate_mapping.get(str(int(alert_id)))
        thresholds = THRESHOLDS[indicator].get(climate_code) if climate_code else None
        if thresholds is None:
            continue  # pas de region climatique dominante connue, ou seuils manquants pour cette region+indicateur (cf. limite ISI/Alpes)

        p80_value = np.nanpercentile(pixel_values, 80)
        low_max, mod_max, high_max, vhigh_max = thresholds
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
        class_grid[mask] = region_class

    return class_grid


def aggregate_p80_by_alert_region_dict(value_native: np.ndarray, alert_region_grid: np.ndarray,
                                        dominant_climate_mapping: dict, indicator: str) -> dict:
    """
    Version "dictionnaire" de aggregate_p80_by_alert_region -- au lieu de
    peindre une grille (pour un rendu raster), retourne directement
    {region_id: {"p80": valeur, "class": 1-5}} par region d'alerte --
    exactement ce qu'il faut pour un rendu VECTORIEL (chaque polygone
    GeoJSON colore/etiquete individuellement cote JS), plutot qu'un PNG
    rasterise (bords en escalier le long des frontieres administratives).
    """
    if indicator not in THRESHOLDS:
        raise ValueError(f"Pas de seuils definis pour l'indicateur '{indicator}'.")

    result = {}
    unique_alert_ids = np.unique(alert_region_grid)
    unique_alert_ids = unique_alert_ids[unique_alert_ids != 0]

    for alert_id in unique_alert_ids:
        mask = alert_region_grid == alert_id
        pixel_values = value_native[mask]
        if np.all(np.isnan(pixel_values)):
            continue

        climate_code = dominant_climate_mapping.get(str(int(alert_id)))
        thresholds = THRESHOLDS[indicator].get(climate_code) if climate_code else None
        if thresholds is None:
            continue

        p80_value = float(np.nanpercentile(pixel_values, 80))
        low_max, mod_max, high_max, vhigh_max = thresholds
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
    region_grid = np.array([[1, 2, 4], [5, 6, 3]], dtype=np.uint8)
    value_grid = np.array([[1.0, 5.0, 2.0], [10.0, 20.0, 0.5]], dtype=np.float32)

    result = classify_by_region(value_grid, region_grid, "fwi_max")
    print("Region grid:\n", region_grid)
    print("Value grid (FWI):\n", value_grid)
    print("Classes resultantes:\n", result)

    print("\n--- Test probabilite de depassement (Solution A) ---")
    # 5 membres, meme grille 2x3. Jura (region 1) : controle=1.0 (classe 1,
    # seuil suivant = 2). Deux membres depassent 2 (3.0 et 2.5).
    members = np.array([
        [[0.5, 0, 0], [0, 0, 0]],
        [[3.0, 0, 0], [0, 0, 0]],
        [[1.0, 0, 0], [0, 0, 0]],
        [[2.5, 0, 0], [0, 0, 0]],
        [[0.8, 0, 0], [0, 0, 0]],
    ], dtype=np.float32)
    prob = compute_exceedance_probability(value_grid, members, region_grid, "fwi_max")
    print(f"Probabilite Jura (attendu 2/5=0.4) : {prob[0,0]}")