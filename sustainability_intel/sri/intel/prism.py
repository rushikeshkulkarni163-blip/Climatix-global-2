"""PRISM — disclosure intelligence & credibility.

Each climate claim type is assessed against the evidence in the same report.
Evidence status (never inferred from absence):
    verified        analyst-verified figure and/or external assurance covering it
    in_report       quantitative or specific support found in the report, not independently verified
    insufficient    the claim is made but the supporting detail is missing
    contradictory   the report contains inconsistent statements on the claim
    not_disclosed   no such claim or disclosure in the report (NOT a greenwashing signal)
    not_applicable  claim type does not apply to the company
The Greenwashing Risk Score is computed only over claims the company makes.
It is a screening indicator for analyst review, not an allegation.
"""
from __future__ import annotations

STATUS = {
    "verified": ("Verified evidence", 0.0),
    "in_report": ("Evidence in report", 0.25),
    "insufficient": ("Insufficient evidence", 0.7),
    "contradictory": ("Contradictory evidence", 1.0),
    "not_disclosed": ("Not disclosed", None),
    "not_applicable": ("Not applicable", None),
}


def c(p: dict, key: str) -> float:
    return float((p["ind"].get(key) or {}).get("points") or 0)


def page_of(p: dict, key: str):
    return (p["ind"].get(key) or {}).get("page")


def _claim(key, label, status, weight, why, evidence, statements=None):
    lab, risk = STATUS[status]
    return {"key": key, "label": label, "status": status, "status_label": lab, "weight": weight, "risk": risk, "why": why,
            "evidence": [e for e in evidence if e], "statements": statements or []}


def _ev(label, page, ok=True, note=None):
    return {"label": label, "page": page, "ok": ok, "note": note}


def assess(p: dict) -> dict:
    sc = p["scan"]["claims"]
    cl = sc["claims"]
    gb = p["ghg_basis"]
    assured_ghg = c(p, "ghg_assured") >= 0.8
    codes = {f.get("code") for f in p["flags"] if isinstance(f, dict)}
    nz_multi = "MULTIPLE_TARGET_YEARS" in codes
    contradiction = next((f for f in p["flags"] if isinstance(f, dict) and f.get("code", "").startswith("CONTRADICT")), None)
    interim = p["targets"]["interim"]
    interim_baselined = [t for t in interim if t.get("base_year")]
    claims = []

    # 1. Net-zero commitment
    nz = p["targets"]["net_zero"]
    if not nz:
        claims.append(_claim("net_zero", "Net-zero commitment", "not_disclosed", 3, "No net-zero target year found in the report.", []))
    else:
        checks = [_ev("Interim target with base year", interim_baselined[0]["page"] if interim_baselined else None, bool(interim_baselined)),
                  _ev("Transition plan / decarbonisation roadmap", page_of(p, "transition_plan"), c(p, "transition_plan") >= 0.8),
                  _ev("Science-based target referenced", page_of(p, "sbti"), c(p, "sbti") >= 0.8),
                  _ev("Verified baseline emissions (Scope 1)", (p["ghg"].get("scope1") or p["ghg"].get("scope12") or {}).get("page"), bool(gb.get("s12")))]
        n = sum(1 for e in checks if e["ok"])
        multi = " The report also cites other net-zero / neutrality years, which may cover different scopes or entities — check the excerpts." if nz_multi else ""
        if contradiction:
            st, why = "contradictory", contradiction["text"]
        elif n >= 3 and assured_ghg:
            st, why = "verified", f"Net zero by {nz}, supported by {n} of 4 checks with externally assured GHG data."
        elif n >= 2:
            st, why = "in_report", f"Net zero by {nz}, supported by {n} of 4 checks in the report."
        else:
            st, why = "insufficient", f"Net zero by {nz} is stated, but only {n} of 4 supporting checks are met (interim target with baseline, transition plan, science-based target, verified baseline)."
        why += multi
        claims.append(_claim("net_zero", "Net-zero commitment", st, 3, why, [_ev(f"Net-zero year {nz}", p["targets"]["net_zero_page"])] + checks,
                             cl["net_zero_statement"]["hits"]))

    # 2. Interim reduction targets
    if not interim:
        claims.append(_claim("interim", "Interim emission-reduction targets", "not_disclosed", 2, "No quantified interim target found.", []))
    else:
        scoped = [t for t in interim if t.get("base_year") and t.get("scope")]
        if scoped and gb.get("s12") and assured_ghg:
            st, why = "verified", f"{len(interim)} quantified target(s); {len(scoped)} state both base year and scope, against assured, verified emissions."
        elif interim_baselined:
            st, why = "in_report", f"{len(interim)} quantified target(s); {len(interim_baselined)} state a base year."
        else:
            st, why = "insufficient", f"{len(interim)} quantified target(s) found without a stated base year, so progress cannot be measured."
        claims.append(_claim("interim", "Interim emission-reduction targets", st, 2, why,
                             [_ev(f"{t['reduction_pct']:g}% by {t['target_year']}" + (f" vs {t['base_year']}" if t.get("base_year") else "") + (f" ({t['scope']})" if t.get("scope") else ""), t.get("page")) for t in interim[:4]]))

    # 3–4. Reported GHG figures
    for key, label, mk in (("ghg_s12", "Reported Scope 1 and 2 emissions", ("scope1", "scope12")), ("ghg_s3", "Reported Scope 3 emissions", ("scope3",))):
        m = next((p["ghg"][k] for k in mk if p["ghg"].get(k)), None)
        ind = "scope1" if key == "ghg_s12" else "scope3"
        located = c(p, ind) > 0
        if m and assured_ghg:
            st, why = "verified", "Figure verified by Climactix against the cited table row; the report states external assurance covering GHG data."
        elif m:
            st, why = "in_report", "Figure verified by Climactix against the cited table row; external assurance of GHG data not confirmed."
        elif located:
            st, why = "in_report", "Disclosed in the report (see page); Climactix has not yet isolated and verified the figure, so it is not used in calculations. This is an extraction limit, not a company gap."
        else:
            st, why = "not_disclosed", "Not found in this report. Not treated as zero."
        claims.append(_claim(key, label, st, 1, why, [_ev(f"{m['label']}: {m['value_as_reported']} {m['unit_as_reported']}", m["page"]) if m else _ev("Disclosure located", page_of(p, ind), located)]))

    # 5. Carbon / climate neutrality statements
    cn = [h for h in cl["carbon_neutral"]["hits"] if h["kind"] == "statement"]
    if not cl["carbon_neutral"]["hits"]:
        claims.append(_claim("carbon_neutral", "Carbon-neutrality statements", "not_disclosed", 3, "No carbon- or climate-neutrality statement found.", []))
    elif not cn:
        claims.append(_claim("carbon_neutral", "Carbon-neutrality statements", "not_applicable", 3,
                             "Neutrality is mentioned only as a goal or context, not as an achieved claim (assessed under net zero).", [], cl["carbon_neutral"]["hits"]))
    else:
        offs = sc["offset_pages"]
        st, why = ("in_report", f"Neutrality statements found; the report discusses carbon credits / certificates on {len(offs)} page(s), so reliance on offsets is disclosed.") if offs else \
                  ("insufficient", "Neutrality statements found, but the report does not explain whether offsets, certificates or reductions underpin them.")
        claims.append(_claim("carbon_neutral", "Carbon-neutrality statements", st, 3, why, [_ev("Credits / certificates discussed", offs[0] if offs else None, bool(offs))], cn))

    # 6. Renewable energy claims
    rh = cl["renewable_claim"]["hits"]
    if not rh:
        claims.append(_claim("renewable", "Renewable energy claims", "not_disclosed", 2, "No quantified renewable-energy statement found.", []))
    else:
        rs = c(p, "renewable_share")
        st, why = ("in_report", "Quantified renewable statements are supported by a renewable-energy share disclosure.") if rs >= 0.8 else \
                  ("insufficient", "Renewable statements found, but the renewable share of total energy is not disclosed as a figure.")
        claims.append(_claim("renewable", "Renewable energy claims", st, 2, why, [_ev("Renewable energy share disclosure", page_of(p, "renewable_share"), rs >= 0.8)], rh))

    # 7. Achieved emission reductions
    ra = [h for h in cl["reduction_achieved"]["hits"] if h["kind"] == "statement"]
    if not ra:
        claims.append(_claim("reduction", "Achieved emission reductions", "not_applicable" if cl["reduction_achieved"]["hits"] else "not_disclosed", 2,
                             "Only forward-looking reduction goals found." if cl["reduction_achieved"]["hits"] else "No achieved-reduction statement found.", []))
    else:
        hist = c(p, "historical_data") >= 0.8
        if gb.get("s12") and hist and assured_ghg:
            st, why = "verified", "Reduction statements are backed by verified current emissions, multi-year comparatives and assured GHG data."
        elif hist:
            st, why = "in_report", "Reduction statements are backed by multi-year comparatives in the report."
        else:
            st, why = "insufficient", "Reduction statements found without multi-year comparatives to check them against."
        claims.append(_claim("reduction", "Achieved emission reductions", st, 2, why, [_ev("Multi-year comparatives", page_of(p, "historical_data"), hist)], ra))

    # 8. Science-based target validation
    sh = cl["sbti_validated"]["hits"]
    if sh:
        claims.append(_claim("sbti", "Science-based target validation", "in_report", 1,
                             "The report states SBTi validation. Not cross-checked against the SBTi target dashboard (dataset not integrated).", [], sh))
    else:
        claims.append(_claim("sbti", "Science-based target validation", "not_disclosed", 1, "No statement of SBTi validation found.", []))

    # 9. Financed emissions (financial sector only)
    if p["financial_sector"]:
        s3 = {x["category"]: x for x in p["scan"]["scope3"]}
        cat15 = s3.get(15, {})
        claims.append(_claim("financed", "Financed emissions", "in_report" if cat15.get("referenced") else "not_disclosed", 2,
                             "Financed emissions (Scope 3 category 15) are referenced; figures not verified by Climactix." if cat15.get("referenced") else
                             "No reference to financed emissions found in this report.", [_ev("Category 15 reference", cat15.get("page"), bool(cat15.get("referenced")))]))
    else:
        claims.append(_claim("financed", "Financed emissions", "not_applicable", 2, "Applies to banks, insurers and asset managers.", []))

    made = [x for x in claims if x["risk"] is not None]
    gw = round(100 * sum(x["weight"] * x["risk"] for x in made) / sum(x["weight"] for x in made), 1) if made else None
    backed = sum(1 for x in made if x["status"] in ("verified", "in_report"))
    evidence_pct = round(100 * backed / len(made), 1) if made else None

    penalties = []
    if nz_multi:
        penalties.append(("More than one net-zero / neutrality year cited without a single stated scope", 5))
    if gb.get("s2_method") == "unspecified":
        penalties.append(("Scope 2 method (market / location) not stated", 5))
    fy_g, rev = gb.get("fiscal_year"), (p.get("fin") or {}).get("revenue")
    if fy_g and rev and rev["fiscal_year"] != fy_g:
        penalties.append((f"Financial year of revenue (FY{rev['fiscal_year']}) differs from emissions (FY{fy_g})", 10))
    for f in p["flags"]:
        if isinstance(f, dict) and f.get("severity") in ("moderate", "elevated") and f.get("code") != "MULTIPLE_TARGET_YEARS":
            penalties.append((f["text"], 10 if f["severity"] == "elevated" else 5))
    consistency = max(0, 100 - sum(x for _, x in penalties))
    assurance_dim = p["sri"]["dimensions"].get("assurance", {}).get("score", 0)
    credibility = round(0.5 * (100 - gw) + 0.3 * assurance_dim + 0.2 * consistency, 1) if gw is not None else None

    fw = {}
    for k, v in (p.get("frameworks_explain") or {}).items():
        fw[k] = {"declared": v.get("declared"), "declared_page": v.get("declared_page"), "coverage": v.get("coverage_pct"),
                 "evidenced": v.get("evidenced"), "partial": v.get("partial"), "missing": v.get("missing"), "mapped": v.get("requirements_mapped")}
    gaps = [{"label": r.get("indicator"), "dimension": r.get("dimension"), "priority": r.get("priority"), "action": r.get("action"), "status": r.get("status")}
            for r in (p.get("recommendations") or [])[:10] if isinstance(r, dict)]
    return {
        "claims": claims,
        "scores": {"completeness": p["sri"]["completeness"], "consistency": consistency, "evidence_backed_pct": evidence_pct,
                   "greenwashing_risk": gw, "greenwashing_band": None if gw is None else ("Low" if gw < 25 else "Moderate" if gw < 50 else "Elevated"),
                   "narrative_credibility": credibility, "disclosure_quality": p["sri"]["overall"], "disclosure_band": p["sri"]["band"]},
        "consistency_penalties": [{"issue": a, "points": b} for a, b in penalties],
        "claims_made": len(made), "claims_backed": backed,
        "context": {"offset_mentions": sc["offset_mentions"], "vague_terms": sc["vague_terms"], "content_pages": sc["content_pages"]},
        "frameworks": fw, "gaps": gaps,
        "note": "Screening indicators for analyst review. Missing disclosures are recorded as 'Not disclosed' and do not raise the greenwashing score.",
    }
