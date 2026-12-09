"""Explainability layer for the Climactix Score (pure functions over a scoring result).

* attribution()  — exact decomposition of the points a company did NOT earn, in overall-score
                   points, per indicator. Σ lost = 100 − overall (before the 1–100 bound).
* path()         — the smallest set of disclosures that would lift the score to the next grade.
* rationale()    — plain-language "why XX and not XY", generated only from the numbers above.
* frameworks()   — Climactix indicator → TCFD / IFRS S2 / ESRS / GRI / BRSR crosswalk and the
                   company's evidenced coverage of each framework, next to what it self-declares.
* lenses()       — what the disclosures mean for a lender, an insurer and an investor:
                   evidenced points (with page) and due-diligence questions for the gaps.
                   Decision-support evidence — never a lend / price / invest recommendation.
"""
from __future__ import annotations

from .taxonomy import DIM_NAME, DIM_WEIGHT, IND, SCORE_BANDS

IND_BY = {d["key"]: d for d in IND}
DIM_W_TOTAL = {d: sum(i["weight"] for i in IND if i["dimension"] == d) for d in DIM_WEIGHT}


# ── 1. Attribution ──────────────────────────────────────────────────────────

def attribution(res: dict) -> dict:
    items = []
    for i in res["indicators"].values():
        share = DIM_WEIGHT[i["dimension"]] * i["weight"] / DIM_W_TOTAL[i["dimension"]] * 100   # max overall points
        items.append({"key": i["key"], "label": i["label"], "dimension": DIM_NAME[i["dimension"]], "max": round(share, 2),
                      "earned": round(share * i["points"], 2), "lost": round(share * (1 - i["points"]), 2),
                      "status": "missing" if i["points"] == 0 else "partial" if i["points"] < 1 else "full", "basis": i["basis"], "page": i.get("page")})
    fw = res["dimensions"]["frameworks"]
    fw_lost = round(DIM_WEIGHT["frameworks"] * (100 - fw["score"]), 2)
    items.append({"key": "frameworks", "label": "Framework alignment breadth", "dimension": DIM_NAME["frameworks"], "max": 5.0,
                  "earned": round(5.0 - fw_lost, 2), "lost": fw_lost, "status": "full" if fw_lost == 0 else "partial",
                  "basis": f"{len(fw.get('frameworks') or [])} frameworks referenced; framework score {fw['score']}", "page": None})
    lost = sorted([x for x in items if x["lost"] > 0.005], key=lambda x: -x["lost"])
    by_dim = {}
    for x in items:
        by_dim.setdefault(x["dimension"], {"earned": 0.0, "lost": 0.0})
        by_dim[x["dimension"]]["earned"] += x["earned"]
        by_dim[x["dimension"]]["lost"] += x["lost"]
    # Rounded once, so the narrative and every panel show identical figures that add up exactly.
    total = round(100 - res["overall"], 1) if res["overall"] > 1 else round(sum(x["lost"] for x in items), 1)
    missing = round(sum(x["lost"] for x in items if x["status"] == "missing"), 1)
    return {"lost": lost, "total_lost": total, "missing_points": missing, "partial_points": round(total - missing, 1),
            "by_dimension": [{"dimension": k, "earned": round(v["earned"], 1), "lost": round(v["lost"], 1)} for k, v in by_dim.items()],
            "check": round(100 - sum(x["lost"] for x in items), 2)}


def _next_band(score: float):
    for floor, b in sorted(SCORE_BANDS):
        if floor > score:
            return floor, b
    return None


def path(res: dict, att: dict) -> dict | None:
    nb = _next_band(res["overall"])
    if not nb:
        return None
    floor, b = nb
    need, steps, gain = round(floor - res["overall"], 2), [], 0.0
    for x in att["lost"]:
        if x["key"] == "frameworks":
            continue
        steps.append({"label": x["label"], "dimension": x["dimension"], "gain": x["lost"], "action": IND_BY[x["key"]]["recommendation"], "status": x["status"]})
        gain += x["lost"]
        if gain >= need:
            break
    return {"next_band": b, "threshold": floor, "points_needed": need, "steps": steps, "gain": round(gain, 2), "reachable": gain >= need}


def rationale(name: str, res: dict, att: dict, pth: dict | None) -> list[str]:
    s, d = res["overall"], res["dimensions"]
    best = max((v for k, v in d.items()), key=lambda v: v["score"])
    worst = min((v for k, v in d.items()), key=lambda v: v["score"])
    out = [f"{name} scores {s:.1f}/100 ({res['band']}). The score measures how completely, specifically and credibly the company discloses in this report — not how much it emits.",
           f"It earns {s:.1f} of 100 available points. The {att['total_lost']:.1f} points not earned split into {att['missing_points']:.1f} for disclosures not found in the report (missing-data penalty) and {att['partial_points']:.1f} for disclosures that are present but generic, unquantified or unassured.",
           f"Strongest dimension: {best['name']} ({best['score']:.0f}). Weakest: {worst['name']} ({worst['score']:.0f})."]
    top = att["lost"][:3]
    if top:
        out.append("The largest single deductions are " + "; ".join(f"{x['label']} (−{x['lost']:.1f}, {x['status']})" for x in top) + ".")
    if pth:
        if pth["reachable"]:
            out.append(f"To reach {pth['next_band']} ({pth['threshold']}) the score needs +{pth['points_needed']:.1f}. Disclosing " + ", ".join(x["label"].lower() for x in pth["steps"]) +
                       f" would add about +{pth['gain']:.1f}, because each indicator's value is fixed by its weight in the methodology.")
        else:
            out.append(f"The next grade ({pth['next_band']}) is not reachable through additional disclosure alone under the current indicators.")
    out.append(f"Confidence is {res['confidence_band'].lower()} ({res['confidence']:.0f}/100): it reflects text quality, evidence strength, verified GHG figures, recency and assurance, and is reported separately from the score.")
    return out


# ── 2. Framework crosswalk ──────────────────────────────────────────────────

# Topic-level mapping of Climactix indicators to framework requirements.
CROSSWALK = {
    "scope1": {"GRI": "305-1", "ESRS": "E1-6", "IFRS S2": "Metrics — GHG emissions", "TCFD": "Metrics & Targets (b)", "BRSR": "Principle 6 (Essential)"},
    "scope2": {"GRI": "305-2", "ESRS": "E1-6", "IFRS S2": "Metrics — GHG emissions", "TCFD": "Metrics & Targets (b)", "BRSR": "Principle 6 (Essential)"},
    "scope3": {"GRI": "305-3", "ESRS": "E1-6", "IFRS S2": "Metrics — GHG emissions", "TCFD": "Metrics & Targets (b)", "BRSR": "Principle 6 (Leadership)"},
    "total_ghg": {"ESRS": "E1-6", "IFRS S2": "Metrics — GHG emissions"},
    "ghg_intensity": {"GRI": "305-4", "ESRS": "E1-6", "TCFD": "Metrics & Targets (a)", "BRSR": "Principle 6 (Essential)"},
    "energy": {"GRI": "302-1", "ESRS": "E1-5", "BRSR": "Principle 6 (Essential)"},
    "renewable_share": {"GRI": "302-1", "ESRS": "E1-5", "BRSR": "Principle 6 (Essential)"},
    "water_withdrawal": {"GRI": "303-3", "ESRS": "E3-4", "BRSR": "Principle 6 (Essential)"},
    "water_consumption": {"GRI": "303-5", "ESRS": "E3-4", "BRSR": "Principle 6 (Essential)"},
    "waste_generated": {"GRI": "306-3", "ESRS": "E5-5", "BRSR": "Principle 6 (Essential)"},
    "waste_recycled": {"GRI": "306-4", "ESRS": "E5-5", "BRSR": "Principle 6 (Essential)"},
    "biodiversity": {"GRI": "304", "ESRS": "E4", "BRSR": "Principle 6"},
    "physical_risk": {"ESRS": "E1 · IRO-1 / SBM-3", "IFRS S2": "Strategy — climate risks", "TCFD": "Strategy (a) · Risk Mgmt (a)"},
    "transition_risk": {"ESRS": "E1 · IRO-1 / SBM-3", "IFRS S2": "Strategy — climate risks", "TCFD": "Strategy (a) · Risk Mgmt (a)"},
    "scenario_analysis": {"ESRS": "E1 · SBM-3 (resilience)", "IFRS S2": "Strategy — climate resilience", "TCFD": "Strategy (c)"},
    "financial_impact": {"ESRS": "E1-9", "IFRS S2": "Strategy — financial effects", "TCFD": "Strategy (b)"},
    "climate_governance": {"ESRS": "ESRS 2 · GOV-1", "IFRS S2": "Governance", "TCFD": "Governance (a)"},
    "risk_integration": {"ESRS": "ESRS 2 · IRO-1", "IFRS S2": "Risk management", "TCFD": "Risk Mgmt (c)"},
    "climate_opportunities": {"ESRS": "E1 · SBM-3", "IFRS S2": "Strategy — opportunities", "TCFD": "Strategy (a)"},
    "adaptation": {"ESRS": "E1-3", "IFRS S2": "Strategy — climate resilience", "TCFD": "Risk Mgmt (b)"},
    "time_horizons": {"IFRS S2": "Strategy — time horizons", "TCFD": "Strategy (a)"},
    "gender_workforce": {"GRI": "405-1", "ESRS": "S1-9", "BRSR": "Section A (employees)"},
    "safety": {"GRI": "403-9", "ESRS": "S1-14", "BRSR": "Principle 3 (Essential)"},
    "ltifr": {"GRI": "403-9", "ESRS": "S1-14", "BRSR": "Principle 3 (Essential)"},
    "turnover": {"GRI": "401-1", "ESRS": "S1-6", "BRSR": "Section A (employees)"},
    "training": {"GRI": "404-1", "ESRS": "S1-13", "BRSR": "Principle 3 (Essential)"},
    "human_rights": {"GRI": "2-23", "ESRS": "S1 / S2 policies", "BRSR": "Principle 5"},
    "community": {"GRI": "413-1", "ESRS": "S3", "BRSR": "Principle 8"},
    "pay_equity": {"GRI": "405-2", "ESRS": "S1-16", "BRSR": "Principle 5"},
    "board_independence": {"GRI": "2-9", "ESRS": "ESRS 2 · GOV-1", "BRSR": "Section B"},
    "board_diversity": {"GRI": "405-1", "ESRS": "ESRS 2 · GOV-1"},
    "esg_committee": {"GRI": "2-12", "ESRS": "ESRS 2 · GOV-1/GOV-2", "IFRS S2": "Governance", "TCFD": "Governance (a)", "BRSR": "Section B"},
    "esg_remuneration": {"GRI": "2-19", "ESRS": "ESRS 2 · GOV-3", "IFRS S2": "Metrics — remuneration"},
    "ethics": {"GRI": "2-23", "ESRS": "G1-1", "BRSR": "Principle 1"},
    "anti_corruption": {"GRI": "205", "ESRS": "G1-3 / G1-4", "BRSR": "Principle 1"},
    "whistleblower": {"GRI": "2-26", "ESRS": "G1-1", "BRSR": "Principle 1"},
    "esg_oversight": {"ESRS": "ESRS 2 · GOV-1", "IFRS S2": "Governance", "TCFD": "Governance (b)"},
    "risk_management": {"ESRS": "ESRS 2 · GOV-5", "TCFD": "Risk Mgmt (c)"},
    "materiality": {"GRI": "3-1 / 3-2", "ESRS": "ESRS 2 · IRO-1", "BRSR": "Section A (material issues)"},
    "supplier_assessment": {"GRI": "308-1 / 414-1", "ESRS": "S2 / G1-2", "BRSR": "Principle 2"},
    "scope3_supplier": {"GRI": "305-3", "ESRS": "E1-6", "IFRS S2": "Metrics — GHG emissions"},
    "traceability": {"ESRS": "E4 / S2", "BRSR": "Principle 2"},
    "sustainable_procurement": {"GRI": "204", "ESRS": "G1-2", "BRSR": "Principle 2"},
    "supplier_decarb": {"ESRS": "E1-3", "IFRS S2": "Metrics — GHG emissions"},
    "supply_labour": {"GRI": "408 / 409", "ESRS": "S2", "BRSR": "Principle 5 (Leadership)"},
    "supplier_code": {"GRI": "2-23", "ESRS": "G1-2", "BRSR": "Principle 2"},
    "net_zero": {"GRI": "3-3", "ESRS": "E1-4", "IFRS S2": "Metrics & targets — climate targets", "TCFD": "Metrics & Targets (c)"},
    "interim_target": {"GRI": "305-5", "ESRS": "E1-4", "IFRS S2": "Metrics & targets — climate targets", "TCFD": "Metrics & Targets (c)"},
    "sbti": {"ESRS": "E1-4", "IFRS S2": "Metrics & targets — climate targets"},
    "transition_plan": {"ESRS": "E1-1", "IFRS S2": "Strategy — transition plan", "TCFD": "Strategy (b)"},
    "carbon_price": {"ESRS": "E1-8", "IFRS S2": "Metrics — internal carbon price", "TCFD": "Metrics & Targets (a)"},
    "climate_capex": {"ESRS": "E1-1 / EU Taxonomy", "IFRS S2": "Metrics — capital deployment", "TCFD": "Metrics & Targets (a)"},
    "green_finance": {"ESRS": "EU Taxonomy"},
    "renewable_target": {"ESRS": "E1-4"},
    "external_assurance": {"GRI": "2-5", "ESRS": "CSRD assurance", "BRSR": "BRSR Core assurance"},
    "ghg_assured": {"GRI": "2-5", "BRSR": "BRSR Core assurance"},
    "methodology": {"GRI": "305 (methods)", "ESRS": "E1-6 (methods)", "IFRS S2": "Metrics — GHG Protocol"},
    "boundary": {"GRI": "2-2", "ESRS": "ESRS 2 · BP-1"},
    "restatement": {"GRI": "2-4", "ESRS": "ESRS 2 · BP-2"},
}
TCFD = [  # the 11 recommended disclosures
    ("Governance (a)", "Board oversight of climate-related risks and opportunities", ["climate_governance", "esg_committee"]),
    ("Governance (b)", "Management's role in assessing and managing them", ["esg_oversight"]),
    ("Strategy (a)", "Climate risks and opportunities over short, medium and long term", ["physical_risk", "transition_risk", "climate_opportunities", "time_horizons"]),
    ("Strategy (b)", "Impact on business, strategy and financial planning", ["financial_impact", "transition_plan"]),
    ("Strategy (c)", "Resilience of strategy under climate scenarios", ["scenario_analysis"]),
    ("Risk Mgmt (a)", "Processes for identifying and assessing climate risks", ["physical_risk", "transition_risk"]),
    ("Risk Mgmt (b)", "Processes for managing climate risks", ["adaptation"]),
    ("Risk Mgmt (c)", "Integration into overall risk management", ["risk_integration"]),
    ("Metrics & Targets (a)", "Metrics used to assess climate risks and opportunities", ["ghg_intensity", "carbon_price", "climate_capex"]),
    ("Metrics & Targets (b)", "Scope 1, 2 and 3 GHG emissions", ["scope1", "scope2", "scope3"]),
    ("Metrics & Targets (c)", "Targets and performance against them", ["net_zero", "interim_target"]),
]
FW_DECLARED = {"TCFD": ["TCFD"], "IFRS S2": ["ISSB"], "ESRS": ["ESRS", "EU_TAXONOMY"], "GRI": ["GRI"], "BRSR": ["BRSR"]}


def frameworks(res: dict) -> dict:
    I = res["indicators"]
    declared = {f["framework"]: f for f in (res["dimensions"]["frameworks"].get("frameworks") or [])}
    out = {}
    for fw in ("TCFD", "IFRS S2", "ESRS", "GRI", "BRSR"):
        keys = [k for k, m in CROSSWALK.items() if fw in m and k in I]
        rows = [{"key": k, "label": I[k]["label"], "ref": CROSSWALK[k][fw], "points": I[k]["points"], "page": I[k].get("page")} for k in keys]
        full = sum(1 for r in rows if r["points"] >= 0.8)
        part = sum(1 for r in rows if 0 < r["points"] < 0.8)
        dec = [declared[d] for d in FW_DECLARED[fw] if d in declared]
        out[fw] = {"requirements_mapped": len(rows), "evidenced": full, "partial": part, "missing": len(rows) - full - part,
                   "coverage_pct": round(100 * sum(min(1.0, r["points"]) for r in rows) / max(1, len(rows)), 1),
                   "declared": bool(dec), "declared_page": dec[0]["page"] if dec else None, "rows": rows}
    tcfd = []
    for code, text, keys in TCFD:
        pts = [I[k]["points"] for k in keys if k in I]
        v = sum(pts) / len(pts) if pts else 0
        tcfd.append({"code": code, "text": text, "credit": round(v, 2), "status": "evidenced" if v >= 0.8 else "partial" if v > 0 else "missing",
                     "pages": sorted({I[k]["page"] for k in keys if k in I and I[k].get("page") and I[k]["points"] > 0})[:4]})
    out["TCFD"]["recommended"] = tcfd
    out["TCFD"]["recommended_evidenced"] = sum(1 for t in tcfd if t["status"] == "evidenced")
    return out


# ── 3. Lender / insurer / investor lenses ───────────────────────────────────

LENSES = {
    "lender": {"title": "Lender (bank credit due diligence)",
               "question": "Can the borrower's transition and climate exposure be assessed over the loan tenor?",
               "items": [
                   ("transition_plan", "Shows how carbon-cost and stranded-asset exposure will be managed over the tenor.", "Is there a costed transition plan with milestones covering the loan tenor?"),
                   ("interim_target", "A dated, baselined target gives a measurable covenant or KPI for sustainability-linked lending.", "What absolute reduction is committed for 2030, against which base year?"),
                   ("climate_capex", "Disclosed capex shows whether the transition is funded, a direct input to cash-flow analysis.", "How much capex is allocated to decarbonisation, and how is it financed?"),
                   ("financial_impact", "Quantified financial effects let a credit analyst stress EBITDA and asset values.", "What is the estimated EBITDA / asset-value impact under a high carbon-price scenario?"),
                   ("transition_risk", "Identifies policy, carbon-price and market risks that can impair repayment capacity.", "Which transition risks are material, and over what horizon?"),
                   ("scope1", "Absolute direct emissions size exposure to carbon pricing and emissions trading.", "What are audited Scope 1 emissions and their trend?"),
                   ("scope2", "Electricity-related emissions show exposure to power-price and grid-decarbonisation policy.", "What are Scope 2 emissions on a market-based basis?"),
                   ("external_assurance", "Third-party assurance makes disclosed figures usable in credit files and covenant testing.", "Which figures are independently assured, and at what level?"),
                   ("green_finance", "Existing green / sustainability-linked instruments evidence a financing framework and reporting discipline.", "Does the company have a green-finance framework with use-of-proceeds reporting?"),
                   ("anti_corruption", "Governance and integrity controls are standard credit-risk considerations.", "How are anti-corruption controls governed and tested?")]},
    "insurer": {"title": "Insurer (underwriting and risk engineering)",
                "question": "Are the insured's physical climate exposures and their management disclosed?",
                "items": [
                    ("physical_risk", "Asset-level physical-hazard assessment is the starting point for catastrophe and property underwriting.", "Which sites are exposed to flood, heat, cyclone or water stress, and how severely?"),
                    ("adaptation", "Disclosed adaptation and resilience measures indicate loss-prevention maturity.", "What adaptation measures are in place at high-exposure sites, and at what cost?"),
                    ("scenario_analysis", "Scenario analysis shows how losses may evolve under warmer pathways.", "Which warming scenarios were tested, and what physical-loss outcomes were found?"),
                    ("risk_integration", "Climate risk inside enterprise risk management signals governed, repeatable risk processes.", "How is climate risk embedded in the enterprise risk register and reviewed?"),
                    ("water_withdrawal", "Water dependency indicates business-interruption exposure in water-stressed regions.", "How much water is withdrawn from water-stressed areas?"),
                    ("safety", "Fatalities and injuries are core liability and workers' compensation indicators.", "What are fatality and recordable-injury trends, including contractors?"),
                    ("ltifr", "LTIFR benchmarks operational safety performance.", "What is the LTIFR trend over three years?"),
                    ("climate_governance", "Board oversight of climate risk indicates accountability for loss prevention.", "Which board committee oversees climate risk and how often?"),
                    ("external_assurance", "Assured data supports reliance in underwriting submissions.", "Is exposure data independently assured?")]},
    "investor": {"title": "Investor (portfolio and stewardship)",
                 "question": "Is the transition strategy credible, governed and measurable?",
                 "items": [
                     ("net_zero", "A dated net-zero target sets the long-term alignment of the holding.", "What is the net-zero year and which scopes does it cover?"),
                     ("interim_target", "Interim targets make the pathway measurable within an investment horizon.", "What interim reductions are committed, against which baseline?"),
                     ("sbti", "Independent validation of targets reduces greenwashing risk.", "Are targets validated by SBTi or a comparable body?"),
                     ("transition_plan", "A transition plan links targets to levers, capex and dependencies.", "What are the main decarbonisation levers and their cost?"),
                     ("scope3", "Value-chain emissions are usually the largest share and drive financed-emissions accounting.", "What are Scope 3 emissions by category?"),
                     ("climate_opportunities", "Disclosed opportunities indicate potential upside from the transition.", "What revenue or capex is linked to low-carbon products?"),
                     ("esg_remuneration", "Pay linked to climate KPIs aligns management incentives.", "What share of executive variable pay is linked to climate / ESG KPIs?"),
                     ("climate_governance", "Board oversight underpins stewardship engagement.", "How does the board oversee climate strategy?"),
                     ("scenario_analysis", "Scenario analysis tests strategy resilience across pathways.", "How resilient is the strategy under a 1.5°C pathway?"),
                     ("external_assurance", "Assured disclosures support reliable portfolio-level aggregation.", "Which climate metrics are assured?")]},
}
LENS_NOTE = ("Decision-support evidence drawn from the company's own report. It does not recommend lending, insurance pricing or investment; "
             "those decisions require the institution's own credit, actuarial and investment analysis.")


def lenses(res: dict) -> dict:
    I = res["indicators"]
    out = {}
    for k, L in LENSES.items():
        sup, dil, tot = [], [], 0.0
        for key, why, q in L["items"]:
            i = I.get(key)
            if not i:
                continue
            tot += i["points"]
            row = {"key": key, "label": i["label"], "why": why, "points": i["points"], "basis": i["basis"], "page": i.get("page")}
            if i["points"] >= 0.8:
                sup.append(row)
            else:
                dil.append({**row, "question": q})
        out[k] = {"title": L["title"], "question": L["question"], "readiness": round(100 * tot / len(L["items"]), 1),
                  "supports": sup, "diligence": dil}
    out["note"] = LENS_NOTE
    return out


def build(name: str, res: dict) -> dict:
    att = attribution(res)
    pth = path(res, att)
    return {"attribution": att, "path": pth, "rationale": rationale(name, res, att, pth), "frameworks": frameworks(res), "lenses": lenses(res)}
