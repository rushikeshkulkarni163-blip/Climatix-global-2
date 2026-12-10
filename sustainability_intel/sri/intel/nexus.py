"""NEXUS — institutional infrastructure: provenance, data quality, lineage, refresh and audit.

NEXUS is not a scoring dashboard. It documents where every value used by the
other products came from and how it was transformed.
"""
from __future__ import annotations

from . import reference

API_ROUTES = [
    ("/api/v1/intel/companies", "Company list with CIS and product summaries", "implemented"),
    ("/api/v1/intel/companies/{id}", "Unified company intelligence record (all products)", "implemented"),
    ("/api/v1/intel/companies/{id}/{product}", "One product's output (orbit, vector, prism, atlas, signal, ledger, nexus, cis)", "implemented"),
    ("/api/v1/intel/vector/simulate", "Re-run VECTOR with user-defined assumptions", "implemented"),
    ("/api/v1/intel/portfolio", "PULSE portfolio analytics for posted holdings", "implemented"),
    ("/api/v1/intel/sources", "Data-source registry and reference datasets", "implemented"),
    ("/api/v1/intel/methodology", "CIS methodology, scenario assumptions, regulatory register", "implemented"),
    ("/api/v1/companies …", "Report-repository API (Module 11)", "implemented"),
]
EXTERNAL = [
    ("Company sustainability reports", "Official company / exchange websites", "connected", "55 reports downloaded; 10 pending retrieval"),
    ("ECB euro reference rates", "European Central Bank", "connected", "Daily FX history"),
    ("ND-GAIN Country Index", "University of Notre Dame", "connected", "Country vulnerability, exposure, readiness, hazard indicators"),
    ("Climactix regulatory register", "Curated from official instruments", "connected", "Dated register; not a live feed"),
    ("Asset-level geolocation", "Company asset registers / commercial datasets", "not_connected", "Needed for site-level physical risk"),
    ("Hazard layers (flood, cyclone, wildfire, heat)", "e.g. WRI Aqueduct, Copernicus, commercial hazard models", "not_connected", "Needed for asset hazard scores"),
    ("NGFS scenario data (Phase V)", "NGFS / IIASA", "not_connected", "Carbon-price and macro paths; current paths are Climactix assumptions"),
    ("Market data (EVIC, market cap, prices)", "Exchanges / data vendors", "not_connected", "Needed for financed emissions and market-based VaR"),
    ("Live news / regulatory / event feeds", "News and regulatory APIs", "not_connected", "Needed for live SIGNAL monitoring"),
    ("SBTi target dashboard", "Science Based Targets initiative", "not_connected", "Needed to verify validation claims"),
    ("Lender credit data (PD, LGD, EAD)", "Institution's own systems", "not_connected", "Needed for expected-credit-loss work"),
]


def sources_registry(build_time: str) -> dict:
    man = reference.manifest()
    curated = []
    for name, key in (("Regulatory register", "regulatory_register"), ("Scenario assumptions", "scenario_assumptions"), ("Sector profiles", "sector_profiles")):
        d = reference.curated(key)
        curated.append({"name": name, "version": d.get("version"), "about": d.get("_about")})
    return {"external": [{"key": k, **v} for k, v in man.items()], "curated": curated,
            "integrations": [{"name": a, "provider": b, "status": c, "note": d} for a, b, c, d in EXTERNAL],
            "api": [{"route": a, "purpose": b, "status": c} for a, b, c in API_ROUTES], "built_at": build_time}


def _lineage(p: dict, key: str, m: dict, used_by: list[str], fin: bool) -> dict:
    steps = [{"step": "Source document", "detail": f"{p['report']['type']} ({p['report']['fy']}) — official PDF, SHA-256 {p['report']['sha256'][:16]}…, retrieved {p['report']['retrieved']}", "url": p["report"]["url"]},
             {"step": "Page and row", "detail": f"p.{m['page']}: “{(m.get('row_text') or m.get('excerpt') or '')[:220]}”", "page": m["page"]},
             {"step": "Value as reported", "detail": f"{m['value_as_reported']} {m.get('unit_as_reported') or ''}".strip()},
             {"step": "Verification", "detail": "Analyst verified: value appears verbatim on the cited row (build fails otherwise)"}]
    if fin:
        steps.append({"step": "Normalised", "detail": f"{m['value']:,.0f} {m['currency']} (FY{m['fiscal_year']}, {m.get('basis') or 'basis as stated'})"})
        if m.get("currency") == "USD":
            steps.append({"step": "Currency conversion", "detail": "Reported in USD — no conversion"})
        elif m.get("fx"):
            steps.append({"step": "Currency conversion", "detail": f"× {m['fx']['usd_per_unit']:.6f} USD per {m['currency']} = US${m['usd'] / 1e6:,.0f} million (mean of {m['fx']['days'] or 'n/a'} ECB daily rates, {m['fx']['period'][0]} to {m['fx']['period'][1]})"})
    else:
        steps.append({"step": "Normalised", "detail": f"{m['value']:,.0f} tCO2e (FY{m.get('fiscal_year')})" + (f" — {m['note']}" if m.get("note") else "")})
    steps.append({"step": "Used by", "detail": ", ".join(used_by)})
    return {"metric": key, "label": m["label"], "steps": steps}


def assess(p: dict, audit: list[dict]) -> dict:
    gb = p["ghg_basis"]
    quality = []
    def q(field, status, source, page=None):
        quality.append({"field": field, "status": status, "source": source, "page": page})
    q("Primary report", "verified", f"{p['report']['type']} {p['report']['fy']} · SHA-256 recorded", None)
    for k, lab in (("scope1", "Scope 1"), ("scope2_market", "Scope 2 (market)"), ("scope2", "Scope 2 (method not stated)"), ("scope2_location", "Scope 2 (location)"), ("scope3", "Scope 3"), ("scope12", "Scope 1+2 combined")):
        m = p["ghg"].get(k)
        if m:
            q(lab, "verified", "Analyst-verified table row", m["page"])
        elif k in ("scope1", "scope3") or (k == "scope2" and not any(p["ghg"].get(x) for x in ("scope2_market", "scope2_location", "scope12"))):
            located = (p["ind"].get("scope2" if k == "scope2" else k) or {}).get("points", 0) > 0
            q(lab, "located" if located else "not_disclosed", "Disclosed in report, figure not isolated" if located else "Not found in report", (p["ind"].get(k) or {}).get("page"))
    for k, lab in (("revenue", "Revenue"), ("ebitda", "EBITDA"), ("operating_profit", "Operating profit")):
        m = (p.get("fin") or {}).get(k)
        q(lab, "verified" if m else "not_available", "Analyst-verified table row" if m else "Not verified from this report", m["page"] if m else None)
    for k, m in (p.get("auto_metrics") or {}).items():
        q(m["label"], "auto_extracted", "Pattern-matched, unreviewed", m["page"])
    q("Net-zero target", "auto_extracted" if p["targets"]["net_zero"] else "not_disclosed", "Parsed from report text", p["targets"]["net_zero_page"])
    q("Climate hazards named", "auto_extracted" if p["climate"]["hazards"] else "not_disclosed", "Parsed from report text")
    q("Country climate context", "external", "ND-GAIN 2026 (domicile country)")
    q("FX rates", "external", f"ECB reference rates to {reference.fx_latest_date()}")
    q("Sector sensitivity", "methodology", "Climactix sector profile (sector-level estimate)")
    q("Scenario outputs", "modelled" if gb.get("s12") else "not_available", "VECTOR under stated assumptions")
    counts = {}
    for x in quality:
        counts[x["status"]] = counts.get(x["status"], 0) + 1
    lineage = []
    for key in ("scope1", "scope12", "scope2_market", "scope2", "scope3"):
        if p["ghg"].get(key):
            lineage.append(_lineage(p, key, p["ghg"][key], ["ORBIT (intensity)", "VECTOR (carbon cost)", "PRISM (claim evidence)", "CIS"] if key != "scope3" else ["ATLAS", "PRISM", "CIS"], False))
    for key in ("revenue", "ebitda"):
        if (p.get("fin") or {}).get(key):
            lineage.append(_lineage(p, key, p["fin"][key], ["VECTOR", "LEDGER", "ORBIT (intensity)", "PULSE (WACI)", "CIS"], True))
    alignment = []
    rev = (p.get("fin") or {}).get("revenue")
    if rev and gb.get("fiscal_year") and rev["fiscal_year"] != gb["fiscal_year"]:
        alignment.append(f"Revenue is FY{rev['fiscal_year']}; emissions are FY{gb['fiscal_year']}.")
    if rev and rev.get("basis") and "standalone" in rev["basis"]:
        alignment.append(f"Revenue basis: {rev['basis']}.")
    for k, m in p["ghg"].items():
        if m.get("note") and "boundary" in m["note"].lower():
            alignment.append(f"{m['label']}: {m['note']}.")
    return {
        "profile": {"company_id": p["id"], "name": p["name"], "sector": p["sector"], "subsector": p["subsector"], "archetype": p["archetype_label"],
                    "country": p["country"], "iso3": p["iso3"], "headquarters": p["hq"], "report_id": p["report"]["id"], "report_type": p["report"]["type"],
                    "reporting_period": f"{p['report']['period_start']} to {p['report']['period_end']}", "fy": p["report"]["fy"],
                    "report_host": (p["report"]["url"] or "").split("/")[2] if p["report"]["url"] else None},
        "quality": quality, "quality_counts": counts, "lineage": lineage, "alignment": alignment,
        "refresh": {"report_retrieved": p["report"]["retrieved"], "fx_to": reference.fx_latest_date(),
                    "ndgain": reference.manifest()["ndgain"]["retrieved_at"][:10], "register": reference.register()["compiled"]},
        "audit": audit[-40:],
    }
