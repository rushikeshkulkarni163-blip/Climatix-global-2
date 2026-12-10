"""Reference datasets used by the intelligence layer (NEXUS data-source registry).

External datasets are downloaded once into ``12_Reference_Data/`` with a manifest
(URL, retrieval time, SHA-256, size). Curated Climactix references (regulatory
register, scenario assumptions, sector profiles) live in ``sri/reference/`` and
are versioned with the code.

    python -m sri.intel.reference fetch      # download / refresh external datasets

External datasets
* ECB euro foreign exchange reference rates (daily, all currencies used here).
  Used to convert reported financial figures to USD at the average rate over
  each company's fiscal period.
* ND-GAIN Country Index (University of Notre Dame, 2026 release, data to 2024).
  Country-level climate vulnerability, exposure, readiness and hazard indicators.
  Used by ORBIT only as *domicile-country context* — never as asset exposure.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import statistics
import sys
import urllib.request
import zipfile
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path

from .. import config

REF_DIR = config.REPO_ROOT / "12_Reference_Data"
MANIFEST = REF_DIR / "reference_manifest.json"
CURATED = Path(__file__).resolve().parents[1] / "reference"
CLIENT_UA = "Mozilla/5.0 (compatible; ClimactixReferenceData/1.0; research use)"

DATASETS = {
    "ecb_fx": {
        "name": "ECB euro foreign exchange reference rates",
        "publisher": "European Central Bank",
        "url": "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip",
        "landing": "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html",
        "file": "ecb_eurofxref_hist.zip",
        "licence": "ECB statistics may be reused with attribution to the source (ECB).",
        "used_by": ["VECTOR", "LEDGER", "PULSE", "CIS"],
    },
    "ndgain": {
        "name": "ND-GAIN Country Index (2026 release, data to 2024)",
        "publisher": "University of Notre Dame Global Adaptation Initiative",
        "url": "https://gain.nd.edu/assets/647440/ndgain_countryindex_2026.zip",
        "landing": "https://gain.nd.edu/our-work/country-index/download-data/",
        "file": "ndgain_countryindex_2026.zip",
        "licence": "Publicly downloadable; no licence statement in the codebook. Attribute ND-GAIN; confirm terms with ND-GAIN before commercial redistribution.",
        "used_by": ["ORBIT", "CIS", "ATLAS"],
    },
}

# ND-GAIN files used (score files are normalised 0-1; higher = more vulnerable / exposed,
# except readiness where higher = more ready).
NDGAIN_SERIES = {
    "vulnerability": ("vulnerability/vulnerability.csv", "Overall vulnerability"),
    "exposure": ("vulnerability/exposure.csv", "Exposure (projected climate hazards)"),
    "sensitivity": ("vulnerability/sensitivity.csv", "Sensitivity"),
    "capacity": ("vulnerability/capacity.csv", "Adaptive capacity (lack of)"),
    "readiness": ("readiness/readiness.csv", "Readiness (higher = more ready)"),
    "water": ("vulnerability/water.csv", "Water sector vulnerability"),
    "food": ("vulnerability/food.csv", "Food sector vulnerability"),
    "infrastructure": ("vulnerability/infrastructure.csv", "Infrastructure sector vulnerability"),
    "habitat": ("vulnerability/habitat.csv", "Human habitat vulnerability"),
    "heat": ("indicators/id_habi_01/score.csv", "Projected change of warm periods"),
    "flood": ("indicators/id_habi_02/score.csv", "Projected change of flood hazard"),
    "sea_level": ("indicators/id_infr_02/score.csv", "Projected change of sea-level-rise impacts"),
    "low_elevation": ("indicators/id_infr_04/score.csv", "Population living under 5 m above sea level"),
    "runoff": ("indicators/id_wate_01/score.csv", "Projected change of annual runoff"),
    "water_withdrawal": ("indicators/id_wate_03/score.csv", "Freshwater withdrawal rate"),
    "cereal_yield": ("indicators/id_food_01/score.csv", "Projected change of cereal yields"),
    "health_heat": ("indicators/id_heal_01/score.csv", "Projected change of deaths from climate-induced diseases"),
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch() -> dict:
    """Download external datasets into 12_Reference_Data and record provenance."""
    REF_DIR.mkdir(parents=True, exist_ok=True)
    man = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    for key, d in DATASETS.items():
        req = urllib.request.Request(d["url"], headers={"User-Agent": CLIENT_UA, "Referer": d["landing"]})
        with urllib.request.urlopen(req, timeout=120) as r:
            blob = r.read()
        zipfile.ZipFile(io.BytesIO(blob)).testzip()
        (REF_DIR / d["file"]).write_bytes(blob)
        man[key] = {**{k: d[k] for k in ("name", "publisher", "url", "landing", "licence", "used_by")}, "file": d["file"],
                    "retrieved_at": _now(), "sha256": hashlib.sha256(blob).hexdigest(), "size_bytes": len(blob)}
        print(f"{key}: {len(blob):,} bytes")
    MANIFEST.write_text(json.dumps(man, indent=1))
    return man


def manifest() -> dict:
    if not MANIFEST.exists():
        raise SystemExit("Reference data missing: run `python -m sri.intel.reference fetch` first.")
    return json.loads(MANIFEST.read_text())


# ── Curated references ──────────────────────────────────────────────────────

@lru_cache(maxsize=None)
def curated(name: str) -> dict:
    return json.loads((CURATED / f"{name}.json").read_text())


def register() -> dict:
    return curated("regulatory_register")


def assumptions() -> dict:
    return curated("scenario_assumptions")


def sectors() -> dict:
    return curated("sector_profiles")


def archetype(subsector: str) -> tuple[str, dict]:
    sp = sectors()
    key = sp["subsector_map"].get(subsector)
    if not key:
        raise KeyError(f"subsector '{subsector}' has no sector profile (add it to sector_profiles.json)")
    return key, sp["archetypes"][key]


# ── ECB FX ──────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _fx_table() -> tuple[dict, str]:
    """{currency: [(date, units per EUR)]}, latest date."""
    zf = zipfile.ZipFile(REF_DIR / DATASETS["ecb_fx"]["file"])
    name = [n for n in zf.namelist() if n.endswith(".csv")][0]
    rows = list(csv.reader(io.TextIOWrapper(zf.open(name), encoding="utf-8")))
    head = [h.strip() for h in rows[0]]
    out: dict[str, list] = {h: [] for h in head[1:] if h}
    latest = None
    for r in rows[1:]:
        d = date.fromisoformat(r[0])
        latest = max(latest, d) if latest else d
        for h, v in zip(head[1:], r[1:]):
            if h and v not in ("N/A", ""):
                out[h].append((d, float(v)))
    out["EUR"] = []
    return out, latest.isoformat()


def fx_latest_date() -> str:
    return _fx_table()[1]


def usd_per_unit(cur: str, start: str, end: str) -> dict:
    """Average USD per one unit of `cur` over [start, end] from ECB daily cross rates (via EUR)."""
    if cur == "USD":
        return {"rate": 1.0, "days": None, "method": "identity", "period": [start, end]}
    tab, _ = _fx_table()
    s, e = date.fromisoformat(start), date.fromisoformat(end)
    usd = {d: v for d, v in tab["USD"] if s <= d <= e}
    if cur == "EUR":
        vals = list(usd.values())
    else:
        loc = {d: v for d, v in tab[cur] if s <= d <= e}
        vals = [usd[d] / loc[d] for d in usd if d in loc]
    if not vals:
        raise ValueError(f"no ECB rates for {cur} in {start}..{end}")
    return {"rate": statistics.mean(vals), "days": len(vals), "method": "mean of ECB daily reference rates (USD per EUR ÷ currency per EUR)",
            "period": [start, end]}


# ── ND-GAIN ─────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _ndgain() -> dict:
    """{series: {iso3: (latest_year, value)}} plus percentile helper data."""
    zf = zipfile.ZipFile(REF_DIR / DATASETS["ndgain"]["file"])
    names = {n.split("resources 2/", 1)[-1]: n for n in zf.namelist() if n.endswith(".csv") and "__MACOSX" not in n}
    out = {}
    for key, (rel, _) in NDGAIN_SERIES.items():
        rows = list(csv.reader(io.TextIOWrapper(zf.open(names[rel]), encoding="utf-8")))
        years = rows[0][2:]
        series = {}
        for r in rows[1:]:
            vals = [(int(y), float(v)) for y, v in zip(years, r[2:]) if v not in ("", "NA")]
            if vals:
                series[r[0]] = vals[-1]
        out[key] = series
    return out


def country_context(iso3: str) -> dict:
    """ND-GAIN latest value and percentile among all countries for each series."""
    data = _ndgain()
    res = {}
    for key, (_, label) in NDGAIN_SERIES.items():
        series = data[key]
        if iso3 not in series:
            res[key] = None
            continue
        yr, v = series[iso3]
        allv = [x[1] for x in series.values()]
        pct = 100 * sum(1 for x in allv if x < v) / max(1, len(allv) - 1)
        res[key] = {"label": label, "value": round(v, 4), "year": yr, "percentile": round(pct, 1), "countries": len(allv)}
    return res


if __name__ == "__main__":
    if sys.argv[1:] == ["fetch"]:
        fetch()
    else:
        print(__doc__)
