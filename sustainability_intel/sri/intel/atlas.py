"""ATLAS — supply-chain & value-chain intelligence.

Company evidence (verified Scope 3 figure, Scope 3 categories referenced, supplier
data points, operating geography) is kept separate from sector-level estimates
(the archetype's value-chain hotspots). Supplier relationships are mapped only
where a report names them with evidence; none are inferred to fill a visual.
"""
from __future__ import annotations

from . import reference


def lvl(level: int) -> float:
    return (level - 1) / 4 * 100


def assess(p: dict) -> dict:
    _, arche = reference.archetype(p["subsector"])
    sp = reference.sectors()
    gb = p["ghg_basis"]
    s3 = p["ghg"].get("scope3")
    cats = p["scan"]["scope3"]
    by_cat = {x["category"]: x for x in cats}
    share = None
    if s3 and gb.get("s12") and gb.get("complete"):
        share = round(100 * s3["value"] / (s3["value"] + gb["s12"]), 1)
    stages = []
    for key, label, cat_ids in sp["stages"]:
        if key == "investments" and not p["financial_sector"]:
            continue
        refs = [by_cat[n] for n in cat_ids if by_cat.get(n, {}).get("referenced")]
        stages.append({"key": key, "label": label, "sector_level": arche["stages"].get(key, 1),
                       "categories": [{"n": n, "label": by_cat[n]["label"]} for n in cat_ids if n in by_cat],
                       "referenced": [{"n": r["category"], "label": r["label"], "page": r["page"], "text": r["text"]} for r in refs]})
    pts = {x["key"]: x for x in p["scan"]["suppliers"]}
    crit = pts.get("supplier_count", {})
    critical = crit if crit.get("found") and "critical" in (crit.get("match") or "").lower() else None
    prep_keys = [("supplier_assessment", 1), ("scope3_supplier", 1), ("supplier_decarb", 1), ("traceability", 0.5), ("sustainable_procurement", 0.5)]
    prep = 100 * sum(float((p["ind"].get(k) or {}).get("points") or 0) * w for k, w in prep_keys) / sum(w for _, w in prep_keys)
    s3_status = "verified" if s3 else ("located" if (p["ind"].get("scope3") or {}).get("points", 0) > 0 else "not_disclosed")
    transparency = {"verified": 100, "located": 50, "not_disclosed": 0}[s3_status]
    referenced = sum(1 for x in cats if x["referenced"])
    exposure = lvl(arche["value_chain"])
    score = 0.35 * (100 - exposure) + 0.35 * prep + 0.30 * transparency  # higher = better managed value-chain exposure
    return {
        "scope3": {"status": s3_status, "value": s3["value"] if s3 else None, "page": s3["page"] if s3 else (p["ind"].get("scope3") or {}).get("page"),
                   "fiscal_year": s3["fiscal_year"] if s3 else None, "share_of_total_pct": share,
                   "categories_referenced": referenced, "categories": cats},
        "stages": stages,
        "sector": {"level": arche["value_chain"], "why": arche["value_chain_why"], "label": arche["label"]},
        "suppliers": p["scan"]["suppliers"],
        "named_suppliers": [],
        "named_suppliers_note": "No supplier relationships are mapped: none were extracted with page-level evidence. Supplier-level mapping needs supplier disclosures or procurement data.",
        "critical_suppliers": critical,
        "concentration": pts.get("purchase_concentration") if pts.get("purchase_concentration", {}).get("found") else None,
        "geography": {"domicile": p["country"], "operations": p["scan"].get("geography")},
        "preparedness": round(prep, 1),
        "exposure": round(exposure, 1),
        "transparency": transparency,
        "value_chain_score": round(score, 1),
    }
