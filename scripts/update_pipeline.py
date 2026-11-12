"""
Orchestre le pipeline complet, dans le bon ordre :
1. fetch_csv_history.py       -- rattrape les nouvelles dates (CSV leger, global)
2. process_daily_stratified.py -- rattrape les nouvelles dates (raster, feuillus/resineux)
3. build_timeseries_json.py   -- reconstruit le JSON consomme par le frontend
Chaque etape est deja resumable individuellement (elle saute ce qui existe
deja) -- cet orchestrateur sert a la fois pour :
- une mise a jour de routine (cron/tache planifiee, ou lancement manuel
  hebdomadaire)
- un RECALCUL COMPLET : si vous supprimez au prealable les CSV/JSON de
  sortie (data/processed/*.csv, *.json sauf gefahrenregionen_wgs84.json et
  region_id.tif qui sont statiques), relancer ce script repart de zero.
Voir aussi check_vhi_version.py -- a executer avant un recalcul complet si
vous soupconnez un changement de version du produit VHI en amont.

Budget de temps PARTAGE : GitHub Actions tue le job externe a 90 min (voir
update-data.yml, timeout-minutes: 90). Une horloge unique demarre ici, au
tout debut du pipeline, et le temps RESTANT (pas un budget fixe redemarre
a chaque etape) est transmis a chaque script via la variable d'environnement
PIPELINE_DEADLINE_TS -- un timestamp absolu que chaque script peut consulter
pour s'arreter proprement de lui-meme, quel que soit le temps deja consomme
par les etapes precedentes. Marge de securite : arret orchestrateur a 78 min
(laisse ~12 min pour setup GitHub Actions + etape finale de commit/push).
"""
import os
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parent
STEPS = [
    "fetch_csv_history.py",
    "process_daily_stratified.py",
    "build_timeseries_json.py",
    "build_stratified_timeseries_json.py",
    "build_monthly_longterm_json.py",
]

MAX_PIPELINE_SECONDS = 78 * 60
MIN_USEFUL_SECONDS = 60  # pas la peine de demarrer une etape avec moins que ca

# Plafond par etape, en plus du budget global partage : sans ca, la
# premiere etape (fetch_csv_history.py, sans filtre saisonnier, arriere
# potentiellement plus lourd) pourrait a elle seule epuiser tout le budget
# partage et affamer process_daily_stratified.py -- devenu notre source
# principale depuis le bug identifie cote swisstopo. None = pas de plafond
# specifique, seul le budget global s'applique.
STEP_CAPS_SECONDS = {
    "fetch_csv_history.py": 20 * 60,
}


def run_step(script_name: str, deadline_ts: float) -> bool:
    remaining = deadline_ts - time.time()
    if remaining < MIN_USEFUL_SECONDS:
        print(f"\nBudget de temps du pipeline epuise -- {script_name} saute, "
              f"sera repris au prochain lancement.", flush=True)
        return True  # pas un echec, juste reporte

    step_cap = STEP_CAPS_SECONDS.get(script_name)
    step_deadline_ts = min(deadline_ts, time.time() + step_cap) if step_cap else deadline_ts

    script_path = SCRIPTS_DIR / script_name
    print(f"\n{'='*60}")
    print(f"  {script_name}  (budget alloue : {(step_deadline_ts - time.time())/60:.0f} min)")
    print(f"{'='*60}", flush=True)

    env = os.environ.copy()
    env["PIPELINE_DEADLINE_TS"] = str(step_deadline_ts)
    result = subprocess.run([sys.executable, str(script_path)], env=env)
    if result.returncode != 0:
        print(f"\nATTENTION : {script_name} a termine avec le code {result.returncode}.")
        return False
    return True


def main():
    deadline_ts = time.time() + MAX_PIPELINE_SECONDS
    for step in STEPS:
        ok = run_step(step, deadline_ts)
        if not ok:
            print(f"\nArret du pipeline apres l'echec de {step}.")
            sys.exit(1)
    print(f"\n{'='*60}")
    print("Pipeline complet termine avec succes.")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()