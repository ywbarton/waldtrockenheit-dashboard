"""
Complete la serie reconstruite des niveaux de danger d'incendie de forêt
(anciennes regions d'alerte -> regions IGNIS) pour le trou entre la fin de la
serie reconstruite existante (2020-12-08) et le lancement du nouveau systeme
(2022-03-22), a partir des messages CAP de l'ancien systeme (FlammPEDit).

Usage :
    python scripts/build_legacy_gap_from_cap.py <dossier_xml> [--check]

Entree : dossier contenant les fichiers 2.49.0.0.756.1.BAFU.FlammPEDit.*.xml
(les fichiers *Teaser* sont ignores : pas de niveaux).
Sortie : ajoute les jours manquants a
data/processed/waldbrand_niveaux_history_2014-2022_reconstruit.csv
(region_id, level, day, changement_niveau), jamais en remplacement de jours
deja presents.

Methode (validee, voir --check) :
 - un message CAP FlammPEDit liste, par info, un niveau (WARNLEVELCH) et les
   anciennes regions (WARNREGIONSCH) concernees ; les regions non listees sont
   au niveau 1 ; plusieurs messages peuvent etre publies le meme jour ;
 - niveau d'une ancienne region un jour J = dernier niveau publie (dernier
   message envoye avant la fin de J) tant que ce message n'a pas expire
   (expires, avec 12 h de tolerance), sinon 1 ;
 - report sur les regions IGNIS via waldbrand_legacy_region_mapping.csv
   (ancienne region au meilleur recouvrement).
Controles (--check) : accord avec la reconstruction existante sur 2020 (~95 %)
et avec les niveaux OBSERVES du nouveau systeme du 22 au 28.03.2022.
"""
import glob
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

NS = {"c": "urn:oasis:names:tc:emergency:cap:1.2"}
DATA_DIR = Path("data/processed")
PUBLIC_DIR = Path("public/data/processed")
OLD_CSV = DATA_DIR / "waldbrand_niveaux_history_2014-2020_reconstruit.csv"  # ancien nom, avant ajout du trou
LEGACY_CSV = DATA_DIR / "waldbrand_niveaux_history_2014-2022_reconstruit.csv"
MAP_CSV = DATA_DIR / "waldbrand_legacy_region_mapping.csv"
TZ = "Europe/Zurich"
HOUR_REF = 23.99      # etat en fin de journee
EXPIRY_SLACK_H = 12   # tolerance sur la fin de validite


def _tx(el, tag):
    x = el.find("c:" + tag, NS)
    return x.text if x is not None else None


def parse_items(xml_dir):
    rows = []
    for f in sorted(glob.glob(os.path.join(xml_dir, "*FlammPEDit.*.xml"))):
        root = ET.parse(f).getroot()
        sent = _tx(root, "sent")
        for info in root.findall("c:info", NS):
            if _tx(info, "language") != "de-CH":
                continue
            level = None
            for p in info.findall("c:parameter", NS):
                if _tx(p, "valueName") == "WARNLEVELCH":
                    level = int(_tx(p, "value"))
            for a in info.findall("c:area", NS):
                for gc in a.findall("c:geocode", NS):
                    if _tx(gc, "valueName") == "WARNREGIONSCH":
                        rows.append({"sent": sent, "level": level, "region": int(_tx(gc, "value")),
                                     "expires": _tx(info, "expires")})
    it = pd.DataFrame(rows)
    for c in ("sent", "expires"):
        it[c] = pd.to_datetime(it[c], utc=True).dt.tz_convert(TZ)
    return it.sort_values("sent")


def legacy_series(it, start, end):
    regions = sorted(it["region"].unique())
    out = {}
    for d in pd.date_range(start, end):
        t = pd.Timestamp(d).tz_localize(TZ) + pd.Timedelta(hours=HOUR_REF)
        sub = it[(it["sent"] <= t) & (it["expires"] >= t - pd.Timedelta(hours=EXPIRY_SLACK_H))]
        s = sub.groupby("region").tail(1).set_index("region")["level"]
        out[d] = s.reindex(regions).fillna(1).astype(int)
    return pd.DataFrame(out).T


def to_regions(df, mapping):
    parts = []
    for _, r in mapping.iterrows():
        if r.legacy_region_nr in df.columns:
            s = df[r.legacy_region_nr]
            parts.append(pd.DataFrame({"region_id": int(r.region_id), "level": s.values.astype(int), "day": s.index}))
    return pd.concat(parts, ignore_index=True)


def main():
    xml_dir = sys.argv[1]
    mapping = pd.read_csv(MAP_CSV).drop_duplicates("region_id")
    it = parse_items(xml_dir)
    old = pd.read_csv(LEGACY_CSV if LEGACY_CSV.exists() else OLD_CSV)
    last = pd.Timestamp(old["day"].max())
    first_obs = pd.read_csv(PUBLIC_DIR / "waldbrand_niveaux_history.csv", usecols=["day", "reconstruit"])
    first_obs = pd.Timestamp(first_obs.loc[first_obs["reconstruit"] == 0, "day"].min())
    start, end = last + pd.Timedelta(days=1), first_obs - pd.Timedelta(days=1)
    if start > end:
        print("Aucun trou a combler.")
        return
    print(f"Trou a combler : {start.date()} -> {end.date()} ({(end - start).days + 1} jours)")

    gap = to_regions(legacy_series(it, start, end), mapping)
    gap["day"] = gap["day"].dt.strftime("%Y-%m-%d")
    gap = gap.sort_values(["region_id", "day"])
    prev = gap.groupby("region_id")["level"].shift(1)
    last_old = old[old["day"] == old["day"].max()].set_index("region_id")["level"]
    prev = prev.fillna(gap["region_id"].map(last_old))
    gap["changement_niveau"] = (gap["level"] != prev)
    gap = gap.sort_values(["region_id", "day"])[["region_id", "level", "day", "changement_niveau"]]

    out = pd.concat([old, gap], ignore_index=True).drop_duplicates(["region_id", "day"], keep="first")
    out = out.sort_values(["region_id", "day"])
    out.to_csv(LEGACY_CSV, index=False)
    print(f"{len(gap)} lignes ajoutees -> {LEGACY_CSV} ({len(out)} lignes, jusqu'au {out['day'].max()})")

    if "--check" in sys.argv:
        obs = pd.read_csv(PUBLIC_DIR / "waldbrand_niveaux_history.csv", parse_dates=["day"])
        obs = obs[(obs["reconstruit"] == 0) & (obs["day"] <= it["sent"].max().tz_localize(None).normalize())]
        rec = to_regions(legacy_series(it, obs["day"].min(), obs["day"].max()), mapping)
        x = rec.merge(obs[["region_id", "day", "level"]], on=["region_id", "day"], suffixes=("_rec", "_obs"))
        print(f"Controle vs niveaux observes {obs['day'].min().date()}..{obs['day'].max().date()} : "
              f"identique {(x.level_rec == x.level_obs).mean():.1%}, a +-1 niveau {((x.level_rec - x.level_obs).abs() <= 1).mean():.1%}")


if __name__ == "__main__":
    main()
