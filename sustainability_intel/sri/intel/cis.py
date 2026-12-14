"""Climactix Score — impact-driven methodology cis-2.1.

A 1–100 score where HIGHER = BETTER CLIMATE POSITION: lower environmental intensity, more
efficient resource use, lower exposure, demonstrated progress, financial headroom and accountable
governance. It answers:
    How environmentally intensive is the company?   → Environmental Performance
    What climate risks does it face?                 → Climate Risk Exposure
    How efficiently does it use resources?           → Resource & Operational Efficiency
    What progress has it achieved?                   → Transition Performance & Readiness
    What does its value chain carry?                 → Supply-Chain & Value-Chain Impact
    What financial consequences could arise?         → Financial Climate Resilience
    Who is accountable?                              → Governance & Accountability

Rules
* Dimension weights are sector-specific (sector_impact_models.json).
* Disclosure quality, evidence coverage and confidence are SUPPORTING measures with zero weight:
  a comprehensive report earns nothing by itself.
* Environmental intensity is scored twice: absolutely (log-scale anchors across all sectors — a
  cement plant is carbon-intensive whatever its peers do) and relative to sector peers (leader or
  laggard within its industry). A high-emitting company cannot reach a high score on the strength
  of its reporting.
* Disclosed preparedness (transition readiness: targets, plans, capex; supplier engagement) is capped
  at 35% of the dimension, measured against the performance weight that is actually rated (cis-2.1),
  so plans and processes cannot stand in for missing or weak measured impact. Scope 3 transparency is
  shown as context with zero weight (cis-2.1): reporting Scope 3 is disclosure, not impact. Preparedness
  can never rate a dimension on its own: Environmental Performance, Efficiency, Transition and
  Value Chain each need at least one performance indicator (verified figure or calculation on one).
* Missing data is never scored as zero. A dimension is rated if ≥ 50% of its applicable indicator
  weight has data. The score is published only if rated dimensions carry ≥ 70% of the weight,
  Environmental Performance is rated, and Efficiency or Transition is rated.
* Data quality: verified 1.0 · calculated (on verified inputs) 0.95 · report disclosure 0.8 ·
  sensitivity 0.75 · modelled 0.7 · external dataset 0.6 · Climactix sector methodology 0.5.
"""
from __future__ import annotations

import math

from . import impact
from .taxonomy_bands import grade

VERSION = "cis-2.1"
QUALITY = {"verified": 1.0, "calculated": 0.95, "report": 0.8, "sensitivity": 0.75, "modelled": 0.7, "external": 0.6, "methodology": 0.5}
NAMES = {k: n for k, n, _ in impact.models()["dimensions"]}
DEFAULT_W = impact.models()["default_weights"]
DIMENSIONS = [(k, NAMES[k], DEFAULT_W[k]) for k in NAMES]
DIM_MIN_COVERAGE = 0.5
OVERALL_MIN_COVERAGE = 0.7
PERF_REQUIRED = ("env", "efficiency", "transition", "value_chain")
READINESS_CAP = 0.35
# log-scale anchors for absolute intensity (score 100 at `lo`, 0 at `hi`) — Climactix methodology, cross-sector
ANCHORS = {
    "ghg_int_rev": (2, 5000, "tCO2e/US$m"),
    "s3_int_rev": (20, 20000, "tCO2e/US$m"),
    "energy_int_rev": (20, 50000, "GJ/US$m"),
    "water_withdrawal_int_rev": (5, 200000, "m³/US$m"),
}
WATER_W = {"high": 0.20, "medium": 0.10, "low": 0.05}


def clamp(x: float, lo: float = 0, hi: float = 100) -> float:
    return max(lo, min(hi, x))


def log_score(x: float, key: str) -> float:
    lo, hi, _ = ANCHORS[key]
    if x <= 0:
        return 100.0
    return clamp(100 * (math.log10(hi) - math.log10(x)) / (math.log10(hi) - math.log10(lo)))


def ind(key, label, value, weight, kind, quality, basis, source, perf=False, na=False, capped=False):
    """`na` = not applicable for structural reasons (too few comparable peers, no comparator): excluded from coverage, so a small
    benchmark sample does not count against the company, but still counted as missing in confidence.
    `capped` = disclosed preparedness: its weight is limited to READINESS_CAP of the dimension against the rated performance weight."""
    return {"key": key, "label": label, "value": None if value is None else round(clamp(value), 1), "weight": round(weight, 4), "type": kind,
            "quality": quality, "basis": basis, "source": source, "performance": perf, "na": bool(na and value is None), "capped": capped}


def apply_cap(inds: list) -> None:
    """Scale capped (disclosed-preparedness) indicators so together they carry at most READINESS_CAP of the dimension,
    measured against the performance weight that has data. The nominal weight is kept for transparency."""
    cap = [x for x in inds if x["capped"]]
    if not cap:
        return
    perf_rated = sum(x["weight"] for x in inds if x["performance"] and x["value"] is not None)
    nominal = sum(x["weight"] for x in cap)
    allowed = READINESS_CAP / (1 - READINESS_CAP) * perf_rated
    f = min(1.0, allowed / nominal) if nominal else 1.0
    for x in cap:
        x["nominal_weight"] = x["weight"]
        x["weight"] = round(x["weight"] * f, 4)


def _rel(bench: dict, key: str):
    """Sector-relative score (peer percentile, 100 = best) if at least 3 peers."""
    b = bench.get(key)
    if not b or b.get("percentile") is None:
        return None, b
    return b["percentile"], b


def compute(p: dict, orbit: dict, vec: dict, prism: dict, atlas: dict, imp: dict, bench: dict) -> dict:
    fs = p["financial_sector"]
    mdl = imp["sector"]
    c = imp["calc"]
    m = imp["metrics"]
    weights = mdl["weights"]
    na_fs = "Not applicable to banks and insurers: their material footprint is financed emissions."
    dims: dict[str, list] = {}

    # 1. Environmental Performance ─────────────────────────────────────────────
    if fs:
        fe = m.get("financed_emissions")
        dims["env"] = [ind("financed_int", "Financed-emissions intensity vs peers", None, 1.0, "performance", "verified",
                           ("Absolute financed emissions verified, but no portfolio denominator (EVIC or outstanding amount) — intensity cannot be compared"
                            if fe else "Financed emissions not disclosed in a verifiable, isolated form"), "Report (PCAF)", True)]
    else:
        g = c.get("ghg_int_rev")
        rel_key = next((k for k in ("kpi", "ghg_int_activity", "ghg_int_rev") if (bench.get(k) or {}).get("percentile") is not None), None)
        rel, rb = _rel(bench, rel_key) if rel_key else (None, None)
        ref = (bench.get("kpi") or {}).get("external")
        has_ref = any(r["metric"] == (mdl.get("kpi") or {}).get("metric") for r in mdl.get("external_refs") or [])
        w = c.get("water_withdrawal_int_rev")
        env = [
            ind("ghg_abs", "Carbon intensity — absolute (Scope 1+2 per US$m revenue)", None if not g else log_score(g["value"], "ghg_int_rev"), 0.35, "performance", "calculated",
                f"{g['value']:,.1f} tCO2e/US$m on log scale: 2 scores 100, 5,000 scores 0 (cross-sector anchors)" if g else "Verified Scope 1+2 or revenue not available",
                "Verified GHG ÷ verified revenue", True),
            ind("ghg_rel", "Carbon intensity — relative to sector peers", rel, 0.30, "performance", "calculated",
                (f"Percentile {rel:.0f} of {rb['n']} {mdl['label']} companies on {impact.lc(rb['label'])}" + (" (provisional)" if rb["adequacy"] == "provisional" else ""))
                if rel is not None else "Not scored: fewer than 3 sector peers with a comparable verified value (benchmark limitation)", "Sector benchmark", True,
                na=bool(g)),
        ]
        if has_ref:
            env.append(ind("ghg_ref", f"{mdl['kpi']['label']} vs published sector reference",
                           None if not ref else clamp(100 * (1.5 - (1 + ref["gap_pct"] / 100))), 0.15, "performance", "calculated",
                           (ref["text"] + " Score: ratio 0.5 → 100, 1.0 → 50, 1.5 → 0.") if ref else "Company does not report the sector KPI on a comparable unit",
                           "Reported KPI + external reference", True))
        env.append(ind("water_abs", "Water withdrawal intensity (m³ per US$m revenue)", None if not w else log_score(w["value"], "water_withdrawal_int_rev"),
                       WATER_W[mdl["material"]["water"]], "performance", "calculated",
                       f"{w['value']:,.0f} m³/US$m on log scale: 5 scores 100, 200,000 scores 0; sector water materiality {mdl['material']['water']}" if w else "Verified water withdrawal or revenue not available",
                       "Verified water ÷ verified revenue", True))
        dims["env"] = env

    # 2. Climate Risk Exposure (ORBIT, inverted) ───────────────────────────────
    ph, tr = orbit["physical"], orbit["transition"]
    dims["exposure"] = [
        ind("phys", "Physical exposure (domicile country + sector)", 100 - ph["exposure"], 0.5, "exposure", "external",
            f"ND-GAIN exposure percentile {ph['components']['country_exposure_percentile']} for {p['country']} (domicile proxy) and sector physical level {ph['components']['sector_physical_level']}/5. Low confidence: no asset locations.",
            "ND-GAIN 2026 · Climactix sector profile"),
        ind("trans", "Transition exposure (sector sensitivity + carbon intensity)", 100 - tr["exposure"], 0.5, "exposure",
            "calculated" if tr["components"]["intensity_percentile"] is not None else "methodology",
            f"Sector transition level {tr['components']['sector_transition_level']}/5" + (f"; carbon-intensity percentile {tr['components']['intensity_percentile']} of {tr['components']['intensity_peers']} companies" if tr["components"]["intensity_percentile"] is not None else " (sector-level estimate only)"),
            "ORBIT"),
    ]

    # 3. Resource & Operational Efficiency ─────────────────────────────────────
    e = c.get("energy_int_rev")
    erel, eb = _rel(bench, "energy_int_rev")
    rs = c.get("renewable_share")
    eff = [
        ind("energy_abs", "Energy intensity — absolute (GJ per US$m revenue)", None if not e else log_score(e["value"], "energy_int_rev"), 0.30, "performance", "calculated",
            f"{e['value']:,.0f} GJ/US$m on log scale: 20 scores 100, 50,000 scores 0" if e else "Verified energy or revenue not available", "Verified energy ÷ verified revenue", True),
        ind("energy_rel", "Energy intensity — relative to sector peers", erel, 0.15, "performance", "calculated",
            f"Percentile {erel:.0f} of {eb['n']} peers" + (" (provisional)" if eb["adequacy"] == "provisional" else "") if erel is not None else "Not scored: fewer than 3 sector peers (benchmark limitation)",
            "Sector benchmark", True, na=bool(e)),
        ind("renewable", "Renewable share of energy", None if not rs else rs["value"], 0.30, "performance", "verified" if rs and rs["kind"] == "reported" else "calculated",
            f"{rs['value']:.1f}% ({impact.lc(rs['basis'])}); the share is the score" if rs else "Renewable energy not verified", "Verified energy figures", True),
    ]
    ek = mdl.get("efficiency_kpi")
    if ek:
        val, basis, na = None, f"{ek['label']} not reported", False
        if ek["metric"] in m:
            x = m[ek["metric"]]
            ext = (bench.get("eff_kpi") or {}).get("external")
            pr = (bench.get("eff_kpi") or {}).get("percentile")
            if ext:
                val = clamp(100 * (1.5 - (1 + ext["gap_pct"] / 100)))
                basis = ext["text"] + " Score: ratio 0.5 → 100, 1.0 → 50, 1.5 → 0."
            elif ek["metric"] == "kpi_tsr":
                val, basis = 2 * x["value"], f"Thermal substitution {x['value']:.0f}% — 50% or more scores 100 (Climactix anchor)"
            elif pr is not None:
                val, basis = pr, f"Percentile {pr:.0f} among sector peers"
            else:
                basis, na = f"{x['value_as_reported']} {x['unit']} reported; not scored — no peer or reference on the same unit (benchmark limitation)", True
        eff.append(ind("eff_kpi", ek["label"], val, 0.15, "performance", "verified", basis, "Reported sector KPI", True, na=na))
    if mdl["material"]["waste"] in ("high", "medium"):
        wr = c.get("waste_recycled_share")
        eff.append(ind("waste_circ", "Waste recycled or reused", None if not wr else wr["value"], 0.10, "performance", "calculated",
                       f"{wr['value']:.0f}% of waste generated" if wr else "Recycled share not verified", "Verified waste figures", True))
    dims["efficiency"] = eff

    # 4. Transition Performance & Readiness ────────────────────────────────────
    gt, kt, rt = c.get("ghg_trend"), c.get("kpi_trend"), c.get("renewable_trend")
    trans = [ind("ghg_trend", "Achieved change in Scope 1+2 (annualised)", None if not gt else 50 - 5 * gt["value"], 0.35, "performance", "calculated",
                 f"{gt['value']:+.1f}%/yr ({gt['basis']}); −10%/yr scores 100, flat 50, +10%/yr 0" if gt else "Only one year of verified Scope 1+2", "Verified multi-year GHG", True)]
    if mdl.get("kpi"):
        trans.append(ind("kpi_trend", f"Achieved change in {impact.lc(mdl['kpi']['label'])}", None if not kt else 50 - 5 * kt["value"], 0.15, "performance", "calculated",
                         f"{kt['value']:+.1f}%/yr ({kt['basis']})" if kt else "No multi-year sector KPI reported", "Reported sector KPI series", True))
    trans.append(ind("renew_trend", "Change in renewable share", None if not rt else 50 + 10 * rt["value"], 0.15, "performance", "calculated",
                     f"{rt['value']:+.1f} pp/yr ({rt['basis']}); +5 pp/yr scores 100, 0 scores 50" if rt else "No multi-year renewable figures", "Verified energy series", True))
    perf_w = sum(x["weight"] for x in trans)
    trans.append(ind("readiness", "Readiness: targets, SBTi, transition plan, capex, carbon price (disclosed)", tr["preparedness"],
                     READINESS_CAP / (1 - READINESS_CAP) * perf_w, "preparedness", "report",
                     "Disclosure-derived; capped at 35% of the dimension's rated weight so plans cannot substitute for achieved change", "ORBIT preparedness", capped=True))
    dims["transition"] = trans

    # 5. Supply-Chain & Value-Chain Impact (ATLAS) ─────────────────────────────
    s3 = c.get("s3_int_rev")
    srel, sb = _rel(bench, "s3_int_rev")
    dims["value_chain"] = [
        ind("s3_abs", "Scope 3 intensity — absolute (per US$m revenue)", None if fs or not s3 else log_score(s3["value"], "s3_int_rev"), 0.30, "performance", "calculated",
            na_fs if fs else (f"{s3['value']:,.0f} tCO2e/US$m on log scale: 20 scores 100, 20,000 scores 0" if s3 else "Verified Scope 3 or revenue not available"), "Verified Scope 3 ÷ revenue", True),
        ind("s3_rel", "Scope 3 intensity — relative to sector peers", None if fs else srel, 0.20, "performance", "calculated",
            na_fs if fs else (f"Percentile {srel:.0f} of {sb['n']} peers" if srel is not None else "Not scored: fewer than 3 sector peers (benchmark limitation)"), "Sector benchmark", True,
            na=bool(s3) and not fs),
        ind("s3_transp", "Scope 3 transparency (context, zero weight)", atlas["transparency"], 0.0, "disclosure", "verified" if atlas["scope3"]["status"] == "verified" else "report",
            {"verified": "Scope 3 figure verified", "located": "Scope 3 disclosed but not isolated", "not_disclosed": "Scope 3 not disclosed"}[atlas["scope3"]["status"]] +
            " — reporting is disclosure, not impact: shown for context, no weight", "Report + Climactix verification"),
        ind("supplier", "Supplier engagement disclosed", atlas["preparedness"], READINESS_CAP / (1 - READINESS_CAP) * 0.50, "preparedness", "report",
            "Supplier ESG assessment, Scope 3 engagement, supplier decarbonisation, traceability, procurement policy; capped at 35% of the dimension's rated weight", "Report disclosures",
            capped=True),
    ]

    # 6. Financial Climate Resilience (VECTOR / LEDGER) ────────────────────────
    fx = {it["key"]: it for it in imp["financial"]["items"]}
    nz = fx.get("carbon_nz15_2030")
    en = fx.get("energy_per_1")
    fin = p.get("fin") or {}
    rev, ebitda, ebit = fin.get("revenue"), fin.get("ebitda"), fin.get("operating_profit")
    margin, mlabel, full = None, "EBITDA margin", 30
    if rev and ebitda:
        margin = 100 * ebitda["value"] / rev["value"]
    elif rev and ebit:
        margin, mlabel, full = 100 * ebit["value"] / rev["value"], "Operating (EBIT) margin — EBITDA not reported", 20
    dims["financial"] = [
        ind("carbon_cost", "Carbon-cost absorption (1.5°C path, 2030, % of profit)", None if fs or not nz or nz["pct_profit"] is None else 100 - 2 * nz["pct_profit"], 0.40, "exposure", "modelled",
            na_fs if fs else (f"{nz['pct_profit']:.1f}% of {imp['financial']['profit_base']} → 100 − 2×; 50% or more scores 0" if nz and nz["pct_profit"] is not None else "VECTOR needs verified Scope 1+2 and EBITDA / operating profit"),
            "VECTOR (modelled)"),
        ind("energy_cost", "Energy-cost sensitivity (per US$1/GJ, % of profit)", None if fs or not en or en["pct_profit"] is None else 100 - 10 * en["pct_profit"], 0.25, "exposure", "sensitivity",
            na_fs if fs else (f"{en['pct_profit']:.2f}% of {imp['financial']['profit_base']} per US$1/GJ → 100 − 10×; 10% or more scores 0" if en and en["pct_profit"] is not None else "Verified energy and EBITDA needed"),
            "Verified energy × unit cost"),
        ind("margin", mlabel, None if fs or margin is None else margin / full * 100, 0.35, "capacity", "verified",
            "Not applicable to banks and insurers" if fs else (f"{margin:.1f}% → {full}% or more scores 100" if margin is not None else "Verified EBITDA / operating profit not available"), "Verified financials"),
    ]

    # 7. Governance & Accountability ───────────────────────────────────────────
    gov_keys = ("climate_governance", "esg_committee", "esg_remuneration")
    oversight = 100 * sum(float((p["ind"].get(k) or {}).get("points") or 0) for k in gov_keys) / len(gov_keys)
    dims["governance"] = [
        ind("oversight", "Board oversight & climate-linked incentives", oversight, 0.35, "preparedness", "report", "Board climate oversight, sustainability committee, ESG-linked remuneration", "Report disclosures"),
        ind("assurance", "External assurance", p["sri"]["dimensions"].get("assurance", {}).get("score"), 0.30, "disclosure", "report", "Assurance level, provider, GHG scope, methodology", "Report disclosures"),
        ind("credibility", "Narrative credibility (PRISM)", prism["scores"]["narrative_credibility"], 0.35, "disclosure", "report",
            f"Greenwashing risk {prism['scores']['greenwashing_risk']}, consistency {prism['scores']['consistency']}, evidence-backed claims {prism['scores']['evidence_backed_pct']}%"
            if prism["scores"]["narrative_credibility"] is not None else "No climate claims to assess", "PRISM"),
    ]

    # ── Aggregate ──────────────────────────────────────────────────────────────
    out_dims, rated_w, total, qual_num, qual_den = [], 0.0, 0.0, 0.0, 0.0
    for key, name, _ in DIMENSIONS:
        w = weights[key]
        inds = dims[key]
        apply_cap(inds)
        tot_w_all = sum(x["weight"] for x in inds)
        tot_w = sum(x["weight"] for x in inds if not x["na"])
        avail = [x for x in inds if x["value"] is not None and x["weight"] > 0]  # zero-weight context indicators are shown, not scored
        cov = sum(x["weight"] for x in avail) / tot_w if tot_w else 0
        score = sum(x["value"] * x["weight"] for x in avail) / sum(x["weight"] for x in avail) if avail else None
        perf_ok = key not in PERF_REQUIRED or any(x["performance"] for x in avail)
        rated = cov >= DIM_MIN_COVERAGE and score is not None and perf_ok and w > 0
        for x in inds:
            qual_den += w * x["weight"] / tot_w_all
            if x["value"] is not None:
                qual_num += w * x["weight"] / tot_w_all * QUALITY[x["quality"]]
        if rated:
            rated_w += w
            total += w * score
        status = "rated" if rated else ("no_performance_data" if avail and not perf_ok else "insufficient_data" if avail else "not_available")
        out_dims.append({"key": key, "name": name, "weight": w, "score": round(score, 1) if rated else None, "raw_score": round(score, 1) if score is not None else None,
                         "coverage": round(100 * cov, 0), "rated": rated, "indicators": inds, "status": status})
    d = {x["key"]: x for x in out_dims}
    reasons = []
    if not d["env"]["rated"]:
        reasons.append("Environmental Performance cannot be rated from verified data" + (" (no verifiable financed-emissions intensity)" if fs else ""))
    if not (d["efficiency"]["rated"] or d["transition"]["rated"]):
        reasons.append("neither Resource Efficiency nor Transition Performance has enough verified performance data")
    if rated_w < OVERALL_MIN_COVERAGE:
        reasons.append(f"rated dimensions cover {round(100 * rated_w)}% of the weight (minimum {int(100 * OVERALL_MIN_COVERAGE)}%)")
    rated_overall = not reasons
    overall = round(clamp(total / rated_w, 1, 100), 0) if rated_overall else None
    confidence = round(100 * qual_num / qual_den, 0) if qual_den else 0
    contrib = [(x, dd["weight"] * x["weight"]) for dd in out_dims if dd["rated"] for x in dd["indicators"] if x["value"] is not None and x["weight"] > 0]
    pos = sorted([q for q in contrib if q[0]["value"] >= 65], key=lambda q: -q[0]["value"] * q[1])[:4]
    neg = sorted([q for q in contrib if q[0]["value"] < 45], key=lambda q: (q[0]["value"], -q[1]))[:4]
    missing = [{"dimension": dd["name"], "indicator": x["label"], "basis": x["basis"], "benchmark_limitation": x["na"]}
               for dd in out_dims for x in dd["indicators"] if x["value"] is None]
    return {
        "version": VERSION, "score": overall, "grade": grade(overall) if overall is not None else None, "rated": rated_overall,
        "rated_weight_pct": round(100 * rated_w, 0), "confidence": confidence,
        "confidence_band": "High" if confidence >= 70 else "Medium" if confidence >= 50 else "Low",
        "not_rated_reason": None if rated_overall else ("Not published: " + "; ".join(reasons) + "."),
        "qualified_assessment": None if rated_overall else [{"dimension": x["name"], "score": x["score"]} for x in out_dims if x["rated"]],
        "sector": {"key": mdl["key"], "label": mdl["label"]}, "weights": weights,
        "dimensions": out_dims,
        "supporting": {
            "disclosure_quality": {"score": p["sri"]["overall"], "band": p["sri"]["band"], "methodology": p["sri"]["methodology"],
                                   "note": "Report quality (Module 11). Shown for context; zero weight in the score."},
            "evidence_coverage": imp["coverage"],
        },
        "positives": [{"label": q[0]["label"], "value": q[0]["value"], "type": q[0]["type"]} for q in pos],
        "risks": [{"label": q[0]["label"], "value": q[0]["value"], "type": q[0]["type"]} for q in neg],
        "missing": missing,
        "history": {"available": bool(imp["calc"].get("ghg_trend")),
                    "note": "Score history needs prior-year reports; achieved change in emissions and energy is measured from the multi-year tables inside the current report."},
        "label": "Climactix analytical assessment (cis-2.1, impact-driven). Not a credit rating, certification or investment recommendation.",
    }
