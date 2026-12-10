"""ORBIT — climate risk intelligence.

Risk scores run 0–100 where HIGHER = MORE RISK. Each score separates
    exposure      what the company is inherently exposed to (external data, sector methodology, verified intensity)
    preparedness  what the report shows the company doing about it (disclosure credits)
    residual risk exposure × (1 − 0.4 × preparedness/100)
Preparedness can reduce risk by at most 40%: a disclosed plan is not proof of
effective adaptation or decarbonisation.

Physical exposure uses ND-GAIN country indicators for the company's DOMICILE
country plus the sector physical-sensitivity level. Asset-level geolocation is
not available, so physical exposure is a domicile proxy with Low confidence and
is never presented as site exposure.
"""
from __future__ import annotations

from . import reference

PREP_CAP = 0.4
HAZARDS = [
    # key, label, ND-GAIN series, report hazard name
    ("heat", "Extreme heat", ["heat"], "heat stress"),
    ("flood", "Flooding", ["flood"], "flood"),
    ("water", "Water stress / drought", ["runoff", "water_withdrawal"], "water stress"),
    ("sea_level", "Sea-level rise", ["sea_level", "low_elevation"], "sea-level rise"),
    ("cyclone", "Cyclone / storm", [], "cyclone / storm"),
    ("wildfire", "Wildfire", [], "wildfire"),
]
DRIVERS = [("carbon pricing", "Carbon pricing"), ("policy / regulation", "Policy & regulation"), ("technology", "Technology shift"),
           ("market / demand", "Market & demand"), ("stranded assets", "Stranded assets"), ("reputation", "Reputation"), ("litigation", "Litigation")]


def lvl(level: int) -> float:
    return (level - 1) / 4 * 100


def credit(p: dict, key: str) -> float:
    return float((p["ind"].get(key) or {}).get("points") or 0)


def weighted(parts: list[tuple[float, float]]) -> float:
    w = sum(x for _, x in parts)
    return 100 * sum(v * x for v, x in parts) / w if w else 0.0


def intensity_reference(profiles: dict) -> list[float]:
    """Scope 1+2 tCO2e per USD million revenue for non-financial companies with verified data."""
    vals = []
    for p in profiles.values():
        i = intensity(p)
        if i is not None and not p.get("financial_sector"):
            vals.append(i)
    return sorted(vals)


def intensity(p: dict) -> float | None:
    gb, rev = p.get("ghg_basis") or {}, (p.get("fin") or {}).get("revenue")
    if not gb.get("s12") or not gb.get("complete") or not rev:
        return None
    return gb["s12"] / (rev["usd"] / 1e6)


def pct_rank(sorted_vals: list[float], v: float) -> float:
    if len(sorted_vals) < 2:
        return 50.0
    below = sum(1 for x in sorted_vals if x < v)
    equal = sum(1 for x in sorted_vals if x == v)
    return round(100 * (below + 0.5 * (equal - 1)) / (len(sorted_vals) - 1), 1)


def quadrant(exposure: float, prep: float) -> str:
    if exposure >= 50:
        return "Exposed, preparing" if prep >= 50 else "Exposed, under-prepared"
    return "Lower exposure, prepared" if prep >= 50 else "Lower exposure, limited preparedness"


def assess(p: dict, ref_intensity: list[float], signal_counts: dict | None = None) -> dict:
    _, arche = reference.archetype(p["subsector"])
    ctx = reference.country_context(p["iso3"]) if p.get("iso3") else {}
    geo = (p.get("scan") or {}).get("geography")
    reported_hazards = set(p["climate"]["hazards"])

    # ── Physical ─────────────────────────────────────────────────────────────
    country_exp = ctx.get("exposure", {}).get("percentile") if ctx.get("exposure") else None
    sector_phys = lvl(arche["physical"])
    phys_exposure = 0.6 * country_exp + 0.4 * sector_phys if country_exp is not None else sector_phys
    phys_prep = weighted([(credit(p, "physical_risk"), 2), (min(4, len(reported_hazards)) / 4, 1), (credit(p, "scenario_analysis"), 1),
                          (credit(p, "adaptation"), 1.5), (credit(p, "financial_impact"), 1)])
    phys_risk = phys_exposure * (1 - PREP_CAP * phys_prep / 100)
    heat = []
    for key, label, series, rep in HAZARDS:
        vals = [ctx[s]["percentile"] for s in series if ctx.get(s)]
        heat.append({"key": key, "label": label, "country_percentile": round(sum(vals) / len(vals), 1) if vals else None,
                     "country_basis": " + ".join(ctx[s]["label"] for s in series if ctx.get(s)) or "No ND-GAIN indicator — hazard dataset required",
                     "disclosed": rep in reported_hazards})

    # ── Transition ───────────────────────────────────────────────────────────
    inten = intensity(p)
    inten_pct = pct_rank(ref_intensity, inten) if inten is not None and not p.get("financial_sector") else None
    sector_trans = lvl(arche["transition"])
    trans_exposure = 0.4 * sector_trans + 0.6 * inten_pct if inten_pct is not None else sector_trans
    trans_prep = weighted([(credit(p, "net_zero"), 1.5), (credit(p, "interim_target"), 1.5), (credit(p, "sbti"), 1), (credit(p, "transition_plan"), 1.5),
                           (credit(p, "carbon_price"), 0.5), (credit(p, "climate_capex"), 1), (credit(p, "transition_risk"), 1)])
    trans_risk = trans_exposure * (1 - PREP_CAP * trans_prep / 100)
    drivers = [{"key": k, "label": lab, "disclosed": k in p["climate"]["drivers"],
                "regulatory_items": (signal_counts or {}).get(k)} for k, lab in DRIVERS]

    composite = 0.4 * phys_risk + 0.6 * trans_risk
    conf_phys = "Low"  # domicile proxy, no asset geolocation
    conf_trans = "Medium" if inten_pct is not None else "Low"
    return {
        "physical": {"exposure": round(phys_exposure, 1), "preparedness": round(phys_prep, 1), "risk": round(phys_risk, 1), "confidence": conf_phys,
                     "quadrant": quadrant(phys_exposure, phys_prep),
                     "components": {"country_exposure_percentile": country_exp, "sector_physical_level": arche["physical"], "sector_physical_why": arche["physical_why"]},
                     "hazards": heat, "hazards_disclosed": sorted(reported_hazards),
                     "country": {"name": p["country"], "iso3": p["iso3"], "ndgain": ctx},
                     "geography": geo,
                     "caveat": "Domicile-country context from ND-GAIN, not asset exposure." + (f" The report states operations in {geo['countries']} countries." if geo else "")},
        "transition": {"exposure": round(trans_exposure, 1), "preparedness": round(trans_prep, 1), "risk": round(trans_risk, 1), "confidence": conf_trans,
                       "quadrant": quadrant(trans_exposure, trans_prep),
                       "components": {"sector_transition_level": arche["transition"], "sector_transition_why": arche["transition_why"],
                                      "intensity_t_per_usd_m": round(inten, 2) if inten is not None else None, "intensity_percentile": inten_pct,
                                      "intensity_peers": len(ref_intensity)},
                       "drivers": drivers},
        "operational_exposure": inten_pct,
        "climate_risk_score": round(composite, 1),
        "method": {"prep_cap": PREP_CAP, "physical_weights": {"country_exposure": 0.6, "sector": 0.4}, "transition_weights": {"sector": 0.4, "intensity": 0.6},
                   "composite_weights": {"physical": 0.4, "transition": 0.6}},
    }
