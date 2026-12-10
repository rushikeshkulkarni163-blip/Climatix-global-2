"""PULSE — portfolio intelligence.

No real holdings are available. PULSE therefore uses a clearly labelled
DEMONSTRATION portfolio (equal weights, one company per sector chosen by a fixed
rule) and lets Terminal users build their own; holdings are never presented as
real investments. Portfolio metrics are computed only over holdings with data,
and coverage is always reported.

    WACI   weighted average carbon intensity (Σ wᵢ · Scope 1+2 tCO2e / US$m revenue), TCFD metric
    carbon cost   Σ wᵢ · gross carbon cost % of EBITDA under each scenario (modelled)
Financed emissions are not computed: they need holding values and EVIC.
"""
from __future__ import annotations

from . import reference

DEMO_NOTE = "Demonstration portfolio — illustrative equal-weight selection of companies in the repository. Not real holdings, not an investment recommendation."


def demo_holdings(results: dict) -> list[dict]:
    """One company per sector: the rated company with the highest CIS confidence (ties → name)."""
    by_sector: dict[str, list] = {}
    for cid, r in results.items():
        if r["cis"]["rated"]:
            by_sector.setdefault(r["sector"], []).append(r)
    picks = []
    for sec in sorted(by_sector):
        best = sorted(by_sector[sec], key=lambda r: (-r["cis"]["confidence"], r["name"]))[0]
        picks.append(best["id"])
    w = round(1 / len(picks), 6) if picks else 0
    return [{"id": c, "weight": w} for c in picks]


def portfolio(holdings: list[dict], results: dict) -> dict:
    a = reference.assumptions()
    tot = sum(h["weight"] for h in holdings) or 1
    rows = []
    for h in holdings:
        r = results[h["id"]]
        rows.append({"id": h["id"], "name": r["name"], "sector": r["sector"], "weight": h["weight"] / tot, "cis": r["cis"]["score"],
                     "intensity": r["orbit"]["transition"]["components"]["intensity_t_per_usd_m"],
                     "transition_risk": r["orbit"]["transition"]["risk"], "physical_risk": r["orbit"]["physical"]["risk"],
                     "cost": {s["id"]: (r["vector"]["results"].get(s["id"]) or {}).get("snapshots", {}).get("2030", {}).get("pct_ebitda") for s in a["scenarios"]},
                     "cvar": (r["vector"]["results"].get("nz15") or {}).get("cvar_pct_ebitda"),
                     "net_zero": r["targets"]["net_zero"], "interim": bool(r["targets"]["interim"]), "sbti": r["sbti"]})

    def wavg(key, sub=None):
        cov = [(x["weight"], (x[key][sub] if sub else x[key])) for x in rows if (x[key][sub] if sub else x[key]) is not None]
        w = sum(c[0] for c in cov)
        return (sum(c[0] * c[1] for c in cov) / w if w else None), round(100 * w, 1)

    cis, cis_cov = wavg("cis")
    cvar, cvar_cov = wavg("cvar")
    waci, waci_cov = wavg("intensity")
    trans, _ = wavg("transition_risk")
    phys, _ = wavg("physical_risk")
    scen = {}
    for s in a["scenarios"]:
        v, cov = wavg("cost", s["id"])
        scen[s["id"]] = {"name": s["name"], "pct_ebitda_2030": None if v is None else round(v, 2), "coverage_pct": cov}
    sectors: dict[str, float] = {}
    for x in rows:
        sectors[x["sector"]] = sectors.get(x["sector"], 0) + x["weight"]
    hhi = sum(v * v for v in sectors.values())
    high = [x["name"] for x in rows if (x["cis"] is not None and x["cis"] < 45) or (x["transition_risk"] is not None and x["transition_risk"] >= 60)]
    return {
        "holdings": rows, "weighted_cis": None if cis is None else round(cis, 1), "cis_coverage_pct": cis_cov,
        "waci": None if waci is None else round(waci, 1), "waci_coverage_pct": waci_cov,
        "transition_risk": None if trans is None else round(trans, 1), "physical_risk": None if phys is None else round(phys, 1),
        "climate_var_pct_ebitda": None if cvar is None else round(cvar, 2), "climate_var_coverage_pct": cvar_cov,
        "scenarios": scen, "sector_weights": {k: round(100 * v, 1) for k, v in sorted(sectors.items(), key=lambda kv: -kv[1])},
        "sector_hhi": round(hhi, 3), "high_risk": high,
        "decarbonisation": {"net_zero_pct": round(100 * sum(x["weight"] for x in rows if x["net_zero"]), 1),
                            "interim_pct": round(100 * sum(x["weight"] for x in rows if x["interim"]), 1),
                            "sbti_pct": round(100 * sum(x["weight"] for x in rows if x["sbti"]), 1)},
        "not_computed": ["Financed emissions (needs holding value and EVIC)", "Portfolio physical Climate VaR (needs asset geolocation)"],
    }


def universe(results: dict) -> dict:
    rated = [r for r in results.values() if r["cis"]["score"] is not None]
    ranking = sorted(rated, key=lambda r: -r["cis"]["score"])
    sectors = {}
    for r in results.values():
        s = sectors.setdefault(r["sector_id"], {"id": r["sector_id"], "name": r["sector"], "companies": 0, "rated": 0, "cis": [], "trans": [], "phys": [], "int": []})
        s["companies"] += 1
        if r["cis"]["score"] is not None:
            s["rated"] += 1
            s["cis"].append(r["cis"]["score"])
        s["trans"].append(r["orbit"]["transition"]["risk"])
        s["phys"].append(r["orbit"]["physical"]["risk"])
        i = r["orbit"]["transition"]["components"]["intensity_t_per_usd_m"]
        if i is not None:
            s["int"].append(i)
    avg = lambda v: round(sum(v) / len(v), 1) if v else None
    sec = [{"id": s["id"], "name": s["name"], "companies": s["companies"], "rated": s["rated"], "cis_avg": avg(s["cis"]), "transition_avg": avg(s["trans"]),
            "physical_avg": avg(s["phys"]), "intensity_median": sorted(s["int"])[len(s["int"]) // 2] if s["int"] else None, "intensity_n": len(s["int"])}
           for s in sorted(sectors.values(), key=lambda s: s["name"])]
    ranks = {r["id"]: i + 1 for i, r in enumerate(ranking)}
    return {"ranking": [r["id"] for r in ranking], "ranks": ranks, "rated": len(rated), "sectors": sec}
