"""VECTOR — climate scenario simulation & financial transmission (transition channel).

Inputs (all from the unified profile): analyst-verified Scope 1 and Scope 2
emissions, analyst-verified revenue and EBITDA (converted to USD at ECB average
rates for the fiscal period), the company's stated net-zero year, and the
scenario assumptions in reference/scenario_assumptions.json.

Model (gross carbon-cost exposure):
    cost(y) = price(y) × coverage × [S1 + S2·include_scope2] × path(y) × (1 − pass_through)
    path(y) = 1                                   (flat: no-action baseline)
            = max(0, 1 − (y − y0)/(NZ − y0))      (commitment: straight line to the stated net-zero year)
Outputs per year are compared with the reported revenue and EBITDA held at their
reported level (static balance sheet). The transition Climate VaR proxy is the
present value of carbon costs over the horizon divided by the present value of
EBITDA over the same horizon.

Every output is a *modelled* value under stated assumptions — never a forecast
and never a reported figure. Physical damages are not modelled (no asset
geolocation); see DATA_GAP_REPORT.
"""
from __future__ import annotations

from . import reference


def price_path(scn: dict, years: list[int], first: int = 2026, last: int = 2050) -> dict[int, float]:
    """Annual prices by linear interpolation between anchor years."""
    pts = list(zip(years, scn["prices"]))
    out = {}
    for y in range(first, last + 1):
        if y <= pts[0][0]:
            out[y] = pts[0][1]
            continue
        for (y0, p0), (y1, p1) in zip(pts, pts[1:]):
            if y0 <= y <= y1:
                out[y] = p0 + (p1 - p0) * (y - y0) / (y1 - y0)
                break
        else:
            out[y] = pts[-1][1]
    return out


def inputs(p: dict) -> dict:
    """Model inputs with their provenance; `ready` says whether the model can run."""
    gb = p.get("ghg_basis") or {}
    fin = p.get("fin") or {}
    rev, ebitda = fin.get("revenue"), fin.get("ebitda")
    ebit = fin.get("operating_profit")
    missing = []
    if not gb.get("s12"):
        missing.append("Verified Scope 1 and 2 emissions")
    if not rev:
        missing.append("Verified revenue")
    if not ebitda:
        missing.append("Verified EBITDA" + (" (operating profit available instead)" if ebit else ""))
    fy_ghg, fy_fin = gb.get("fiscal_year"), rev["fiscal_year"] if rev else None
    return {
        "s1": gb.get("s1"), "s2": gb.get("s2"), "s12": gb.get("s12"), "combined_only": gb.get("combined_only"), "s2_method": gb.get("s2_method"),
        "scope2_missing": bool(gb.get("s1")) and not gb.get("s2") and not gb.get("combined_only"),
        "ghg_fy": fy_ghg, "revenue_usd": rev["usd"] if rev else None, "ebitda_usd": ebitda["usd"] if ebitda else None,
        "ebit_usd": ebit["usd"] if ebit else None, "fin_fy": fy_fin, "currency": rev["currency"] if rev else None,
        "usd_per_unit": rev["fx"]["usd_per_unit"] if rev else None,
        "net_zero": (p.get("targets") or {}).get("net_zero"),
        "fy_aligned": fy_ghg is not None and fy_fin is not None and fy_ghg == fy_fin,
        "ready": bool(gb.get("s12")), "financial_ready": bool(gb.get("s12") and rev),
        "missing": missing, "financial_sector": p.get("financial_sector", False),
    }


def run(inp: dict, scn: dict, years: list[int], params: dict) -> dict | None:
    if not inp["ready"]:
        return None
    first, last = 2026, int(params.get("horizon_end", 2050))
    prices = price_path(scn, years, first, max(last, 2050))
    cov = params["coverage_pct"] / 100
    pt = params["pass_through_pct"] / 100
    r = params["discount_rate_pct"] / 100
    y0 = inp["ghg_fy"] or first - 1
    nz = inp["net_zero"]
    s1 = inp["s1"] if inp["s1"] is not None else inp["s12"]  # combined-only figures are treated as one priced base
    s2 = 0.0 if inp["combined_only"] else (inp["s2"] or 0.0)
    base = s1 + (s2 if params["include_scope2"] else 0.0)
    series = []
    pv_cost = pv_ebitda = pv_rev = 0.0
    for y in range(first, max(last, 2050) + 1):
        f = 1.0
        if params["emissions_path"] == "commitment" and nz and nz > y0:
            f = max(0.0, 1 - (y - y0) / (nz - y0))
        direct = prices[y] * cov * s1 * f * (1 - pt)
        indirect = prices[y] * cov * (s2 if params["include_scope2"] else 0.0) * f * (1 - pt)
        cost = direct + indirect
        row = {"year": y, "price": round(prices[y], 2), "emissions": round(base * f, 1), "cost_usd": cost, "direct_usd": direct, "indirect_usd": indirect,
               "pct_revenue": 100 * cost / inp["revenue_usd"] if inp["revenue_usd"] else None,
               "pct_ebitda": 100 * cost / inp["ebitda_usd"] if inp["ebitda_usd"] else None}
        series.append(row)
        if y <= last:
            d = (1 + r) ** (y - first + 1)
            pv_cost += cost / d
            if inp["ebitda_usd"]:
                pv_ebitda += inp["ebitda_usd"] / d
            if inp["revenue_usd"]:
                pv_rev += inp["revenue_usd"] / d
    at = {row["year"]: row for row in series}
    return {
        "scenario": scn["id"], "series": series,
        "snapshots": {str(y): {k: at[y][k] for k in ("price", "emissions", "cost_usd", "direct_usd", "indirect_usd", "pct_revenue", "pct_ebitda")} for y in (2030, 2040, 2050)},
        "pv_cost_usd": pv_cost,
        "cvar_pct_ebitda": 100 * pv_cost / pv_ebitda if pv_ebitda else None,
        "cvar_pct_revenue": 100 * pv_cost / pv_rev if pv_rev else None,
    }


def simulate(p: dict) -> dict:
    a = reference.assumptions()
    inp = inputs(p)
    params = dict(a["defaults"])
    results = {s["id"]: run(inp, s, a["years"], params) for s in a["scenarios"]}
    commit = None
    if inp["ready"] and inp["net_zero"]:
        commit = run(inp, next(s for s in a["scenarios"] if s["id"] == params["scenario"]), a["years"], {**params, "emissions_path": "commitment"})
    notes = []
    if inp["ready"] and not inp["fy_aligned"] and inp["fin_fy"]:
        notes.append(f"Emissions are for FY{inp['ghg_fy']} and financials for FY{inp['fin_fy']}; ratios combine different years.")
    if inp["combined_only"]:
        notes.append("Only a combined Scope 1+2 figure is verified; the whole figure is priced as one base and the direct/indirect split is not shown.")
    if inp["scope2_missing"]:
        notes.append("Scope 2 is not verified for this company; only Scope 1 is priced, so exposure is understated.")
    if inp["financial_sector"]:
        notes.append("For banks and insurers, operational carbon cost is not representative of transition exposure, which sits in financed and insured emissions (not available).")
    if p.get("ghg") and any("boundary" in (v.get("note") or "").lower() for v in p["ghg"].values()):
        notes.append("The verified emissions figure has a stated boundary (see note) that may differ from the financial boundary.")
    return {"inputs": inp, "defaults": params, "results": results, "commitment_path": commit, "notes": notes,
            "status": "modelled" if inp["financial_ready"] else ("emissions_only" if inp["ready"] else "not_available")}
