"""LEDGER — financial intelligence.

Separates four kinds of number and labels each:
    reported    analyst-verified figures from the company's report (page-referenced)
    calculated  arithmetic on reported figures (margins, USD conversion at ECB rates)
    modelled    VECTOR scenario outputs under stated assumptions
    assumption  user-editable scenario parameters
No PD, LGD or expected credit loss is computed: those need borrower, facility
and collateral data that the reports do not contain. LEDGER lists which ECL
inputs are available.
"""
from __future__ import annotations

from . import reference


def _pct(a, b):
    return round(100 * a / b, 2) if a is not None and b else None


def assess(p: dict, vec: dict, orbit: dict) -> dict:
    fin = p.get("fin") or {}
    rev, ebitda, ebit = fin.get("revenue"), fin.get("ebitda"), fin.get("operating_profit")
    statements = [{"metric": k, "label": f["label"], "value": f["value"], "currency": f["currency"], "reported": f"{f['value_as_reported']} {f['unit_as_reported']}",
                   "usd": f.get("usd"), "fx": f.get("fx"), "fiscal_year": f["fiscal_year"], "basis": f["basis"], "page": f["page"],
                   "row_text": f["row_text"], "note": f["note"], "kind": "reported"} for k, f in fin.items() if f["currency"] != "%"]
    calc = []
    if rev and ebitda:
        calc.append({"label": "EBITDA margin", "value": _pct(ebitda["value"], rev["value"]), "unit": "%", "kind": "calculated",
                     "basis": f"EBITDA ÷ revenue, both FY{rev['fiscal_year']}" + ("" if ebitda["fiscal_year"] == rev["fiscal_year"] else " (years differ)")})
    elif rev and ebit:
        calc.append({"label": "Operating (EBIT) margin", "value": _pct(ebit["value"], rev["value"]), "unit": "%", "kind": "calculated", "basis": "Operating profit ÷ revenue (EBITDA not reported)"})
    inten = orbit["transition"]["components"]["intensity_t_per_usd_m"]
    if inten is not None:
        calc.append({"label": "Scope 1+2 carbon intensity of revenue", "value": inten, "unit": "tCO2e per US$ million", "kind": "calculated",
                     "basis": "Verified Scope 1+2 ÷ verified revenue in USD (ECB average rate for the fiscal period)"})

    liabilities, opcost = [], []
    a = reference.assumptions()
    for s in a["scenarios"]:
        r = vec["results"].get(s["id"])
        if not r:
            continue
        for y in ("2030", "2040", "2050"):
            sn = r["snapshots"][y]
            liabilities.append({"scenario": s["id"], "scenario_name": s["name"], "year": int(y), "price": sn["price"], "cost_usd": sn["cost_usd"],
                                "cost_local": sn["cost_usd"] / rev["fx"]["usd_per_unit"] if rev else None, "currency": rev["currency"] if rev else None,
                                "pct_revenue": sn["pct_revenue"], "pct_ebitda": sn["pct_ebitda"], "kind": "modelled"})
        sn = r["snapshots"]["2030"]
        opcost.append({"scenario": s["id"], "scenario_name": s["name"], "indirect_usd": sn["indirect_usd"], "direct_usd": sn["direct_usd"],
                       "pct_revenue_indirect": _pct(sn["indirect_usd"], vec["inputs"]["revenue_usd"]), "kind": "modelled"})

    capex = [{"text": h["text"], "page": h["page"], "kind": "auto_extracted"} for h in p["scan"]["capex"]]
    ci = p["ind"].get("climate_capex") or {}
    if ci.get("points", 0) > 0 and ci.get("excerpt"):
        capex.append({"text": ci["excerpt"], "page": ci.get("page"), "kind": "disclosure_excerpt"})

    nz15 = vec["results"].get("nz15")
    b2 = vec["results"].get("b2")
    m2030 = nz15["snapshots"]["2030"] if nz15 else None
    # Bands: % of EBITDA — High ≥ 20, Medium ≥ 5. Where EBITDA is not verified the cost is expressed
    # against revenue instead, with bands High ≥ 5, Medium ≥ 1 (labelled in the measure).
    def band(x, on_revenue=False):
        if x is None:
            return "Not quantifiable"
        hi, mid = (5, 1) if on_revenue else (20, 5)
        return "High" if x >= hi else "Medium" if x >= mid else "Low"
    rev_only = not vec["inputs"]["ebitda_usd"] and bool(vec["inputs"]["revenue_usd"])
    denom = vec["inputs"]["revenue_usd"] if rev_only else vec["inputs"]["ebitda_usd"]
    unit = "% of revenue (EBITDA not verified)" if rev_only else "% of EBITDA"
    combined = vec["inputs"]["combined_only"]
    materiality = [
        {"item": "Carbon cost — Scope 1+2 combined (as reported)" if combined else "Carbon cost — direct (Scope 1)", "measure": unit + ", 1.5°C, 2030", "value": _pct(m2030["direct_usd"], denom) if m2030 else None, "kind": "modelled"},
        {"item": "Carbon cost — indirect via electricity (Scope 2)", "measure": unit + ", 1.5°C, 2030", "value": None if combined else (_pct(m2030["indirect_usd"], denom) if m2030 else None),
         "kind": "not_available" if combined else "modelled", "note": "Not separable: only a combined Scope 1+2 figure is verified." if combined else None},
        {"item": "Carbon cost — below-2°C pathway (Scope 1+2)", "measure": unit + ", <2°C, 2030", "value": _pct(b2["snapshots"]["2030"]["cost_usd"], denom) if b2 else None, "kind": "modelled"},
        {"item": "Physical damage to assets / revenue", "measure": "% of EBITDA", "value": None, "kind": "not_available", "note": "Requires asset geolocation and damage functions."},
        {"item": "Demand shift / stranded assets", "measure": "% of revenue", "value": None, "kind": "not_available", "note": "Requires product- and asset-level revenue."},
    ]
    for m in materiality:
        m["band"] = band(m["value"], rev_only) if m["kind"] == "modelled" else "Not quantifiable"

    inp = vec["inputs"]
    ecl = [
        {"input": "Borrower financials (revenue, EBITDA)", "status": "available" if rev and ebitda else ("partial" if rev else "missing"), "source": "Verified from report" if rev else None},
        {"input": "Emissions baseline (Scope 1+2)", "status": "available" if inp["s12"] else "missing", "source": "Verified from report" if inp["s12"] else None},
        {"input": "Transition cost sensitivity", "status": "available" if vec["status"] == "modelled" else "missing", "source": "VECTOR (modelled)" if vec["status"] == "modelled" else None},
        {"input": "Physical exposure of collateral / assets", "status": "proxy", "source": "Domicile-country ND-GAIN context only"},
        {"input": "Sector classification", "status": "available", "source": "Climactix sector profile"},
        {"input": "Probability of default (PD)", "status": "missing", "source": None, "note": "Needs lender rating models and borrower credit data."},
        {"input": "Loss given default (LGD) / collateral", "status": "missing", "source": None, "note": "Needs facility and collateral terms."},
        {"input": "Exposure at default (EAD)", "status": "missing", "source": None, "note": "Needs the lender's facility data."},
    ]
    insights = []
    if m2030 and inp["ebitda_usd"]:
        insights.append(f"If all verified Scope 1+2 emissions were priced at the 1.5°C scenario's 2030 price (US${m2030['price']:.0f}/t, assumption), the gross cost would equal {m2030['pct_ebitda']:.1f}% of reported EBITDA, before pass-through or free allocation.")
    if nz15 and nz15.get("cvar_pct_ebitda") is not None:
        insights.append(f"Present value of 1.5°C carbon costs to 2050 equals {nz15['cvar_pct_ebitda']:.1f}% of the present value of EBITDA held flat (transition Climate VaR proxy, 8% discount rate).")
    if vec.get("commitment_path") and nz15:
        c = vec["commitment_path"]
        insights.append(f"Meeting the stated net-zero year on a straight line would cut that present value to {c['cvar_pct_ebitda']:.1f}% of EBITDA — the value at stake in delivering the commitment." if c.get("cvar_pct_ebitda") is not None else "")
    if not capex:
        insights.append("No climate-related capex figure was found in this report, so transition-capex needs cannot be compared with the modelled carbon cost.")
    elif m2030:
        insights.append("Climate-related capex is discussed in the report (see excerpts); compare its scale with the modelled carbon cost before drawing conclusions.")
    if p["financial_sector"]:
        insights.append("For a bank or insurer, these operational figures do not capture the material channel (financed / insured emissions and client credit risk).")
    return {"statements": statements, "calculated": calc, "carbon_liabilities": liabilities, "operating_costs": opcost, "transition_capex": capex,
            "materiality": materiality, "ecl_inputs": ecl, "insights": [x for x in insights if x],
            "lenses": {
                "bank": "Use as borrower-level transition inputs (emissions baseline, carbon-cost sensitivity) alongside the lender's own PD/LGD models; does not replace credit assessment.",
                "insurer": "Physical channel is a domicile proxy only; underwriting needs site-level hazard data. Transition inputs inform investment-portfolio analysis.",
                "investor": "Carbon-cost sensitivity and intensity support portfolio screening and engagement; not an investment recommendation."},
            "status": vec["status"]}
