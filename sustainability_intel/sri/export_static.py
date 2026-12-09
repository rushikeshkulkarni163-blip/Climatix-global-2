"""Export the repository as a static data bundle for the public Climactix Terminal walkthrough.

Writes Climatix-global/terminal-report-data.json (served next to terminal-walkthrough.html).
No PDFs and no local paths are included: evidence links point to each company's official
report URL with the cited page.

Usage: python -m sri.export_static
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from . import config
from .api import doc_scope
from .taxonomy import DIMENSIONS, band

OUT = Path(__file__).resolve().parents[2] / "terminal-report-data.json"
BAND_LABEL = {"AAA": "Leading disclosure", "AA": "Advanced disclosure", "A": "Strong disclosure", "BBB": "Established disclosure",
              "BB": "Developing disclosure", "B": "Limited disclosure", "CCC": "Weak disclosure"}


def trim(s: str | None, n: int = 170) -> str | None:
    if not s:
        return None
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def _explain(e: dict | None) -> dict | None:
    if not e:
        return None
    a, fw, L = e["attribution"], e["frameworks"], e["lenses"]
    return {
        "rationale": e["rationale"],
        "lost": [[x["label"], x["dimension"], x["lost"], x["status"], x["basis"], x["page"]] for x in a["lost"][:16]],
        "total_lost": a["total_lost"], "missing_points": a["missing_points"], "partial_points": a["partial_points"],
        "by_dimension": a["by_dimension"], "path": e["path"],
        "frameworks": {k: {"mapped": v["requirements_mapped"], "evidenced": v["evidenced"], "partial": v["partial"], "missing": v["missing"], "coverage": v["coverage_pct"],
                           "declared": v["declared"], "declared_page": v["declared_page"], "rows": [[r["label"], r["ref"], r["points"], r["page"]] for r in v["rows"]]}
                       for k, v in fw.items()},
        "tcfd": fw["TCFD"]["recommended"],
        "lenses": {k: {"title": v["title"], "question": v["question"], "readiness": v["readiness"],
                       "supports": [[x["label"], x["why"], x["basis"], x["page"]] for x in v["supports"]],
                       "diligence": [[x["label"], x["why"], x["question"], x["points"], x["page"]] for x in v["diligence"]]}
                   for k, v in L.items() if k != "note"},
        "lens_note": L["note"],
    }


def main() -> None:
    db = sqlite3.connect(config.DB_PATH)
    db.row_factory = sqlite3.Row
    q = lambda sql, a=(): [dict(r) for r in db.execute(sql, a)]
    J = lambda s: json.loads(s) if s else None

    companies = []
    for c in q("""SELECT c.*, s.name sector, r.report_type, r.fy_label, r.source_url, r.pages, r.status, r.pending_reason,
                  r.assurance_status, r.frameworks, r.sha256, r.download_date FROM companies c JOIN sectors s ON s.id=c.sector_id
                  JOIN sustainability_reports r ON r.company_id=c.id AND r.is_primary=1 ORDER BY c.name"""):
        o = {"id": c["id"], "name": c["name"], "hq": c["headquarters"], "country": c["country"], "sector_id": c["sector_id"], "sector": c["sector"],
             "subsector": c["subsector"],
             "report": {"type": c["report_type"], "fy": c["fy_label"], "url": c["source_url"], "pages": c["pages"],
                        "retrieved": (c["download_date"] or "")[:10] or None, "sha256": c["sha256"]},
             "scope": doc_scope(c["report_type"])}
        sc = q("SELECT result_json FROM climactix_scores WHERE company_id=?", (c["id"],))
        if not sc:
            o["pending"] = c["pending_reason"] or "Not retrieved"
            companies.append(o)
            continue
        r = J(sc[0]["result_json"])
        cra = q("SELECT * FROM climate_risk_assessments WHERE company_id=?", (c["id"],))[0]
        asr = q("SELECT * FROM assurance_records WHERE company_id=?", (c["id"],))[0]
        inds = r["indicators"]
        o.update({
            "score": {"overall": r["overall"], "band": r["band"], "band_label": BAND_LABEL.get(r["band"]), "confidence": r["confidence"],
                      "confidence_band": r["confidence_band"], "completeness": r["data_completeness"], "quantitative": r["quantitative_share"],
                      "scores": r["scores"], "peer": r["peer"], "confidence_components": r["confidence_components"]},
            "dims": {d: {"score": r["dimensions"][d]["score"], "missing": r["dimensions"][d]["missing_penalty"], "partial": r["dimensions"][d]["partial_deduction"]} for d, _, _ in DIMENSIONS},
            # [key, label, dimension, points, basis, page, excerpt]
            "ind": [[i["key"], i["label"], i["dimension"], i["points"], i["basis"], i.get("page"), trim(i.get("excerpt")) if i["points"] > 0 else None] for i in inds.values()],
            "metrics": [{"metric": m["metric_key"], "label": m["label"], "value": m["value"], "unit": m["unit"], "reported": f"{m['value_as_reported']} {m['unit_as_reported']}",
                         "fy": m["fiscal_year"], "page": m["page"], "status": m["verification_status"], "note": m["note"]}
                        for m in q("SELECT * FROM extracted_metrics WHERE company_id=? ORDER BY id", (c["id"],))],
            "located": {k: {"located": inds[k]["points"] > 0, "page": inds[k].get("page")} for k in ("scope1", "scope2", "scope3")},
            "targets": {"net_zero": cra["net_zero_year"], "net_zero_page": cra["net_zero_page"], "net_zero_excerpt": trim(cra["net_zero_excerpt"]),
                        "interim": [{k: t[k] for k in ("reduction_pct", "target_year", "base_year", "scope", "page")} for t in (J(cra["interim_targets"]) or [])[:4]],
                        "carbon_price": (J(cra["internal_carbon_price"]) or {}).get("price")},
            "climate": {"physical": cra["physical_risk_status"], "transition": cra["transition_risk_status"], "scenario": cra["scenario_analysis_status"],
                        "financial": cra["financial_impact_status"], "hazards": J(cra["hazards"]), "drivers": J(cra["transition_drivers"]), "scenarios": J(cra["scenarios"])},
            "assurance": {"level": asr["level"], "providers": J(asr["providers"]), "standards": J(asr["standards"]), "page": asr["page"]},
            "frameworks": [[f["framework"], f["label"], f["page"]] for f in r["dimensions"]["frameworks"]["frameworks"]],
            "module": [[m["key"], m["label"], m["status"], m["page"]] for m in J(cra["sector_module"])],
            "flags": [[f["severity"], f["text"]] for f in r["flags"]],
            "recs": [[x["indicator"], x["priority"], x["action"], x["status"]] for x in r["recommendations"]],
            "missing": [m["label"] for m in r["missing_disclosures"]],
            "initiatives": r.get("initiatives", []),
            "lineage": {"pages": c["pages"], "image_pages": len(J(q("SELECT pages_without_text FROM sustainability_reports WHERE id=?", (c["id"] + "--primary",))[0]["pages_without_text"]) or []),
                        "indicators": len(r["indicators"]), "disclosed": sum(1 for i in inds.values() if i["points"] > 0),
                        "evidence": db.execute("SELECT COUNT(*) FROM source_evidence WHERE company_id=?", (c["id"],)).fetchone()[0],
                        "verified": sum(1 for m in q("SELECT verification_status FROM extracted_metrics WHERE company_id=?", (c["id"],)) if m["verification_status"] == "analyst_verified"),
                        "frameworks": len(r["dimensions"]["frameworks"]["frameworks"] or [])},
            "explain": _explain(r.get("explain")),
        })
        companies.append(o)

    sectors = []
    for b in q("SELECT b.*, s.name FROM sector_benchmarks b JOIN sectors s ON s.id=b.sector_id ORDER BY b.average DESC"):
        sectors.append({"id": b["sector_id"], "name": b["name"], "companies": b["companies"], "average": b["average"], "median": b["median"], "min": b["min"], "max": b["max"],
                        "dims": J(b["dimension_averages"]), "ranking": [x["company_id"] for x in J(b["ranking"])], "top": J(b["top"]), "bottom": J(b["bottom"]),
                        "gaps": [[g["label"], g["dimension"], g["disclosing"], g["share_pct"]] for g in J(b["disclosure_gaps"])[:12]],
                        "module": [[m["label"], m["disclosing"], m["share_pct"], m["companies"]] for m in J(b["materiality_module"])],
                        "periods": J(b["reporting_periods"]), "note": b["comparability_note"]})
    scored = [c for c in companies if "score" in c]
    meta = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "methodology": config.SCORING_VERSION,
        "label": "Climactix analytical assessment of disclosure quality in each company's latest published report — not a certification, credit rating or regulatory rating.",
        "totals": {"companies": len(scored), "pending": len(companies) - len(scored), "sectors": len(sectors), "countries": len({c["country"] for c in scored}),
                   "pages": sum(c["report"]["pages"] or 0 for c in scored), "verified_ghg": sum(1 for c in scored for m in c["metrics"] if m["status"] == "analyst_verified"),
                   "metrics": sum(len(c["metrics"]) for c in scored), "evidence": db.execute("SELECT COUNT(*) FROM source_evidence").fetchone()[0],
                   "average": round(sum(c["score"]["overall"] for c in scored) / len(scored), 1)},
        "fy_labels": sorted({c["report"]["fy"] for c in scored}),
        "bands": [{"grade": g, "label": BAND_LABEL[g], "min": m} for m, g in [(85, "AAA"), (75, "AA"), (65, "A"), (55, "BBB"), (45, "BB"), (35, "B"), (0, "CCC")]],
        "dimensions": [{"id": d, "name": n, "weight": w} for d, n, w in DIMENSIONS],
        "demo_name_map": {"tata-motors": "tata-motors", "reliance": "reliance-industries", "lnt": "larsen-toubro", "mnm": "mahindra", "infosys": "infosys"},
        "source_note": "Each report was retrieved from the company's or stock exchange's official website. Evidence links open the official PDF at the cited page.",
    }
    assert all(band(c["score"]["overall"]) == c["score"]["band"] for c in scored)
    OUT.write_text(json.dumps({"meta": meta, "sectors": sectors, "companies": companies}, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"wrote {OUT.name}: {OUT.stat().st_size // 1024} KB, {len(scored)} scored + {len(companies) - len(scored)} pending")


if __name__ == "__main__":
    main()
