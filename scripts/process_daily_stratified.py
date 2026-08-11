"""
Extrait les stats feuillus/resineux/mixte pour CHAQUE jour depuis
REFERENCE_START, et les accumule dans un CSV leger.

Principe : le gros fichier (raster VHI, ~130 Mo/jour) n'est jamais
conserve -- on le telecharge, on en extrait 3 chiffres par region, on le
supprime, on passe au jour suivant. Le stockage persistant reste minuscule
(juste le CSV de sortie) ; ce qui prend du temps, c'est le telechargement
cumule (~130 Mo x nombre de jours), pas l'espace disque.

Resumable comme fetch_csv_history.py : relancable sans tout refaire.
"""

import argparse
import csv
import os
import datetime
import os
import time

import fetch_stac
import stats_core

OUTPUT_CSV = "data/processed/vhi_stratified_daily.csv"
REFERENCE_START = datetime.date(2018, 1, 1)  # aligne avec le reste du pipeline
VEGETATION_ONLY = True  # avril-octobre uniquement, coherent avec le reste
SLEEP_BETWEEN_REQUESTS = 0.5

# Arret propre AVANT la limite externe de GitHub Actions (1h30), pour ne
# jamais se faire tuer en pleine operation (finally/cleanup non garanti sur
# un kill externe) -- la reprise se fait naturellement au run suivant grace
# a l'ecriture incrementale deja en place (flush apres chaque succes).
#
# Budget PARTAGE avec les autres etapes du pipeline (voir update_pipeline.py) :
# si PIPELINE_DEADLINE_TS est fourni (lancement via l'orchestrateur), on
# respecte ce delai absolu, qui tient compte du temps deja consomme par
# fetch_csv_history.py avant nous. En lancement isolé (pas de variable
# d'environnement), on retombe sur un budget fixe raisonnable par defaut.
STANDALONE_MAX_RUNTIME_SECONDS = 75 * 60


def get_deadline_ts(t_start: float) -> float:
    shared_deadline = os.environ.get("PIPELINE_DEADLINE_TS")
    if shared_deadline:
        return float(shared_deadline)
    return t_start + STANDALONE_MAX_RUNTIME_SECONDS

FIELDNAMES = [
    "date", "region_id",
    "mean_vhi_global", "pixel_count_global",
    "mean_vhi_feuillus", "pixel_count_feuillus",
    "mean_vhi_resineux", "pixel_count_resineux",
    "mean_vhi_mixte", "pixel_count_mixte",
]


def load_existing_dates(path: str) -> set:
    dates = set()
    try:
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                dates.add(row["date"])
    except FileNotFoundError:
        pass
    return dates


def date_range(start: datetime.date, end: datetime.date):
    current = start
    while current <= end:
        if not VEGETATION_ONLY or 4 <= current.month <= 10:
            yield current
        current += datetime.timedelta(days=1)


def main():
    parser = argparse.ArgumentParser(description="Backfill quotidien VHI stratifie par type de foret.")
    parser.add_argument("--start", type=str, default=None, help="YYYY-MM-DD (defaut: REFERENCE_START)")
    parser.add_argument("--end", type=str, default=None, help="YYYY-MM-DD (defaut: aujourd'hui)")
    args = parser.parse_args()

    start = datetime.date.fromisoformat(args.start) if args.start else REFERENCE_START
    end = datetime.date.fromisoformat(args.end) if args.end else datetime.date.today()

    os.makedirs(os.path.dirname(OUTPUT_CSV), exist_ok=True)
    existing_dates = load_existing_dates(OUTPUT_CSV)
    print(f"{len(existing_dates)} dates deja traitees. Plage demandee : {start} -> {end}", flush=True)

    file_exists = len(existing_dates) > 0
    out_f = open(OUTPUT_CSV, "a", newline="", encoding="utf-8")
    writer = csv.DictWriter(out_f, fieldnames=FIELDNAMES)
    if not file_exists:
        writer.writeheader()

    n_done, n_skipped, n_errors = 0, 0, 0
    t_start = time.time()
    deadline_ts = get_deadline_ts(t_start)

    for day in date_range(start, end):
        if time.time() > deadline_ts:
            print(f"\nBudget de temps atteint (apres {(time.time()-t_start)/60:.0f} min sur ce script) -- "
                  f"arret propre, la reprise se fera au prochain lancement.", flush=True)
            break

        date_str = day.isoformat()
        if date_str in existing_dates:
            n_skipped += 1
            continue

        vhi_path = None
        try:
            vhi_path, actual_date = fetch_stac.fetch_raster(date_str)
            stats = stats_core.compute_region_foresttype_stats(vhi_path)

            for region_id, region_stats in stats.items():
                row = {"date": date_str, "region_id": region_id}
                row["mean_vhi_global"] = region_stats.get("mean_vhi_global")
                row["pixel_count_global"] = region_stats.get("pixel_count_global")
                for forest_type in ["feuillus", "resineux", "mixte"]:
                    row[f"mean_vhi_{forest_type}"] = region_stats.get(f"mean_vhi_{forest_type}")
                    row[f"pixel_count_{forest_type}"] = region_stats.get(f"pixel_count_{forest_type}")
                writer.writerow(row)

            out_f.flush()
            n_done += 1
            status = f"OK ({len(stats)} regions)"

        except RuntimeError as e:
            n_errors += 1
            status = f"pas d'item ({e})"
        except Exception as e:
            n_errors += 1
            status = f"ERREUR {type(e).__name__}: {e}"

        finally:
            # Le raster ne doit jamais s'accumuler sur le disque -- on le
            # supprime immediatement, qu'il ait ete traite avec succes ou non.
            if vhi_path and os.path.exists(vhi_path):
                os.remove(vhi_path)

        elapsed = time.time() - t_start
        print(f"[{date_str}] {status} -- fait:{n_done} sautees:{n_skipped} erreurs:{n_errors} ({elapsed/3600:.1f}h)",
              flush=True)

        time.sleep(SLEEP_BETWEEN_REQUESTS)

    out_f.close()
    print(f"\nTermine. Nouvelles dates: {n_done}, deja presentes: {n_skipped}, erreurs: {n_errors}", flush=True)
    print(f"Sortie: {OUTPUT_CSV}", flush=True)


if __name__ == "__main__":
    main()