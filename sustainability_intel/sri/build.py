"""Build the repository: apply analyst review → score → benchmark → SQLite → exports.

Usage: python -m sri.build
"""
from __future__ import annotations

import csv
import json
import re
import sqlite3
import statistics
from datetime import datetime, timezone
from pathlib import Path

from . import config
from .extract import load_pages
from .fetch import load_manifest, load_sources
from . import explain, initiatives
from .scoring import compute
from .taxonomy import DIM_NAME, DIMENSIONS, FRAMEWORKS, IND, SECTOR_MODULES

RAW = config.DISCLOSURES / "raw"
REVIEW = Path(__file__).with_name("review") / "ghg_verified.json"
REJECTED = Path(__file__).with_name("review") / "auto_rejected.json"
GHG_KEYS = {"scope1", "scope2", "scope2_market", "scope2_location", "scope3", "total_ghg", "scope12"}
NOW = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
METRIC_LABEL = {
    "scope1": "Scope 1 GHG emissions", "scope2": "Scope 2 GHG emissions (method not stated)", "scope2_market": "Scope 2 GHG emissions (market-based)",
    "scope2_location": "Scope 2 GHG emissions (location-based)", "scope3": "Scope 3 GHG emissions", "total_ghg": "Total GHG emissions", "scope12": "Scope 1+2 GHG emissions (combined as reported)",
    "energy": "Total energy consumption", "water_withdrawal": "Water withdrawal", "water_consumption": "Water consumption",
    "waste_generated": "Total waste generated",
}
AUDIT_EVENTS: list[tuple] = []


def audit(action: str, entity: str, entity_id: str, detail: str, actor: str = "sri.build") -> None:
    AUDIT_EVENTS.append((NOW, actor, action, entity, entity_id, detail))


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


USP = re.compile(r"[\u00a0\u2000-\u200a\u202f]")


def _num(tok: str) -> float:
    return float(USP.sub("", tok).replace(",", "").replace(" ", ""))


def apply_review(cid: str, raw: dict, pdf: Path, review: dict, pages_cache: dict) -> dict:
    """Return the value set used for scoring: verified GHG figures + high-confidence auto figures."""
    out = {}
    rejected = json.loads(REJECTED.read_text()).get(cid, {}) if REJECTED.exists() else {}
    for k, v in raw["values"].items():
        if k in rejected:
            audit("reject_metric", "extracted_metric", f"{cid}:{k}", rejected[k], actor="analyst-review")
            continue
        if k in GHG_KEYS:
            continue  # GHG figures are used only when analyst-verified
        if v.get("unit") == "%":
            continue  # free-text percentages are too error-prone to publish as figures
        if v.get("confidence", 0) >= 0.8 and v.get("year_basis") == raw["target_year"]:
            out[k] = {**v, "verification_status": "auto_extracted", "fiscal_year": v.get("year_basis")}
    rv = review.get(cid, {})
    if rv:
        if cid not in pages_cache:
            pages_cache[cid] = {p.no: p for p in load_pages(pdf)[0]}
        pages = pages_cache[cid]
    for k, e in rv.items():
        p = pages.get(e["p"])
        rx = re.compile(e["row"], re.I)
        hit = None
        for i, row in enumerate(p.rows if p else []):
            if rx.search(row.text) and e["v"] in USP.sub(" ", row.text):
                hit = (i, row)
                break
        if not hit:
            raise SystemExit(f"REVIEW CHECK FAILED: {cid}.{k}: '{e['v']}' not found in a row matching /{e['row']}/ on p.{e['p']}")
        i, row = hit
        excerpt = " | ".join(p.rows[j].text for j in range(max(0, i - 2), min(len(p.rows), i + 1)))
        value = _num(e["v"]) * e["scale"]
        unit_rep = {1: "tCO2e", 1000: "thousand tCO2e", 1000000: "million tCO2e"}[e["scale"]]
        out[k] = {"metric": k, "value": round(value, 3), "unit": "tCO2e", "value_as_reported": e["v"], "unit_as_reported": unit_rep,
                  "page": e["p"], "excerpt": re.sub(r"\s+", " ", excerpt)[:600], "row_text": row.text[:300], "fiscal_year": e["year"],
                  "year_basis": e["year"], "confidence": 0.95, "verification_status": "analyst_verified", "note": e.get("note"),
                  "method": "table-row extraction + analyst verification against page"}
        audit("verify_metric", "extracted_metric", f"{cid}:{k}", f"{e['v']} ({unit_rep}) p.{e['p']} FY{e['year']}", actor="analyst-review")
    # indicator 'scope2' resolves to market-based, else unspecified, else location-based
    return out


def percentile(values: list[float], v: float) -> float:
    if len(values) < 2:
        return 100.0
    below = sum(1 for x in values if x < v)
    equal = sum(1 for x in values if x == v)
    return round(100 * (below + 0.5 * (equal - 1)) / (len(values) - 1), 1)


def build() -> None:
    sources = {s["id"]: s for s in load_sources()}
    man = load_manifest()
    review = {k: v for k, v in json.loads(REVIEW.read_text()).items() if not k.startswith("_")}
    pages_cache: dict = {}
    companies, scores, raws, valsets = {}, {}, {}, {}
    for cid, src in sources.items():
        m = man.get(cid, {})
        companies[cid] = src
        if m.get("status") != "downloaded" or not (RAW / f"{cid}.json").exists():
            continue
        raw = json.loads((RAW / f"{cid}.json").read_text())
        vals = apply_review(cid, raw, config.REPO_ROOT / m["stored_as"], review, pages_cache)
        raws[cid], valsets[cid] = raw, vals
        scores[cid] = compute(src, raw, vals)
        scores[cid]["explain"] = explain.build(src["company"], scores[cid])
        scores[cid]["initiatives"] = initiatives.extract(cid)
        audit("score", "climactix_score", cid, f"overall {scores[cid]['overall']} ({scores[cid]['band']}), confidence {scores[cid]['confidence']}")

    # ── Peer statistics and sector benchmarks ──────────────────────────────
    allv = [s["overall"] for s in scores.values()]
    by_sector: dict[str, list[str]] = {}
    for cid in scores:
        by_sector.setdefault(sources[cid]["sector"], []).append(cid)
    for sec, ids in by_sector.items():
        sv = [scores[c]["overall"] for c in ids]
        ranked = sorted(ids, key=lambda c: -scores[c]["overall"])
        for c in ids:
            scores[c]["peer"] = {"sector": sec, "sector_percentile": percentile(sv, scores[c]["overall"]), "sector_rank": ranked.index(c) + 1,
                                 "sector_size": len(ids), "sector_average": round(statistics.mean(sv), 1),
                                 "universe_percentile": percentile(allv, scores[c]["overall"]), "universe_size": len(allv)}
    benchmarks = {}
    for sec, ids in sorted(by_sector.items()):
        sv = [scores[c]["overall"] for c in ids]
        ranked = sorted(ids, key=lambda c: -scores[c]["overall"])
        dim_avg = {d: round(statistics.mean(scores[c]["dimensions"][d]["score"] for c in ids), 1) for d, _, _ in DIMENSIONS}
        gaps = []
        for d in IND:
            disclosed = [c for c in ids if scores[c]["indicators"][d["key"]]["points"] > 0]
            gaps.append({"key": d["key"], "label": d["label"], "dimension": DIM_NAME[d["dimension"]], "disclosing": len(disclosed),
                         "share_pct": round(100 * len(disclosed) / len(ids), 1), "not_disclosing": [sources[c]["company"] for c in ids if c not in disclosed]})
        module = []
        for key, label, _ in SECTOR_MODULES.get(sec, []):
            hits = [c for c in ids if any(x["key"] == key and x["status"] == "disclosed" for x in raws[c]["sector_module"])]
            module.append({"key": key, "label": label, "disclosing": len(hits), "share_pct": round(100 * len(hits) / len(ids), 1),
                           "companies": [sources[c]["company"] for c in hits]})
        periods = sorted({sources[c]["fy_label"] for c in ids})
        benchmarks[sec] = {
            "sector": sec, "sector_id": slug(sec), "companies": len(ids), "average": round(statistics.mean(sv), 1), "median": round(statistics.median(sv), 1),
            "min": min(sv), "max": max(sv), "dimension_averages": dim_avg,
            "ranking": [{"rank": i + 1, "company_id": c, "company": sources[c]["company"], "overall": scores[c]["overall"], "band": scores[c]["band"],
                         "confidence_band": scores[c]["confidence_band"], "fy_label": sources[c]["fy_label"], "report_type": sources[c]["report_type"]} for i, c in enumerate(ranked)],
            "top": [sources[c]["company"] for c in ranked[:3]], "bottom": [sources[c]["company"] for c in ranked[-3:]][::-1],
            "disclosure_gaps": sorted(gaps, key=lambda g: g["share_pct"]), "materiality_module": module,
            "reporting_periods": periods,
            "comparability_note": ("Reporting periods differ within this peer group (" + ", ".join(periods) + "). Scores assess disclosure quality of each company's latest report and are comparable on that basis; reported figures are not period-aligned.")
            if len(periods) > 1 else f"All peers report for {periods[0]}.",
            "document_types": sorted({sources[c]["report_type"] for c in ids}),
        }
        # derived intensity-free comparison of reported GHG (only verified figures)
        benchmarks[sec]["ghg_reported"] = [{"company": sources[c]["company"], **{k: valsets[c][k]["value"] for k in ("scope1", "scope2_market", "scope2_location", "scope2", "scope3") if k in valsets[c]},
                                            "fiscal_year": next((valsets[c][k]["fiscal_year"] for k in ("scope1", "scope3") if k in valsets[c]), None)} for c in ranked]
    # length-bias check (brief: long reports must not score higher by default)
    pc = [raws[c]["meta"]["page_count"] for c in scores]
    try:
        r = statistics.correlation(pc, [scores[c]["overall"] for c in scores])
    except Exception:
        r = None
    qa = {"length_score_correlation": round(r, 3) if r is not None else None, "companies_scored": len(scores)}

    write_db(sources, man, raws, valsets, scores, benchmarks, qa)
    write_files(sources, man, raws, valsets, scores, benchmarks, qa)
    print(f"scored {len(scores)} companies; sectors {len(benchmarks)}; length/score r={qa['length_score_correlation']}")


# ── SQLite ──────────────────────────────────────────────────────────────────

SCHEMA = """
CREATE TABLE sectors (id TEXT PRIMARY KEY, name TEXT NOT NULL, company_count INTEGER NOT NULL);
CREATE TABLE companies (id TEXT PRIMARY KEY, name TEXT NOT NULL, headquarters TEXT, country TEXT, sector_id TEXT NOT NULL REFERENCES sectors(id),
  subsector TEXT, source_listing_url TEXT, coverage_status TEXT NOT NULL);
CREATE TABLE sustainability_reports (id TEXT PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), is_primary INTEGER NOT NULL, status TEXT NOT NULL,
  report_type TEXT, fy_label TEXT, period_start TEXT, period_end TEXT, source_url TEXT, final_url TEXT, source_attribution TEXT, discovery_listing_url TEXT,
  download_date TEXT, file_name TEXT, stored_path TEXT, sha256 TEXT, size_bytes INTEGER, pages INTEGER, text_layer_coverage REAL, pages_without_text TEXT,
  frameworks TEXT, assurance_status TEXT, pending_reason TEXT);
CREATE TABLE extracted_metrics (id INTEGER PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), report_id TEXT NOT NULL REFERENCES sustainability_reports(id),
  metric_key TEXT NOT NULL, label TEXT, value REAL, unit TEXT, value_as_reported TEXT, unit_as_reported TEXT, fiscal_year INTEGER, page INTEGER, excerpt TEXT,
  method TEXT, confidence REAL, verification_status TEXT NOT NULL, note TEXT);
CREATE TABLE esg_disclosures (id INTEGER PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), report_id TEXT NOT NULL REFERENCES sustainability_reports(id),
  indicator_key TEXT NOT NULL, label TEXT, dimension TEXT, kind TEXT, status TEXT, points REAL, weight REAL, basis TEXT, page INTEGER, excerpt TEXT);
CREATE TABLE climate_risk_assessments (company_id TEXT PRIMARY KEY REFERENCES companies(id), report_id TEXT NOT NULL REFERENCES sustainability_reports(id),
  physical_risk_status TEXT, transition_risk_status TEXT, scenario_analysis_status TEXT, financial_impact_status TEXT, hazards TEXT, transition_drivers TEXT,
  scenarios TEXT, net_zero_year INTEGER, net_zero_page INTEGER, net_zero_excerpt TEXT, interim_targets TEXT, internal_carbon_price TEXT, sector_module TEXT);
CREATE TABLE climactix_scores (company_id TEXT PRIMARY KEY REFERENCES companies(id), report_id TEXT NOT NULL REFERENCES sustainability_reports(id),
  overall REAL NOT NULL, band TEXT, environmental REAL, climate_intelligence REAL, social REAL, governance REAL, supply_chain REAL,
  disclosure_transparency REAL, assurance_credibility REAL, data_completeness REAL, quantitative_share REAL, confidence REAL, confidence_band TEXT,
  sector_percentile REAL, universe_percentile REAL, sector_rank INTEGER, methodology_version TEXT, computed_at TEXT, result_json TEXT NOT NULL);
CREATE TABLE sector_benchmarks (sector_id TEXT PRIMARY KEY REFERENCES sectors(id), companies INTEGER, average REAL, median REAL, min REAL, max REAL,
  dimension_averages TEXT, ranking TEXT, top TEXT, bottom TEXT, disclosure_gaps TEXT, materiality_module TEXT, reporting_periods TEXT, comparability_note TEXT,
  ghg_reported TEXT, computed_at TEXT);
CREATE TABLE assurance_records (company_id TEXT PRIMARY KEY REFERENCES companies(id), report_id TEXT NOT NULL REFERENCES sustainability_reports(id),
  level TEXT, providers TEXT, standards TEXT, page INTEGER, excerpt TEXT, assurance_pages TEXT);
CREATE TABLE source_evidence (id INTEGER PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), report_id TEXT NOT NULL REFERENCES sustainability_reports(id),
  ref_type TEXT NOT NULL, ref_key TEXT NOT NULL, page INTEGER, excerpt TEXT);
CREATE TABLE scoring_methodology (version TEXT NOT NULL, dimension_id TEXT NOT NULL, name TEXT, weight REAL, indicators TEXT, PRIMARY KEY (version, dimension_id));
CREATE TABLE audit_trail (id INTEGER PRIMARY KEY, ts TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, entity TEXT, entity_id TEXT, detail TEXT);
CREATE INDEX ix_metrics_company ON extracted_metrics(company_id);
CREATE INDEX ix_disc_company ON esg_disclosures(company_id);
CREATE INDEX ix_evidence_company ON source_evidence(company_id);
"""


def report_id(cid: str, role: str = "primary", n: int = 0) -> str:
    return f"{cid}--{role}{'' if role == 'primary' else n}"


def write_db(sources, man, raws, valsets, scores, benchmarks, qa) -> None:
    config.DATABASE.mkdir(parents=True, exist_ok=True)
    if config.DB_PATH.exists():
        config.DB_PATH.unlink()
    db = sqlite3.connect(config.DB_PATH)
    db.executescript(SCHEMA)
    J = lambda o: json.dumps(o, ensure_ascii=False)
    sectors = {}
    for s in sources.values():
        sectors.setdefault(s["sector"], 0)
        sectors[s["sector"]] += 1
    db.executemany("INSERT INTO sectors VALUES (?,?,?)", [(slug(k), k, v) for k, v in sectors.items()])
    for cid, s in sources.items():
        m = man.get(cid, {})
        status = "scored" if cid in scores else "pending"
        db.execute("INSERT INTO companies VALUES (?,?,?,?,?,?,?,?)", (cid, s["company"], s["hq"], s["country"], slug(s["sector"]), s["subsector"],
                   f"{config.SOURCE_SITE}/{s['sr_slug']}" if s.get("sr_slug") else None, status))
        raw = raws.get(cid)
        fws = ", ".join(f["framework"] for f in raw["frameworks"]) if raw else None
        asr = raw["assurance"].get("level") if raw else None
        db.execute("INSERT INTO sustainability_reports VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            report_id(cid), cid, 1, m.get("status", "pending"), s["report_type"], s["fy_label"], s["period_start"], s["period_end"], s.get("url"),
            m.get("final_url"), f"{s['company']} — official publication; retrieved from the company's / exchange's own website",
            f"{config.SOURCE_SITE}/{s['sr_slug']}" if s.get("sr_slug") else None, m.get("downloaded_at"),
            Path(m["stored_as"]).name if m.get("stored_as") else None, m.get("stored_as"), m.get("sha256"), m.get("size_bytes"), m.get("pages"),
            raw["meta"]["text_layer_coverage"] if raw else None, J(raw["meta"]["pages_without_text_layer"]) if raw else None, fws,
            asr or ("not found" if raw else None), m.get("reason") if m.get("status") != "downloaded" else None))
        for n, comp in enumerate(m.get("companions", []), 1):
            db.execute("INSERT INTO sustainability_reports VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                report_id(cid, "companion", n), cid, 0, "downloaded (companion)", "Business Responsibility and Sustainability Report", None, None, None,
                comp.get("url"), comp.get("final_url"), f"{s['company']} — official publication", None, comp.get("downloaded_at"),
                Path(comp["stored_as"]).name, comp["stored_as"], comp.get("sha256"), comp.get("size_bytes"), comp.get("pages"), None, None, None, None, None))
    for cid, sc in scores.items():
        rid, raw, vals = report_id(cid), raws[cid], valsets[cid]
        for k, v in vals.items():
            db.execute("INSERT INTO extracted_metrics (company_id, report_id, metric_key, label, value, unit, value_as_reported, unit_as_reported, fiscal_year, page, excerpt, method, confidence, verification_status, note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (cid, rid, k, METRIC_LABEL.get(k, k), v["value"], v["unit"], str(v["value_as_reported"]), v["unit_as_reported"], v.get("fiscal_year"), v["page"],
                        v.get("excerpt"), v.get("method"), v.get("confidence"), v["verification_status"], v.get("note")))
            db.execute("INSERT INTO source_evidence (company_id, report_id, ref_type, ref_key, page, excerpt) VALUES (?,?,?,?,?,?)", (cid, rid, "metric", k, v["page"], v.get("excerpt")))
        for i in sc["indicators"].values():
            db.execute("INSERT INTO esg_disclosures (company_id, report_id, indicator_key, label, dimension, kind, status, points, weight, basis, page, excerpt) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       (cid, rid, i["key"], i["label"], i["dimension"], i["kind"], i["status"], i["points"], i["weight"], i["basis"], i.get("page"), i.get("excerpt")))
            if i.get("page"):
                db.execute("INSERT INTO source_evidence (company_id, report_id, ref_type, ref_key, page, excerpt) VALUES (?,?,?,?,?,?)", (cid, rid, "indicator", i["key"], i["page"], i.get("excerpt")))
        for f in raw["frameworks"]:
            db.execute("INSERT INTO source_evidence (company_id, report_id, ref_type, ref_key, page, excerpt) VALUES (?,?,?,?,?,?)", (cid, rid, "framework", f["framework"], f["page"], f.get("excerpt")))
        st = lambda k: sc["indicators"][k]["status"]
        t, cd = raw["targets"], raw["climate_detail"]
        nz = t.get("net_zero") or {}
        db.execute("INSERT INTO climate_risk_assessments VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (cid, rid, st("physical_risk"), st("transition_risk"), st("scenario_analysis"),
                   st("financial_impact"), J(cd["hazards_identified"]), J(cd["transition_drivers"]), J(cd["scenarios_referenced"]), nz.get("target_year"), nz.get("page"),
                   nz.get("excerpt"), J(t.get("interim")), J(t.get("internal_carbon_price")), J(raw["sector_module"])))
        a = raw["assurance"]
        db.execute("INSERT INTO assurance_records VALUES (?,?,?,?,?,?,?,?)", (cid, rid, a.get("level"), J(a.get("providers")), J(a.get("standards")), a.get("page"), a.get("excerpt"), J(a.get("assurance_pages"))))
        p, s = sc["peer"], sc["scores"]
        db.execute("INSERT INTO climactix_scores VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (cid, rid, sc["overall"], sc["band"], s["environmental"], s["climate_intelligence"], s["social"],
                   s["governance"], s["supply_chain"], s["disclosure_transparency"], s["assurance_credibility"], sc["data_completeness"], sc["quantitative_share"], sc["confidence"],
                   sc["confidence_band"], p["sector_percentile"], p["universe_percentile"], p["sector_rank"], sc["methodology_version"], NOW, J(sc)))
    for sec, b in benchmarks.items():
        db.execute("INSERT INTO sector_benchmarks VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (b["sector_id"], b["companies"], b["average"], b["median"], b["min"], b["max"],
                   J(b["dimension_averages"]), J(b["ranking"]), J(b["top"]), J(b["bottom"]), J(b["disclosure_gaps"]), J(b["materiality_module"]), J(b["reporting_periods"]),
                   b["comparability_note"], J(b["ghg_reported"]), NOW))
    for did, name, w in DIMENSIONS:
        inds = [{"key": d["key"], "label": d["label"], "kind": d["kind"], "weight": d["weight"]} for d in IND if d["dimension"] == did]
        if did == "frameworks":
            inds = [{"key": k, "label": lab, "points": pts} for k, lab, _, pts in FRAMEWORKS]
        db.execute("INSERT INTO scoring_methodology VALUES (?,?,?,?,?)", (config.SCORING_VERSION, did, name, w, J(inds)))
    # audit trail: download events + build events
    for cid, m in man.items():
        if m.get("attempted_at"):
            AUDIT_EVENTS.append((m.get("attempted_at"), "sri.fetch", "retrieve_report", "sustainability_report", cid,
                                 f"{m.get('status')}: {m.get('final_url') or m.get('url')} {m.get('reason') or ''}".strip()))
        for rj in m.get("rejected", []):
            AUDIT_EVENTS.append((rj.get("downloaded_at") or NOW, "sri.qa", "reject_document", "sustainability_report", cid, rj.get("reason")))
    audit("build", "repository", "all", f"{len(scores)} companies scored; length/score correlation r={qa['length_score_correlation']}")
    db.executemany("INSERT INTO audit_trail (ts, actor, action, entity, entity_id, detail) VALUES (?,?,?,?,?,?)", sorted(AUDIT_EVENTS))
    db.commit()
    db.close()


# ── File exports ────────────────────────────────────────────────────────────


def write_files(sources, man, raws, valsets, scores, benchmarks, qa) -> None:
    import pandas as pd

    db = sqlite3.connect(config.DB_PATH)
    tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    csv_dir = config.DATABASE / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    frames = {}
    for t in tables:
        df = pd.read_sql_query(f"SELECT * FROM {t}", db)
        if t == "climactix_scores":
            df = df.drop(columns=["result_json"])
        frames[t] = df
        df.to_csv(csv_dir / f"{t}.csv", index=False)
    # Master Excel: company-wise ESG metrics + scores + disclosures
    wide = []
    for cid, src in sources.items():
        sc = scores.get(cid)
        row = {"Company": src["company"], "Sector": src["sector"], "Subsector": src["subsector"], "Country": src["country"], "HQ": src["hq"],
               "Report": src["report_type"], "Period": src["fy_label"], "Status": "Scored" if sc else "Pending — " + (man.get(cid, {}).get("reason") or "not retrieved")}
        if sc:
            row.update({"Climactix Score": sc["overall"], "Band": sc["band"], **{DIM_NAME.get(d, d): sc["dimensions"][d]["score"] for d in sc["dimensions"]},
                        "Climate Intelligence": sc["scores"]["climate_intelligence"], "Disclosure Transparency": sc["scores"]["disclosure_transparency"],
                        "Data completeness %": sc["data_completeness"], "Confidence": sc["confidence"], "Confidence band": sc["confidence_band"],
                        "Sector percentile": sc["peer"]["sector_percentile"], "Net-zero year": (raws[cid]["targets"].get("net_zero") or {}).get("target_year"),
                        "Assurance": raws[cid]["assurance"].get("level") or "Not found", "Frameworks": ", ".join(f["framework"] for f in raws[cid]["frameworks"])})
            for k in ("scope1", "scope2_market", "scope2_location", "scope2", "scope3", "energy", "water_withdrawal", "water_consumption", "waste_generated"):
                v = valsets[cid].get(k)
                row[f"{METRIC_LABEL[k]} ({v['unit'] if v else ''})".replace(" ()", "")] = v["value"] if v else "Not disclosed / not isolated"
                if v:
                    row[f"{METRIC_LABEL[k]} — page"] = v["page"]
                    row[f"{METRIC_LABEL[k]} — status"] = v["verification_status"]
        wide.append(row)
    master = pd.DataFrame(wide)
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

    clean = lambda df: df.map(lambda x: ILLEGAL_CHARACTERS_RE.sub("", x) if isinstance(x, str) else x)
    frames = {k: clean(v) for k, v in frames.items()}
    master = clean(master)
    xlsx = config.REPO_ROOT / "Climactix_Sustainability_Intelligence_Master.xlsx"
    with pd.ExcelWriter(xlsx, engine="openpyxl") as xw:
        pd.DataFrame([{"Item": k, "Value": v} for k, v in {
            "Title": "Climactix Sustainability Intelligence Repository — master dataset", "Built": NOW, "Methodology": config.SCORING_VERSION,
            "Companies in scope": len(sources), "Companies scored": len(scores), "Reports downloaded (primary)": sum(1 for m in man.values() if m.get("status") == "downloaded"),
            "Companion documents": sum(len(m.get("companions", [])) for m in man.values()),
            "Scores": "Climactix analytical assessments of disclosure quality — not certifications, credit ratings or regulatory ratings.",
            "Missing data": "Shown as 'Not disclosed / not isolated'. Never treated as zero.",
            "GHG figures": "Only analyst-verified figures (page-referenced) are published; other figures are auto-extracted and labelled.",
            "Length bias check": f"Correlation between report page count and score: r = {qa['length_score_correlation']}"}.items()]).to_excel(xw, sheet_name="README", index=False)
        master.to_excel(xw, sheet_name="Company ESG metrics", index=False)
        for t in ("climactix_scores", "extracted_metrics", "esg_disclosures", "climate_risk_assessments", "assurance_records", "sector_benchmarks", "sustainability_reports", "source_evidence", "scoring_methodology", "audit_trail"):
            frames[t].to_excel(xw, sheet_name=t[:31], index=False)
    db.close()

    # Per-company profiles (03) and scorecards (05)
    for cid, sc in scores.items():
        src, raw = sources[cid], raws[cid]
        prof = {"company": src, "report": {**{k: man[cid].get(k) for k in ("url", "final_url", "stored_as", "sha256", "pages", "downloaded_at")}},
                "frameworks": raw["frameworks"], "assurance": raw["assurance"], "targets": raw["targets"], "climate_detail": raw["climate_detail"],
                "sector_module": raw["sector_module"], "metrics": valsets[cid], "score_summary": {k: sc[k] for k in ("overall", "band", "scores", "confidence", "confidence_band", "data_completeness", "peer")}}
        (config.PROFILES / f"{cid}.json").write_text(json.dumps(prof, indent=1, ensure_ascii=False))
        (config.SCORING / f"{cid}_scorecard.json").write_text(json.dumps(sc, indent=1, ensure_ascii=False))
        (config.SCORING / f"{cid}_scorecard.md").write_text(scorecard_md(src, sc, valsets[cid], raw))
    (config.SCORING / "all_scores.json").write_text(json.dumps({c: {k: s[k] for k in ("overall", "band", "scores", "confidence", "confidence_band", "data_completeness", "peer")} for c, s in scores.items()}, indent=1))
    (config.DISCLOSURES / "disclosure_matrix.csv").write_text(_matrix(sources, scores))
    for sec, b in benchmarks.items():
        (config.BENCHMARKS / f"{b['sector_id']}.json").write_text(json.dumps(b, indent=1, ensure_ascii=False))
        (config.BENCHMARKS / f"{b['sector_id']}.md").write_text(benchmark_md(b))
    # Comparative datasets (07)
    with (config.COMPARATIVE / "company_comparison.csv").open("w", newline="") as f:
        w = csv.writer(f)
        hdr = ["company_id", "company", "sector", "period", "overall", "band", *[d for d, _, _ in DIMENSIONS], "climate_intelligence", "disclosure_transparency",
               "data_completeness", "confidence", "net_zero_year", "assurance", "scope1_tco2e", "scope2_market_tco2e", "scope2_location_tco2e", "scope3_tco2e"]
        w.writerow(hdr)
        for cid, sc in sorted(scores.items(), key=lambda x: -x[1]["overall"]):
            v = valsets[cid]
            g = lambda k: v[k]["value"] if k in v else ""
            w.writerow([cid, sources[cid]["company"], sources[cid]["sector"], sources[cid]["fy_label"], sc["overall"], sc["band"], *[sc["dimensions"][d]["score"] for d, _, _ in DIMENSIONS],
                        sc["scores"]["climate_intelligence"], sc["scores"]["disclosure_transparency"], sc["data_completeness"], sc["confidence"],
                        (raws[cid]["targets"].get("net_zero") or {}).get("target_year", ""), raws[cid]["assurance"].get("level") or "not found",
                        g("scope1"), g("scope2_market"), g("scope2_location") or g("scope2"), g("scope3")])
    (config.COMPARATIVE / "indicator_matrix.csv").write_text(_matrix(sources, scores))
    (config.AUDIT / "qa_summary.json").write_text(json.dumps(qa, indent=2))


def _matrix(sources, scores) -> str:
    keys = [d["key"] for d in IND]
    lines = ["company_id,company,sector," + ",".join(keys)]
    for cid, sc in scores.items():
        lines.append(",".join([cid, '"' + sources[cid]["company"] + '"', '"' + sources[cid]["sector"] + '"'] + [f"{sc['indicators'][k]['points']:.2f}" for k in keys]))
    return "\n".join(lines) + "\n"


def scorecard_md(src, sc, vals, raw) -> str:
    L = [f"# {src['company']} — Climactix Score scorecard", "",
         f"*{sc['label']}*", "",
         f"**Report assessed:** {src['report_type']} ({src['fy_label']}) — {src.get('url')}", "",
         f"| Overall | Band | Data completeness | Confidence | Sector percentile |", "|---:|:--:|---:|:--|---:|",
         f"| **{sc['overall']}** / 100 | {sc['band']} | {sc['data_completeness']}% | {sc['confidence_band']} ({sc['confidence']}) | {sc['peer']['sector_percentile']} (rank {sc['peer']['sector_rank']} of {sc['peer']['sector_size']}) |", "",
         "## Dimension scores", "", "| Dimension | Weight | Score | Missing-data penalty | Partial-disclosure deduction |", "|---|---:|---:|---:|---:|"]
    for d in sc["dimensions"].values():
        L.append(f"| {d['name']} | {int(d['weight'] * 100)}% | {d['score']} | {d['missing_penalty']} | {d['partial_deduction']} |")
    L += ["", "## Reported GHG figures (not scored — performance shown for context)", "", "| Metric | Value | Year | Page | Status |", "|---|---:|---:|---:|---|"]
    for k in ("scope1", "scope2_market", "scope2_location", "scope2", "scope3"):
        v = vals.get(k)
        L.append(f"| {METRIC_LABEL[k]} | {v['value']:,.0f} tCO2e | {v.get('fiscal_year') or ''} | {v['page']} | {v['verification_status']} |" if v else f"| {METRIC_LABEL[k]} | Not disclosed / not isolated | | | |")
    L += ["", "## Indicator evidence", "", "| Dimension | Indicator | Points | Basis | Page |", "|---|---|---:|---|---:|"]
    for i in sc["indicators"].values():
        L.append(f"| {DIM_NAME[i['dimension']]} | {i['label']} | {i['points']:.2f} | {i['basis']} | {i.get('page') or ''} |")
    L += ["", "## Missing disclosures", ""] + [f"- **{m['label']}** ({m['dimension']}) — {m['recommendation']}" for m in sc["missing_disclosures"]]
    L += ["", "## Claim–evidence consistency flags", ""] + ([f"- [{f['severity']}] {f['text']}" for f in sc["flags"]] or ["- None raised"])
    L += ["", "## Improvement recommendations", ""] + [f"{n}. **{r['indicator']}** ({r['priority']}): {r['action']}" for n, r in enumerate(sc["recommendations"], 1)]
    return "\n".join(L) + "\n"


def benchmark_md(b) -> str:
    L = [f"# Sector benchmark — {b['sector']}", "", f"Companies: {b['companies']} · Average Climactix Score: **{b['average']}** · Median {b['median']} · Range {b['min']}–{b['max']}", "",
         f"> {b['comparability_note']}", "", "## Ranking", "", "| Rank | Company | Score | Band | Confidence | Period | Report |", "|---:|---|---:|:--:|---|---|---|"]
    L += [f"| {r['rank']} | {r['company']} | {r['overall']} | {r['band']} | {r['confidence_band']} | {r['fy_label']} | {r['report_type']} |" for r in b["ranking"]]
    L += ["", "## Dimension averages", "", "| Dimension | Sector average |", "|---|---:|"] + [f"| {DIM_NAME[k]} | {v} |" for k, v in b["dimension_averages"].items()]
    L += ["", "## Largest disclosure gaps", "", "| Indicator | Dimension | Peers disclosing |", "|---|---|---:|"] + [f"| {g['label']} | {g['dimension']} | {g['disclosing']}/{b['companies']} ({g['share_pct']}%) |" for g in b["disclosure_gaps"][:12]]
    if b["materiality_module"]:
        L += ["", "## Sector-specific materiality indicators", "", "| Indicator | Peers disclosing | Companies |", "|---|---:|---|"] + [f"| {m['label']} | {m['disclosing']}/{b['companies']} | {', '.join(m['companies'])} |" for m in b["materiality_module"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    build()
