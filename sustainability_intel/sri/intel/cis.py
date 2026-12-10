"""Climactix Climate Intelligence Score™ (CIS) — methodology cis-1.0.

A 1–100 score where HIGHER = STRONGER CLIMATE POSITION (lower risk, better
performance, better managed). It consolidates the products; it is not an average
of disclosure scores, and disclosure quality carries only 10% of the weight.

Every indicator is typed so that performance, exposure, preparedness, capacity and
disclosure are never conflated, and carries a data-quality factor:
    verified 1.0 · report 0.8 · modelled 0.7 · external 0.6 · methodology 0.5
Coverage rules (missing data is never scored as zero):
    a dimension is rated only if ≥ 50% of its indicator weight has data;
    the overall score is published only if rated dimensions carry ≥ 70% of the weight
    AND at least one hard-data dimension (Environmental Performance or Financial
    Resilience) is rated — otherwise the score would rest on disclosure-derived evidence.
Confidence = weight-averaged data quality × coverage (High ≥ 70, Medium ≥ 50, Low).
"""
from __future__ import annotations

import math

from .taxonomy_bands import grade

VERSION = "cis-1.0"
QUALITY = {"verified": 1.0, "report": 0.8, "modelled": 0.7, "external": 0.6, "methodology": 0.5}
DIMENSIONS = [
    ("disclosure", "Disclosure Quality", 0.10),
    ("performance", "Environmental Performance", 0.15),
    ("physical", "Physical Climate Risk", 0.15),
    ("transition", "Transition Risk", 0.20),
    ("financial", "Financial Resilience", 0.15),
    ("value_chain", "Value Chain Exposure", 0.10),
    ("governance", "Governance & Credibility", 0.15),
]
DIM_MIN_COVERAGE = 0.5
OVERALL_MIN_COVERAGE = 0.7
HARD_DATA = ("performance", "financial")  # at least one must be rated for the CIS to be published


def clamp(x: float, lo: float = 0, hi: float = 100) -> float:
    return max(lo, min(hi, x))


def ind(key, label, value, weight, kind, quality, basis, source):
    return {"key": key, "label": label, "value": None if value is None else round(clamp(value), 1), "weight": weight, "type": kind,
            "quality": quality, "basis": basis, "source": source}


ARCHETYPE_MIN_PEERS = 3
SECTOR_MIN_PEERS = 4


def peer_rank(peers: dict, cid: str, key: str):
    """Percentile (0 = lowest value) of a metric within the company's peer group.

    Peer group = companies of the same sector archetype if at least 3 have the metric;
    otherwise the broad repository sector if at least 4 have it; otherwise not rated.
    Returns (percentile, n, group_label) or (None, n, reason)."""
    arch = (peers.get("archetype") or {}).get(key) or {}
    sec = (peers.get("sector") or {}).get(key) or {}
    if cid in arch and len(arch) >= ARCHETYPE_MIN_PEERS:
        vals, label = arch, f"{peers.get('archetype_label')} peers"
    elif cid in sec and len(sec) >= SECTOR_MIN_PEERS:
        vals, label = sec, f"broad {peers.get('sector_label')} sector (mixed business models)"
    else:
        return None, len(sec), None
    v = vals[cid]
    others = sorted(vals.values())
    below = sum(1 for x in others if x < v)
    equal = sum(1 for x in others if x == v)
    return 100 * (below + 0.5 * (equal - 1)) / (len(others) - 1), len(others), label


def compute(p: dict, orbit: dict, vec: dict, prism: dict, atlas: dict, peers: dict) -> dict:
    cid = p["id"]
    fs = p["financial_sector"]
    dims = {}

    # 1. Disclosure quality
    dims["disclosure"] = [ind("sri", "Climactix disclosure score (report quality)", p["sri"]["overall"], 1, "disclosure", "report",
                              f"{p['sri']['overall']} / 100 ({p['sri']['band']}) under {p['sri']['methodology']}", "Module 11 — Report Intelligence")]

    # 2. Environmental performance (sector-relative; lower intensity is better)
    r12, n12, g12 = peer_rank(peers, cid, "int12")
    r3, n3, g3 = peer_rank(peers, cid, "int3")
    have12 = cid in ((peers.get("sector") or {}).get("int12") or {})
    have3 = cid in ((peers.get("sector") or {}).get("int3") or {})
    na_fs = "Not applicable to banks and insurers: performance depends on financed emissions (not available)."
    dims["performance"] = [
        ind("int12", "Scope 1+2 carbon intensity vs peers", None if fs or r12 is None else 100 - r12, 0.7, "performance", "verified",
            na_fs if fs else (f"{peers['sector']['int12'][cid]:.1f} tCO2e/US$m; percentile {r12:.0f} among {n12} {g12} with verified data (lower intensity scores higher)" if r12 is not None else
                              ("Too few peers with verified emissions and revenue for a fair comparison" if have12 else "Verified Scope 1+2 or revenue not available")),
            "Verified GHG + verified revenue (ECB FX)"),
        ind("int3", "Scope 3 intensity vs peers", None if fs or r3 is None else 100 - r3, 0.3, "performance", "verified",
            na_fs if fs else (f"Percentile {r3:.0f} among {n3} {g3} with verified Scope 3 and revenue" if r3 is not None else
                              ("Too few peers with verified Scope 3 and revenue" if have3 else "Verified Scope 3 or revenue not available")),
            "Verified Scope 3 + verified revenue"),
    ]

    # 3. Physical climate risk (ORBIT, inverted)
    ph = orbit["physical"]
    dims["physical"] = [
        ind("phys_exposure", "Physical exposure (domicile country + sector)", 100 - ph["exposure"], 0.5, "exposure", "external",
            f"ND-GAIN exposure percentile {ph['components']['country_exposure_percentile']} for {p['country']} (domicile proxy) and sector level {ph['components']['sector_physical_level']}/5",
            "ND-GAIN 2026 · Climactix sector profile"),
        ind("phys_prep", "Physical-risk preparedness disclosed", ph["preparedness"], 0.5, "preparedness", "report",
            "Credits for physical-risk assessment, hazards identified, scenario analysis, adaptation measures and quantified impact", "Report disclosures"),
    ]

    # 4. Transition risk (ORBIT, inverted) — exposure and preparedness kept apart
    tr = orbit["transition"]
    dims["transition"] = [
        ind("trans_sector", "Sector transition sensitivity", 100 - (tr["components"]["sector_transition_level"] - 1) / 4 * 100, 0.3, "exposure", "methodology",
            tr["components"]["sector_transition_why"], "Climactix sector profile (sector-level estimate)"),
        ind("trans_intensity", "Carbon intensity vs universe", None if fs or tr["components"]["intensity_percentile"] is None else 100 - tr["components"]["intensity_percentile"], 0.35, "exposure", "verified",
            na_fs if fs else (f"{tr['components']['intensity_t_per_usd_m']} tCO2e/US$m; percentile {tr['components']['intensity_percentile']} of {tr['components']['intensity_peers']} non-financial companies"
                              if tr["components"]["intensity_percentile"] is not None else "Verified Scope 1+2 or revenue not available"),
            "Verified GHG + verified revenue"),
        ind("trans_prep", "Transition preparedness disclosed", tr["preparedness"], 0.35, "preparedness", "report",
            "Credits for net-zero and interim targets, science-based targets, transition plan, carbon price, climate capex, transition-risk assessment", "Report disclosures"),
    ]

    # 5. Financial resilience (VECTOR + verified financials)
    inp = vec["inputs"]
    nz15 = vec["results"].get("nz15")
    pct_e = nz15["snapshots"]["2030"]["pct_ebitda"] if nz15 else None
    fin = p.get("fin") or {}
    rev, ebitda, ebit = fin.get("revenue"), fin.get("ebitda"), fin.get("operating_profit")
    margin, mlabel, full = None, "EBITDA margin", 30
    if rev and ebitda:
        margin = 100 * ebitda["value"] / rev["value"]
    elif rev and ebit:
        margin, mlabel, full = 100 * ebit["value"] / rev["value"], "Operating (EBIT) margin — EBITDA not reported", 20
    dims["financial"] = [
        ind("carbon_absorb", "Carbon-cost absorption (1.5°C, 2030, % of EBITDA)", None if fs or pct_e is None else 100 - 2 * pct_e, 0.5, "exposure", "modelled",
            na_fs if fs else (f"Gross carbon cost = {pct_e:.1f}% of EBITDA → score 100 − 2×{pct_e:.1f}" if pct_e is not None else "; ".join(inp["missing"]) or "Not available"),
            "VECTOR (modelled)"),
        ind("margin", mlabel, None if fs or margin is None else margin / full * 100, 0.3, "capacity", "verified",
            "Not applicable to banks and insurers" if fs else (f"{margin:.1f}% → {full}% or more scores 100" if margin is not None else "Verified EBITDA / operating profit not available"),
            "Verified financials"),
        ind("scale", "Scale (revenue, USD)", None if not rev else (math.log10(rev["usd"]) - 9) / 2 * 100, 0.2, "capacity", "verified",
            f"Revenue US${rev['usd'] / 1e9:,.1f} bn → US$1 bn scores 0, US$100 bn scores 100" if rev else "Verified revenue not available", "Verified financials (ECB FX)"),
    ]

    # 6. Value-chain exposure (ATLAS)
    dims["value_chain"] = [
        ind("vc_sector", "Sector value-chain exposure", 100 - atlas["exposure"], 0.35, "exposure", "methodology", atlas["sector"]["why"], "Climactix sector profile (sector-level estimate)"),
        ind("vc_prep", "Supplier engagement disclosed", atlas["preparedness"], 0.35, "preparedness", "report",
            "Credits for supplier ESG assessment, Scope 3 supplier engagement, supplier decarbonisation, traceability, procurement policy", "Report disclosures"),
        ind("vc_s3", "Scope 3 transparency", atlas["transparency"], 0.30, "disclosure", "verified" if atlas["scope3"]["status"] == "verified" else "report",
            {"verified": "Scope 3 figure verified", "located": "Scope 3 disclosed but not isolated", "not_disclosed": "Scope 3 not disclosed"}[atlas["scope3"]["status"]], "Report + Climactix verification"),
    ]

    # 7. Governance & credibility (PRISM + assurance + oversight)
    gov_keys = ("climate_governance", "esg_committee", "esg_remuneration")
    oversight = 100 * sum(float((p["ind"].get(k) or {}).get("points") or 0) for k in gov_keys) / len(gov_keys)
    dims["governance"] = [
        ind("credibility", "Narrative credibility (PRISM)", prism["scores"]["narrative_credibility"], 0.4, "disclosure", "report",
            f"Greenwashing risk {prism['scores']['greenwashing_risk']}, consistency {prism['scores']['consistency']}, evidence-backed claims {prism['scores']['evidence_backed_pct']}%"
            if prism["scores"]["narrative_credibility"] is not None else "No climate claims to assess", "PRISM"),
        ind("assurance", "External assurance", p["sri"]["dimensions"].get("assurance", {}).get("score"), 0.3, "disclosure", "report", "Assurance level, provider, GHG scope, methodology", "Report disclosures"),
        ind("oversight", "Board oversight & incentives", oversight, 0.3, "preparedness", "report", "Board climate oversight, sustainability committee, ESG-linked remuneration", "Report disclosures"),
    ]

    out_dims, rated_w, total, qual_num, qual_den = [], 0.0, 0.0, 0.0, 0.0
    for key, name, w in DIMENSIONS:
        inds = dims[key]
        avail = [x for x in inds if x["value"] is not None]
        cov = sum(x["weight"] for x in avail) / sum(x["weight"] for x in inds)
        score = sum(x["value"] * x["weight"] for x in avail) / sum(x["weight"] for x in avail) if avail else None
        rated = cov >= DIM_MIN_COVERAGE and score is not None
        for x in inds:
            qual_den += w * x["weight"]
            if x["value"] is not None:
                qual_num += w * x["weight"] * QUALITY[x["quality"]]
        if rated:
            rated_w += w
            total += w * score
        types = {}
        for x in avail:
            types[x["type"]] = types.get(x["type"], 0) + x["weight"]
        out_dims.append({"key": key, "name": name, "weight": w, "score": round(score, 1) if rated else None, "raw_score": round(score, 1) if score is not None else None,
                         "coverage": round(100 * cov, 0), "rated": rated, "indicators": inds,
                         "status": "rated" if rated else ("insufficient_data" if avail else "not_available")})
    hard = [d for d in out_dims if d["key"] in HARD_DATA and d["rated"]]
    rated_overall = rated_w >= OVERALL_MIN_COVERAGE and bool(hard)
    not_rated_reason = None
    if not rated_overall:
        not_rated_reason = ("Neither Environmental Performance nor Financial Resilience can be rated from verified data, so the score would rest on disclosure-derived evidence."
                            if not hard else f"Rated dimensions cover {round(100 * rated_w)}% of the weight (minimum {int(100 * OVERALL_MIN_COVERAGE)}%).")
    overall = round(clamp(total / rated_w, 1, 100), 0) if rated_w and rated_overall else None
    confidence = round(100 * qual_num / qual_den, 0) if qual_den else 0
    contrib = [(x, d["weight"] * x["weight"]) for d in out_dims if d["rated"] for x in d["indicators"] if x["value"] is not None]
    pos = sorted([c for c in contrib if c[0]["value"] >= 65], key=lambda c: -c[0]["value"] * c[1])[:3]
    neg = sorted([c for c in contrib if c[0]["value"] < 50], key=lambda c: (c[0]["value"], -c[1]))[:3]
    missing = [{"dimension": d["name"], "indicator": x["label"], "basis": x["basis"]} for d in out_dims for x in d["indicators"] if x["value"] is None]
    return {
        "version": VERSION, "score": overall, "grade": grade(overall) if overall is not None else None, "rated": rated_overall,
        "rated_weight_pct": round(100 * rated_w, 0), "confidence": confidence,
        "confidence_band": "High" if confidence >= 70 else "Medium" if confidence >= 50 else "Low",
        "not_rated_reason": not_rated_reason,
        "dimensions": out_dims,
        "positives": [{"label": c[0]["label"], "value": c[0]["value"], "type": c[0]["type"]} for c in pos],
        "risks": [{"label": c[0]["label"], "value": c[0]["value"], "type": c[0]["type"]} for c in neg],
        "missing": missing,
        "history": {"available": False, "note": "One reporting period per company is in the repository; score changes over time need prior-year reports."},
        "label": "Climactix analytical assessment (cis-1.0) consolidating the product outputs. Not a credit rating, certification or investment recommendation.",
    }
