"""Climactix intelligence API (/api/v1/intel) — read the shared company intelligence
records and re-run VECTOR / PULSE with user-defined inputs.

Mounted on the repository API app (sri.api) so it shares authentication (Terminal
session), structured errors and audit logging. Every response separates reported,
calculated, modelled and assumed values exactly as the stored outputs do.
"""
from __future__ import annotations

import json
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, field_validator

from ..api import ApiError, authed, one, rows
from . import benchmark, cis, impact, reference, vector

router = APIRouter(dependencies=[Depends(authed)], prefix="/intel", tags=["Climate Intelligence OS"])
PRODUCTS = ("impact", "orbit", "vector", "prism", "atlas", "signal", "ledger", "nexus")
J = lambda s: json.loads(s) if s else None


def _company(cid: str) -> dict:
    m = one("SELECT * FROM company_master WHERE company_id = ?", (cid,))
    if not m:
        raise ApiError(404, "company_not_found", f"No company with id '{cid}'.")
    return m


def _outputs(cid: str) -> dict:
    return {r["product"]: J(r["output_json"]) for r in rows("SELECT product, output_json FROM product_outputs WHERE company_id = ?", (cid,))}


def _cis(cid: str) -> dict | None:
    r = one("SELECT * FROM cis_scores WHERE company_id = ?", (cid,))
    if not r:
        return None
    return {"score": r["score"], "grade": r["grade"], "rated": bool(r["rated"]), "rated_weight_pct": r["rated_weight_pct"], "confidence": r["confidence"],
            "confidence_band": r["confidence_band"], "methodology_version": r["methodology_version"], "dimensions": J(r["dimensions_json"]),
            "impact_sector": r["impact_sector"], "benchmark_category": r["benchmark_category"], "category_basis": r["category_basis"], "computed_at": r["computed_at"]}


@router.get("/companies", summary="Companies with Climate Intelligence Score and product headlines")
def list_companies(sector: Optional[str] = None, rated: Optional[bool] = None):
    out = []
    for m in rows("SELECT * FROM company_master ORDER BY name"):
        if sector and m["sector"] != sector:
            continue
        s = _cis(m["company_id"])
        if rated is not None and (s is None or s["rated"] != rated):
            continue
        o = _outputs(m["company_id"]) if s else {}
        out.append({"company_id": m["company_id"], "name": m["name"], "sector": m["sector"], "country": m["country"], "coverage": m["coverage"],
                    "cis": {k: s[k] for k in ("score", "grade", "rated", "confidence", "confidence_band")} if s else None,
                    "orbit": {"physical_risk": o["orbit"]["physical"]["risk"], "transition_risk": o["orbit"]["transition"]["risk"]} if o else None,
                    "vector_status": o["vector"]["status"] if o else None})
    return {"items": out, "total": len(out)}


@router.get("/companies/{company_id}", summary="Unified company intelligence record (all products)")
def get_company(company_id: str):
    m = _company(company_id)
    fin = rows("SELECT metric, label, value, currency, value_usd, usd_per_unit, fiscal_year, basis, value_as_reported, unit_as_reported, page, verification_status, note "
               "FROM financial_metrics WHERE company_id = ?", (company_id,))
    return {"company": m, "cis": _cis(company_id), "financials": fin, "products": _outputs(company_id),
            "label": "Climactix analytical intelligence. Modelled values are labelled; not credit ratings, certifications or investment advice."}


@router.get("/companies/{company_id}/{product}", summary="One product's output for a company")
def get_product(company_id: str, product: str):
    _company(company_id)
    if product == "cis":
        return _cis(company_id) or {}
    if product not in PRODUCTS:
        raise ApiError(404, "product_not_found", f"Unknown product '{product}'. Use one of: cis, " + ", ".join(PRODUCTS) + ".")
    o = _outputs(company_id).get(product)
    if o is None:
        raise ApiError(404, "not_available", f"No {product} output for '{company_id}' (report pending).")
    return o


class VectorParams(BaseModel):
    company_id: str
    scenario: Literal["nz15", "b2", "dt", "cp3"] = "nz15"
    coverage_pct: float = Field(100, ge=0, le=100)
    pass_through_pct: float = Field(0, ge=0, le=100)
    include_scope2: bool = True
    emissions_path: Literal["flat", "commitment"] = "flat"
    discount_rate_pct: float = Field(8, ge=0, le=30)
    horizon_end: int = Field(2050, ge=2030, le=2050)
    prices: Optional[list[float]] = Field(None, description="Override carbon prices (US$/tCO2e) at the scenario anchor years")

    @field_validator("prices")
    @classmethod
    def _prices(cls, v):
        if v is not None:
            n = len(reference.assumptions()["years"])
            if len(v) != n or any(x < 0 or x > 5000 for x in v):
                raise ValueError(f"prices must be {n} values between 0 and 5000")
        return v


@router.post("/vector/simulate", summary="Re-run VECTOR with user-defined assumptions")
def simulate(p: VectorParams):
    o = _outputs(p.company_id).get("vector") if _company(p.company_id) else None
    if not o or not o["inputs"]["ready"]:
        raise ApiError(422, "insufficient_data", "Verified Scope 1 and 2 emissions are not available for this company; VECTOR does not estimate them.")
    a = reference.assumptions()
    scn = dict(next(s for s in a["scenarios"] if s["id"] == p.scenario))
    if p.prices:
        scn["prices"] = p.prices
    params = p.model_dump(exclude={"company_id", "scenario", "prices"})
    res = vector.run(o["inputs"], scn, a["years"], params)
    return {"company_id": p.company_id, "scenario": scn, "assumptions": {**params, "kind": "user-defined assumption"}, "inputs": o["inputs"],
            "result": res, "kind": "modelled", "note": "Gross carbon-cost exposure under the stated assumptions; not a forecast."}


class Holding(BaseModel):
    company_id: str
    weight: float = Field(..., gt=0)


class PortfolioIn(BaseModel):
    holdings: list[Holding] = Field(..., min_length=1, max_length=100)


@router.post("/portfolio", summary="PULSE analytics for posted holdings (demonstration / user-supplied weights)")
def portfolio(body: PortfolioIn):
    from . import pulse
    results = {}
    for h in body.holdings:
        m = _company(h.company_id)
        o = _outputs(h.company_id)
        if not o:
            raise ApiError(422, "company_pending", f"'{h.company_id}' has no intelligence record (report pending).")
        c = _cis(h.company_id)
        results[h.company_id] = {"id": h.company_id, "name": m["name"], "sector": m["sector"], "cis": {"score": c["score"]}, "orbit": o["orbit"], "vector": {"results": _vector_results(o)},
                                 "targets": {"net_zero": o["vector"]["inputs"]["net_zero"], "interim": [x for x in o["prism"]["claims"] if x["key"] == "interim" and x["status"] != "not_disclosed"]},
                                 "sbti": any(x["key"] == "sbti" and x["status"] != "not_disclosed" for x in o["prism"]["claims"])}
    out = pulse.portfolio([{"id": h.company_id, "weight": h.weight} for h in body.holdings], results)
    out["note"] = "Weights are as posted; holdings are not verified as real positions. Metrics cover holdings with data; coverage is reported."
    return out


def _vector_results(o: dict) -> dict:
    a = reference.assumptions()
    return {s["id"]: vector.run(o["vector"]["inputs"], s, a["years"], dict(a["defaults"])) for s in a["scenarios"]}


@router.get("/sources", summary="Data-source registry and reference datasets")
def sources():
    ds = rows("SELECT * FROM reference_datasets")
    return {"external": [{**d, "used_by": J(d["used_by"])} for d in ds], "register": {"version": reference.register()["version"], "compiled": reference.register()["compiled"]},
            "assumptions_version": reference.assumptions()["version"], "sector_profiles_version": reference.sectors()["version"]}


@router.get("/methodology", summary="CIS methodology, scenario assumptions and regulatory register")
def methodology():
    return {"cis": {"version": cis.VERSION, "dimensions": [{"key": k, "name": n, "default_weight": w} for k, n, w in cis.DIMENSIONS], "quality_factors": cis.QUALITY,
                    "anchors": {k: {"lo": a[0], "hi": a[1], "unit": a[2]} for k, a in cis.ANCHORS.items()},
                    "rules": {"dimension_min_coverage": cis.DIM_MIN_COVERAGE, "overall_min_coverage": cis.OVERALL_MIN_COVERAGE,
                              "performance_required": list(cis.PERF_REQUIRED), "readiness_cap": cis.READINESS_CAP,
                              "publication": "rated weight ≥ 70%, Environmental Performance rated, and Efficiency or Transition rated",
                              "disclosure_weight": 0, "category_floors": {"industry_leader": benchmark.LEADER_FLOOR, "above_average": benchmark.ABOVE_FLOOR}}},
            "sector_models_version": impact.models()["version"],
            "scenario_assumptions": reference.assumptions(), "regulatory_register": reference.register()}


@router.get("/lineage/{company_id}", summary="Evidence lineage steps for verified figures")
def lineage(company_id: str, metric: Optional[str] = Query(None)):
    _company(company_id)
    sql, args = "SELECT metric, step_no, step, detail FROM data_lineage WHERE company_id = ?", (company_id,)
    if metric:
        sql, args = sql + " AND metric = ?", args + (metric,)
    out: dict[str, list] = {}
    for r in rows(sql + " ORDER BY metric, step_no", args):
        out.setdefault(r["metric"], []).append({"step": r["step"], "detail": r["detail"]})
    return {"company_id": company_id, "lineage": out}


@router.get("/impact/{company_id}", summary="Company impact intelligence: verified performance, impact pathways, benchmark, actions")
def company_impact(company_id: str):
    _company(company_id)
    r = one("SELECT output_json FROM product_outputs WHERE company_id = ? AND product = 'impact'", (company_id,))
    if not r:
        raise ApiError(404, "impact_not_available", f"No impact record for '{company_id}' (report pending).")
    metrics = rows("""SELECT metric, fiscal_year, value, unit, kind, verification_status, value_as_reported, page, basis, note FROM impact_metrics
                      WHERE company_id = ? ORDER BY metric, fiscal_year""", (company_id,))
    return {"company_id": company_id, "score": _cis(company_id), "impact": J(r["output_json"]), "metrics_table": metrics,
            "label": "Reported, calculated, modelled, sensitivity and external values are labelled by 'kind'. Modelled values are not forecasts or realised outcomes."}


@router.get("/benchmarks", summary="Sector benchmarks on verified performance (sample adequacy labelled)")
def benchmarks(sector: Optional[str] = Query(None, description="Impact-sector key, e.g. power, metals_steel")):
    sql, args = "SELECT * FROM impact_benchmarks", ()
    if sector:
        if sector not in impact.models()["sectors"]:
            raise ApiError(404, "sector_not_found", f"Unknown impact sector '{sector}'.")
        sql, args = sql + " WHERE sector = ?", (sector,)
    out = [{**{k: v for k, v in b.items() if k != "values_json"}, "values": J(b["values_json"])} for b in rows(sql + " ORDER BY sector, metric", args)]
    cats = rows("SELECT company_id, impact_sector, score, grade, benchmark_category, category_basis FROM cis_scores" + (" WHERE impact_sector = ?" if sector else ""), args)
    return {"adequacy_rules": {"full": f"n ≥ {benchmark.FULL}", "provisional": f"n = {benchmark.PROVISIONAL}–{benchmark.FULL - 1}", "pairwise": "n = 2", "none": "n ≤ 1"},
            "metrics": out, "categories": cats}


@router.get("/sector-models", summary="Sector impact methodology (20 sectors)")
def sector_models():
    return impact.models()
