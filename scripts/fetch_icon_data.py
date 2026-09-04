"""
Etape 1 : recuperation des donnees ICON-CH1-EPS / ICON-CH2-EPS (run
deterministe uniquement, perturbed=False -- pas besoin de l'ensemble pour
ce premier test) pour une journee complete, via le plugin officiel
MeteoSwiss.

Installation prealable :
    pip install earthkit-data-meteoswiss-opendata

Variables necessaires au calcul FWI (4 parametres meteo) :
    - temperature 2m       -> T_2M (a confirmer)
    - humidite relative 2m -> RELHUM_2M (a confirmer)
    - vent 10m              -> FF_10M (a confirmer)
    - precipitations totales -> TOT_PREC (CONFIRME dans la doc officielle)

IMPORTANT : seul TOT_PREC est verifie avec certitude. Les 3 autres noms
sont mes meilleures suppositions bases sur les conventions ICON standard,
PAS verifiees empiriquement (pas d'acces reseau a data.geo.admin.ch depuis
mon environnement). Lance d'abord list_available_variables() ci-dessous
pour confirmer les noms exacts avant de t'appuyer dessus.
"""

import datetime as dt

import earthkit.data as ekd
import requests

STAC_SEARCH_URL = "https://data.geo.admin.ch/api/stac/v1/search"


def list_available_variables(collection: str, ref_time_iso: str) -> list:
    """
    Interroge directement l'API STAC (sans passer par earthkit) pour
    lister les variables reellement disponibles pour une collection a une
    date de reference donnee -- permet de confirmer les noms exacts
    (T_2M, RELHUM_2M, FF_10M ?) avant de les coder en dur.

    NON TESTE EN CONDITIONS REELLES (pas d'acces reseau depuis mon
    environnement) -- si la structure JSON retournee differe de ce qui
    est suppose ici (feature['properties']['forecast:variable']),
    inspecte `response.json()` directement pour ajuster.
    """
    payload = {
        "collections": [collection],
        "forecast:reference_datetime": ref_time_iso,
    }
    resp = requests.post(STAC_SEARCH_URL, json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    variables = set()
    for feature in data.get("features", []):
        var = feature.get("properties", {}).get("forecast:variable")
        if var:
            variables.add(var)

    if not variables:
        print("Aucune variable trouvee -- structure de reponse inattendue, inspecte data.geo.admin.ch/api/stac/v1/search a la main.")
        print(json.dumps(data, indent=2)[:2000])  # apercu brut pour debug

    return sorted(variables)


def fetch_icon_hourly(collection: str, variable: str, ref_time: dt.datetime, lead_hours: list):
    """
    Recupere une variable pour une liste d'echeances horaires, run
    deterministe uniquement (perturbed=False). Retourne un xarray.Dataset.
    """
    forecast = ekd.from_source(
        "meteoswiss-opendata",
        collection=collection,
        variable=variable,
        perturbed=False,
        ref_time=ref_time,
        lead_time=[dt.timedelta(hours=h) for h in lead_hours],
    )
    return forecast.to_xarray(profile="grib")


if __name__ == "__main__":
    import json

    # Run 00h UTC du jour courant -- meme heure de reference pour CH1 et
    # CH2 (cf. discussion sur l'alignement des runs).
    ref = dt.datetime.now(dt.timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    ref_iso = ref.strftime("%Y-%m-%dT%H:%M:%SZ")
    hours = list(range(24))  # journee complete, necessaire pour FFMC/ISI horaires

    print(f"Reference : {ref_iso}\n")

    print("--- Variables disponibles (ICON-CH1-EPS) ---")
    vars_ch1 = list_available_variables("ch.meteoschweiz.ogd-forecasting-icon-ch1", ref_iso)
    print(vars_ch1)

    print("\n--- Variables disponibles (ICON-CH2-EPS) ---")
    vars_ch2 = list_available_variables("ch.meteoschweiz.ogd-forecasting-icon-ch2", ref_iso)
    print(vars_ch2)

    print("\n--- Test de recuperation TOT_PREC (variable confirmee) ---")
    precip = fetch_icon_hourly("ogd-forecasting-icon-ch1", "TOT_PREC", ref, hours)
    print(precip)