"""Unified company profile — the shared intelligence record every product reads.

One record per company, keyed by the repository company ID. It is assembled from
the repository database (company master, report registry, disclosures, verified
GHG metrics, targets, assurance, disclosure score), the verified financial review,
page-level text scans and reference datasets. Products (ORBIT, VECTOR, PRISM,
ATLAS, PULSE, SIGNAL, LEDGER) only read this record; NEXUS documents it.

Every value keeps its status: analyst_verified (checked against the cited page),
auto_extracted (pattern-matched, unreviewed), external (reference dataset),
methodology (Climactix sector judgement), modelled (computed under stated
assumptions) or not_available.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date

from .. import config
from ..api import doc_scope
from . import evidence, reference

J = lambda s: json.loads(s) if s else None


def _db() -> sqlite3.Connection:
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def _shift(iso: str, years: int) -> str:
    d = date.fromisoformat(iso)
    try:
        return d.replace(year=d.year + years).isoformat()
    except ValueError:  # 29 Feb
        return d.replace(year=d.year + years, day=28).isoformat()


def fiscal_period(report: dict, fiscal_year: int) -> tuple[str, str]:
    """Fiscal period for a figure: the report period, shifted if the figure belongs to another year."""
    delta = fiscal_year - int(report["period_end"][:4])
    return _shift(report["period_start"], delta), _shift(report["period_end"], delta)


def ghg_basis(ghg: dict) -> dict:
    """Scope 1 and Scope 2 used for modelling (Scope 2: market-based > unspecified > location-based)."""
    s1 = ghg.get("scope1")
    s2 = ghg.get("scope2_market") or ghg.get("scope2") or ghg.get("scope2_location")
    s12 = ghg.get("scope12")
    s3 = ghg.get("scope3")
    if s1 and s2:
        return {"s1": s1["value"], "s2": s2["value"], "s12": s1["value"] + s2["value"], "s3": s3["value"] if s3 else None,
                "s2_method": s2["metric"].replace("scope2_", "").replace("scope2", "unspecified"), "combined_only": False,
                "fiscal_year": s1.get("fiscal_year"), "complete": True}
    if s12:
        return {"s1": None, "s2": None, "s12": s12["value"], "s3": s3["value"] if s3 else None, "s2_method": "combined",
                "combined_only": True, "fiscal_year": s12.get("fiscal_year"), "complete": True}
    if s1:
        return {"s1": s1["value"], "s2": None, "s12": s1["value"], "s3": s3["value"] if s3 else None, "s2_method": None,
                "combined_only": False, "fiscal_year": s1.get("fiscal_year"), "complete": False}
    return {"s1": None, "s2": None, "s12": None, "s3": s3["value"] if s3 else None, "s2_method": None, "combined_only": False,
            "fiscal_year": s3.get("fiscal_year") if s3 else None, "complete": False}


def load_all() -> dict[str, dict]:
    db = _db()
    q = lambda sql, a=(): [dict(r) for r in db.execute(sql, a)]
    man = json.loads((config.AUDIT / "download_manifest.json").read_text())
    sp = reference.sectors()
    out = {}
    for c in q("""SELECT c.*, s.name sector FROM companies c JOIN sectors s ON s.id = c.sector_id ORDER BY c.name"""):
        cid = c["id"]
        r = q("SELECT * FROM sustainability_reports WHERE company_id=? AND is_primary=1", (cid,))[0]
        arche_key, arche = reference.archetype(c["subsector"])
        base = {
            "id": cid, "name": c["name"], "hq": c["headquarters"], "country": c["country"], "iso3": sp["country_iso3"].get(c["country"]),
            "sector": c["sector"], "sector_id": c["sector_id"], "subsector": c["subsector"],
            "archetype": arche_key, "archetype_label": arche["label"], "financial_sector": arche["financial_sector"],
            "report": {"id": r["id"], "type": r["report_type"], "fy": r["fy_label"], "period_start": r["period_start"], "period_end": r["period_end"],
                       "url": r["final_url"] or r["source_url"], "pages": r["pages"], "sha256": r["sha256"], "retrieved": (r["download_date"] or "")[:10] or None,
                       "status": r["status"], "attribution": r["source_attribution"], "text_layer": r["text_layer_coverage"]},
            "scope": doc_scope(r["report_type"]),
            "pending": None if c["coverage_status"] == "scored" else (r["pending_reason"] or "Report pending retrieval"),
        }
        if base["pending"]:
            out[cid] = base
            continue
        sc = J(q("SELECT result_json FROM climactix_scores WHERE company_id=?", (cid,))[0]["result_json"])
        metrics = {m["metric_key"]: {"metric": m["metric_key"], "label": m["label"], "value": m["value"], "unit": m["unit"],
                                     "value_as_reported": m["value_as_reported"], "unit_as_reported": m["unit_as_reported"],
                                     "fiscal_year": m["fiscal_year"], "page": m["page"], "excerpt": m["excerpt"],
                                     "verification_status": m["verification_status"], "note": m["note"]}
                   for m in q("SELECT * FROM extracted_metrics WHERE company_id=? ORDER BY id", (cid,))}
        cra = q("SELECT * FROM climate_risk_assessments WHERE company_id=?", (cid,))
        cra = cra[0] if cra else {}
        asr = q("SELECT * FROM assurance_records WHERE company_id=?", (cid,))
        asr = asr[0] if asr else {}
        ghg = {k: v for k, v in metrics.items() if k in ("scope1", "scope2", "scope2_market", "scope2_location", "scope3", "scope12", "total_ghg")}
        pdf = config.REPO_ROOT / man[cid]["stored_as"]
        base.update({
            "sri": {"overall": sc["overall"], "band": sc["band"], "confidence": sc["confidence"], "confidence_band": sc["confidence_band"],
                    "completeness": sc["data_completeness"], "scores": sc["scores"],
                    "dimensions": {d: {"score": v["score"]} for d, v in sc["dimensions"].items()},
                    "peer": sc.get("peer"), "methodology": sc["methodology_version"]},
            "ind": {k: {"label": v["label"], "dimension": v["dimension"], "points": v["points"], "status": v["status"], "page": v.get("page"),
                        "excerpt": v.get("excerpt"), "basis": v.get("basis"), "recommendation": v.get("recommendation")} for k, v in sc["indicators"].items()},
            "flags": sc.get("flags") or [],
            "recommendations": sc.get("recommendations") or [],
            "frameworks_explain": (sc.get("explain") or {}).get("frameworks") or {},
            "ghg": ghg,
            "ghg_basis": ghg_basis(ghg),
            "auto_metrics": {k: v for k, v in metrics.items() if k not in ghg},
            "targets": {"net_zero": cra.get("net_zero_year"), "net_zero_page": cra.get("net_zero_page"), "net_zero_excerpt": cra.get("net_zero_excerpt"),
                        "interim": J(cra.get("interim_targets")) or [], "carbon_price": J(cra.get("internal_carbon_price"))},
            "climate": {"physical": cra.get("physical_risk_status"), "transition": cra.get("transition_risk_status"),
                        "scenario": cra.get("scenario_analysis_status"), "financial": cra.get("financial_impact_status"),
                        "hazards": J(cra.get("hazards")) or [], "drivers": J(cra.get("transition_drivers")) or [], "scenarios": J(cra.get("scenarios")) or []},
            "assurance": {"level": asr.get("level"), "providers": J(asr.get("providers")) or [], "standards": J(asr.get("standards")) or [], "page": asr.get("page")},
            "fin": evidence.verified_financials(cid, pdf, r["sha256"]),
            "scan": evidence.scan_all(cid),
        })
        # Financial figures in USD at the average ECB rate over each figure's fiscal period
        for k, f in base["fin"].items():
            if f["currency"] == "%":
                continue
            ps, pe = fiscal_period(base["report"], f["fiscal_year"])
            fx = reference.usd_per_unit(f["currency"], ps, pe)
            f["usd"] = f["value"] * fx["rate"]
            f["fx"] = {"usd_per_unit": fx["rate"], "days": fx["days"], "period": fx["period"], "source": "ECB euro reference rates"}
        out[cid] = base
    db.close()
    return out
