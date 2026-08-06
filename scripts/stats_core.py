"""
Calcul vectorise des stats VHI par region x type de foret.

Difference cle vs la version precedente : au lieu d'une boucle Python sur
chaque region a l'interieur de chaque bloc (O(n_blocs x n_regions), tres
couteux), on lit le raster region_id.tif (precalcule une fois par
build_region_raster.py) et on fait un seul bincount vectorise par bloc sur
une cle combinee (region, type_foret). Un ordre de grandeur plus rapide,
important pour pouvoir tourner sur plusieurs dates dans le backfill selectif.
"""

import numpy as np
import rasterio
from rasterio.windows import Window

MIXITY_PATH = "data/raw/waldmischungsgrad.tif"
REGION_RASTER_PATH = "data/processed/region_id.tif"

# 0=global(tous pixels valides), 1=feuillus, 2=resineux, 3=mixte
FOREST_TYPE_LABELS = ["feuillus", "resineux", "mixte"]


def _forest_type_index(mix_block: np.ndarray) -> np.ndarray:
    """Retourne un array d'index 0/1/2 (feuillus/resineux/mixte) par pixel."""
    idx = np.full(mix_block.shape, 2, dtype=np.uint8)  # defaut: mixte
    idx[mix_block > 75] = 0  # feuillus
    idx[mix_block < 25] = 1  # resineux
    return idx


def compute_region_foresttype_stats(vhi_path: str, max_region_id: int = 100) -> dict:
    """Calcule, pour chaque region d'alerte, la moyenne VHI globale et par
    type de foret (feuillus/resineux/mixte), ainsi que les comptes de
    pixels. Retourne un dict {region_id_str: {...}}."""

    with rasterio.open(MIXITY_PATH) as mix_src, \
         rasterio.open(REGION_RASTER_PATH) as reg_src, \
         rasterio.open(vhi_path) as vhi_src:

        col_offset = int(round((mix_src.bounds.left - vhi_src.bounds.left) / vhi_src.res[0]))
        row_offset = int(round((vhi_src.bounds.top - mix_src.bounds.top) / vhi_src.res[1]))

        mix_nodata = mix_src.nodata
        vhi_nodata = vhi_src.nodata

        n_region_bins = max_region_id + 1
        n_type_bins = len(FOREST_TYPE_LABELS)

        # accumulateurs : somme VHI et compte, par (region, type)
        sum_vhi = np.zeros((n_region_bins, n_type_bins), dtype=np.float64)
        count = np.zeros((n_region_bins, n_type_bins), dtype=np.int64)

        n_blocks = 0
        for _, window in mix_src.block_windows(1):
            n_blocks += 1

            mix_block = mix_src.read(1, window=window)
            reg_block = reg_src.read(1, window=window)

            vhi_window = Window(
                col_off=window.col_off + col_offset,
                row_off=window.row_off + row_offset,
                width=window.width,
                height=window.height,
            )
            vhi_block = vhi_src.read(1, window=vhi_window)

            valid = (mix_block != mix_nodata) & (vhi_block != vhi_nodata) & (reg_block != 0) \
                & (vhi_block <= 100)  # exclut les pixels hors echelle (bruit/artefact, cf. controle qualite)
            if not valid.any():
                continue

            mix_v = mix_block[valid]
            reg_v = reg_block[valid].astype(np.int64)
            vhi_v = vhi_block[valid].astype(np.float64)
            type_v = _forest_type_index(mix_v).astype(np.int64)

            flat_key = reg_v * n_type_bins + type_v
            sum_bin = np.bincount(flat_key, weights=vhi_v, minlength=n_region_bins * n_type_bins)
            cnt_bin = np.bincount(flat_key, minlength=n_region_bins * n_type_bins)

            sum_vhi += sum_bin.reshape(n_region_bins, n_type_bins)
            count += cnt_bin.reshape(n_region_bins, n_type_bins)

    # Construction du dict de sortie
    results = {}
    present_regions = np.where(count.sum(axis=1) > 0)[0]
    for reg_id in present_regions:
        entry = {}
        total_sum = sum_vhi[reg_id].sum()
        total_count = count[reg_id].sum()
        entry["mean_vhi_global"] = float(total_sum / total_count) if total_count else None
        entry["pixel_count_global"] = int(total_count)

        for i, label in enumerate(FOREST_TYPE_LABELS):
            c = count[reg_id, i]
            entry[f"mean_vhi_{label}"] = float(sum_vhi[reg_id, i] / c) if c else None
            entry[f"pixel_count_{label}"] = int(c)

        results[str(reg_id)] = entry

    return results