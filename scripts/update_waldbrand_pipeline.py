"""
Pipeline quotidien : met a jour l'historique des niveaux de danger de feu de
foret (toutes regions d'alerte), a partir de l'API JSON non documentee de
waldbrandgefahr.ch.

Contrairement a un backfill complet a chaque execution, ce script ne
re-interroge qu'une fenetre glissante recente (par defaut 7 jours, pour
couvrir d'eventuelles corrections retroactives publiees apres coup) et fait
un upsert dans l'historique local persistant. L'historique complet vit dans
le repo (CSV), independant de la profondeur de retention reelle du serveur
source.

Sorties (dans data/processed/) :
- waldbrand_niveaux_history.csv   : historique complet 2014-aujourd hui, une ligne = 1 region x 1 jour (format long allege : region_id, day, level, reconstruit)
- waldbrand_regions_metadata.csv  : une ligne par region (noms 4 langues, canton, ancienne region utilisee pour 2014-2020)
- waldbrand_levels_by_date.json   : { "AAAA-MM-JJ": { "<region>": <niveau>, ... }, ... }
- waldbrand_dates_index.json      : liste triee des dates disponibles (pour le selecteur)
"""

import json
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import requests
from pyproj import Transformer
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://www.waldbrandgefahr.ch/de"
TZ = "Europe/Zurich"

DATA_DIR = Path("data/processed")
# Fichier interne : format brut (region, canton, level, day), sert de
# memoire au pipeline pour l'upsert incremental. Reste a la racine du repo
# (non servi publiquement), meme convention que les CSV VHI existants.
HISTORY_CSV = DATA_DIR / "waldbrand_niveaux_history_internal.csv"

# Tout ce qui est fetch/telecharge cote client (page HTML) doit vivre sous
# public/ pour etre reellement servi par Vercel -- contrairement au CSV VHI
# existant, le CSV public d'ici est directement lie a un bouton de
# telechargement sur la page, donc il doit etre servable.
PUBLIC_DATA_DIR = Path("public/data/processed")
PUBLIC_HISTORY_CSV = PUBLIC_DATA_DIR / "waldbrand_niveaux_history.csv"
BY_DATE_JSON = PUBLIC_DATA_DIR / "waldbrand_levels_by_date.json"
DATES_INDEX_JSON = PUBLIC_DATA_DIR / "waldbrand_dates_index.json"
# Metadonnees des regions (noms 4 langues, canton, ancienne region utilisee pour
# la reconstruction) -- evite de dupliquer ces colonnes sur chaque ligne de
# l'historique public.
METADATA_CSV = PUBLIC_DATA_DIR / "waldbrand_regions_metadata.csv"
# Niveaux reconstruits 2014-2020 (anciennes regions d'alerte reportees sur les
# regions IGNIS par meilleur recouvrement geographique, methode inspiree du WSL).
# Fichiers INTERNES (sources statiques, non regeneres par le pipeline) :
#   LEGACY_CSV     : region_id, level, day, changement_niveau
#   LEGACY_MAP_CSV : region_id, legacy_region_nr, part_region_couverte
# Ajoutes a la serie UNIQUEMENT pour les jours absents de l'historique
# observe -- jamais en remplacement d'une valeur observee.
LEGACY_CSV = DATA_DIR / "waldbrand_niveaux_history_2014-2020_reconstruit.csv"
LEGACY_MAP_CSV = DATA_DIR / "waldbrand_legacy_region_mapping.csv"
REGIONS_GEOJSON = PUBLIC_DATA_DIR / "waldbrand_regions.geojson"

# Source officielle des limites geographiques des regions d'alerte (BAFU /
# geo.admin.ch). Coordonnees livrees en EPSG:2056 (LV95) -> reprojetees en
# EPSG:4326 (WGS84) pour affichage Leaflet.
BOUNDARIES_URL = (
    "https://data.geo.admin.ch/ch.bafu.gefahren-waldbrand_warnung/"
    "gefahren-waldbrand_warnung/gefahren-waldbrand_warnung_2056.geojson"
)

# Fenetre glissante re-interrogee a chaque execution (couvre les corrections
# retroactives eventuelles sans tout retelecharger).
INCREMENTAL_WINDOW_DAYS = 7

# Date de depart pour un premier backfill complet (historique CSV absent).
BACKFILL_START_DATE = "2022-01-01"


def _transform_coords(coords, transformer: Transformer):
    """Transforme recursivement une structure de coordonnees GeoJSON
    (Polygon/MultiPolygon imbriques) de EPSG:2056 vers EPSG:4326."""
    if isinstance(coords[0], (int, float)):
        lon, lat = transformer.transform(coords[0], coords[1])
        return [lon, lat]
    return [_transform_coords(c, transformer) for c in coords]


def fetch_and_convert_boundaries(session: requests.Session, force: bool = False) -> pd.DataFrame:
    """
    Telecharge les limites geographiques officielles des regions d'alerte
    (BAFU/geo.admin.ch), reprojette EPSG:2056 -> EPSG:4326, et sauvegarde
    localement. Les limites changent rarement -> pas besoin de re-fetch a
    chaque execution, sauf si le fichier local est absent ou si force=True.

    Retourne une table de reference (une ligne par region_id, avec ses noms
    dans les 4 langues + canton) -- utilisee a la fois pour joindre
    l'historique (regions nommees en texte, langue variable) et pour
    enrichir la sortie finale avec des colonnes multilingues.
    """
    if REGIONS_GEOJSON.exists() and not force:
        with open(REGIONS_GEOJSON, encoding="utf-8") as f:
            raw = json.load(f)
        features = raw["features"]
    else:
        resp = session.get(BOUNDARIES_URL, timeout=60)
        resp.raise_for_status()
        raw_source = resp.json()
        transformer = Transformer.from_crs("EPSG:2056", "EPSG:4326", always_xy=True)

        features = []
        for feat in raw_source.get("features", []):
            geom = feat["geometry"]
            geom_out = {
                "type": geom["type"],
                "coordinates": _transform_coords(geom["coordinates"], transformer),
            }
            props = feat.get("properties", {})
            props_out = {
                "region_id": props.get("region_id"),
                "canton": props.get("canton"),
                "name_de": props.get("name_de"),
                "name_fr": props.get("name_fr"),
                "name_it": props.get("name_it"),
                "name_en": props.get("name_en"),
            }
            features.append({"type": "Feature", "geometry": geom_out, "properties": props_out})

        PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(REGIONS_GEOJSON, "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "features": features}, f, ensure_ascii=False)
        print(f"Limites geographiques : {len(features)} regions telechargees et sauvegardees ({REGIONS_GEOJSON})")

    return pd.DataFrame([feat["properties"] for feat in features])


def _build_name_lookup(regions_ref: pd.DataFrame) -> pd.DataFrame:
    """Table longue nom-normalise -> region_id, toutes langues confondues,
    utilisee pour matcher l'historique (langue variable selon la source)."""
    rows = []
    for _, r in regions_ref.iterrows():
        for lang in ("name_de", "name_fr", "name_it", "name_en"):
            name = r.get(lang)
            if pd.notna(name):
                rows.append({"name_norm": str(name).strip().lower(), "region_id": r["region_id"]})
    return pd.DataFrame(rows).drop_duplicates(subset="name_norm")


def _build_session() -> requests.Session:
    session = requests.Session()
    retries = Retry(total=5, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retries))
    session.headers.update(
        {"User-Agent": "BAFU-Waldschutz-Waldbranddashboard/1.0 (yannick.barton@bafu.admin.ch)"}
    )
    return session


def fetch_all_pages(from_date: str, to_date: str, session: requests.Session, sleep_s: float = 0.3) -> pd.DataFrame:
    """Recupere toutes les pages de l'API gefahrenlage pour une plage de dates.
    Affiche un log de progression par page (plage de dates couverte par la
    page + total cumule), utile pour suivre l'avancement d'un backfill long."""
    all_rows = []
    page = 1
    while True:
        url = f"{BASE_URL}/aktuelle-gefahrenlage.json"
        params = {"valid_from": from_date, "valid_until": to_date, "page": page}
        resp = session.get(url, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        rows = data.get("data", data) if isinstance(data, dict) else data
        if not rows:
            break

        # Log de progression : plage de dates couverte par cette page,
        # pour savoir ou en est le backfill sans attendre la fin.
        page_dates = pd.to_datetime(
            [r.get("valid_from") for r in rows if r.get("valid_from")], utc=True, errors="coerce"
        ).dropna()
        if len(page_dates) > 0:
            date_range = f"{page_dates.min().strftime('%Y-%m-%d')} -> {page_dates.max().strftime('%Y-%m-%d')}"
        else:
            date_range = "n/a"
        all_rows.extend(rows)
        print(f"  Page {page}: {len(rows)} episodes ({date_range}), cumule: {len(all_rows)}")

        page += 1
        time.sleep(sleep_s)
    return pd.DataFrame(all_rows) if all_rows else pd.DataFrame()


def episodes_to_daily(df: pd.DataFrame) -> pd.DataFrame:
    """Transforme les episodes (valid_from/valid_until) en une ligne par jour."""
    if df.empty:
        return df

    d = df.copy()
    d["valid_from"] = pd.to_datetime(d["valid_from"], utc=True).dt.tz_convert(TZ).dt.floor("D")

    now_local = pd.Timestamp.now(tz=TZ).floor("D")
    valid_until = pd.to_datetime(d["valid_until"], utc=True, errors="coerce")
    valid_until = valid_until.dt.tz_convert(TZ).dt.floor("D") - pd.Timedelta(days=1)
    d["valid_until"] = valid_until.fillna(now_local)

    d = d[d["valid_until"] >= d["valid_from"]]
    if d.empty:
        return d

    d = d.assign(
        day=[pd.date_range(s, e, freq="D") for s, e in zip(d["valid_from"], d["valid_until"])]
    ).explode("day")
    d["day"] = d["day"].dt.strftime("%Y-%m-%d")

    cols = [c for c in ["region", "canton", "level", "day"] if c in d.columns]
    return d[cols].drop_duplicates(subset=["region", "day"], keep="last").reset_index(drop=True)


def fill_gaps(history: pd.DataFrame) -> pd.DataFrame:
    """
    Comble les jours sans nouvelle proposition cantonale (typiquement les
    weekends) en reconduisant le dernier niveau connu par region, plutot
    que de laisser un trou. Chaque ligne comblee est marquee explicitement
    (colonne 'observe' = False) pour ne rien cacher aux utilisateurs du
    fichier final : ils peuvent filtrer sur observe=True s'ils veulent
    uniquement les valeurs fraichement publiees.
    """
    if history.empty:
        return history

    h = history.copy()
    h["day"] = pd.to_datetime(h["day"])
    h["observe"] = True

    filled_parts = []
    for region, grp in h.groupby("region", sort=False):
        grp = grp.set_index("day").sort_index()
        full_idx = pd.date_range(grp.index.min(), grp.index.max(), freq="D")
        reindexed = grp.reindex(full_idx)
        reindexed["region"] = region
        reindexed["canton"] = reindexed["canton"].ffill()
        reindexed["level"] = reindexed["level"].ffill()
        reindexed["observe"] = reindexed["observe"].fillna(False)
        # Premier jour d'un nouveau niveau (different du jour precedent
        # pour cette meme region) -- le premier jour de la serie compte
        # aussi comme un changement (pas de valeur precedente connue).
        reindexed["changement_niveau"] = reindexed["level"].ne(reindexed["level"].shift(1))
        filled_parts.append(reindexed)

    out = pd.concat(filled_parts).reset_index().rename(columns={"index": "day"})
    out["day"] = out["day"].dt.strftime("%Y-%m-%d")
    return out[["region", "canton", "level", "day", "observe", "changement_niveau"]]


def load_existing_history() -> pd.DataFrame:
    if HISTORY_CSV.exists():
        return pd.read_csv(HISTORY_CSV, dtype={"level": "Int64"})
    return pd.DataFrame(columns=["region", "canton", "level", "day"])


def upsert_history(existing: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    if existing.empty:
        return new
    if new.empty:
        return existing
    combined = pd.concat([existing, new], ignore_index=True)
    # En cas de recouvrement (fenetre glissante), la nouvelle valeur ecrase
    # l'ancienne pour le meme (region, jour) -- garde la derniere occurrence.
    combined = combined.drop_duplicates(subset=["region", "day"], keep="last")
    return combined.sort_values(["day", "region"]).reset_index(drop=True)


def load_legacy():
    """Series reconstruites 2014-2020 (None si le fichier est absent)."""
    if not LEGACY_CSV.exists():
        return None
    return pd.read_csv(LEGACY_CSV, dtype={"region_id": "Int64", "level": "Int64"})


def add_legacy_days(by_date: dict, legacy) -> dict:
    """Ajoute les jours reconstruits (2014-2020) manquants a by_date."""
    if legacy is None:
        return by_date
    added = 0
    for day, grp in legacy.groupby("day"):
        if day in by_date:
            continue
        by_date[day] = {str(int(r)): int(l) for r, l in zip(grp["region_id"], grp["level"])}
        added += 1
    print(f"Jours reconstruits ajoutes a la serie affichee : {added}")
    return by_date


def write_outputs(history: pd.DataFrame, regions_ref: pd.DataFrame):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Fichier interne (etat brut, sert a l'upsert du prochain run) --
    # colonnes inchangees, jamais enrichies ni comblees.
    history.to_csv(HISTORY_CSV, index=False)

    # Le comblement des trous (weekends sans nouvelle proposition
    # cantonale) et l'enrichissement multilingue ne s'appliquent qu'aux
    # sorties PUBLIQUES, pas a la memoire interne du pipeline.
    filled = fill_gaps(history)

    name_lookup = _build_name_lookup(regions_ref)
    h = filled.copy()
    h["name_norm"] = h["region"].str.strip().str.lower()
    h = h.merge(name_lookup, on="name_norm", how="left")
    unmatched = h[h["region_id"].isna()]["region"].unique()
    if len(unmatched) > 0:
        print(f"ATTENTION : {len(unmatched)} region(s) sans correspondance geometrique : {list(unmatched)[:10]}")

    # Enrichissement avec les noms dans les 4 langues (cout negligeable :
    # pas de nouvel appel API, juste une jointure locale sur region_id).
    h = h.merge(
        regions_ref[["region_id", "name_de", "name_fr", "name_it", "name_en"]],
        on="region_id", how="left",
    )

    legacy = load_legacy()

    # --- Metadonnees : une ligne par region (colonnes dupliquees sorties de l'historique)
    meta_cols = ["region_id", "region", "canton", "name_de", "name_fr", "name_it", "name_en"]
    meta = (h[meta_cols].dropna(subset=["region_id"]).drop_duplicates(subset="region_id")
            .rename(columns={"region": "region_source"}))
    meta["region_id"] = meta["region_id"].astype(int)
    if LEGACY_MAP_CSV.exists():
        meta = meta.merge(pd.read_csv(LEGACY_MAP_CSV), on="region_id", how="left")
    meta.sort_values("region_id").to_csv(METADATA_CSV, index=False)

    # --- Historique public allege (format "long", une ligne = region x jour) :
    # region_id, day, level, reconstruit (0 = IGNIS observe, 1 = reconstruit 2014-2020).
    # `observe` (vrai pour 99,99 % des lignes) et `changement_niveau` (calculable :
    # level != niveau de la veille) ne sont volontairement plus publies.
    main_df = h[["region_id", "day", "level"]].copy()
    main_df["reconstruit"] = 0
    if legacy is not None:
        first_obs = main_df.groupby("region_id")["day"].min()
        leg = legacy[["region_id", "day", "level"]].copy()
        leg = leg[leg["day"] < leg["region_id"].map(first_obs).fillna("9999-12-31")]
        leg["reconstruit"] = 1
        main_df = pd.concat([main_df, leg], ignore_index=True)
    main_df["region_id"] = main_df["region_id"].astype("Int64")
    # Tri par jour puis region : les nouvelles lignes s'ajoutent en fin de fichier,
    # donc Git ne stocke que l'ajout quotidien.
    main_df = main_df.sort_values(["day", "region_id"]).reset_index(drop=True)
    main_df.to_csv(PUBLIC_HISTORY_CSV, index=False)

    by_date = {}
    for day, grp in h.groupby("day"):
        # Cle = region_id si trouve, sinon nom brut en secours (permet de
        # ne perdre aucune donnee meme si une region n'a pas ete matchee).
        keys = grp["region_id"].fillna(grp["region"]).astype(str)
        # Conversion explicite en int Python natif -- pandas/numpy renvoie
        # des int64, non serialisables tels quels par le module json.
        levels = grp["level"].apply(lambda v: int(v) if pd.notna(v) else None)
        by_date[day] = dict(zip(keys, levels))
    by_date = add_legacy_days(by_date, legacy)
    with open(BY_DATE_JSON, "w", encoding="utf-8") as f:
        json.dump(by_date, f, ensure_ascii=False, separators=(",", ":"))

    dates_sorted = sorted(by_date.keys())
    with open(DATES_INDEX_JSON, "w", encoding="utf-8") as f:
        json.dump(dates_sorted, f)


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Mise a jour de l'historique waldbrand.")
    parser.add_argument("--from-date", dest="from_date", default=None,
                         help="Date de debut (AAAA-MM-JJ). Par defaut : backfill complet ou fenetre glissante.")
    parser.add_argument("--to-date", dest="to_date", default=None,
                         help="Date de fin (AAAA-MM-JJ). Par defaut : aujourd'hui.")
    args = parser.parse_args()

    session = _build_session()

    regions_ref = fetch_and_convert_boundaries(session)

    existing = load_existing_history()

    if args.from_date:
        from_date = args.from_date
        print(f"Plage de dates forcee via --from-date : depuis {from_date}")
    elif existing.empty:
        # Premiere execution : backfill complet
        from_date = BACKFILL_START_DATE
        print(f"Aucun historique existant -> backfill complet depuis {from_date}")
    else:
        from_date = (date.today() - timedelta(days=INCREMENTAL_WINDOW_DAYS)).isoformat()
        print(f"Historique existant ({len(existing)} lignes) -> mise a jour incrementale depuis {from_date}")

    to_date = args.to_date or date.today().isoformat()
    raw = fetch_all_pages(from_date, to_date, session)
    new_daily = episodes_to_daily(raw)

    updated = upsert_history(existing, new_daily)
    write_outputs(updated, regions_ref)

    print(f"Episodes bruts recuperes : {len(raw)}")
    print(f"Historique final : {len(updated)} lignes, {updated['day'].nunique() if not updated.empty else 0} jours, "
          f"{updated['region'].nunique() if not updated.empty else 0} regions")


if __name__ == "__main__":
    main()