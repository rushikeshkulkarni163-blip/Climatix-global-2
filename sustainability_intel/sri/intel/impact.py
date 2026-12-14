"""Impact layer — what companies report, what it means, and what impact it creates.

    REPORTED DATA → OPERATIONAL MEANING → ENVIRONMENTAL IMPACT → ECONOMIC IMPACT
    → FINANCIAL IMPACT → SECTOR BENCHMARK

Inputs
* review/impact_verified.json — analyst-verified operational and environmental figures
  (energy, renewable energy, water, waste, production / activity, reported sector KPIs,
  financed emissions) with page, row and prior-year values. Every value — and every
  prior-year value — must appear verbatim on the cited row of the company's PDF, or the
  build stops (same rule as the GHG and financial reviews).
* The unified profile (verified GHG and financials, targets, disclosures).
* reference/sector_impact_models.json — sector operating model, denominators, KPIs.

Every number carries a `kind`:
    reported   — stated by the company and verified on the cited page
    calculated — arithmetic on reported figures (intensities, shares, growth rates)
    modelled   — computed under stated scenario assumptions (VECTOR)
    sensitivity — a unit-cost sensitivity (e.g. per US$1/GJ); no price forecast
    external   — a dated, cited third-party reference value
A calculated or modelled value is never presented as a realised outcome.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from functools import lru_cache
from pathlib import Path

from .. import config
from ..extract import load_pages

REVIEW = Path(__file__).resolve().parents[1] / "review" / "impact_verified.json"
GHG_REVIEW = Path(__file__).resolve().parents[1] / "review" / "ghg_verified.json"
MODELS = Path(__file__).resolve().parents[1] / "reference" / "sector_impact_models.json"
CACHE = config.REPO_ROOT / "13_Intelligence_OS" / ".impact_verified_cache.json"
USP = re.compile(r"[  -​ ]")

UNITS = {"energy": "GJ", "energy_renewable": "GJ", "water_withdrawal": "m³", "water_consumption": "m³", "waste": "t", "waste_recycled": "t",
         "generation": "MWh", "renewable_pct": "%", "kpi_tsr": "%", "kpi_pue": "PUE", "financed_emissions": "tCO2e",
         "scope3_cat11": "tCO2e", "scope3_cat1": "tCO2e", "units_sold": "units"}
GHG_SCALE_KEYS = ("scope1", "scope2", "scope2_market", "scope2_location", "scope12")


def _num(tok: str) -> float:
    return float(USP.sub("", tok).replace(",", "").replace(" ", ""))


def _clean(s: str, n: int = 300) -> str:
    s = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", s or "")
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


@lru_cache(maxsize=1)
def review() -> dict:
    return json.loads(REVIEW.read_text())


@lru_cache(maxsize=1)
def models() -> dict:
    return json.loads(MODELS.read_text())


def sector_of(cid: str, archetype: str) -> str:
    m = models()
    return m["company_overrides"].get(cid) or m["archetype_map"].get(archetype) or "manufacturing"


def model(cid: str, archetype: str) -> dict:
    key = sector_of(cid, archetype)
    return {"key": key, **models()["sectors"][key]}


# ── Verification ─────────────────────────────────────────────────────────────

def _match(pages: dict, cid: str, key: str, p: int, row: str, values: list[str]):
    pg = pages.get(p)
    rx = re.compile(row, re.I)
    for row_ in pg.rows if pg else []:
        t = USP.sub(" ", row_.text)
        if rx.search(t) and all(v in t for v in values):
            return t
    raise SystemExit(f"IMPACT REVIEW CHECK FAILED: {cid}.{key}: {values} not on a row matching /{row}/ on p.{p}")


def verify(cid: str, pdf: Path, sha256: str | None = None) -> dict:
    """Apply the analyst review for one company; raise SystemExit if any value is not on its cited row.

    Returns {"metrics": {key: metric}, "ghg_hist": {scope_key: {year: tCO2e}}}. Cached per (entries, PDF SHA-256)."""
    rv = review()
    entries = rv.get(cid) or {}
    gh = (rv.get("_ghg_hist") or {}).get(cid) or {}
    if not entries and not gh:
        return {"metrics": {}, "ghg_hist": {}}
    gv = json.loads(GHG_REVIEW.read_text()).get(cid) or {}
    key = hashlib.sha256((json.dumps([entries, gh, {k: gv.get(k) for k in gh}], sort_keys=True) + (sha256 or "")).encode()).hexdigest() if sha256 else None
    cache = json.loads(CACHE.read_text()) if key and CACHE.exists() else {}
    if key and cache.get(cid, {}).get("key") == key:
        return cache[cid]["out"]
    pages = {pg.no: pg for pg in load_pages(pdf)[0]}
    metrics = {}
    for k, e in entries.items():
        parts = e.get("parts") or [e]
        rows, total, series = [], 0.0, {}
        for part in parts:
            hist = part.get("hist") or {}
            t = _match(pages, cid, k, part["p"], part["row"], [part["v"], *hist.values()])
            rows.append({"page": part["p"], "row_text": _clean(t), "value_as_reported": part["v"]})
            total += _num(part["v"])
            for y, hv in hist.items():
                series[int(y)] = series.get(int(y), 0.0) + _num(hv)
        if len(parts) > 1:  # a prior year counts only if every part reports it
            series = {y: v for y, v in series.items() if all(str(y) in (pp.get("hist") or {}) for pp in parts)}
        sc = e["scale"]
        val = total * sc
        ser = {int(e["year"]): val, **{y: v * sc for y, v in series.items()}}
        metrics[k] = {"metric": k, "label": rv["_metrics"].get(k, k), "value": val, "unit": e.get("unit") or UNITS.get(k, ""), "year": int(e["year"]),
                      "series": {str(y): ser[y] for y in sorted(ser)}, "value_as_reported": " + ".join(pp["v"] for pp in parts),
                      "page": parts[0]["p"], "pages": sorted({pp["p"] for pp in parts}), "rows": rows, "note": e.get("note"),
                      "status": "analyst_verified", "kind": "reported" if len(parts) == 1 else "calculated",
                      "method": "table-row match + analyst verification" if len(parts) == 1 else "sum of verified reported rows (Climactix calculation)"}
    ghg_hist = {}
    for sk, hist in gh.items():
        g = gv.get(sk)
        if not g:
            raise SystemExit(f"IMPACT REVIEW CHECK FAILED: {cid}._ghg_hist.{sk} has no verified GHG entry")
        _match(pages, cid, f"ghg_hist.{sk}", g["p"], g["row"], [g["v"], *hist.values()])
        ghg_hist[sk] = {str(y): _num(v) * g["scale"] for y, v in hist.items()}
    out = {"metrics": metrics, "ghg_hist": ghg_hist}
    if key:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
        cache[cid] = {"key": key, "out": out}
        CACHE.write_text(json.dumps(cache))
    return out


# ── Calculations ────────────────────────────────────────────────────────────

def cagr(series: dict) -> dict | None:
    """Annualised % change between the earliest and latest year of a series (needs ≥ 2 years and positive values)."""
    ys = sorted((int(y), v) for y, v in series.items() if v is not None)
    if len(ys) < 2 or ys[0][1] <= 0 or ys[-1][1] <= 0:
        return None
    (y0, v0), (y1, v1) = ys[0], ys[-1]
    yoy = None
    if ys[-2][0] == y1 - 1 and ys[-2][1] > 0:
        yoy = 100 * (v1 / ys[-2][1] - 1)
    return {"from": y0, "to": y1, "years": y1 - y0, "annual_pct": round(100 * ((v1 / v0) ** (1 / (y1 - y0)) - 1), 2),
            "total_pct": round(100 * (v1 / v0 - 1), 1), "yoy_pct": None if yoy is None else round(yoy, 1)}


def ghg_series(p: dict, hist: dict) -> dict:
    """Scope 1+2 series on the same basis as the modelled Scope 1+2 (market-based Scope 2 preferred)."""
    gb = p.get("ghg_basis") or {}
    g = p.get("ghg") or {}
    fy = gb.get("fiscal_year")
    out = {}
    if gb.get("s12") and fy:
        out[str(fy)] = gb["s12"]
    if gb.get("combined_only"):
        for y, v in (hist.get("scope12") or {}).items():
            out[y] = v
        return dict(sorted(out.items()))
    s2key = next((k for k in ("scope2_market", "scope2", "scope2_location") if g.get(k)), None)
    h1 = hist.get("scope1") or {}
    h2 = hist.get(s2key) or {} if s2key else {}
    for y, v in h1.items():
        if not s2key:  # Scope 1 only (no Scope 2 verified): the series stays Scope 1, matching the modelled base
            out[y] = v
        elif y in h2:
            out[y] = v + h2[y]
    return dict(sorted(out.items()))


def _usd_m(p: dict) -> tuple[float | None, int | None]:
    rev = (p.get("fin") or {}).get("revenue")
    if not rev or not rev.get("usd"):
        return None, None
    return rev["usd"] / 1e6, rev["fiscal_year"]


def calc(p: dict, ver: dict, mdl: dict) -> dict:
    """Calculated indicators from verified inputs. Each value: {value, unit, kind, basis, year}."""
    m = ver["metrics"]
    gb = p.get("ghg_basis") or {}
    rev_m, rev_fy = _usd_m(p)
    out: dict[str, dict] = {}

    def put(key, value, unit, basis, year=None, label=None, note=None):
        if value is None or (isinstance(value, float) and (math.isnan(value) or math.isinf(value))):
            return
        out[key] = {"value": value, "unit": unit, "kind": "calculated", "basis": basis, "year": year, "label": label or key, "note": note}

    def per_rev(num, num_year, key, unit, label, num_label):
        if num is None or not rev_m:
            return
        note = None
        if num_year and rev_fy and num_year != rev_fy:
            if abs(num_year - rev_fy) > 1:
                return
            note = f"{num_label} FY{num_year} over revenue FY{rev_fy} — periods differ by one year."
        put(key, num / rev_m, unit, f"{num_label} ÷ verified revenue (US${rev_m:,.0f}m, ECB average rate)", num_year, label, note)

    s12, fy = gb.get("s12"), gb.get("fiscal_year")
    per_rev(s12, fy, "ghg_int_rev", "tCO2e/US$m", "Scope 1+2 intensity per revenue", "Scope 1+2")
    s3 = (p.get("ghg") or {}).get("scope3")
    if s3:
        per_rev(s3["value"], s3.get("fiscal_year"), "s3_int_rev", "tCO2e/US$m", "Scope 3 intensity per revenue", "Scope 3")
    for k, lab in (("energy", "Energy"), ("water_withdrawal", "Water withdrawal"), ("waste", "Waste generated")):
        if k in m:
            per_rev(m[k]["value"], m[k]["year"], f"{k}_int_rev", f"{UNITS[k]}/US$m", f"{lab} per revenue", lab)
    # renewable share
    if "renewable_pct" in m:
        out["renewable_share"] = {"value": m["renewable_pct"]["value"], "unit": "%", "kind": "reported", "basis": "Share of renewable sources in total energy, as reported",
                                  "year": m["renewable_pct"]["year"], "label": "Renewable share of energy", "series": m["renewable_pct"]["series"]}
    elif "energy" in m and "energy_renewable" in m and m["energy"]["year"] == m["energy_renewable"]["year"] and m["energy"]["value"]:
        e, r = m["energy"], m["energy_renewable"]
        ser = {y: 100 * r["series"][y] / e["series"][y] for y in r["series"] if y in e["series"] and e["series"][y]}
        out["renewable_share"] = {"value": 100 * r["value"] / e["value"], "unit": "%", "kind": "calculated", "basis": "Renewable energy ÷ total energy (both verified)",
                                  "year": e["year"], "label": "Renewable share of energy", "series": ser}
    if "waste" in m and "waste_recycled" in m and m["waste"]["value"]:
        put("waste_recycled_share", 100 * m["waste_recycled"]["value"] / m["waste"]["value"], "%", "Waste recycled ÷ waste generated (both verified)",
            m["waste"]["year"], "Waste recycled share")
    # activity intensity on the sector denominator
    act = mdl.get("activity")
    if act and act["metric"] in m and s12:
        a = m[act["metric"]]
        if a["year"] == fy:
            if act["metric"] == "generation":
                put("ghg_int_activity", s12 * 1e6 / (a["value"] * 1e3), "gCO2e/kWh", f"Scope 1+2 ÷ {lc(a['label'])} ({a['value'] / 1e6:,.1f} TWh)", fy,
                    "Scope 1+2 per kWh generated")
            elif a["unit"] == "ASK":
                put("ghg_int_activity", s12 * 1e6 / a["value"], "gCO2e/ASK", "Scope 1+2 ÷ available seat-kilometres", fy, "Scope 1+2 per ASK")
            else:
                put("ghg_int_activity", s12 / a["value"], f"tCO2e/{a['unit']}", f"Scope 1+2 ÷ {lc(act['label'])} ({a['value']:,.0f} {a['unit']})", fy,
                    f"Scope 1+2 per {a['unit']}")
    if act and act["metric"] in m and "energy" in m and m["energy"]["year"] == m[act["metric"]]["year"] and act["metric"] != "generation":
        a = m[act["metric"]]
        put("energy_int_activity", m["energy"]["value"] / a["value"], f"GJ/{a['unit']}", f"Energy ÷ {lc(act['label'])}", a["year"], f"Energy per {a['unit']}")
    # trends
    ser12 = ghg_series(p, ver["ghg_hist"])
    tr = cagr(ser12)
    if tr:
        out["ghg_trend"] = {"value": tr["annual_pct"], "unit": "%/yr", "kind": "calculated", "basis": f"Annualised change in verified Scope 1+2, FY{tr['from']}–FY{tr['to']}",
                            "year": tr["to"], "label": "Scope 1+2 trend", "detail": tr, "series": ser12}
    for k in ("energy", "water_withdrawal", "waste"):
        if k in m:
            t = cagr(m[k]["series"])
            if t:
                put(f"{k}_trend", t["annual_pct"], "%/yr", f"Annualised change, FY{t['from']}–FY{t['to']}", t["to"], f"{m[k]['label']} trend")
                out[f"{k}_trend"]["detail"] = t
    kpi = mdl.get("kpi")
    if kpi and kpi["metric"] in m:
        t = cagr(m[kpi["metric"]]["series"])
        if t:
            put("kpi_trend", t["annual_pct"], "%/yr", f"Annualised change in the reported {lc(kpi['label'])}, FY{t['from']}–FY{t['to']}", t["to"], "Sector KPI trend")
            out["kpi_trend"]["detail"] = t
    # product impact: lifetime use-phase emissions of products sold in the year (Scope 3 category 11)
    u = m.get("scope3_cat11")
    if u:
        uv, uy = u["value"], u["year"]
        if s3 and s3.get("fiscal_year") == uy and s3["value"]:
            put("use_phase_share", 100 * uv / s3["value"], "%", "Scope 3 category 11 ÷ total Scope 3 (both verified, same table boundary)", uy, "Use-phase share of Scope 3")
        if s12 and fy == uy:
            put("use_phase_vs_ops", uv / s12, "×", "Scope 3 category 11 ÷ verified Scope 1+2", uy, "Use-phase emissions vs own operations")
        per_rev(uv, uy, "use_phase_int_rev", "tCO2e/US$m", "Use-phase emissions per revenue", "Scope 3 category 11")
        n = m.get("units_sold")
        if n and n["year"] == uy and n["value"]:
            put("use_phase_per_unit", uv / n["value"], "tCO2e/unit", f"Scope 3 category 11 ÷ products sold ({n['value']:,.0f} units, verified); lifetime emissions per unit, mixed product types", uy,
                "Lifetime use-phase emissions per product sold", n.get("note"))
        t = cagr(u["series"])
        if t:
            put("use_phase_trend", t["annual_pct"], "%/yr", f"Change in Scope 3 category 11, FY{t['from']}–FY{t['to']}", t["to"], "Use-phase emissions trend")
            out["use_phase_trend"]["detail"] = t
    rs = out.get("renewable_share")
    if rs and len(rs.get("series") or {}) >= 2:
        ys = sorted((int(y), v) for y, v in rs["series"].items())
        (y0, v0), (y1, v1) = ys[0], ys[-1]
        put("renewable_trend", (v1 - v0) / (y1 - y0), "pp/yr", f"Change in renewable share, FY{y0}–FY{y1}", y1, "Renewable share trend")
    return out


# ── Economic and financial transmission ─────────────────────────────────────

def financial(p: dict, ver: dict, vec: dict) -> dict:
    """Carbon and energy cost exposure relative to EBITDA. VECTOR results are modelled; unit sensitivities need no price forecast."""
    fin = p.get("fin") or {}
    ebitda = (fin.get("ebitda") or {}).get("usd")
    ebit = (fin.get("operating_profit") or {}).get("usd")
    rev = (fin.get("revenue") or {}).get("usd")
    base = ebitda or ebit
    base_label = "EBITDA" if ebitda else ("operating profit (EBITDA not reported)" if ebit else None)
    s12 = (p.get("ghg_basis") or {}).get("s12")
    m = ver["metrics"]
    out = {"profit_base": base_label, "items": []}
    if s12:
        per10 = s12 * 10
        out["items"].append({"key": "carbon_per_10", "label": "Carbon-cost sensitivity: each US$10/tCO2e on Scope 1+2", "kind": "sensitivity",
                             "usd": per10, "pct_profit": 100 * per10 / base if base else None, "pct_revenue": 100 * per10 / rev if rev else None,
                             "basis": f"{s12:,.0f} tCO2e × US$10. Gross: before free allocation, exemptions and pass-through."})
    nz = (vec.get("results") or {}).get("nz15")
    if nz:
        sn = nz["snapshots"]["2030"]
        out["items"].append({"key": "carbon_nz15_2030", "label": "Modelled carbon cost, 1.5°C orderly scenario, 2030 (VECTOR)", "kind": "modelled",
                             "usd": sn["cost_usd"], "pct_profit": sn.get("pct_ebitda"), "pct_revenue": sn.get("pct_revenue"),
                             "basis": f"Price US${sn['price']:.0f}/t (Climactix assumption, not NGFS output) × reported Scope 1+2 held flat; 100% coverage, 0% pass-through."})
    if "energy" in m:
        e = m["energy"]["value"]
        out["items"].append({"key": "energy_per_1", "label": "Energy-cost sensitivity: each US$1/GJ change in delivered energy cost", "kind": "sensitivity",
                             "usd": e, "pct_profit": 100 * e / base if base else None, "pct_revenue": 100 * e / rev if rev else None,
                             "basis": f"{e:,.0f} GJ × US$1. A unit sensitivity, not a price forecast."})
    if "water_withdrawal" in m:
        w = m["water_withdrawal"]["value"]
        out["items"].append({"key": "water_per_1", "label": "Water-cost sensitivity: each US$1/m³ change in water cost", "kind": "sensitivity",
                             "usd": w, "pct_profit": 100 * w / base if base else None, "pct_revenue": 100 * w / rev if rev else None,
                             "basis": f"{w:,.0f} m³ × US$1. Includes cooling water where the company reports it; a unit sensitivity, not a price forecast."})
    for it in out["items"]:
        for k in ("pct_profit", "pct_revenue"):
            if it[k] is not None:
                it[k] = round(it[k], 2)
    return out


def target_pace(p: dict, calc_: dict) -> dict | None:
    """Indicative comparison of the achieved Scope 1+2 trend with the pace implied by the nearest absolute interim target.

    Targets are auto-extracted from the report text (not analyst-verified), so this is shown as indicative and never scored."""
    tr = calc_.get("ghg_trend")
    if not tr:
        return None
    cands = [t for t in (p.get("targets") or {}).get("interim") or []
             if t.get("reduction_pct") and t.get("target_year") and t.get("base_year") and t["target_year"] > t["base_year"]
             and re.search(r"scope\s*1", t.get("scope") or "", re.I) and not re.search(r"intensity|per\s", t.get("excerpt") or "", re.I)]
    if not cands:
        return None
    t = sorted(cands, key=lambda t: t["target_year"])[0]
    required = 100 * (1 - (1 - t["reduction_pct"] / 100) ** (1 / (t["target_year"] - t["base_year"])))
    achieved = -tr["value"]
    ratio = achieved / required if required else None
    status = "ahead of the implied pace" if ratio is not None and ratio >= 1 else ("reducing, but slower than the implied pace" if achieved > 0 else "emissions rising against a reduction target")
    return {"target": f"−{t['reduction_pct']:.0f}% {t.get('scope') or ''} by {t['target_year']} vs {t['base_year']}".strip(), "page": t.get("page"),
            "required_annual_pct": round(required, 2), "achieved_annual_pct": round(achieved, 2), "status": status,
            "caveat": "Target auto-extracted from the report text and not analyst-verified; target boundary may differ from the verified Scope 1+2 boundary. Indicative, not scored."}


# ── Impact pathways ─────────────────────────────────────────────────────────

def _f(v, d=0):
    if v is None:
        return "—"
    if abs(v) >= 1e9:
        return f"{v / 1e9:,.2f} bn"
    if abs(v) >= 1e6:
        return f"{v / 1e6:,.2f} m"
    return f"{v:,.{d}f}"


def _chg(v: float) -> str:
    """"changed +4.2%", or "was essentially unchanged" when the move rounds to zero."""
    return f"changed {v:+.1f}%" if abs(v) >= 0.05 else "was essentially unchanged (less than ±0.1%)"


def lc(s: str) -> str:
    """Lower-case the first letter of a label unless it starts an acronym (CO2, PUE, GHG)."""
    return s if len(s) > 1 and s[1].isupper() or s[:3] == "CO2" else s[:1].lower() + s[1:]


def _src(x):
    return {"page": x.get("page"), "pages": x.get("pages"), "rows": x.get("rows")}


def pathways(p: dict, ver: dict, c: dict, fin_: dict, mdl: dict, bench: dict) -> list[dict]:
    """REPORTED → OPERATIONAL → ENVIRONMENTAL → ECONOMIC → FINANCIAL → BENCHMARK for each material indicator with data."""
    m, gb = ver["metrics"], p.get("ghg_basis") or {}
    B = bench or {}
    out = []

    def bline(key):
        b = B.get(key)
        ext = (B.get("kpi") or {}).get("external") if key in ("kpi", "ghg_int_activity") else None
        if not b:
            return {"stage": "Sector benchmark", "kind": "calculated", "text": "No comparable peer value."}
        st = {"stage": "Sector benchmark", "kind": "calculated", "text": b["summary"]}
        if ext:
            st["external"] = ext["text"]
        return st

    fi = {it["key"]: it for it in fin_["items"]}
    if gb.get("s12"):
        g = p["ghg"]
        s1 = g.get("scope1")
        steps = [{"stage": "Reported", "kind": "reported",
                  "text": f"Scope 1+2 of {_f(gb['s12'])} tCO2e in FY{gb['fiscal_year']} ({gb.get('s2_method') or 'combined'} Scope 2)" + (f"; Scope 1 is {100 * s1['value'] / gb['s12']:.0f}% of the total." if s1 and gb['s12'] else "."),
                  "source": {"page": (s1 or g.get("scope12") or {}).get("page")}}]
        op = []
        if c.get("ghg_int_activity"):
            op.append(f"{c['ghg_int_activity']['value']:,.2f} {c['ghg_int_activity']['unit']} on the sector denominator")
        if mdl.get("kpi") and mdl["kpi"]["metric"] in m:
            k = m[mdl["kpi"]["metric"]]
            op.append(f"reported {lc(mdl['kpi']['label'])} {k['value_as_reported']} {k['unit']}")
        if c.get("ghg_int_rev"):
            op.append(f"{c['ghg_int_rev']['value']:,.1f} tCO2e per US$m of revenue")
        steps.append({"stage": "Operational meaning", "kind": "calculated", "text": ("Carbon intensity: " + "; ".join(op) + ".") if op else "No denominator available for an intensity."})
        tr = c.get("ghg_trend")
        steps.append({"stage": "Environmental impact", "kind": "calculated",
                      "text": (f"Absolute Scope 1+2 {_chg(tr['detail']['total_pct'])} between FY{tr['detail']['from']} and FY{tr['detail']['to']} ({tr['value']:+.1f}% a year)."
                               if tr else "Only one reporting year verified: direction of travel not yet established.")})
        if "carbon_per_10" in fi:
            x = fi["carbon_per_10"]
            steps.append({"stage": "Economic impact", "kind": "sensitivity",
                          "text": f"Each US$10/tCO2e of carbon cost on Scope 1+2 is US${_f(x['usd'])} a year, gross of free allocation and pass-through."})
        if "carbon_nz15_2030" in fi and fi["carbon_nz15_2030"]["pct_profit"] is not None:
            x = fi["carbon_nz15_2030"]
            steps.append({"stage": "Financial impact", "kind": "modelled",
                          "text": f"Modelled 2030 carbon cost under the 1.5°C assumption path: US${_f(x['usd'])}, {x['pct_profit']:.1f}% of {fin_['profit_base']} (static balance sheet; not a forecast)."})
        elif "carbon_per_10" in fi and fi["carbon_per_10"]["pct_profit"] is not None:
            steps.append({"stage": "Financial impact", "kind": "sensitivity",
                          "text": f"Each US$10/t equals {fi['carbon_per_10']['pct_profit']:.2f}% of {fin_['profit_base']}."})
        elif "carbon_nz15_2030" in fi and fi["carbon_nz15_2030"]["pct_revenue"] is not None:
            x = fi["carbon_nz15_2030"]
            steps.append({"stage": "Financial impact", "kind": "modelled",
                          "text": f"Modelled 2030 carbon cost under the 1.5°C assumption path: US${_f(x['usd'])}, {x['pct_revenue']:.1f}% of revenue. "
                                  "No verified EBITDA on the same boundary, so the effect on profit is not quantified."})
        else:
            steps.append({"stage": "Financial impact", "kind": "calculated", "text": "Verified EBITDA or operating profit not available: financial transmission not quantified."})
        steps.append(bline("ghg_int_activity" if "ghg_int_activity" in B else ("kpi" if "kpi" in B else "ghg_int_rev")))
        out.append({"key": "ghg", "label": "Operational GHG emissions (Scope 1+2)", "frameworks": models()["frameworks"]["scope12"], "steps": steps})

    if "energy" in m:
        e = m["energy"]
        steps = [{"stage": "Reported", "kind": e["kind"], "text": f"Energy consumption {_f(e['value'])} GJ in FY{e['year']} ({e['value_as_reported']} as reported).", "source": _src(e)}]
        op = []
        if c.get("energy_int_activity"):
            op.append(f"{c['energy_int_activity']['value']:,.2f} {c['energy_int_activity']['unit']}")
        if mdl.get("efficiency_kpi") and mdl["efficiency_kpi"]["metric"] in m:
            k = m[mdl["efficiency_kpi"]["metric"]]
            op.append(f"reported {lc(mdl['efficiency_kpi']['label'])} {k['value_as_reported']} {k['unit']}")
        if c.get("energy_int_rev"):
            op.append(f"{c['energy_int_rev']['value']:,.0f} GJ per US$m of revenue")
        if c.get("renewable_share"):
            op.append(f"renewable share {c['renewable_share']['value']:.1f}%")
        steps.append({"stage": "Operational meaning", "kind": "calculated", "text": "Energy productivity: " + "; ".join(op) + "." if op else "No denominator available."})
        t = c.get("energy_trend")
        steps.append({"stage": "Environmental impact", "kind": "calculated",
                      "text": (f"Energy use {_chg(t['detail']['total_pct'])} between FY{t['detail']['from']} and FY{t['detail']['to']}." if t else "Single year verified.")
                      + (f" Fossil dependence: {100 - c['renewable_share']['value']:.0f}% of energy from non-renewable sources." if c.get("renewable_share") else "")})
        x = fi.get("energy_per_1")
        if x:
            steps.append({"stage": "Economic impact", "kind": "sensitivity", "text": f"Each US$1/GJ change in delivered energy cost moves operating cost by US${_f(x['usd'])} a year."})
            steps.append({"stage": "Financial impact", "kind": "sensitivity",
                          "text": f"That is {x['pct_profit']:.2f}% of {fin_['profit_base']}." if x["pct_profit"] is not None else
                          (f"That is {x['pct_revenue']:.2f}% of revenue; verified EBITDA not available." if x["pct_revenue"] is not None else "Verified EBITDA not available.")})
        steps.append(bline("energy_int_rev"))
        out.append({"key": "energy", "label": "Energy use and mix", "frameworks": models()["frameworks"]["energy"], "steps": steps})

    if "water_withdrawal" in m:
        w = m["water_withdrawal"]
        steps = [{"stage": "Reported", "kind": "reported", "text": f"Water withdrawal {_f(w['value'])} m³ in FY{w['year']}." + (f" Consumption {_f(m['water_consumption']['value'])} m³." if "water_consumption" in m else ""), "source": _src(w)}]
        steps.append({"stage": "Operational meaning", "kind": "calculated", "text": f"{c['water_withdrawal_int_rev']['value']:,.0f} m³ per US$m of revenue." if c.get("water_withdrawal_int_rev") else "No revenue denominator."})
        t = c.get("water_withdrawal_trend")
        steps.append({"stage": "Environmental impact", "kind": "calculated",
                      "text": (f"Withdrawal {_chg(t['detail']['total_pct'])} between FY{t['detail']['from']} and FY{t['detail']['to']}. " if t else "")
                      + f"Water materiality for the sector: {mdl['material']['water']}. Basin-level stress is not assessed (no site coordinates)."})
        x = fi.get("water_per_1")
        if x:
            steps.append({"stage": "Economic impact", "kind": "sensitivity", "text": f"Each US$1/m³ change in water cost is US${_f(x['usd'])} a year."})
            steps.append({"stage": "Financial impact", "kind": "sensitivity", "text": f"That is {x['pct_profit']:.2f}% of {fin_['profit_base']}." if x["pct_profit"] is not None else
                          (f"That is {x['pct_revenue']:.2f}% of revenue; verified EBITDA not available." if x["pct_revenue"] is not None else "Verified EBITDA not available.")})
        steps.append(bline("water_withdrawal_int_rev"))
        out.append({"key": "water", "label": "Water", "frameworks": models()["frameworks"]["water"], "steps": steps})

    if "waste" in m:
        w = m["waste"]
        steps = [{"stage": "Reported", "kind": "reported", "text": f"Waste generated {_f(w['value'])} t in FY{w['year']}." + (f" {c['waste_recycled_share']['value']:.0f}% recycled or reused." if c.get("waste_recycled_share") else ""), "source": _src(w)},
                 {"stage": "Operational meaning", "kind": "calculated", "text": f"{c['waste_int_rev']['value']:,.1f} t per US$m of revenue." if c.get("waste_int_rev") else "No revenue denominator."}]
        t = c.get("waste_trend")
        steps.append({"stage": "Environmental impact", "kind": "calculated",
                      "text": (f"Waste {_chg(t['detail']['total_pct'])} between FY{t['detail']['from']} and FY{t['detail']['to']}. " if t else "") + (w.get("note") if len(w.get("note") or "") > 12 else "")})
        steps.append(bline("waste_int_rev"))
        out.append({"key": "waste", "label": "Waste and residues", "frameworks": models()["frameworks"]["waste"], "steps": steps})

    s3 = (p.get("ghg") or {}).get("scope3")
    if s3:
        steps = [{"stage": "Reported", "kind": "reported", "text": f"Scope 3 of {_f(s3['value'])} tCO2e in FY{s3.get('fiscal_year')}" + (f", {s3['value'] / gb['s12']:.1f}× operational Scope 1+2." if gb.get("s12") else "."), "source": {"page": s3.get("page")}},
                 {"stage": "Operational meaning", "kind": "calculated", "text": f"{c['s3_int_rev']['value']:,.1f} tCO2e per US$m of revenue." if c.get("s3_int_rev") else "No revenue denominator."},
                 {"stage": "Environmental impact", "kind": "calculated", "text": f"Value-chain emissions are {('the dominant' if gb.get('s12') and s3['value'] > gb['s12'] else 'a secondary')} part of the footprint; materiality for the sector: {mdl['material']['scope3']}."},
                 {"stage": "Economic impact", "kind": "calculated", "text": "Transmits through supplier input costs and customer demand, not through the company's own carbon bill; not quantified (no supplier-level cost data)."},
                 bline("s3_int_rev")]
        out.append({"key": "scope3", "label": "Value-chain emissions (Scope 3)", "frameworks": models()["frameworks"]["scope3"], "steps": steps})

    if "scope3_cat11" in m:
        u = m["scope3_cat11"]
        t = c.get("use_phase_trend")
        n = m.get("units_sold")
        steps = [{"stage": "Reported", "kind": "reported", "text": f"Use of sold products (Scope 3 category 11): {_f(u['value'])} tCO2e in FY{u['year']}" +
                  (f", {c['use_phase_share']['value']:.0f}% of Scope 3." if c.get("use_phase_share") else "."), "source": _src(u)},
                 {"stage": "Operational meaning", "kind": "calculated", "text": (f"{c['use_phase_per_unit']['value']:,.1f} tCO2e over the life of each of the {_f(n['value'])} products sold. " if c.get("use_phase_per_unit") and n else "") +
                  (f"{c['use_phase_int_rev']['value']:,.0f} tCO2e per US$m of revenue." if c.get("use_phase_int_rev") else "No revenue denominator.")},
                 {"stage": "Environmental impact", "kind": "calculated", "text": (f"The products' use phase emits {c['use_phase_vs_ops']['value']:,.0f}× the company's own Scope 1+2, so product design and powertrain mix, not plant efficiency, set the footprint. " if c.get("use_phase_vs_ops") else "") +
                  (f"Category 11 {_chg(t['detail']['total_pct'])} between FY{t['detail']['from']} and FY{t['detail']['to']}." if t else "")},
                 {"stage": "Economic impact", "kind": "calculated", "text": "Transmits through product regulation (fuel-economy and fleet-CO2 standards, ICE phase-out) and demand shift between combustion and electric products; not quantified (no sales-weighted fleet emissions or powertrain split verified)."},
                 bline("use_phase_int_rev") if B.get("use_phase_int_rev") else {"stage": "Sector benchmark", "kind": "calculated", "text": "No peer with a verified category 11 figure on the same unit yet."}]
        out.append({"key": "products", "label": "Product use-phase emissions (sold products)", "frameworks": models()["frameworks"]["scope3"], "steps": steps})

    if "financed_emissions" in m:
        fe = m["financed_emissions"]
        out.append({"key": "financed", "label": "Financed / investment-portfolio emissions", "frameworks": models()["frameworks"]["financed"], "steps": [
            {"stage": "Reported", "kind": "reported", "text": f"{_f(fe['value'])} tCO2e in FY{fe['year']}. {fe.get('note') or ''}", "source": _src(fe)},
            {"stage": "Operational meaning", "kind": "calculated", "text": "No portfolio denominator (EVIC or outstanding amount) verified, so no intensity is calculated."},
            {"stage": "Financial impact", "kind": "calculated", "text": "Credit or valuation effects are not computed: no counterparty-level exposure data."}]})
    return out


def actions(p: dict, c: dict, fin_: dict, mdl: dict, bench: dict, pace: dict | None, metrics: dict) -> list[dict]:
    """Rule-selected improvement priorities, each tied to the evidence that triggered it."""
    acts = []
    tr = c.get("ghg_trend")
    if tr and tr["value"] > 0:
        acts.append({"priority": 1, "action": "Reverse the rise in operational emissions", "why": f"Verified Scope 1+2 rose {tr['value']:+.1f}% a year (FY{tr['detail']['from']}–FY{tr['detail']['to']})."})
    if pace and pace["achieved_annual_pct"] < pace["required_annual_pct"]:
        a = pace["achieved_annual_pct"]
        acts.append({"priority": 1, "action": "Close the gap to the stated reduction pace",
                     "why": (f"Scope 1+2 {'fell' if a > 0 else 'rose'} {abs(a):.1f}% a year against a {pace['required_annual_pct']:.1f}% annual reduction implied by "
                             f"'{pace['target']}' (target auto-extracted, indicative).")})
    b = bench.get("kpi")
    if b and b.get("external") and b["external"].get("gap_pct") is not None and b["external"]["gap_pct"] > 10:
        acts.append({"priority": 1, "action": f"Close the gap to the sector reference on {lc(mdl['kpi']['label'])}", "why": b["external"]["text"]})
    fx = {it["key"]: it for it in fin_["items"]}
    x = fx.get("carbon_nz15_2030")
    if x and x["pct_profit"] is not None and x["pct_profit"] >= 10:
        acts.append({"priority": 1, "action": "Publish a costed abatement plan and capex schedule", "why": f"Modelled 2030 carbon cost of {x['pct_profit']:.0f}% of {fin_['profit_base']} under the 1.5°C assumption path."})
    rs = c.get("renewable_share")
    br = bench.get("renewable_share")
    if rs and br and br.get("median") is not None and rs["value"] < br["median"]:
        acts.append({"priority": 2, "action": "Raise the renewable share of energy", "why": f"{rs['value']:.1f}% vs a peer median of {br['median']:.1f}% ({br['group']})."})
    elif rs and rs["value"] < 20 and mdl["key"] not in ("power",):
        acts.append({"priority": 2, "action": "Raise the renewable share of energy", "why": f"Renewable sources provide {rs['value']:.1f}% of energy."})
    for key, lab in (("water_withdrawal_int_rev", "water intensity"), ("energy_int_rev", "energy intensity"), ("ghg_int_rev", "carbon intensity per revenue")):
        bb = bench.get(key)
        if bb and bb.get("position") == "worse" and bb.get("adequacy") in ("full", "provisional"):
            acts.append({"priority": 2, "action": f"Bring {lab} towards the peer median", "why": bb["summary"]})
    if not (p.get("ghg") or {}).get("scope3") and mdl["material"]["scope3"] == "high":
        acts.append({"priority": 2, "action": "Publish an isolated, category-level Scope 3 inventory", "why": "Scope 3 is highly material for the sector and no verified figure could be isolated from the report."})
    if not tr:
        acts.append({"priority": 3, "action": "Report multi-year operational emissions on a consistent boundary", "why": "Only one year of verified Scope 1+2 is available, so progress cannot be measured."})
    if p.get("financial_sector") and "financed_emissions" not in metrics:
        acts.append({"priority": 1, "action": "Disclose PCAF-aligned financed emissions by sector", "why": "Financed emissions are the material footprint of a bank or insurer and could not be verified from the report."})
    seen, out = set(), []
    for a in sorted(acts, key=lambda a: a["priority"]):
        if a["action"] not in seen:
            seen.add(a["action"])
            out.append(a)
    return out[:6]


def coverage(p: dict, ver: dict, mdl: dict) -> dict:
    """Evidence coverage: share of the sector's material indicators that have a verified figure."""
    m = ver["metrics"]
    g = p.get("ghg") or {}
    need = [("Scope 1+2", bool((p.get("ghg_basis") or {}).get("s12"))), ("Energy", "energy" in m),
            ("Renewable energy", "energy_renewable" in m or "renewable_pct" in m)]
    if mdl["material"]["scope3"] in ("high", "medium"):
        need.append(("Scope 3", bool(g.get("scope3"))))
    if mdl["material"]["water"] in ("high", "medium"):
        need.append(("Water withdrawal", "water_withdrawal" in m))
    if mdl["material"]["waste"] in ("high", "medium"):
        need.append(("Waste", "waste" in m))
    if mdl.get("activity"):
        need.append((mdl["activity"]["label"], mdl["activity"]["metric"] in m))
    if mdl.get("kpi"):
        need.append((mdl["kpi"]["label"] + " (reported)", mdl["kpi"]["metric"] in m))
    if p.get("financial_sector"):
        need = [("Financed emissions", "financed_emissions" in m), ("Own-operations energy", "energy" in m)]
    need.append(("Revenue", bool((p.get("fin") or {}).get("revenue"))))
    have = sum(1 for _, ok in need if ok)
    return {"pct": round(100 * have / len(need)), "items": [{"label": l, "verified": ok} for l, ok in need],
            "history": bool(ver["ghg_hist"]) or any(len(x["series"]) > 1 for x in m.values())}
