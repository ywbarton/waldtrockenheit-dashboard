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
"""

import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).parent

STEPS = [
    "fetch_csv_history.py",
    "process_daily_stratified.py",
    "build_timeseries_json.py",
]


def run_step(script_name: str) -> bool:
    script_path = SCRIPTS_DIR / script_name
    print(f"\n{'='*60}")
    print(f"  {script_name}")
    print(f"{'='*60}", flush=True)

    result = subprocess.run([sys.executable, str(script_path)])
    if result.returncode != 0:
        print(f"\nATTENTION : {script_name} a termine avec le code {result.returncode}.")
        return False
    return True


def main():
    for step in STEPS:
        ok = run_step(step)
        if not ok:
            print(f"\nArret du pipeline apres l'echec de {step}.")
            sys.exit(1)

    print(f"\n{'='*60}")
    print("Pipeline complet termine avec succes.")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()