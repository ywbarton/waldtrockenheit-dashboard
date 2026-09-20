"""
Recupere et met en cache LOCALEMENT le cycle KENDA-CH1 le plus recent,
destine a etre execute CHAQUE HEURE (cron horaire) -- PAS une fois par
jour.

Pourquoi ce script existe separement de compute_kenda_archive.py :
l'API OGD MeteoSwiss ne conserve que 24h d'historique. Essayer de
recuperer une fenetre complete de 24h EN UNE SEULE FOIS, en fin de
journee, echoue en pratique -- confirme concretement : au moment de la
requete, le point le plus ancien de la fenetre (hier midi) a deja
depasse la limite de retention. La seule approche fiable est
d'accumuler chaque cycle horaire LOCALEMENT, des sa publication, pour ne
plus jamais avoir besoin de redemander a l'API une donnee vieille de
plus d'1-2h.

Auto-reparation : a chaque execution, verifie les ~26 dernieres heures
et comble tout trou trouve dans le cache local (pas seulement l'heure
courante) -- si une execution precedente a echoue ou a ete sautee
(panne reseau, cron manque), la suivante rattrape automatiquement, tant
que l'heure manquante est encore dans la fenetre de retention de l'API.

Format du cache : un fichier .npz par heure UTC (data/kenda_cache/kenda_{YYYYMMDDHH}.npz),
contenant les grilles deja regridees (pas besoin de reregrider a la
lecture). Nettoyage automatique des fichiers plus vieux que
CACHE_RETENTION_HOURS a chaque execution.
"""

import datetime as dt
from pathlib import Path

import earthkit.data as ekd
import numpy as np

from compute_fwi_national import log, relative_humidity_from_dewpoint
from regrid_icon import build_nearest_index_mapping, regrid_values

KENDA_COLLECTION = "ogd-analysis-kenda-ch1"
CACHE_DIR = Path("data/kenda_cache")
CACHE_FILENAME_TEMPLATE = "kenda_{hour_str}.npz"

# Marge au-dela des 24h reellement utiles (fenetre midi-a-midi) -- laisse
# une heure ou deux de tampon avant de considerer un fichier comme
# definitivement inutile, sans pour autant accumuler indefiniment.
CACHE_RETENTION_HOURS = 78  # 3 jours (72h) + marge de securite de 6h -- l'ancienne valeur (30h) ne pouvait STRUCTURELLEMENT jamais fournir assez de recul pour calculer l'historique 3 jours de compute_kenda_hourly_fwi.py (HISTORY_DAYS=3, besoin de 72h), quelles que soient les conditions -- confirme en pratique (les jours les plus anciens etaient systematiquement incomplets, pas seulement lors des pannes MeteoSwiss).

# Nombre d'heures en arriere verifiees a CHAQUE execution pour combler
# d'eventuels trous -- aligne sur CACHE_RETENTION_HOURS (verifier une
# heure deja en cache coute quasiment rien, juste un test d'existence de
# fichier) : permet un vrai rattrapage apres une panne prolongee
# (week-end, serveur en maintenance), tant que la retention API le
# permet encore.
BACKFILL_LOOKBACK_HOURS = CACHE_RETENTION_HOURS


def hour_floor(t: dt.datetime) -> dt.datetime:
    return t.replace(minute=0, second=0, microsecond=0)


def cache_path_for_hour(hour: dt.datetime) -> Path:
    return CACHE_DIR / CACHE_FILENAME_TEMPLATE.format(hour_str=hour.strftime("%Y%m%d%H"))


def extract_native_1d(data_array) -> np.ndarray:
    """Extrait le tableau 1D des points natifs depuis un DataArray xarray,
    quelle que soit la presence ou non d'une dimension "temps/echeance"
    de taille 1 en tete -- observe empiriquement que ce n'est PAS toujours
    coherent avec le cas "plusieurs echeances dans une seule requete"
    (utilise ailleurs dans le projet pour les previsions), qui lui a
    toujours cette dimension. Pour une requete a UNE SEULE echeance sur
    KENDA, la forme obtenue s'est revelee differente en pratique (plantage
    sur .values[0] -- "invalid index to scalar variable", signe que la
    dimension supplementaire n'existait pas)."""
    values = data_array.values
    if values.ndim == 1:
        return values
    if values.ndim == 2 and values.shape[0] == 1:
        return values[0]
    raise ValueError(f"Forme inattendue pour un DataArray natif KENDA : {values.shape} -- "
                      f"ni 1D ni (1, n_native), verifier la structure du dataset retourne.")


def fetch_and_cache_hour(hour: dt.datetime, nearest_idx: np.ndarray) -> bool:
    """Tente de recuperer+regrider+sauvegarder le cycle KENDA pour UNE
    heure UTC precise. Retourne True si reussi, False si l'heure n'est
    pas (ou plus) disponible -- ne leve PAS d'exception pour ce cas
    attendu (heure pas encore publiee, ou deja hors retention), pour ne
    pas interrompre le rattrapage des autres heures de la boucle."""
    out_path = cache_path_for_hour(hour)
    if out_path.exists():
        return True  # deja en cache, rien a faire

    try:
        ds_t = ekd.from_source("meteoswiss-opendata", collection=KENDA_COLLECTION, variable="T_2M",
                                perturbed=False, ref_time=hour, lead_time=[dt.timedelta(hours=0)]).to_xarray(profile="grib")
        ds_td = ekd.from_source("meteoswiss-opendata", collection=KENDA_COLLECTION, variable="TD_2M",
                                 perturbed=False, ref_time=hour, lead_time=[dt.timedelta(hours=0)]).to_xarray(profile="grib")
        ds_u = ekd.from_source("meteoswiss-opendata", collection=KENDA_COLLECTION, variable="U_10M",
                                perturbed=False, ref_time=hour, lead_time=[dt.timedelta(hours=0)]).to_xarray(profile="grib")
        ds_v = ekd.from_source("meteoswiss-opendata", collection=KENDA_COLLECTION, variable="V_10M",
                                perturbed=False, ref_time=hour, lead_time=[dt.timedelta(hours=0)]).to_xarray(profile="grib")
        # Precipitation : echeance 1 UNIQUEMENT (absente a l'echeance 0,
        # cf. docstring de compute_kenda_archive.py) -- deja l'increment
        # de CETTE heure precise, pas un cumul a differencier.
        ds_p = ekd.from_source("meteoswiss-opendata", collection=KENDA_COLLECTION, variable="TOT_PREC",
                                perturbed=False, ref_time=hour, lead_time=[dt.timedelta(hours=1)]).to_xarray(profile="grib")
    except Exception as err:
        log(f"  {hour.isoformat()} : pas encore disponible ou echec ({err}) -- reessaiera a la prochaine execution.")
        return False

    var_t, var_td = list(ds_t.data_vars)[0], list(ds_td.data_vars)[0]
    var_u, var_v, var_p = list(ds_u.data_vars)[0], list(ds_v.data_vars)[0], list(ds_p.data_vars)[0]

    temp_c = regrid_values(extract_native_1d(ds_t[var_t]) - 273.15, nearest_idx)
    dewpoint_c = regrid_values(extract_native_1d(ds_td[var_td]) - 273.15, nearest_idx)
    u = regrid_values(extract_native_1d(ds_u[var_u]), nearest_idx)
    v = regrid_values(extract_native_1d(ds_v[var_v]), nearest_idx)
    precip_hourly = np.clip(regrid_values(extract_native_1d(ds_p[var_p]), nearest_idx), 0, None)

    rh = relative_humidity_from_dewpoint(temp_c, dewpoint_c)
    wind_kmh = np.sqrt(u ** 2 + v ** 2) * 3.6

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out_path, temp_c=temp_c.astype(np.float32), rh=rh.astype(np.float32),
                         wind_kmh=wind_kmh.astype(np.float32), precip_hourly=precip_hourly.astype(np.float32))
    log(f"  {hour.isoformat()} : recupere et mis en cache ({out_path.name}).")
    return True


def cleanup_old_cache(now: dt.datetime):
    """Supprime les fichiers de cache plus vieux que CACHE_RETENTION_HOURS
    -- evite une accumulation indefinie sur le disque."""
    if not CACHE_DIR.exists():
        return
    cutoff = now - dt.timedelta(hours=CACHE_RETENTION_HOURS)
    for f in CACHE_DIR.glob("kenda_*.npz"):
        try:
            hour_str = f.stem.replace("kenda_", "")
            file_hour = dt.datetime.strptime(hour_str, "%Y%m%d%H").replace(tzinfo=dt.timezone.utc)
            if file_hour < cutoff:
                f.unlink()
                log(f"  Nettoyage : {f.name} supprime (plus vieux que {CACHE_RETENTION_HOURS}h).")
        except ValueError:
            continue  # nom de fichier inattendu -- ignore plutot que planter


def main():
    try:
        log("=" * 70)
        log("CACHE HORAIRE KENDA -- demarrage")
        log("=" * 70)

        now = dt.datetime.now(dt.timezone.utc)
        current_hour = hour_floor(now)

        log("Construction du maillage cible + correspondance grille native...")
        sample_ds = ekd.from_source(
            "meteoswiss-opendata", collection=KENDA_COLLECTION, variable="T_2M",
            perturbed=False, ref_time="latest", lead_time=[dt.timedelta(hours=0)],
        ).to_xarray(profile="grib")
        nearest_idx, _, _, _, _ = build_nearest_index_mapping(
            sample_ds["latitude"].values, sample_ds["longitude"].values
        )
        log(f"  Mapping KENDA : {sample_ds.sizes.get('values', '?')} points natifs -> grille {nearest_idx.shape}")
        del sample_ds

        log(f"Verification/rattrapage des {BACKFILL_LOOKBACK_HOURS} dernieres heures...")
        n_fetched, n_already_cached = 0, 0
        for h in range(BACKFILL_LOOKBACK_HOURS):
            hour = current_hour - dt.timedelta(hours=h)
            already_there = cache_path_for_hour(hour).exists()
            success = fetch_and_cache_hour(hour, nearest_idx)
            if success and not already_there:
                n_fetched += 1
            elif already_there:
                n_already_cached += 1

        cleanup_old_cache(now)

        log(f"Termine : {n_fetched} nouvelle(s) heure(s) mise(s) en cache, "
            f"{n_already_cached} deja presente(s).")

    except Exception as err:
        log(f"ERREUR : {err}")
        raise


if __name__ == "__main__":
    main()