"""Climactix Disclosure Score — methodology climactix-disclosure-score-1.0.

What the score measures: the quality, completeness, specificity and credibility
of what a company discloses in the collected report. It is NOT a measure of
environmental performance: a company with high emissions that reports them
completely and with assurance scores well; reported performance is shown next to
the score but never enters it.

Rules (brief §4, CLAUDE.md scoring rules):
* each indicator earns points for evidence quality (quantitative figure > specific
  narrative > generic mention > index reference only > nothing);
* missing disclosures are itemised as a separate, transparent penalty, never
  treated as zero emissions or as evidence of poor performance;
* report length is not an input; an indicator counts once however often it appears;
* every point traces to a page reference and excerpt;
* the output is a Climactix analytical assessment, not a certification or rating
  issued under any regulatory regime.
"""
from __future__ import annotations

from datetime import date

from . import config
from .taxonomy import DIM_NAME, DIM_WEIGHT, DIMENSIONS, IND, band

TODAY = date(2026, 12, 8)

VALUE_KEYS = {
    "scope1": ["scope1"], "scope2": ["scope2_market", "scope2", "scope2_location"], "scope3": ["scope3"],
    "total_ghg": ["total_ghg"], "energy": ["energy"], "water_withdrawal": ["water_withdrawal"],
    "water_consumption": ["water_consumption"], "waste_generated": ["waste_generated"],
    "renewable_share": ["renewable_share"], "waste_recycled": ["waste_recycled_pct"], "gender_workforce": ["women_workforce"],
}
CORE_GHG = ("scope1", "scope2", "scope3")


def _value_for(ind_key: str, values: dict) -> dict | None:
    for k in VALUE_KEYS.get(ind_key, []):
        v = values.get(k)
        if v and v.get("verification_status") != "rejected":
            return v
    return None


def _months_since(iso: str) -> int:
    y, m, _ = (int(x) for x in iso.split("-"))
    return (TODAY.year - y) * 12 + TODAY.month - m


def score_indicator(d: dict, raw: dict, values: dict, src: dict) -> dict:
    key, kind = d["key"], d["kind"]
    ev = raw["indicators"].get(key, {"status": "not_found"})
    out = {"key": key, "label": d["label"], "dimension": d["dimension"], "weight": d["weight"], "kind": kind,
           "status": ev.get("status", "not_found"), "page": ev.get("page"), "excerpt": ev.get("excerpt"),
           "recommendation": d["recommendation"]}
    pts, basis = 0.0, "Not found in the report"
    if kind == "quant":
        v = _value_for(key, values)
        if v:
            pts = 1.0
            basis = f"Quantitative figure reported ({v['value_as_reported']} {v['unit_as_reported']}, p.{v['page']})"
            out.update(page=v["page"], excerpt=v.get("excerpt") or out["excerpt"], value=v["value"], unit=v["unit"],
                       verification_status=v.get("verification_status", "auto_extracted"))
            out["status"] = "disclosed"
        elif ev.get("status") == "disclosed" and ev.get("quantitative_context"):
            pts, basis = 0.8, "Quantitative disclosure located; figure not isolated by the extractor"
        elif ev.get("status") == "disclosed":
            pts, basis = 0.45, "Mentioned without a reported figure"
        elif ev.get("status") == "referenced_only":
            pts, basis = 0.2, "Referenced only in a content index"
    elif kind == "qual":
        if ev.get("status") == "disclosed":
            # Full credit needs a quantified statement near the disclosure or sustained treatment
            # A passing mention earns partial credit. The number of pages mentioning a topic is
            # deliberately NOT used: it would reward report length rather than disclosure quality.
            strong = bool(ev.get("specific"))
            pts = 1.0 if strong else 0.6
            basis = "Substantive disclosure with specifics" if strong else "Generic / passing mention"
        elif ev.get("status") == "referenced_only":
            pts, basis = 0.3, "Referenced only in a content index"
    elif kind == "target":
        t = raw["targets"]
        if key == "net_zero":
            nz = t.get("net_zero")
            if nz:
                pts, basis = 1.0, f"Net-zero target year {nz['target_year']} stated (p.{nz['page']})"
                out.update(page=nz["page"], excerpt=nz["excerpt"], status="disclosed")
            elif ev.get("status") == "disclosed":
                pts, basis = 0.4, "Net-zero / neutrality referenced without a dated target"
        elif key == "interim_target":
            it = t.get("interim") or []
            with_base = [x for x in it if x.get("base_year")]
            if with_base:
                x = with_base[0]
                pts, basis = 1.0, f"{x['reduction_pct']:g}% reduction by {x['target_year']} vs {x['base_year']} (p.{x['page']})"
                out.update(page=x["page"], excerpt=x["excerpt"], status="disclosed")
            elif it:
                x = it[0]
                pts, basis = 0.7, f"{x['reduction_pct']:g}% reduction by {x['target_year']}; base year not stated alongside (p.{x['page']})"
                out.update(page=x["page"], excerpt=x["excerpt"], status="disclosed")
            elif ev.get("status") == "disclosed":
                pts, basis = 0.4, "Reduction ambition referenced without quantified target"
        else:
            if ev.get("status") == "disclosed":
                pts, basis = (1.0, "Dated target stated") if ev.get("specific") else (0.5, "Target referenced without specifics")
    elif kind == "derived":
        if key == "historical_data":
            yrs = max((len(values[k].get("header_years") or []) for k in values if k in ("scope1", "scope2", "scope2_market", "scope3", "energy", "water_withdrawal")), default=0)
            pts = 1.0 if yrs >= 3 else 0.7 if yrs == 2 else 0.0
            basis = f"{yrs} reporting years presented in data tables" if yrs else "No multi-year data table detected"
            out["status"] = "disclosed" if yrs >= 2 else "not_found"
        elif key == "assurance_level":
            lvl = raw["assurance"].get("level")
            pts = {"reasonable": 1.0, "mixed (limited and reasonable)": 0.9, "limited": 0.7, "unspecified": 0.4}.get(lvl, 0.0)
            basis = f"Assurance level: {lvl}" if lvl else "No assurance statement found"
            out.update(status="disclosed" if lvl else "not_found", page=raw["assurance"].get("page"), excerpt=raw["assurance"].get("excerpt"))
        elif key == "assurance_provider":
            prov = raw["assurance"].get("providers") or []
            pts = 1.0 if prov else 0.0
            basis = f"Provider named: {', '.join(prov)}" if prov else "Assurance provider not identified"
            out["status"] = "disclosed" if prov else "not_found"
        elif key == "data_recency":
            mo = _months_since(src["period_end"])
            pts = 1.0 if mo <= 12 else 0.7 if mo <= 24 else 0.4 if mo <= 36 else 0.1
            basis = f"Reporting period ended {src['period_end']} ({mo} months before assessment)"
            out["status"] = "disclosed"
    out["points"] = round(pts, 3)
    out["basis"] = basis
    return out


def score_frameworks(raw: dict) -> tuple[float, list]:
    fws = raw["frameworks"]
    total = min(100, sum(f["points"] for f in fws if f["framework"] not in ("SDG", "UNGC")) + min(4, sum(f["points"] for f in fws if f["framework"] in ("SDG", "UNGC"))))
    return float(total), fws


def flags(raw: dict, values: dict, inds: dict) -> list[dict]:
    """Claim–evidence consistency checks. Analytical observations, not findings of wrongdoing."""
    out = []
    nz = raw["targets"].get("net_zero")
    if nz and not _value_for("scope3", values) and inds["scope3"]["points"] < 0.8:
        out.append({"code": "NZ_WITHOUT_SCOPE3", "severity": "elevated", "text": f"Net-zero target ({nz['target_year']}) stated, but Scope 3 emissions are not quantified in the report."})
    if nz and not raw["targets"].get("interim"):
        out.append({"code": "NZ_WITHOUT_INTERIM", "severity": "moderate", "text": "Long-term net-zero target without a quantified interim (e.g. 2030) reduction target in the report."})
    if nz and nz.get("other_years_stated"):
        out.append({"code": "MULTIPLE_TARGET_YEARS", "severity": "info", "text": f"Report cites more than one net-zero/neutrality year ({', '.join(str(y) for y in [nz['target_year']] + nz['other_years_stated'])}); may reflect different scopes or entities — check excerpts."})
    if not raw["assurance"].get("level"):
        out.append({"code": "NO_ASSURANCE", "severity": "elevated", "text": "No independent assurance statement found in the report; reported figures are unverified by a third party."})
    elif inds["ghg_assured"]["points"] == 0:
        out.append({"code": "GHG_NOT_IN_ASSURANCE", "severity": "moderate", "text": "Assurance statement present, but GHG data could not be confirmed within its scope."})
    if inds["transition_plan"]["points"] > 0 and inds["climate_capex"]["points"] == 0:
        out.append({"code": "PLAN_WITHOUT_CAPEX", "severity": "moderate", "text": "Transition plan referenced without disclosed climate-related capital expenditure."})
    if inds["scenario_analysis"]["points"] > 0 and inds["financial_impact"]["points"] == 0:
        out.append({"code": "SCENARIO_WITHOUT_FINANCIALS", "severity": "info", "text": "Scenario analysis referenced, but financial effects of climate risks are not quantified."})
    return out


def compute(src: dict, raw: dict, values: dict) -> dict:
    inds = {d["key"]: score_indicator(d, raw, values, src) for d in IND}
    fw_score, fws = score_frameworks(raw)
    dims = {}
    for did, name, w in DIMENSIONS:
        if did == "frameworks":
            dims[did] = {"id": did, "name": name, "weight": w, "score": round(fw_score, 1), "missing_penalty": round(100 - fw_score, 1),
                         "partial_deduction": 0.0, "indicators": [], "frameworks": fws, "completeness": round(min(1.0, len(fws) / 6) * 100, 1)}
            continue
        items = [i for i in inds.values() if i["dimension"] == did]
        W = sum(i["weight"] for i in items)
        earned = sum(i["weight"] * i["points"] for i in items)
        missing = sum(i["weight"] for i in items if i["points"] == 0)
        partial = sum(i["weight"] * (1 - i["points"]) for i in items if i["points"] > 0)
        dims[did] = {"id": did, "name": name, "weight": w, "score": round(100 * earned / W, 1),
                     "missing_penalty": round(100 * missing / W, 1), "partial_deduction": round(100 * partial / W, 1),
                     "completeness": round(100 * sum(i["weight"] for i in items if i["points"] > 0) / W, 1),
                     "indicators": [i["key"] for i in items]}
    overall = round(max(1.0, min(100.0, sum(dims[d]["score"] * DIM_WEIGHT[d] for d in dims))), 1)
    scorable = [i for i in inds.values()]
    Wall = sum(i["weight"] * DIM_WEIGHT[i["dimension"]] for i in scorable)
    completeness = 100 * sum(i["weight"] * DIM_WEIGHT[i["dimension"]] for i in scorable if i["points"] > 0) / Wall
    quant = [i for i in scorable if i["kind"] == "quant"]
    quant_share = 100 * sum(1 for i in quant if i.get("value") is not None) / len(quant)
    transparency = round(0.5 * completeness + 0.3 * quant_share + 0.2 * fw_score, 1)
    climate_intel = round((dims["climate_risk"]["score"] * 20 + dims["decarbonisation"]["score"] * 10) / 30, 1)

    # Confidence: how much the score can be relied on (not how good the company is).
    tl = raw["meta"]["text_layer_coverage"]
    strong_pts = sum(i["weight"] * DIM_WEIGHT[i["dimension"]] * i["points"] for i in scorable
                     if i.get("value") is not None or "specifics" in i["basis"] or "Dated" in i["basis"] or i["kind"] == "derived")
    all_pts = sum(i["weight"] * DIM_WEIGHT[i["dimension"]] * i["points"] for i in scorable) or 1
    ghg_disclosed = [k for k in CORE_GHG if inds[k].get("value") is not None]
    ghg_verified = [k for k in ghg_disclosed if inds[k].get("verification_status") == "analyst_verified"]
    verif = (len(ghg_verified) / len(ghg_disclosed)) if ghg_disclosed else 0.0
    recency = inds["data_recency"]["points"]
    assured = 1.0 if raw["assurance"].get("level") else 0.0
    conf_components = {"text_layer_coverage": round(tl, 3), "evidence_strength": round(strong_pts / all_pts, 3),
                       "core_metric_verification": round(verif, 3), "data_recency": recency, "external_assurance": assured}
    conf_w = {"text_layer_coverage": 0.2, "evidence_strength": 0.3, "core_metric_verification": 0.25, "data_recency": 0.15, "external_assurance": 0.1}
    confidence = round(100 * sum(conf_components[k] * conf_w[k] for k in conf_w), 1)
    conf_band = "High" if confidence >= 75 else "Medium" if confidence >= 55 else "Low"

    missing = sorted([i for i in scorable if i["points"] == 0], key=lambda i: -i["weight"] * DIM_WEIGHT[i["dimension"]])
    partial = sorted([i for i in scorable if 0 < i["points"] < 0.8], key=lambda i: -(1 - i["points"]) * i["weight"] * DIM_WEIGHT[i["dimension"]])
    strengths = sorted([dims[d] for d in dims if dims[d]["score"] >= 75], key=lambda x: -x["score"])
    weaknesses = sorted([dims[d] for d in dims if dims[d]["score"] < 50], key=lambda x: x["score"])
    recs = [{"indicator": i["label"], "dimension": DIM_NAME[i["dimension"]], "priority": "High" if i["weight"] * DIM_WEIGHT[i["dimension"]] >= 0.2 else "Medium",
             "action": i["recommendation"], "status": "missing" if i["points"] == 0 else "partial"} for i in (missing + partial)[:10]]

    return {
        "company_id": src["id"], "methodology_version": config.SCORING_VERSION, "engine_version": config.ENGINE_VERSION,
        "overall": overall, "band": band(overall),
        "scores": {"overall": overall, "environmental": dims["environmental"]["score"], "climate_intelligence": climate_intel,
                   "social": dims["social"]["score"], "governance": dims["governance"]["score"], "supply_chain": dims["supply_chain"]["score"],
                   "disclosure_transparency": transparency, "assurance_credibility": dims["assurance"]["score"]},
        "dimensions": dims, "indicators": inds,
        "data_completeness": round(completeness, 1), "quantitative_share": round(quant_share, 1),
        "confidence": confidence, "confidence_band": conf_band, "confidence_components": conf_components, "confidence_weights": conf_w,
        "missing_disclosures": [{"key": i["key"], "label": i["label"], "dimension": DIM_NAME[i["dimension"]], "recommendation": i["recommendation"]} for i in missing],
        "partial_disclosures": [{"key": i["key"], "label": i["label"], "dimension": DIM_NAME[i["dimension"]], "basis": i["basis"]} for i in partial],
        "strengths": [{"dimension": s["name"], "score": s["score"]} for s in strengths],
        "weaknesses": [{"dimension": w["name"], "score": w["score"]} for w in weaknesses],
        "recommendations": recs, "flags": flags(raw, values, inds),
        "label": "Climactix analytical assessment of disclosure quality — not a certification, credit rating or regulatory rating.",
    }
