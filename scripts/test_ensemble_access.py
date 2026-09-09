"""
Etape 0 (bloquante) de l'integration de l'incertitude par ensemble :
valider comment recuperer les membres perturbes via
earthkit-data-meteoswiss-opendata -- jamais teste jusqu'ici (seulement
perturbed=False, le run deterministe/controle).

Questions auxquelles ce script doit repondre :
1. perturbed=True renvoie-t-il TOUS les membres d'un coup (avec une
   dimension supplementaire dans le xarray, ex. "number"/"realization"),
   ou faut-il specifier un membre precis un par un ?
2. Combien de membres sont effectivement retournes (attendu : 11 pour
   CH1-EPS, 21 pour CH2-EPS) ?
3. Le controle (perturbed=False) est-il un membre parmi les autres, ou
   completement separe ?
4. Cout reseau/temps pour recuperer l'ensemble complet vs un seul membre
   (determine si on peut se permettre l'ensemble complet en usage courant,
   ou seulement en investigation ponctuelle).

ATTENTION : script non teste dans mon environnement (pas d'acces reseau a
data.geo.admin.ch) -- premiere execution reelle a faire chez toi.
"""

import datetime as dt
import time

import earthkit.data as ekd

REF_TIME_HOUR_UTC = 0


def log(msg: str):
    print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def test_perturbed_all_members(collection: str, ref_time: dt.datetime):
    log(f"Test 1 : perturbed=True, un seul parametre (T_2M), une seule echeance (h+10), {collection}...")
    t0 = time.time()
    forecast = ekd.from_source(
        "meteoswiss-opendata",
        collection=collection,
        variable="T_2M",
        perturbed=True,
        ref_time=ref_time,
        lead_time=[dt.timedelta(hours=10)],
    )
    ds = forecast.to_xarray(profile="grib")
    log(f"  Recupere en {time.time() - t0:.1f}s")
    log(f"  Dimensions : {dict(ds.sizes)}")
    log(f"  Coordonnees disponibles : {list(ds.coords)}")
    log(f"  Variables de donnees : {list(ds.data_vars)}")
    return ds


def test_perturbed_vs_control(collection: str, ref_time: dt.datetime):
    log(f"Test 2 : comparaison perturbed=False (controle) vs perturbed=True, {collection}...")
    ds_control = ekd.from_source(
        "meteoswiss-opendata", collection=collection, variable="T_2M",
        perturbed=False, ref_time=ref_time, lead_time=[dt.timedelta(hours=10)],
    ).to_xarray(profile="grib")
    log(f"  Controle : dimensions = {dict(ds_control.sizes)}")

    ds_perturbed = ekd.from_source(
        "meteoswiss-opendata", collection=collection, variable="T_2M",
        perturbed=True, ref_time=ref_time, lead_time=[dt.timedelta(hours=10)],
    ).to_xarray(profile="grib")
    log(f"  Perturbe : dimensions = {dict(ds_perturbed.sizes)}")

    # Est-ce que le controle est identique au membre 0 (ou un autre) de
    # l'ensemble perturbe, ou vraiment separe ? A verifier visuellement
    # une fois les dimensions connues -- le code exact dependra de la
    # structure reelle (ex. ds_perturbed.sel(number=0) si une dimension
    # 'number' existe).
    log("  -> Compare manuellement les valeurs si une dimension membre existe (voir print ci-dessus).")


def main():
    today = dt.date.today()
    ref_time = dt.datetime.combine(today, dt.time(REF_TIME_HOUR_UTC, 0), tzinfo=dt.timezone.utc)

    log("=" * 70)
    log("TEST D'ACCES AUX MEMBRES D'ENSEMBLE -- CH1-EPS")
    log("=" * 70)
    ds_ch1 = test_perturbed_all_members("ogd-forecasting-icon-ch1", ref_time)

    log("\n" + "=" * 70)
    log("COMPARAISON CONTROLE VS PERTURBE -- CH1-EPS")
    log("=" * 70)
    test_perturbed_vs_control("ogd-forecasting-icon-ch1", ref_time)

    log("\nTermine. Inspecte les dimensions/coordonnees affichees ci-dessus pour la suite.")


if __name__ == "__main__":
    main()