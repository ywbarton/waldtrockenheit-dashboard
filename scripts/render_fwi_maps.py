"""
Convertit chaque GeoTIFF produit par compute_fwi_national.py en :
- une image PNG coloree (fond transparent sur les pixels NaN), utilisable
  comme calque superpose sur une carte Leaflet (L.imageOverlay) ;
- un fichier JSON associe : bornes geographiques (WGS84, pour positionner
  l'image), min/max (pour la legende), et les valeurs brutes par pixel
  (pour afficher la vraie valeur au survol -- une image ne suffit pas
  pour ca, la couleur seule ne permet pas de retrouver la valeur exacte).

Palette de couleurs par indicateur :
- FWI/ISI/FFMC/DC/DMC/BUI : degrade vert -> jaune -> orange -> rouge
  (danger croissant), coherent avec les autres pages du dashboard.
- Temperature : degrade bleu -> jaune -> rouge (froid -> chaud).
- Humidite relative : degrade rouge -> jaune -> bleu (sec -> humide --
  INVERSE des autres, une RH basse est le signal de danger).
- Vent : degrade blanc -> bleu fonce (calme -> fort).
- Precipitations : degrade blanc -> bleu fonce (sec -> pluvieux).

Installation :
    pip install pillow numpy rasterio pyproj
"""

import json
import shutil
import struct
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.warp import Resampling, calculate_default_transform, reproject

from regrid_icon import CH_BOUNDS_LV95
from classify_fwi_regions import (classify_indicator, aggregate_p80_by_alert_region_dict, OFFICIAL_LEVEL_NAMES,
                                    OFFICIAL_LEVEL_COLORS, THRESHOLDS as REGION_THRESHOLDS)
from classify_weather import classify_weather, WEATHER_CLASSIFICATIONS
from compute_fwi_national import sanitize_for_json

INPUT_DIR = Path("data/fwi_intermediate")
OUTPUT_DIR = Path("public/data/processed/fwi")

# (nom_cle, min_theorique, max_theorique, palette, inverse)
# min/max "theoriques" -- pas le min/max reel du jour -- pour que la
# legende reste comparable d'un jour a l'autre (une echelle qui change
# selon les valeurs du jour serait trompeuse pour comparer J1 vs J3).
INDICATOR_CONFIG = {
    "fwi_max": {"vmin": 0, "vmax": 30, "palette": "danger", "unit": ""},
    "isi_max": {"vmin": 0, "vmax": 20, "palette": "danger", "unit": ""},
    "ffmc_max": {"vmin": 60, "vmax": 100, "palette": "danger", "unit": ""},
    "dc": {"vmin": 0, "vmax": 800, "palette": "danger", "unit": ""},
    "dmc": {"vmin": 0, "vmax": 100, "palette": "danger", "unit": ""},
    "bui": {"vmin": 0, "vmax": 100, "palette": "danger", "unit": ""},
    "temp_max": {"vmin": -5, "vmax": 35, "palette": "temp", "unit": "°C"},
    "rh_min": {"vmin": 10, "vmax": 100, "palette": "humidity", "unit": "%"},
    "wind_max": {"vmin": 0, "vmax": 60, "palette": "wind", "unit": "km/h"},
    "precip_sum": {"vmin": 0, "vmax": 30, "palette": "precip", "unit": "mm"},
}

# Indicateurs ayant une grille "heure du pic" associee (pas de couleur a
# generer pour celle-ci, juste ses valeurs brutes pour le tooltip --
# DC/DMC/BUI/precip_sum n'en ont pas, cf. discussion sur l'agregation).
HOUR_COMPANION = {
    "ffmc_max": "ffmc_max_hour", "isi_max": "isi_max_hour", "fwi_max": "fwi_max_hour",
    "temp_max": "temp_max_hour", "rh_min": "rh_min_hour", "wind_max": "wind_max_hour",
}

# Points de controle des degrades (position 0-1, couleur RGB)
PALETTES = {
    "danger": [(0.0, (46, 139, 87)), (0.4, (240, 200, 40)), (0.7, (230, 126, 34)), (1.0, (200, 40, 30))],
    "temp": [(0.0, (49, 111, 145)), (0.5, (240, 200, 40)), (1.0, (192, 83, 44))],
    "humidity": [(0.0, (192, 83, 44)), (0.5, (240, 200, 40)), (1.0, (49, 111, 145))],  # inverse : sec=rouge
    "wind": [(0.0, (245, 245, 245)), (1.0, (30, 60, 120))],
    "precip": [(0.0, (245, 245, 245)), (1.0, (20, 50, 130))],
}


def reproject_to_webmercator(tif_path: Path):
    """
    Reprojette un raster LV95 (EPSG:2056) en Web Mercator (EPSG:3857)
    avant affichage. INDISPENSABLE : un rectangle en LV95 n'est PAS un
    rectangle exact en lat/lon (cisaillement du a la convergence des
    meridiens) -- L.imageOverlay de Leaflet suppose une image parfaitement
    rectangulaire en Web Mercator (correspondance exacte avec un
    rectangle lat/lon, par construction de cette projection). Sans cette
    etape, l'image affichee est visiblement decalee pres des bords du
    domaine.

    Retourne (tableau reprojete, bounds WGS84 {southWest, northEast}).
    """
    with rasterio.open(tif_path) as src:
        src_crs, src_bounds = src.crs, src.bounds
        dst_width, dst_height = src.width, src.height

        # dst_transform CONSTRUIT MANUELLEMENT a partir d'une conversion
        # DIRECTE des 4 coins LV95 -- cf. reproject_array_to_webmercator
        # pour le detail complet du raisonnement (l'image et ses limites
        # declarees doivent deriver de la MEME geometrie, sinon l'image
        # entiere est etiree/comprimee de facon incoherente -- cause
        # confirmee d'un decalage variable selon la position).
        to_3857 = Transformer.from_crs(src_crs, "EPSG:3857", always_xy=True)
        merc_left, merc_bottom = to_3857.transform(src_bounds.left, src_bounds.bottom)
        merc_right, merc_top = to_3857.transform(src_bounds.right, src_bounds.top)
        dst_transform = rasterio.transform.from_bounds(merc_left, merc_bottom, merc_right, merc_top, dst_width, dst_height)

        dst_array = np.full((dst_height, dst_width), np.nan, dtype=np.float32)
        # src_nodata adapte au type source -- un raster entier (ex.
        # fwi_region_id.tif, uint8) ne peut pas utiliser NaN comme valeur
        # NoData (leve une ValueError), contrairement aux rasters flottants
        # (indices FWI) ou NaN represente directement les pixels invalides.
        src_nodata = np.nan if np.issubdtype(src.dtypes[0], np.floating) else src.nodata
        reproject(
            source=rasterio.band(src, 1),
            destination=dst_array,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=dst_transform,
            dst_crs="EPSG:3857",
            src_nodata=src_nodata,
            dst_nodata=np.nan,
            resampling=Resampling.nearest,
        )

    transformer = Transformer.from_crs(src_crs, "EPSG:4326", always_xy=True)
    lon_w, lat_s = transformer.transform(src_bounds.left, src_bounds.bottom)
    lon_e, lat_n = transformer.transform(src_bounds.right, src_bounds.top)
    bounds_wgs84 = {"southWest": [lat_s, lon_w], "northEast": [lat_n, lon_e]}

    return dst_array, bounds_wgs84


def interpolate_color(value_norm: np.ndarray, palette_key: str) -> np.ndarray:
    """Interpole une couleur RGB pour chaque valeur normalisee (0-1),
    selon les points de controle de la palette. Retourne un tableau
    (H, W, 3) uint8."""
    stops = PALETTES[palette_key]
    positions = np.array([s[0] for s in stops])
    colors = np.array([s[1] for s in stops])  # (n_stops, 3)

    value_norm_clipped = np.clip(value_norm, 0, 1)
    rgb = np.zeros((*value_norm.shape, 3), dtype=np.uint8)
    for channel in range(3):
        rgb[..., channel] = np.interp(value_norm_clipped, positions, colors[:, channel])
    return rgb


def render_discrete_classes_with_colors(class_grid: np.ndarray, colors: list, out_png: Path):
    """Version generique de render_discrete_weather -- accepte une liste
    de couleurs explicite plutot qu'une entree WEATHER_CLASSIFICATIONS,
    necessaire pour l'IQR (bornes calculees dynamiquement par rendu, pas
    une classification fixe predefinie)."""
    rgba = np.zeros((*class_grid.shape, 4), dtype=np.uint8)
    for level, color_hex in enumerate(colors, start=1):
        r, g, b = int(color_hex[1:3], 16), int(color_hex[3:5], 16), int(color_hex[5:7], 16)
        mask = class_grid == level
        rgba[mask] = [r, g, b, 200]
    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, mode="RGBA").save(out_png)


def render_discrete_weather(class_grid: np.ndarray, indicator: str, out_png: Path):
    """Rendu categoriel pour un parametre meteo (nombre de classes variable
    selon l'indicateur, cf. classify_weather.py), transparent sur 0 (NaN)."""
    render_discrete_classes_with_colors(class_grid, WEATHER_CLASSIFICATIONS[indicator]["colors"], out_png)


# Palette Viridis (6 points, echantillonnage standard) -- perceptuellement
# uniforme, lisible en niveaux de gris, convention frequente pour une
# grandeur continue sans notion de "danger" associee (contrairement aux 5
# degres officiels rouge/vert utilises pour le FWI).
VIRIDIS_6 = ["#440154", "#414487", "#2a788e", "#22a884", "#7ad151", "#fde725"]


def classify_into_n_bins(data: np.ndarray, n_bins: int, max_val: float) -> np.ndarray:
    """Classification en n_bins classes EGALES entre 0 et max_val --
    utilisee pour l'IQR, dont l'echelle varie d'un jour a l'autre (pas de
    seuils universels comme pour les autres parametres meteo). Retourne
    un tableau uint8, 0 = NaN/invalide, 1..n_bins sinon."""
    valid = np.isfinite(data)
    class_grid = np.zeros(data.shape, dtype=np.uint8)
    if max_val <= 0 or not np.isfinite(max_val):
        return class_grid  # tout a 0/transparent -- pas de plage valide a classifier (ex. IQR nul partout)
    bin_width = max_val / n_bins
    with np.errstate(invalid="ignore"):
        indices = np.clip((data / bin_width).astype(np.int32), 0, n_bins - 1) + 1
    class_grid[valid] = indices[valid]
    return class_grid


def render_discrete_classes(class_grid: np.ndarray, out_png: Path):
    """Rendu categoriel (5 classes de danger officielles), transparent
    sur 0 (non classifiable -- hors Suisse, region inconnue, ou seuils
    manquants pour cette region+indicateur)."""
    rgba = np.zeros((*class_grid.shape, 4), dtype=np.uint8)
    for level, color_hex in OFFICIAL_LEVEL_COLORS.items():
        r, g, b = int(color_hex[1:3], 16), int(color_hex[3:5], 16), int(color_hex[5:7], 16)
        mask = class_grid == level
        rgba[mask] = [r, g, b, 200]
    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, mode="RGBA").save(out_png)


def render_indicator(data: np.ndarray, config: dict, out_png: Path):
    """Genere l'image PNG coloree (RGBA, transparent sur NaN) a partir
    d'un tableau deja reprojete en Web Mercator."""
    valid_mask = np.isfinite(data)
    value_range = config["vmax"] - config["vmin"]
    if value_range == 0:
        # Cas limite reel (pas juste theorique) : par exemple un jour
        # totalement sec, ou l'IQR de precipitation vaut 0 partout (tous
        # les membres d'ensemble s'accordent) -- vmax==vmin, la division
        # normale donnerait 0/0=NaN partout. Valeur normalisee uniforme
        # (0.0, couleur du bas de la palette) plutot qu'un calcul indefini.
        value_norm = np.zeros_like(data)
    else:
        # np.errstate supprime l'avertissement -- attendu et sans
        # consequence, les positions NaN de `data` sont de toute facon
        # remplacees juste apres (np.where) et masquees par alpha=0.
        with np.errstate(invalid="ignore"):
            value_norm = (data - config["vmin"]) / value_range
    value_norm = np.where(valid_mask, value_norm, 0.0)  # valeur factice sur NaN, masquee par alpha=0 de toute facon
    rgb = interpolate_color(value_norm, config["palette"])

    alpha = np.where(valid_mask, 200, 0).astype(np.uint8)  # 200/255 : legere transparence meme sur donnees valides
    rgba = np.dstack([rgb, alpha])

    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, mode="RGBA").save(out_png)


GRID_MAGIC = b"GRD1"


def export_raw_values(data: np.ndarray, out_path: Path, decimals: int = 1):
    """Exporte les valeurs brutes par pixel -- necessaire pour afficher la
    vraie valeur au survol (la couleur seule ne permet pas de la retrouver a
    partir d'une image). Prend le tableau DEJA reprojete en Web Mercator, pour
    garantir un alignement pixel a pixel exact avec l'image PNG affichee.

    FORMAT BINAIRE COMPACT (.bin), a la place de l'ancien JSON : un JSON de
    221x350 valeurs pesait ~390 Ko (chaque valeur ou "null" ecrite en texte),
    contre ~155 Ko ici, et il y en a plus de 200 dans chaque deploiement Vercel
    (limite Hobby de 10 Go de "Deployment Storage", depassee).

    Structure (little-endian) :
      octets 0-3  : magic "GRD1"
      octets 4-5  : hauteur (uint16)
      octets 6-7  : largeur (uint16)
      octets 8-11 : echelle (float32) -- valeur reelle = entier / echelle
      octets 12.. : hauteur*largeur entiers int16, ligne par ligne ; -32768 = pas
                    de donnee (NaN)
    L'echelle part de 10**decimals ; si une valeur ne tient pas dans un int16
    (|valeur|*echelle > 32767), l'echelle est reduite d'un facteur 10 jusqu'a ce
    que ca tienne -- precision reduite plutot que debordement. Le decodeur JS
    (decodeValuesGrid dans fwi_national.html) lit l'echelle dans l'en-tete.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    height, width = data.shape
    valid = np.isfinite(data)
    scale = 10 ** decimals
    if valid.any():
        max_abs = float(np.abs(data[valid]).max())
        while scale > 1 and max_abs * scale > 32767:
            scale //= 10
    scaled = np.full(data.shape, -32768, dtype=np.int32)
    scaled[valid] = np.clip(np.round(data[valid] * scale), -32767, 32767).astype(np.int32)
    with open(out_path, "wb") as f:
        f.write(GRID_MAGIC + struct.pack("<HHf", height, width, float(scale)))
        f.write(scaled.astype("<i2").tobytes())
    # Supprime l'ancien fichier JSON du meme nom : sinon il resterait dans
    # public/ (donc dans chaque deploiement) alors qu'aucun code ne le lit plus.
    legacy_json = out_path.with_suffix(".json")
    if legacy_json.exists():
        legacy_json.unlink()


def reproject_array_to_webmercator(array: np.ndarray, reference_tif_path: Path, nodata_value):
    """
    Comme reproject_to_webmercator, mais reprojette un tableau DEJA EN
    MEMOIRE (par ex. apres masquage/classification en LV95 natif) plutot
    que de relire un fichier -- necessaire pour l'architecture
    "combiner en natif, reprojeter une seule fois a la fin" (cf. commentaire
    dans main()). Le fichier de reference sert uniquement a recuperer le
    CRS/transform source, PAS les donnees elles-memes.

    dst_width/dst_height FORCES a la taille de la grille source (PAS la
    taille par defaut choisie automatiquement par calculate_default_transform).

    dst_transform CONSTRUIT MANUELLEMENT a partir d'une conversion
    DIRECTE des 4 coins LV95 natifs (PAS calculate_default_transform,
    qui echantillonne toute la frontiere en interne pour tenir compte de
    sa courbure sous la reprojection -- une transformation legerement
    DIFFERENTE de celle utilisee pour bounds_wgs84 ci-dessous). Sans
    cette coherence, l'IMAGE elle-meme etait reprojetee selon UNE
    geometrie (GDAL), mais Leaflet recevait des limites de placement
    calculees selon une AUTRE geometrie (conversion directe) -- deux
    references DIFFERENTES pour la MEME image, ce qui etirait/comprimait
    l'image entiere de facon incoherente et produisait un decalage qui
    VARIAIT selon la position (pire au nord ou au sud selon les cas) --
    confirme en pratique. Construire dst_transform ICI a partir de la
    MEME conversion directe que bounds_wgs84 elimine cette incoherence
    par construction : l'image et ses limites declarees proviennent
    desormais TOUJOURS de la meme geometrie.
    """
    with rasterio.open(reference_tif_path) as src:
        src_transform, src_crs, src_bounds = src.transform, src.crs, src.bounds
        dst_width, dst_height = src.width, src.height

    # Conversion DIRECTE des 4 coins LV95 -> Web Mercator (pour la
    # reprojection elle-meme) ET -> WGS84 (pour bounds_wgs84, ce que
    # Leaflet utilise pour placer l'image) -- LA MEME transformation de
    # base (les 4 coins LV95 natifs) alimente les deux, garantissant leur
    # coherence par construction.
    to_3857 = Transformer.from_crs(src_crs, "EPSG:3857", always_xy=True)
    merc_left, merc_bottom = to_3857.transform(src_bounds.left, src_bounds.bottom)
    merc_right, merc_top = to_3857.transform(src_bounds.right, src_bounds.top)
    dst_transform = rasterio.transform.from_bounds(merc_left, merc_bottom, merc_right, merc_top, dst_width, dst_height)

    dst_array = np.full((dst_height, dst_width), np.nan, dtype=np.float32)
    reproject(
        source=array.astype(np.float32),
        destination=dst_array,
        src_transform=src_transform,
        src_crs=src_crs,
        dst_transform=dst_transform,
        dst_crs="EPSG:3857",
        src_nodata=nodata_value,
        dst_nodata=np.nan,
        resampling=Resampling.nearest,
    )

    to_4326 = Transformer.from_crs(src_crs, "EPSG:4326", always_xy=True)
    lon_w, lat_s = to_4326.transform(src_bounds.left, src_bounds.bottom)
    lon_e, lat_n = to_4326.transform(src_bounds.right, src_bounds.top)
    bounds_wgs84 = {"southWest": [lat_s, lon_w], "northEast": [lat_n, lon_e]}

    return dst_array, bounds_wgs84


def load_raster_native(tif_path: Path) -> np.ndarray:
    """Charge un raster tel quel (espace natif LV95, PAS de reprojection)
    -- NaN pour les pixels NoData, quel que soit le type source."""
    with rasterio.open(tif_path) as src:
        data = src.read(1).astype(np.float32)
        if src.nodata is not None:
            data = np.where(data == src.nodata, np.nan, data)
    return data


def main():
    metadata_path = INPUT_DIR / "run_metadata.json"
    run_date, run_datetime_utc, day_sources = None, None, {}
    if metadata_path.exists():
        with open(metadata_path) as f:
            metadata = json.load(f)
        run_date = metadata.get("today")
        run_datetime_utc = metadata.get("run_datetime_utc")
        day_sources = metadata.get("day_sources", {})
    else:
        print(f"ATTENTION : {metadata_path} introuvable -- pas de date de run disponible pour le manifeste.")

    manifest = {"bounds": None, "run_date": run_date, "run_datetime_utc": run_datetime_utc,
                "day_sources": day_sources, "days": {}}

    # IMPORTANT -- masque foret et classification par region se font ICI,
    # en espace natif LV95 (PAS apres reprojection Web Mercator). Deux
    # rasters reprojetes INDEPENDAMMENT (ex. region catégorielle +
    # valeur continue) peuvent legerement se desaligner aux FRONTIERES
    # entre zones (chaque reproject() recalcule sa propre grille de
    # sortie Web Mercator, un rééchantillonnage independant peut choisir
    # un pixel source different de part et d'autre d'une meme frontiere
    # selon le raster) -- observe empiriquement (pixel isole mal classe
    # pile a la frontiere Nordalpen/Zentralalpen, secteur Pilatus).
    # En combinant TOUT en LV95 natif (grille commune garantie identique
    # pixel a pixel, meme grille source pour region/masque/valeur) puis en
    # reprojetant UNE SEULE FOIS le resultat deja combine, ce risque
    # disparait par construction.
    forest_mask_tif = INPUT_DIR / "forest_mask.tif"
    forest_mask_native = None
    if forest_mask_tif.exists():
        print("Chargement du masque foret (applique par defaut a tous les indicateurs)...")
        forest_mask_native = load_raster_native(forest_mask_tif)
    else:
        print(f"Pas de masque foret trouve ({forest_mask_tif}) -- aucun masquage applique. Lance build_forest_mask.py pour l'activer.")

    country_mask_tif = INPUT_DIR / "country_mask.tif"
    country_mask_native = None
    if country_mask_tif.exists():
        print("Chargement du masque national (Suisse + Liechtenstein)...")
        country_mask_native = load_raster_native(country_mask_tif)
    else:
        print(f"Pas de masque national trouve ({country_mask_tif}) -- pixels hors Suisse/Liechtenstein non masques. "
              f"Lance build_country_mask.py pour l'activer.")

    # Export du masque COMBINE (foret ET interieur du pays) pour le
    # PROTOTYPE graphique par pixel -- permet au frontend de limiter le
    # survol/clic aux seuls pixels valides (foret suisse/liechtensteinoise),
    # avec recherche du pixel valide le plus proche sinon (evite de
    # "snapper" en zone non forestiere, hors Suisse, ou en haute montagne
    # sans donnee, demande explicitement).
    if forest_mask_native is not None and country_mask_native is not None:
        if forest_mask_native.shape == country_mask_native.shape:
            snap_mask = ((forest_mask_native > 0) & (country_mask_native > 0)).astype(int)
            snap_mask_path = Path("public/data/processed/fwi/pixel_snap_mask.json")
            snap_mask_path.parent.mkdir(parents=True, exist_ok=True)
            with open(snap_mask_path, "w") as f:
                json.dump(snap_mask.flatten().tolist(), f)
            print(f"  Export prototype pixel (masque de snapping foret+pays) : {snap_mask_path}")
        else:
            print(f"  ATTENTION : shapes different entre masque foret {forest_mask_native.shape} et masque "
                  f"national {country_mask_native.shape} -- masque de snapping non exporte.")

    manifest["region_values"] = None  # conserve la cle pour compatibilite frontend -- plus de raster de regions climatiques (seuils nationaux uniques desormais, cf. classify_fwi_regions.py)

    # Regions d'alerte -- necessaire pour l'agregation P80 (carte 2 des
    # indices FWI). Plus besoin de la correspondance region climatique
    # dominante (dominant_climate_mapping) -- seuils nationaux uniques,
    # le meme seuil s'applique a toutes les regions d'alerte.
    alert_region_tif = INPUT_DIR / "alert_region_id.tif"
    alert_region_grid_native = None
    alert_region_values_filename = None
    if alert_region_tif.exists():
        print("Chargement des regions d'alerte...")
        alert_region_grid_native = np.round(load_raster_native(alert_region_tif))
        # Export reprojete -- necessaire pour savoir sur QUELLE region
        # d'alerte l'utilisateur a clique sur les cartes raster
        # (controle/moyenne/max), afin de faire defiler vers le
        # graphique et y selectionner automatiquement la bonne region.
        alert_region_3857, _ = reproject_array_to_webmercator(alert_region_grid_native, alert_region_tif, 0)
        alert_region_json = OUTPUT_DIR / "alert_region_values.bin"
        export_raw_values(alert_region_3857, alert_region_json, decimals=0)
        alert_region_values_filename = alert_region_json.name
    else:
        print(f"Pas de regions d'alerte trouvees ({alert_region_tif}) -- "
              f"la carte agregee P80 ne sera pas generee (lance build_alert_region_mapping.py pour l'activer).")
    manifest["alert_region_values"] = alert_region_values_filename

    tif_files = sorted(INPUT_DIR.glob("*.tif"))
    if not tif_files:
        print(f"Aucun fichier .tif trouve dans {INPUT_DIR}/ -- lance d'abord compute_fwi_national.py")
        return

    for tif_path in tif_files:
        # Nom de fichier attendu : <indicateur>_J<jour>.tif
        stem = tif_path.stem
        try:
            indicator, day_part = stem.rsplit("_J", 1)
            day = int(day_part)
        except ValueError:
            print(f"Nom de fichier inattendu, ignore : {tif_path.name}")
            continue

        if indicator not in INDICATOR_CONFIG:
            continue  # ignore les grilles "_hour" (traitees a part ci-dessous, en compagnon de leur indicateur principal)

        config = INDICATOR_CONFIG[indicator]
        png_path = OUTPUT_DIR / f"{indicator}_J{day}.png"
        json_path = OUTPUT_DIR / f"{indicator}_J{day}_values.bin"

        print(f"Rendu {indicator} J{day}...")
        data_native = load_raster_native(tif_path)

        if forest_mask_native is not None:
            if forest_mask_native.shape == data_native.shape:
                data_native = np.where(forest_mask_native > 0, data_native, np.nan)
            else:
                print(f"  ATTENTION : shape masque foret {forest_mask_native.shape} != shape indicateur "
                      f"{data_native.shape} -- masquage ignore pour {indicator} J{day}.")
        if country_mask_native is not None:
            if country_mask_native.shape == data_native.shape:
                data_native = np.where(country_mask_native > 0, data_native, np.nan)
            else:
                print(f"  ATTENTION : shape masque national {country_mask_native.shape} != shape indicateur "
                      f"{data_native.shape} -- masquage ignore pour {indicator} J{day}.")

        # Reprojection de la valeur continue -- TOUJOURS necessaire (tooltip),
        # et reutilisee pour le rendu si l'indicateur reste en degrade continu
        # (evite de reprojeter deux fois la meme donnee).
        values_3857, bounds_wgs84 = reproject_array_to_webmercator(data_native, tif_path, np.nan)
        if manifest["bounds"] is None:
            manifest["bounds"] = bounds_wgs84  # identique pour tous (meme emprise/grille source)

        is_fwi_index = indicator in REGION_THRESHOLDS  # les 6 indices FWI ont un seuil national -- pas les 4 params meteo
        is_weather_index = indicator in WEATHER_CLASSIFICATIONS
        used_discrete = is_fwi_index  # seuil national unique -- plus besoin d'une grille de regions pour classifier, toujours possible des que l'indicateur en a un
        classification_type = None  # None = degrade continu ; "danger_levels" ou "weather_bins" sinon -- cf. commentaire plus bas sur pourquoi un simple booleen ne suffit pas

        if used_discrete:
            # Classification directe -- seuil national unique, pas besoin
            # d'une grille de regions pour savoir quel seuil appliquer.
            class_grid_native = classify_indicator(data_native, indicator).astype(np.float32)
            class_grid_3857, _ = reproject_array_to_webmercator(class_grid_native, tif_path, 0)
            class_grid_3857 = np.nan_to_num(class_grid_3857, nan=0.0)  # bords non classifiables -> 0 (transparent), evite un cast NaN->uint8 indefini
            render_discrete_classes(np.round(class_grid_3857).astype(np.uint8), png_path)
            classification_type = "danger_levels"
        elif is_weather_index:
            # Classification EN NATIF (meme principe -- pas de risque de
            # desalignement entre deux reprojections independantes).
            # Seuils UNIVERSELS (pas regionaux) -- cf. classify_weather.py.
            weather_class_native = classify_weather(data_native, indicator).astype(np.float32)
            weather_class_3857, _ = reproject_array_to_webmercator(weather_class_native, tif_path, 0)
            weather_class_3857 = np.nan_to_num(weather_class_3857, nan=0.0)
            render_discrete_weather(np.round(weather_class_3857).astype(np.uint8), indicator, png_path)
            used_discrete = True
            # IMPORTANT : un simple booleen "discrete" ne suffirait pas ici
            # -- la page devrait savoir QUEL schema de legende afficher
            # (les 5 degres de danger officiels a couleurs fixes, ou les
            # tranches meteo a nombre VARIABLE de classes et couleurs
            # propres a chaque parametre, cf. classify_weather.py). Sans
            # cette distinction explicite, la page tenterait a tort
            # d'afficher la legende danger (5 niveaux) pour une carte
            # meteo, qui n'a rien a voir.
            classification_type = "weather_bins"
        else:
            render_indicator(values_3857, config, png_path)

        export_raw_values(values_3857, json_path)

        # --- Carte 2 -----------------------------------------------------
        # Indices FWI (6) -> agregation P80 par region d'alerte, classee
        # selon le seuil NATIONAL UNIQUE de l'indicateur (rendu en blocs
        # pleins, une couleur par region d'alerte -- pas un raster pixel
        # par pixel). Parametres meteo (4) -> IQR (incertitude, remplace
        # le STD utilise precedemment).
        cards = {"aggregated": None, "mean": None, "max": None, "iqr": None}
        if is_fwi_index:
            if alert_region_grid_native is not None:
                if alert_region_grid_native.shape == data_native.shape:
                    # Export en DICTIONNAIRE (region_id -> p80+classe), pas
                    # un raster -- rendu en vrais polygones GeoJSON cote
                    # JS (contours nets des regions d'alerte), pas un PNG
                    # rasterise (bords en escalier le long des frontieres).
                    p80_dict = aggregate_p80_by_alert_region_dict(
                        data_native, alert_region_grid_native, indicator
                    )
                    p80_json = OUTPUT_DIR / f"{indicator}_aggregated_J{day}.json"
                    with open(p80_json, "w") as f:
                        json.dump(sanitize_for_json(p80_dict), f)
                    cards["aggregated"] = {"values": p80_json.name, "unit": config["unit"]}
                else:
                    print(f"  ATTENTION : shapes incompatibles pour l'agregation P80 -- "
                          f"{indicator} J{day}, carte agregee non generee.")
            else:
                print(f"  Pas de regions d'alerte/correspondance -- {indicator} J{day} : carte agregee non generee.")

            # Cartes moyenne/max d'ensemble -- classees PIXEL PAR PIXEL avec
            # les memes seuils regionaux que la carte de controle (pas
            # l'agregation par region d'alerte, differente de la carte
            # ci-dessus). La moyenne d'ensemble est plus stable que le
            # controle seul a J+2/J+3 ; le minimum a ete abandonne (peu
            # actionnable pour un outil de danger, cf. discussion).
            for card_key, suffix in [("mean", "mean"), ("max", "max")]:
                ens_tif = INPUT_DIR / f"{indicator}_{suffix}_J{day}.tif"
                if not ens_tif.exists():
                    print(f"  Pas de fichier {suffix} trouve pour {indicator} J{day} -- carte {card_key} non generee.")
                    continue
                ens_native = load_raster_native(ens_tif)
                if forest_mask_native is not None and forest_mask_native.shape == ens_native.shape:
                    ens_native = np.where(forest_mask_native > 0, ens_native, np.nan)
                if country_mask_native is not None and country_mask_native.shape == ens_native.shape:
                    ens_native = np.where(country_mask_native > 0, ens_native, np.nan)
                if is_fwi_index:
                    ens_class_native = classify_indicator(ens_native, indicator).astype(np.float32)
                    ens_class_3857, _ = reproject_array_to_webmercator(ens_class_native, ens_tif, 0)
                    ens_class_3857 = np.nan_to_num(ens_class_3857, nan=0.0)
                    ens_png = OUTPUT_DIR / f"{indicator}_{card_key}_J{day}.png"
                    render_discrete_classes(np.round(ens_class_3857).astype(np.uint8), ens_png)
                    # Valeur BRUTE (pas la classe) exportee aussi -- necessaire
                    # pour un tooltip utile (jusqu'ici, ces 2 cartes n'avaient
                    # aucune valeur consultable au survol).
                    ens_3857, _ = reproject_array_to_webmercator(ens_native, ens_tif, np.nan)
                    ens_json = OUTPUT_DIR / f"{indicator}_{card_key}_J{day}_values.bin"
                    export_raw_values(ens_3857, ens_json)
                    cards[card_key] = {"png": ens_png.name, "values": ens_json.name, "unit": config["unit"]}
                else:
                    print(f"  Pas de raster de regions -- carte {card_key} pour {indicator} J{day} non classifiee.")
        else:
            iqr_tif = INPUT_DIR / f"{indicator}_iqr_J{day}.tif"
            if iqr_tif.exists():
                iqr_native = load_raster_native(iqr_tif)
                if forest_mask_native is not None and forest_mask_native.shape == iqr_native.shape:
                    iqr_native = np.where(forest_mask_native > 0, iqr_native, np.nan)
                if country_mask_native is not None and country_mask_native.shape == iqr_native.shape:
                    iqr_native = np.where(country_mask_native > 0, iqr_native, np.nan)
                iqr_3857, _ = reproject_array_to_webmercator(iqr_native, iqr_tif, np.nan)
                iqr_png = OUTPUT_DIR / f"{indicator}_iqr_J{day}.png"
                iqr_json = OUTPUT_DIR / f"{indicator}_iqr_J{day}_values.bin"
                # Discretise en 7 classes egales, palette Viridis -- plus
                # lisible qu'un degrade continu mono-teinte (signale comme
                # difficile a lire). Bornes calculees DYNAMIQUEMENT (le
                # max d'IQR varie d'un jour a l'autre, pas d'echelle
                # universelle possible ici).
                iqr_max = float(np.nanmax(iqr_3857)) if np.isfinite(np.nanmax(iqr_3857)) else 0.0
                iqr_class_3857 = classify_into_n_bins(iqr_3857, n_bins=len(VIRIDIS_6), max_val=iqr_max)
                render_discrete_classes_with_colors(iqr_class_3857, VIRIDIS_6, iqr_png)
                export_raw_values(iqr_3857, iqr_json)
                iqr_bounds = [round(iqr_max * i / len(VIRIDIS_6), 2) for i in range(1, len(VIRIDIS_6))]
                cards["iqr"] = {"png": iqr_png.name, "values": iqr_json.name, "unit": config["unit"],
                                 "discrete_bounds": iqr_bounds, "discrete_colors": VIRIDIS_6}
            else:
                print(f"  Pas de fichier IQR trouve pour {indicator} J{day} -- carte d'incertitude non generee.")

        entry = {
            "png": png_path.name, "values": json_path.name,
            "vmin": config["vmin"], "vmax": config["vmax"], "unit": config["unit"],
            "discrete": used_discrete,
            "classification_type": classification_type,
            "cards": cards,
        }
        if classification_type == "weather_bins":
            # La page a besoin des etiquettes/couleurs pour construire sa
            # legende -- nombre de classes VARIABLE selon le parametre,
            # contrairement aux 5 degres de danger fixes (deja codes en
            # dur cote JS pour ceux-la).
            entry["weather_legend"] = {"labels": WEATHER_CLASSIFICATIONS[indicator]["labels"],
                                        "colors": WEATHER_CLASSIFICATIONS[indicator]["colors"]}

        hour_key = HOUR_COMPANION.get(indicator)
        if hour_key:
            hour_tif = INPUT_DIR / f"{hour_key}_J{day}.tif"
            if hour_tif.exists():
                hour_json = OUTPUT_DIR / f"{hour_key}_J{day}_values.bin"
                hour_data_3857, _ = reproject_to_webmercator(hour_tif)
                export_raw_values(hour_data_3857, hour_json, decimals=0)
                entry["hour_values"] = hour_json.name
            else:
                print(f"  ATTENTION : grille d'heure attendue introuvable : {hour_tif}")

        manifest["days"].setdefault(str(day), {})[indicator] = entry

    # Copie des fichiers d'evolution horaire par region -- generes par
    # compute_fwi_national.py dans INPUT_DIR (data/fwi_intermediate/),
    # mais jamais copies vers OUTPUT_DIR (le dossier reellement servi par
    # le site) -- oubli corrige ici, sinon la page les cherche a un
    # endroit ou ils n'ont jamais ete places (404 systematique).
    for day in range(4):
        for prefix in ["hourly_by_region_control", "hourly_by_region_ensemble"]:
            hourly_src = INPUT_DIR / f"{prefix}_J{day}.json"
            if hourly_src.exists():
                shutil.copy(hourly_src, OUTPUT_DIR / hourly_src.name)
                print(f"  Copie : {hourly_src.name}")
            else:
                print(f"  Pas de fichier trouve pour {prefix} J{day} ({hourly_src}) -- pas copie.")

    # Seuils eux-memes -- necessaire cote page pour dessiner les bandes de
    # fond colorees par degre de danger sur le graphique horaire.
    # Structure PLATE desormais (seuil national unique par indicateur,
    # plus de decoupage par region climatique) -- {indicateur: [seuils]}.
    with open(OUTPUT_DIR / "region_thresholds.json", "w") as f:
        json.dump(REGION_THRESHOLDS, f)
    print("  Export : region_thresholds.json")

    with open(OUTPUT_DIR / "manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"\nTermine. Fichiers dans {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()