"""
Backfill quotidien du CSV FOREST-WARNREGIONS depuis avril 2017.

v2 : affichage systematique (chaque iteration, flush force) pour ne jamais
donner l'impression que le script est bloque -- meme les dates en erreur
sont maintenant affichees.

v3 : respecte le budget de temps PARTAGE avec les autres etapes du
pipeline (voir update_pipeline.py). Ce script n'a pas de filtre saisonnier
(contrairement a process_daily_stratified.py) -- il retente donc chaque
jour d'hiver depuis 2017 a chaque lancement, potentiellement des centaines
de tentatives vouees a l'echec si l'absence hivernale est permanente. Pas
de cache d'abandon definitif pour autant : certaines dates ont deja reussi
apres plusieurs echecs (ex. incident reseau transitoire), donc impossible
de garantir qu'un echec restera un echec pour toujours.
"""

import csv
import datetime
import io
import os
import time

import fetch_stac

OUTPUT_CSV = "data/processed/vhi_csv_timeseries.csv"
SLEEP_BETWEEN_REQUESTS = 0.2

# Budget PARTAGE avec les autres etapes (voir update_pipeline.py). Si
# PIPELINE_DEADLINE_TS est fourni (lancement via l'orchestrateur), on
# respecte ce delai absolu. En lancement isole, budget fixe par defaut.
STANDALONE_MAX_RUNTIME_SECONDS = 20 * 60


def get_deadline_ts(t_start: float) -> float:
    shared_deadline = os.environ.get("PIPELINE_DEADLINE_TS")
    if shared_deadline:
        return float(shared_deadline)
    return t_start + STANDALONE_MAX_RUNTIME_SECONDS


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


def main():
    os.makedirs(os.path.dirname(OUTPUT_CSV), exist_ok=True)

    existing_dates = load_existing_dates(OUTPUT_CSV)
    print(f"{len(existing_dates)} dates deja presentes.", flush=True)

    print("Recherche de la date de debut reelle des donnees...", flush=True)
    start_str = fetch_stac.find_earliest_available_date(probe_year=2017)
    START_DATE = datetime.date.fromisoformat(start_str)
    print(f"Date de debut trouvee : {START_DATE}", flush=True)

    file_exists = len(existing_dates) > 0
    out_f = open(OUTPUT_CSV, "a", newline="", encoding="utf-8")
    writer = None

    current = START_DATE
    today = datetime.date.today()
    n_done, n_skipped, n_errors = 0, 0, 0
    t_start = time.time()
    deadline_ts = get_deadline_ts(t_start)

    while current <= today:
        if time.time() > deadline_ts:
            print(f"\nBudget de temps atteint (apres {(time.time()-t_start)/60:.0f} min sur ce script) -- "
                  f"arret propre, la reprise se fera au prochain lancement.", flush=True)
            break

        date_str = current.isoformat()

        if date_str in existing_dates:
            n_skipped += 1
            current += datetime.timedelta(days=1)
            continue

        status = "?"
        try:
            raw_csv = fetch_stac.fetch_csv_bytes(date_str)
            reader = csv.DictReader(io.StringIO(raw_csv.decode("utf-8")))
            rows = list(reader)

            if writer is None:
                fieldnames = ["date"] + reader.fieldnames
                writer = csv.DictWriter(out_f, fieldnames=fieldnames)
                if not file_exists:
                    writer.writeheader()
                    file_exists = True

            for row in rows:
                writer.writerow({"date": date_str, **row})

            out_f.flush()
            n_done += 1
            status = f"OK ({len(rows)} regions)"

        except RuntimeError as e:
            n_errors += 1
            status = f"pas d'item ({e})"
        except Exception as e:
            n_errors += 1
            status = f"ERREUR {type(e).__name__}: {e}"

        elapsed = time.time() - t_start
        print(f"[{date_str}] {status}  -- fait:{n_done} sautees:{n_skipped} erreurs:{n_errors} ({elapsed:.0f}s)",
              flush=True)

        time.sleep(SLEEP_BETWEEN_REQUESTS)
        current += datetime.timedelta(days=1)

    out_f.close()
    print(f"\nTermine. Nouvelles dates: {n_done}, deja presentes: {n_skipped}, erreurs: {n_errors}", flush=True)
    print(f"Sortie: {OUTPUT_CSV}", flush=True)


if __name__ == "__main__":
    main()