"""Climactix Sustainability Report Intelligence API (FastAPI, read-only).

Routes are served under /api/v1 (versioned, per platform API rules) and mirrored
under /api for the paths named in the project brief.

Security
* Authentication (SRI_AUTH_MODE=terminal, default): the caller's Climactix Terminal
  session cookie is validated against the Terminal service (/api/v1/auth/me), so the
  repository is only available to signed-in Terminal users. SRI_AUTH_MODE=none is for
  local development and automated tests only.
* Files are streamed by report id; the stored path is resolved server-side, confined
  to the originals folder, and never appears in any response.
* Every request is written to the audit_trail table and to 11_Audit_Logs/api_access.log.

Run:  uvicorn sri.api:app --port 8200
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sqlite3
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from . import config
from .taxonomy import DIM_NAME, DIMENSIONS, FRAMEWORKS, IND, SCORE_BANDS, SECTOR_MODULES

AUTH_MODE = os.environ.get("SRI_AUTH_MODE", "terminal")
TERMINAL_API = os.environ.get("TERMINAL_API_URL", "http://localhost:8100")
TERMINAL_COOKIE = os.environ.get("TERMINAL_COOKIE_NAME", "")  # empty → forward the whole Cookie header

log = logging.getLogger("sri.api")
_access = logging.getLogger("sri.access")
if not _access.handlers:
    config.AUDIT.mkdir(parents=True, exist_ok=True)
    h = logging.FileHandler(config.AUDIT / "api_access.log")
    h.setFormatter(logging.Formatter("%(message)s"))
    _access.addHandler(h)
    _access.setLevel(logging.INFO)

app = FastAPI(title="Climactix Sustainability Report Intelligence API", version="1.0.0",
              description="Report-backed disclosure intelligence for the Climactix Terminal. Scores are Climactix analytical "
                          "assessments of disclosure quality — not certifications, credit ratings or regulatory ratings.")


# ── Errors ──────────────────────────────────────────────────────────────────

class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


@app.exception_handler(ApiError)
async def _api_error(_: Request, e: ApiError):
    return JSONResponse(status_code=e.status, content={"error": {"code": e.code, "message": e.message}})


@app.exception_handler(HTTPException)
async def _http_error(_: Request, e: HTTPException):
    return JSONResponse(status_code=e.status_code, content={"error": {"code": "http_error", "message": str(e.detail)}})


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, e: RequestValidationError):
    return JSONResponse(status_code=422, content={"error": {"code": "validation_error", "message": "Invalid request parameters", "details": json.loads(json.dumps(e.errors(), default=str))}})


@app.exception_handler(Exception)
async def _unhandled(_: Request, e: Exception):
    log.exception("unhandled error")
    return JSONResponse(status_code=500, content={"error": {"code": "internal_error", "message": "An internal error occurred."}})


# ── DB ──────────────────────────────────────────────────────────────────────

def db() -> sqlite3.Connection:
    if not config.DB_PATH.exists():
        raise ApiError(503, "repository_unavailable", "The repository database has not been built.")
    c = sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def rows(sql: str, args: tuple = ()) -> list[dict]:
    with db() as c:
        return [dict(r) for r in c.execute(sql, args)]


def one(sql: str, args: tuple = ()) -> dict | None:
    r = rows(sql, args)
    return r[0] if r else None


J = lambda s: json.loads(s) if s else None


# ── Auth + audit ────────────────────────────────────────────────────────────

_session_cache: dict[str, tuple[float, dict]] = {}


def principal(request: Request) -> dict:
    if AUTH_MODE == "none":
        return {"user": "local-dev", "role": "developer"}
    cookie = request.headers.get("cookie", "")
    if TERMINAL_COOKIE:
        m = re.search(rf"(?:^|;\s*){re.escape(TERMINAL_COOKIE)}=([^;]+)", cookie)
        cookie = f"{TERMINAL_COOKIE}={m.group(1)}" if m else ""
    auth = request.headers.get("authorization", "")
    if not cookie and not auth:
        raise ApiError(401, "not_authenticated", "Sign in to the Climactix Terminal to access the repository.")
    key = hashlib.sha256((cookie + auth).encode()).hexdigest()
    hit = _session_cache.get(key)
    if hit and hit[0] > time.time():
        return hit[1]
    req = urllib.request.Request(f"{TERMINAL_API}/api/v1/auth/me", headers={k: v for k, v in (("Cookie", cookie), ("Authorization", auth)) if v})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            me = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise ApiError(401 if e.code in (401, 403) else 503, "not_authenticated" if e.code in (401, 403) else "auth_unavailable",
                       "Your Terminal session is not valid." if e.code in (401, 403) else "The Terminal authentication service is unavailable.")
    except Exception:
        raise ApiError(503, "auth_unavailable", "The Terminal authentication service is unavailable.")
    p = {"user": me.get("user", {}).get("email", "unknown"), "role": me.get("user", {}).get("role"), "organisation": me.get("organisation", {}).get("name")}
    _session_cache[key] = (time.time() + 60, p)
    return p


@app.middleware("http")
async def audit_mw(request: Request, call_next):
    t = time.time()
    resp = await call_next(request)
    actor = getattr(request.state, "actor", "anonymous")
    entry = {"ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "actor": actor, "method": request.method, "path": request.url.path,
             "query": str(request.url.query)[:300], "status": resp.status_code, "ms": round(1000 * (time.time() - t))}
    _access.info(json.dumps(entry))
    if request.url.path.startswith("/api"):
        try:
            with sqlite3.connect(config.DB_PATH) as c:
                c.execute("INSERT INTO audit_trail (ts, actor, action, entity, entity_id, detail) VALUES (?,?,?,?,?,?)",
                          (entry["ts"], actor, f"api.{request.method.lower()}", "endpoint", request.url.path[:200], f"status={resp.status_code} q={entry['query'][:200]}"))
        except sqlite3.Error:
            pass
    return resp


def authed(request: Request) -> dict:
    p = principal(request)
    request.state.actor = p["user"]
    return p


# ── Shaping helpers ─────────────────────────────────────────────────────────

def doc_scope(report_type: str | None) -> dict:
    rt = (report_type or "").lower()
    if "environmental" in rt:
        s, n = "Environmental-only report", "Covers environmental performance; governance, social and climate-risk governance disclosures may sit in other publications."
    elif "databook" in rt:
        s, n = "ESG data book", "Data tables with limited narrative; strategy and risk disclosures sit in the integrated report."
    elif "business responsibility" in rt and "incl" not in rt:
        s, n = "BRSR filing", "SEBI-format disclosure; climate scenario and transition-plan content usually sits in the integrated report."
    elif "transition plan" in rt or "climate and nature" in rt:
        s, n = "Climate-focused report", "Climate and transition disclosures only; social and governance coverage is out of the document's scope."
    elif "performance report" in rt:
        s, n = "Performance data report", "Metrics-focused; strategy and risk narrative sits in the annual report."
    else:
        s, n = "Comprehensive sustainability / integrated report", None
    return {"scope": s, "note": n, "partial": n is not None}


def ghg_located(cid: str) -> dict:
    """Whether each GHG scope was located in the report (disclosed), whether or not a figure was isolated."""
    st = {x["indicator_key"]: x for x in rows("SELECT indicator_key, points, page FROM esg_disclosures WHERE company_id=? AND indicator_key IN ('scope1','scope2','scope3')", (cid,))}
    return {k: {"located": bool(st.get(k) and st[k]["points"] > 0), "page": st[k]["page"] if st.get(k) else None} for k in ("scope1", "scope2", "scope3")}


def company_row(r: dict) -> dict:
    out = {k: r[k] for k in ("id", "name", "headquarters", "country", "subsector", "coverage_status") if k in r}
    out["sector"] = {"id": r["sector_id"], "name": r.get("sector_name")}
    if r.get("overall") is not None:
        out["score"] = {"overall": r["overall"], "band": r["band"], "confidence": r["confidence"], "confidence_band": r["confidence_band"],
                        "data_completeness": r["data_completeness"], "sector_percentile": r["sector_percentile"], "sector_rank": r["sector_rank"]}
    else:
        out["score"] = None
    out["report"] = {"id": r.get("report_id"), "type": r.get("report_type"), "fy_label": r.get("fy_label"), "status": r.get("report_status")}
    out["document_scope"] = doc_scope(r.get("report_type"))
    return out


BASE_COMPANY_SQL = """SELECT c.*, s.name AS sector_name, sc.overall, sc.band, sc.confidence, sc.confidence_band, sc.data_completeness,
  sc.sector_percentile, sc.sector_rank, r.id AS report_id, r.report_type, r.fy_label, r.status AS report_status
  FROM companies c JOIN sectors s ON s.id = c.sector_id
  LEFT JOIN climactix_scores sc ON sc.company_id = c.id
  LEFT JOIN sustainability_reports r ON r.company_id = c.id AND r.is_primary = 1"""


def paginate(items: list, page: int, page_size: int) -> dict:
    total = len(items)
    start = (page - 1) * page_size
    return {"items": items[start:start + page_size], "page": page, "page_size": page_size, "total": total,
            "pages": max(1, -(-total // page_size))}


def report_out(r: dict) -> dict:
    keep = ("id", "company_id", "is_primary", "status", "report_type", "fy_label", "period_start", "period_end", "source_url", "final_url",
            "source_attribution", "download_date", "file_name", "sha256", "size_bytes", "pages", "text_layer_coverage",
            "frameworks", "assurance_status", "pending_reason")
    out = {k: r.get(k) for k in keep}
    out["is_primary"] = bool(out["is_primary"])
    out["downloadable"] = bool(r.get("stored_path")) and str(r.get("status", "")).startswith("downloaded")
    out["file_url"] = f"/reports/{r['id']}/file" if out["downloadable"] else None
    out["pages_without_text_layer"] = J(r.get("pages_without_text"))
    return out


# ── Routes ──────────────────────────────────────────────────────────────────

r = APIRouter(dependencies=[Depends(authed)])


@r.get("/intelligence/overview", tags=["Overview"], summary="Repository totals and score distribution")
def overview():
    comp = rows(BASE_COMPANY_SQL)
    rep = rows("SELECT status, is_primary, fy_label, period_end FROM sustainability_reports")
    scored = [c for c in comp if c["overall"] is not None]
    bins = [{"range": f"{lo}–{lo + 9 if lo < 90 else 100}", "from": lo, "count": sum(1 for c in scored if lo <= c["overall"] < lo + 10 or (lo == 90 and c["overall"] == 100))} for lo in range(0, 100, 10)]
    bands = {b: sum(1 for c in scored if c["band"] == b) for _, b in SCORE_BANDS}
    metrics = one("SELECT COUNT(*) n, SUM(verification_status='analyst_verified') v FROM extracted_metrics")
    disc = one("SELECT COUNT(*) n, SUM(points>0) d FROM esg_disclosures")
    ev = one("SELECT COUNT(*) n FROM source_evidence")
    years = sorted({r["period_end"][:4] for r in rep if r["period_end"]})
    sectors = rows("SELECT s.id, s.name, COUNT(c.id) companies, ROUND(AVG(sc.overall),1) average FROM sectors s LEFT JOIN companies c ON c.sector_id=s.id LEFT JOIN climactix_scores sc ON sc.company_id=c.id GROUP BY s.id ORDER BY average DESC")
    return {
        "totals": {"reports_collected": sum(1 for x in rep if str(x["status"]).startswith("downloaded")),
                   "primary_reports": sum(1 for x in rep if x["is_primary"] and x["status"] == "downloaded"),
                   "companion_documents": sum(1 for x in rep if not x["is_primary"]),
                   "reports_pending": sum(1 for x in rep if x["is_primary"] and x["status"] != "downloaded"),
                   "companies_covered": len(comp), "companies_scored": len(scored), "sectors": len({c["sector_id"] for c in comp}),
                   "countries": len({c["country"] for c in comp}), "metrics_extracted": metrics["n"], "metrics_analyst_verified": metrics["v"],
                   "disclosure_items_assessed": disc["n"], "disclosure_items_found": disc["d"], "evidence_references": ev["n"]},
        "countries": sorted({c["country"] for c in comp}), "reporting_period_end_years": years,
        "fy_labels": sorted({x["fy_label"] for x in rep if x["fy_label"]}),
        "score_distribution": bins, "band_distribution": bands,
        "average_score": round(sum(c["overall"] for c in scored) / len(scored), 1) if scored else None,
        "sectors": sectors,
        "basis": "Climactix analytical assessment of disclosure quality in each company's latest collected report. Not a certification, credit rating or regulatory rating.",
    }


@r.get("/reports", tags=["Reports"], summary="Search and filter the report database")
def list_reports(q: Optional[str] = None, sector: Optional[str] = None, country: Optional[str] = None, status: Optional[str] = None,
                 primary_only: bool = True, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200)):
    sql = """SELECT r.*, c.name company, c.country, c.sector_id, s.name sector FROM sustainability_reports r JOIN companies c ON c.id=r.company_id JOIN sectors s ON s.id=c.sector_id"""
    items = rows(sql + " ORDER BY c.name, r.is_primary DESC")
    out = []
    for it in items:
        if primary_only and not it["is_primary"]:
            continue
        if sector and it["sector_id"] != sector:
            continue
        if country and it["country"].lower() != country.lower():
            continue
        if status and not str(it["status"]).startswith(status):
            continue
        if q and q.lower() not in f"{it['company']} {it['report_type']} {it['fy_label']} {it['country']}".lower():
            continue
        o = report_out(it)
        o.update(company=it["company"], country=it["country"], sector={"id": it["sector_id"], "name": it["sector"]})
        out.append(o)
    return paginate(out, page, page_size)


@r.get("/reports/{report_id}", tags=["Reports"])
def get_report(report_id: str):
    it = one("SELECT r.*, c.name company FROM sustainability_reports r JOIN companies c ON c.id=r.company_id WHERE r.id=?", (report_id,))
    if not it:
        raise ApiError(404, "not_found", "Report not found.")
    o = report_out(it)
    o["company"] = it["company"]
    return o


@r.get("/reports/{report_id}/file", tags=["Reports"], summary="Stream the original PDF (unmodified)", response_class=FileResponse)
def report_file(report_id: str):
    it = one("SELECT stored_path, file_name, status FROM sustainability_reports WHERE id=?", (report_id,))
    if not it or not it["stored_path"]:
        raise ApiError(404, "not_found", "No stored file for this report.")
    root = config.ORIGINALS.resolve()
    p = (config.REPO_ROOT / it["stored_path"]).resolve()
    if root not in p.parents or not p.is_file():
        raise ApiError(404, "not_found", "File unavailable.")
    return FileResponse(p, media_type="application/pdf", filename=it["file_name"], content_disposition_type="inline")


@r.get("/companies", tags=["Companies"], summary="Searchable company database")
def list_companies(q: Optional[str] = None, sector: Optional[str] = None, country: Optional[str] = None, band: Optional[str] = None,
                   min_score: Optional[float] = Query(None, ge=0, le=100), scored_only: bool = False,
                   sort: str = Query("score", pattern="^(score|name|completeness|confidence)$"), page: int = Query(1, ge=1), page_size: int = Query(100, ge=1, le=200)):
    items = [company_row(c) for c in rows(BASE_COMPANY_SQL)]
    if q:
        items = [i for i in items if q.lower() in f"{i['name']} {i['country']} {i['sector']['name']} {i['subsector']}".lower()]
    if sector:
        items = [i for i in items if i["sector"]["id"] == sector]
    if country:
        items = [i for i in items if i["country"].lower() == country.lower()]
    if band:
        items = [i for i in items if i["score"] and i["score"]["band"] == band]
    if min_score is not None:
        items = [i for i in items if i["score"] and i["score"]["overall"] >= min_score]
    if scored_only:
        items = [i for i in items if i["score"]]
    key = {"score": lambda i: -(i["score"]["overall"] if i["score"] else -1), "name": lambda i: i["name"],
           "completeness": lambda i: -(i["score"]["data_completeness"] if i["score"] else -1), "confidence": lambda i: -(i["score"]["confidence"] if i["score"] else -1)}[sort]
    return paginate(sorted(items, key=key), page, page_size)


def _company(cid: str) -> dict:
    c = one(BASE_COMPANY_SQL + " WHERE c.id=?", (cid,))
    if not c:
        raise ApiError(404, "not_found", "Company not found.")
    return c


@r.get("/companies/{company_id}", tags=["Companies"], summary="Company intelligence profile")
def get_company(company_id: str):
    c = _company(company_id)
    out = company_row(c)
    out["reports"] = [report_out(x) for x in rows("SELECT * FROM sustainability_reports WHERE company_id=? ORDER BY is_primary DESC", (company_id,))]
    if c["overall"] is None:
        out["pending"] = True
        return out
    metrics = rows("SELECT metric_key, label, value, unit, value_as_reported, unit_as_reported, fiscal_year, page, excerpt, method, confidence, verification_status, note FROM extracted_metrics WHERE company_id=? ORDER BY id", (company_id,))
    cra = one("SELECT * FROM climate_risk_assessments WHERE company_id=?", (company_id,))
    asr = one("SELECT * FROM assurance_records WHERE company_id=?", (company_id,))
    res = J(one("SELECT result_json FROM climactix_scores WHERE company_id=?", (company_id,))["result_json"])
    inds = res["indicators"]
    by_dim = lambda d: [{k: i.get(k) for k in ("key", "label", "status", "points", "basis", "page", "excerpt", "kind")} for i in inds.values() if i["dimension"] == d]
    out.update({
        "metrics": metrics,
        "environmental": by_dim("environmental"),
        "climate_risk": {"indicators": by_dim("climate_risk"), "physical_risk_status": cra["physical_risk_status"], "transition_risk_status": cra["transition_risk_status"],
                         "scenario_analysis_status": cra["scenario_analysis_status"], "financial_impact_status": cra["financial_impact_status"],
                         "hazards_identified": J(cra["hazards"]), "transition_drivers": J(cra["transition_drivers"]), "scenarios_referenced": J(cra["scenarios"])},
        "decarbonisation": {"indicators": by_dim("decarbonisation"), "net_zero": {"target_year": cra["net_zero_year"], "page": cra["net_zero_page"], "excerpt": cra["net_zero_excerpt"]} if cra["net_zero_year"] else None,
                            "interim_targets": J(cra["interim_targets"]) or [], "internal_carbon_price": J(cra["internal_carbon_price"])},
        "social": by_dim("social"), "governance": by_dim("governance"), "supply_chain": by_dim("supply_chain"),
        "assurance": {"level": asr["level"], "providers": J(asr["providers"]), "standards": J(asr["standards"]), "page": asr["page"], "excerpt": asr["excerpt"],
                      "indicators": by_dim("assurance")},
        "frameworks": res["dimensions"]["frameworks"]["frameworks"],
        "sector_module": J(cra["sector_module"]),
        "score_summary": {k: res[k] for k in ("overall", "band", "scores", "data_completeness", "quantitative_share", "confidence", "confidence_band", "peer", "label")},
        "flags": res["flags"], "ghg_located": ghg_located(company_id),
    })
    return out


@r.get("/scores", tags=["Scores"], summary="All company scores (eight Climactix scores per company)")
def list_scores(sector: Optional[str] = None):
    items = rows("""SELECT c.id, c.name, c.country, c.sector_id, s.name sector, r.report_type, r.fy_label, sc.overall, sc.band, sc.environmental, sc.climate_intelligence,
      sc.social, sc.governance, sc.supply_chain, sc.disclosure_transparency, sc.assurance_credibility, sc.data_completeness, sc.confidence, sc.confidence_band,
      sc.sector_percentile, sc.universe_percentile, sc.sector_rank FROM climactix_scores sc JOIN companies c ON c.id=sc.company_id JOIN sectors s ON s.id=c.sector_id
      JOIN sustainability_reports r ON r.id=sc.report_id ORDER BY sc.overall DESC""")
    if sector:
        items = [i for i in items if i["sector_id"] == sector]
    for i in items:
        i["document_scope"] = doc_scope(i.pop("report_type"))
    return {"items": items, "total": len(items)}


@r.get("/companies/{company_id}/score", tags=["Scores"], summary="Full Climactix Score result with reasoning")
def get_score(company_id: str):
    _company(company_id)
    s = one("SELECT result_json FROM climactix_scores WHERE company_id=?", (company_id,))
    if not s:
        raise ApiError(404, "not_scored", "This company has no scored report (report pending).")
    res = J(s["result_json"])
    sec = one("SELECT dimension_averages FROM sector_benchmarks WHERE sector_id=(SELECT sector_id FROM companies WHERE id=?)", (company_id,))
    res["sector_dimension_averages"] = J(sec["dimension_averages"]) if sec else None
    return res


@r.get("/companies/{company_id}/disclosures", tags=["Companies"], summary="Indicator-level disclosures with page evidence")
def get_disclosures(company_id: str, dimension: Optional[str] = None, status: Optional[str] = None):
    _company(company_id)
    items = rows("SELECT indicator_key, label, dimension, kind, status, points, weight, basis, page, excerpt FROM esg_disclosures WHERE company_id=? ORDER BY id", (company_id,))
    if dimension:
        items = [i for i in items if i["dimension"] == dimension]
    if status:
        items = [i for i in items if i["status"] == status]
    for i in items:
        i["dimension_name"] = DIM_NAME.get(i["dimension"], i["dimension"])
    return {"company_id": company_id, "items": items, "total": len(items)}


@r.get("/companies/{company_id}/evidence", tags=["Companies"], summary="Source evidence references (page + excerpt)")
def get_evidence(company_id: str, page: int = Query(1, ge=1), page_size: int = Query(100, ge=1, le=500)):
    _company(company_id)
    return paginate(rows("SELECT ref_type, ref_key, page, excerpt, report_id FROM source_evidence WHERE company_id=? ORDER BY page", (company_id,)), page, page_size)


@r.get("/sectors", tags=["Sectors"])
def list_sectors():
    out = []
    for s in rows("SELECT s.*, b.average, b.median, b.min, b.max, b.top, b.bottom, b.dimension_averages, b.companies scored FROM sectors s LEFT JOIN sector_benchmarks b ON b.sector_id=s.id ORDER BY b.average DESC"):
        out.append({"id": s["id"], "name": s["name"], "companies": s["company_count"], "companies_scored": s["scored"] or 0, "average": s["average"], "median": s["median"],
                    "min": s["min"], "max": s["max"], "top": J(s["top"]), "bottom": J(s["bottom"]), "dimension_averages": J(s["dimension_averages"])})
    return {"items": out, "dimensions": [{"id": d, "name": n, "weight": w} for d, n, w in DIMENSIONS]}


@r.get("/sectors/{sector_id}/benchmark", tags=["Sectors"], summary="Sector benchmark: ranking, gaps, materiality indicators")
def sector_benchmark(sector_id: str):
    b = one("SELECT b.*, s.name FROM sector_benchmarks b JOIN sectors s ON s.id=b.sector_id WHERE b.sector_id=?", (sector_id,))
    if not b:
        raise ApiError(404, "not_found", "Sector not found.")
    out = {k: (J(v) if k in ("dimension_averages", "ranking", "top", "bottom", "disclosure_gaps", "materiality_module", "reporting_periods", "ghg_reported") else v) for k, v in b.items()}
    uni = one("SELECT ROUND(AVG(overall),1) a FROM climactix_scores")["a"]
    allb = rows("SELECT companies, dimension_averages FROM sector_benchmarks")
    n = sum(x["companies"] for x in allb) or 1
    out["universe_average"] = uni
    out["universe_dimension_averages"] = {d: round(sum(J(x["dimension_averages"])[d] * x["companies"] for x in allb) / n, 1) for d, _, _ in DIMENSIONS}
    # dimension matrix for heatmap: every company x dimension
    out["matrix"] = [{"company_id": x["company_id"], "company": x["company"], "dimensions": {d: J(one("SELECT result_json FROM climactix_scores WHERE company_id=?", (x["company_id"],))["result_json"])["dimensions"][d]["score"] for d, _, _ in DIMENSIONS}}
                     for x in out["ranking"]]
    ids = {x["company"]: x["company_id"] for x in out["ranking"]}
    for g in out["ghg_reported"]:
        g["located"] = ghg_located(ids[g["company"]])
    out["module_definition"] = [{"key": k, "label": lab} for k, lab, _ in SECTOR_MODULES.get(out["name"], [])]
    return out


@r.get("/compare", tags=["Comparison"], summary="Compare two to six companies side by side")
def compare(companies: str = Query(..., description="Comma-separated company ids, 2–6")):
    ids = [c.strip() for c in companies.split(",") if c.strip()]
    if not 2 <= len(ids) <= 6:
        raise ApiError(400, "invalid_selection", "Select between two and six companies.")
    out = []
    for cid in ids:
        c = _company(cid)
        base = company_row(c)
        s = one("SELECT result_json FROM climactix_scores WHERE company_id=?", (cid,))
        if not s:
            base["pending"] = True
            out.append(base)
            continue
        res = J(s["result_json"])
        cra = one("SELECT net_zero_year, interim_targets, hazards, scenarios, physical_risk_status, transition_risk_status, scenario_analysis_status FROM climate_risk_assessments WHERE company_id=?", (cid,))
        asr = one("SELECT level, providers FROM assurance_records WHERE company_id=?", (cid,))
        met = {m["metric_key"]: m for m in rows("SELECT metric_key, value, unit, fiscal_year, page, verification_status FROM extracted_metrics WHERE company_id=?", (cid,))}
        it = J(cra["interim_targets"]) or []
        base.update({
            "scores": res["scores"], "dimensions": {d: res["dimensions"][d]["score"] for d, _, _ in DIMENSIONS},
            "data_completeness": res["data_completeness"], "confidence": res["confidence"], "confidence_band": res["confidence_band"],
            "emissions": {k: met.get(k) for k in ("scope1", "scope2_market", "scope2_location", "scope2", "scope3")},
            "ghg_located": ghg_located(cid),
            "targets": {"net_zero_year": cra["net_zero_year"], "interim": it[:3]},
            "climate_risk": {"physical": cra["physical_risk_status"], "transition": cra["transition_risk_status"], "scenario_analysis": cra["scenario_analysis_status"],
                             "hazards": J(cra["hazards"]), "scenarios": J(cra["scenarios"])},
            "governance": {i["key"]: i["points"] for i in res["indicators"].values() if i["dimension"] == "governance"},
            "assurance": {"level": asr["level"], "providers": J(asr["providers"])},
            "frameworks": [f["framework"] for f in res["dimensions"]["frameworks"]["frameworks"]],
            "missing_count": len(res["missing_disclosures"]),
        })
        out.append(base)
    return {"companies": out, "dimensions": [{"id": d, "name": n, "weight": w} for d, n, w in DIMENSIONS],
            "governance_indicators": [{"key": d["key"], "label": d["label"]} for d in IND if d["dimension"] == "governance"]}


@r.get("/investor/screen", tags=["Investor"], summary="Investor / lender screen: reported data vs Climactix-derived insight")
def investor_screen(sector: Optional[str] = None):
    out = []
    for c in rows(BASE_COMPANY_SQL + " WHERE sc.overall IS NOT NULL"):
        if sector and c["sector_id"] != sector:
            continue
        res = J(one("SELECT result_json FROM climactix_scores WHERE company_id=?", (c["id"],))["result_json"])
        cra = one("SELECT * FROM climate_risk_assessments WHERE company_id=?", (c["id"],))
        asr = one("SELECT level, providers FROM assurance_records WHERE company_id=?", (c["id"],))
        met = {m["metric_key"]: m for m in rows("SELECT metric_key, value, fiscal_year, verification_status FROM extracted_metrics WHERE company_id=?", (c["id"],))}
        I = res["indicators"]
        gov_gaps = [I[k]["label"] for k in ("esg_committee", "esg_remuneration", "climate_governance", "board_independence", "anti_corruption", "whistleblower") if I[k]["points"] == 0]
        s1 = met.get("scope1", {}).get("value")
        s2 = (met.get("scope2_market") or met.get("scope2") or met.get("scope2_location") or {}).get("value")
        s3 = met.get("scope3", {}).get("value")
        s3_share = round(100 * s3 / (s1 + s2 + s3), 1) if all(v is not None for v in (s1, s2, s3)) and (s1 + s2 + s3) > 0 else None
        green = [k for k in ("green_finance", "climate_capex") if I[k]["points"] > 0]
        fw = [f["framework"] for f in res["dimensions"]["frameworks"]["frameworks"]]
        out.append({
            "company_id": c["id"], "company": c["name"], "sector": c["sector_name"], "country": c["country"], "fy_label": c["fy_label"],
            "document_scope": doc_scope(c["report_type"])["scope"],
            "reported": {  # what the company states
                "net_zero_year": cra["net_zero_year"], "interim_targets": len(J(cra["interim_targets"]) or []),
                "scope1": s1, "scope2": s2, "scope3": s3, "ghg_fiscal_year": (met.get("scope1") or met.get("scope3") or {}).get("fiscal_year"),
                "assurance_level": asr["level"], "assurance_providers": J(asr["providers"]),
                "hazards_identified": J(cra["hazards"]), "scenarios_referenced": J(cra["scenarios"]),
                "eu_taxonomy": "EU_TAXONOMY" in fw, "ghg_located": ghg_located(c["id"]),
            },
            "derived": {  # Climactix analytical layer
                "disclosure_quality": c["overall"], "band": c["band"],
                "transition_preparedness": res["dimensions"]["decarbonisation"]["score"], "climate_risk_disclosure": res["dimensions"]["climate_risk"]["score"],
                "physical_risk_disclosure": "Assessed with hazards named" if I["physical_risk"]["points"] >= 1 and J(cra["hazards"]) else "Referenced" if I["physical_risk"]["points"] > 0 else "Not disclosed",
                "scenario_analysis": "Yes" if I["scenario_analysis"]["points"] >= 1 else "Referenced" if I["scenario_analysis"]["points"] > 0 else "Not disclosed",
                "governance_gaps": gov_gaps, "governance_score": res["dimensions"]["governance"]["score"],
                "supply_chain_transparency": res["dimensions"]["supply_chain"]["score"], "scope3_share_pct": s3_share,
                "green_finance_alignment": "Green finance and climate capex disclosed" if len(green) == 2 else ("Partial — " + ", ".join(I[k]["label"].lower() for k in green)) if green else "Not disclosed",
                "data_reliability": {"confidence": res["confidence"], "band": res["confidence_band"], "completeness": res["data_completeness"],
                                     "verified_ghg_metrics": sum(1 for m in met.values() if m["verification_status"] == "analyst_verified")},
                "flags": [f["text"] for f in res["flags"] if f["severity"] in ("elevated", "moderate")],
            },
        })
    out.sort(key=lambda x: -x["derived"]["disclosure_quality"])
    return {"items": out, "total": len(out),
            "legend": {"reported": "Figures and statements as published by the company in the cited report (page-referenced).",
                       "derived": "Climactix analytical assessment computed from the report under methodology " + config.SCORING_VERSION + ". Not investment advice or a credit view."}}


@r.get("/methodology", tags=["Methodology"])
def methodology():
    return {"version": config.SCORING_VERSION, "dimensions": [{"id": d, "name": n, "weight": w, "indicators": [{"key": i["key"], "label": i["label"], "kind": i["kind"], "weight": i["weight"]} for i in IND if i["dimension"] == d]} for d, n, w in DIMENSIONS],
            "frameworks": [{"key": k, "label": lab, "points": pts} for k, lab, _, pts in FRAMEWORKS],
            "bands": [{"floor": f, "band": b} for f, b in SCORE_BANDS],
            "rules": ["Scores measure disclosure quality, specificity and credibility — not environmental performance.",
                      "Each indicator counts once; report length is not an input.",
                      "Missing disclosures are itemised as a separate penalty and never treated as zero emissions.",
                      "GHG figures are published only after analyst verification against the cited page.",
                      "Confidence reflects text-layer quality, evidence strength, verification share, data recency and assurance."],
            "label": "Climactix analytical assessments — not certifications, credit ratings or regulatory ratings."}


@r.get("/audit", tags=["Audit"], summary="Recent audit trail entries")
def audit_trail(limit: int = Query(100, ge=1, le=1000), action: Optional[str] = None):
    sql = "SELECT ts, actor, action, entity, entity_id, detail FROM audit_trail"
    args: tuple = ()
    if action:
        sql += " WHERE action = ?"
        args = (action,)
    return {"items": rows(sql + " ORDER BY id DESC LIMIT ?", args + (limit,))}


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "database": config.DB_PATH.exists(), "auth_mode": AUTH_MODE}


app.include_router(r, prefix="/api/v1")
app.include_router(r, prefix="/api", include_in_schema=False)

from .intel.api import router as intel_router  # noqa: E402  (imports helpers defined above)

app.include_router(intel_router, prefix="/api/v1")
