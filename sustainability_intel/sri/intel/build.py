"""Build the Climactix intelligence layer on top of the report repository.

    python -m sri.build            # repository: reports → disclosures → disclosure score (Module 11)
    python -m sri.intel.build      # this step: shared company intelligence → products → CIS → exports

Writes
* SQLite (same database, new tables): company_master, financial_metrics, reference_datasets,
  regulatory_register, intel_claims, scenario_results, cis_scores, product_outputs, data_lineage
* 13_Intelligence_OS/companies/<id>.json and the generated documentation
* Climatix-global/terminal-intel-data.json for the Terminal walkthrough
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .. import config
from . import atlas, benchmark, cis, docs, impact, ledger, nexus, orbit, prism, profile, pulse, reference, signal, vector

OUT_DIR = config.REPO_ROOT / "13_Intelligence_OS"
STATIC = Path(__file__).resolve().parents[3] / "terminal-intel-data.json"
NOW = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

SCHEMA = """
DROP TABLE IF EXISTS company_master; DROP TABLE IF EXISTS financial_metrics; DROP TABLE IF EXISTS reference_datasets;
DROP TABLE IF EXISTS regulatory_register; DROP TABLE IF EXISTS intel_claims; DROP TABLE IF EXISTS scenario_results;
DROP TABLE IF EXISTS cis_scores; DROP TABLE IF EXISTS product_outputs; DROP TABLE IF EXISTS data_lineage;
DROP TABLE IF EXISTS impact_metrics; DROP TABLE IF EXISTS impact_benchmarks;
CREATE TABLE company_master (company_id TEXT PRIMARY KEY REFERENCES companies(id), name TEXT NOT NULL, sector TEXT, subsector TEXT, archetype TEXT,
  country TEXT, iso3 TEXT, headquarters TEXT, report_id TEXT REFERENCES sustainability_reports(id), reporting_period_start TEXT, reporting_period_end TEXT,
  fy_label TEXT, report_host TEXT, financial_sector INTEGER, coverage TEXT, updated_at TEXT);
CREATE TABLE financial_metrics (id INTEGER PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), report_id TEXT NOT NULL, metric TEXT NOT NULL,
  label TEXT, value REAL, currency TEXT, value_usd REAL, usd_per_unit REAL, fx_period TEXT, fiscal_year INTEGER, basis TEXT, value_as_reported TEXT,
  unit_as_reported TEXT, page INTEGER, row_text TEXT, excerpt TEXT, verification_status TEXT NOT NULL, note TEXT);
CREATE TABLE reference_datasets (key TEXT PRIMARY KEY, name TEXT, publisher TEXT, url TEXT, retrieved_at TEXT, sha256 TEXT, size_bytes INTEGER, licence TEXT, used_by TEXT);
CREATE TABLE regulatory_register (id TEXT PRIMARY KEY, title TEXT, instrument TEXT, jurisdiction TEXT, type TEXT, status TEXT, source TEXT, compiled TEXT, item_json TEXT);
CREATE TABLE intel_claims (id INTEGER PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), claim_key TEXT, label TEXT, status TEXT, weight REAL,
  reasoning TEXT, evidence_json TEXT, statements_json TEXT);
CREATE TABLE scenario_results (company_id TEXT NOT NULL REFERENCES companies(id), scenario TEXT NOT NULL, year INTEGER NOT NULL, price_usd REAL, emissions_t REAL,
  cost_usd REAL, pct_revenue REAL, pct_ebitda REAL, assumptions_version TEXT, PRIMARY KEY (company_id, scenario, year));
CREATE TABLE cis_scores (company_id TEXT PRIMARY KEY REFERENCES companies(id), score REAL, grade TEXT, rated INTEGER, rated_weight_pct REAL, confidence REAL,
  confidence_band TEXT, methodology_version TEXT, dimensions_json TEXT, impact_sector TEXT, benchmark_category TEXT, category_basis TEXT, computed_at TEXT);
CREATE TABLE impact_metrics (id INTEGER PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), metric TEXT NOT NULL, fiscal_year INTEGER, value REAL,
  unit TEXT, kind TEXT NOT NULL, verification_status TEXT, value_as_reported TEXT, page INTEGER, row_text TEXT, basis TEXT, note TEXT);
CREATE TABLE impact_benchmarks (sector TEXT NOT NULL, metric TEXT NOT NULL, unit TEXT NOT NULL, label TEXT, direction TEXT, n INTEGER, adequacy TEXT,
  median REAL, values_json TEXT, PRIMARY KEY (sector, metric, unit));
CREATE INDEX IF NOT EXISTS ix_impact_company ON impact_metrics(company_id);
CREATE TABLE product_outputs (company_id TEXT NOT NULL REFERENCES companies(id), product TEXT NOT NULL, output_json TEXT NOT NULL, computed_at TEXT,
  PRIMARY KEY (company_id, product));
CREATE TABLE data_lineage (id INTEGER PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), metric TEXT, step_no INTEGER, step TEXT, detail TEXT);
CREATE INDEX IF NOT EXISTS ix_fin_company ON financial_metrics(company_id);
CREATE INDEX IF NOT EXISTS ix_claims_company ON intel_claims(company_id);
"""


def _audit_rows(db: sqlite3.Connection, cid: str) -> list[dict]:
    rows = db.execute("SELECT ts, actor, action, entity, entity_id, detail FROM audit_trail WHERE entity_id = ? OR entity_id LIKE ? ORDER BY id",
                      (cid, cid + ":%")).fetchall()
    return [dict(zip(("ts", "actor", "action", "entity", "entity_id", "detail"), r)) for r in rows]


def run() -> dict:
    profiles = profile.load_all()
    scored = {k: p for k, p in profiles.items() if not p.get("pending")}
    ref_int = orbit.intensity_reference(scored)

    # peer metrics for CIS performance (non-financial, verified data only), by sector and by archetype
    by_sector: dict[str, dict] = {}
    by_arch: dict[str, dict] = {}
    for cid, p in scored.items():
        if p["financial_sector"]:
            continue
        i12 = orbit.intensity(p)
        rev = (p.get("fin") or {}).get("revenue")
        for grp in (by_sector.setdefault(p["sector_id"], {"int12": {}, "int3": {}}), by_arch.setdefault(p["archetype"], {"int12": {}, "int3": {}})):
            if i12 is not None:
                grp["int12"][cid] = i12
            if rev and p["ghg"].get("scope3"):
                grp["int3"][cid] = p["ghg"]["scope3"]["value"] / (rev["usd"] / 1e6)

    man = json.loads((config.AUDIT / "download_manifest.json").read_text())
    entries = {}
    for cid, p in scored.items():
        ver = impact.verify(cid, config.REPO_ROOT / man[cid]["stored_as"], p["report"]["sha256"])
        mdl = impact.model(cid, p["archetype"])
        entries[cid] = {"name": p["name"], "p": p, "mdl": mdl, "metrics": ver["metrics"], "ghg_hist": ver["ghg_hist"], "calc": impact.calc(p, ver, mdl)}
    bench = benchmark.build(entries)

    db = sqlite3.connect(config.DB_PATH)
    previous = {}
    try:
        previous = {r[0]: {"score": r[1], "grade": r[2], "version": r[3]} for r in db.execute("SELECT company_id, score, grade, methodology_version FROM cis_scores")}
    except sqlite3.OperationalError:
        pass
    results = {}
    for cid, p in scored.items():
        vec = vector.simulate(p)
        pr = prism.assess(p)
        regs = signal.applicable(p)
        counts = {}
        for it in regs:
            k = signal.DRIVER_FOR_TYPE.get(it["type"])
            counts[k] = counts.get(k, 0) + 1
        orb = orbit.assess(p, ref_int, counts)
        at = atlas.assess(p)
        sig = signal.assess(p, vec, pr)
        led = ledger.assess(p, vec, orb)
        e = entries[cid]
        ver = {"metrics": e["metrics"], "ghg_hist": e["ghg_hist"]}
        mdl, calc_, bc = e["mdl"], e["calc"], bench["companies"][cid]
        fin_ = impact.financial(p, ver, vec)
        pace = impact.target_pace(p, calc_)
        imp = {"sector": {k: mdl.get(k) for k in ("key", "label", "material", "weights", "activity", "kpi", "efficiency_kpi", "external_refs", "not_computed", "sasb", "financial_sector")},
               "metrics": e["metrics"], "calc": calc_, "financial": fin_, "target_pace": pace, "coverage": impact.coverage(p, ver, mdl),
               "ghg_series": impact.ghg_series(p, e["ghg_hist"])}
        score = cis.compute(p, orb, vec, pr, at, imp, bc)
        imp["benchmark"] = bc
        imp["pathways"] = impact.pathways(p, ver, calc_, fin_, mdl, bc)
        imp["actions"] = impact.actions(p, calc_, fin_, mdl, bc, pace, e["metrics"])
        nx = nexus.assess(p, _audit_rows(db, cid))
        results[cid] = {"id": cid, "name": p["name"], "sector": p["sector"], "sector_id": p["sector_id"], "profile": p,
                        "targets": p["targets"], "sbti": float((p["ind"].get("sbti") or {}).get("points") or 0) >= 0.8,
                        "cis": score, "impact": imp, "orbit": orb, "vector": vec, "prism": pr, "atlas": at, "signal": sig, "ledger": led, "nexus": nx}
    cats = benchmark.categorize(results)
    for cid, r in results.items():
        r["impact"]["category"] = cats[cid]
    write_changes(previous, results)
    sectors_out = bench["sectors"]
    uni = pulse.universe(results)
    holdings = pulse.demo_holdings(results)
    demo = pulse.portfolio(holdings, results)
    registry = nexus.sources_registry(NOW)
    write_db(db, profiles, results, registry, sectors_out)
    db.close()
    write_files(profiles, results, uni, demo, registry, sectors_out)
    docs.write(results, uni, demo, registry, profiles, OUT_DIR)
    rated = sum(1 for r in results.values() if r["cis"]["rated"])
    print(f"intel: {len(results)} companies · CIS rated {rated} · VECTOR financial {sum(1 for r in results.values() if r['vector']['status'] == 'modelled')} "
          f"· emissions-only {sum(1 for r in results.values() if r['vector']['status'] == 'emissions_only')}")
    return results


def write_db(db, profiles, results, registry, sectors_out) -> None:
    db.executescript(SCHEMA)
    J = lambda o: json.dumps(o, ensure_ascii=False, default=str)
    for cid, p in profiles.items():
        nx = results[cid]["nexus"]["profile"] if cid in results else {}
        db.execute("INSERT INTO company_master VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (cid, p["name"], p["sector"], p["subsector"], p["archetype"], p["country"], p["iso3"], p["hq"], p["report"]["id"],
                    p["report"]["period_start"], p["report"]["period_end"], p["report"]["fy"], nx.get("report_host"), int(p["financial_sector"]),
                    "pending" if p.get("pending") else "intelligence", NOW))
    for cid, r in results.items():
        p = r["profile"]
        for k, f in (p.get("fin") or {}).items():
            db.execute("""INSERT INTO financial_metrics (company_id, report_id, metric, label, value, currency, value_usd, usd_per_unit, fx_period, fiscal_year, basis,
                          value_as_reported, unit_as_reported, page, row_text, excerpt, verification_status, note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                       (cid, p["report"]["id"], k, f["label"], f["value"], f["currency"], f.get("usd"), (f.get("fx") or {}).get("usd_per_unit"),
                        J((f.get("fx") or {}).get("period")), f["fiscal_year"], f["basis"], f["value_as_reported"], f["unit_as_reported"], f["page"],
                        f["row_text"], f["excerpt"], f["verification_status"], f["note"]))
            db.execute("INSERT INTO audit_trail (ts, actor, action, entity, entity_id, detail) VALUES (?,?,?,?,?,?)",
                       (NOW, "analyst-review", "verify_financial", "financial_metric", f"{cid}:{k}", f"{f['value_as_reported']} {f['unit_as_reported']} p.{f['page']} FY{f['fiscal_year']}"))
        for c in r["prism"]["claims"]:
            db.execute("INSERT INTO intel_claims (company_id, claim_key, label, status, weight, reasoning, evidence_json, statements_json) VALUES (?,?,?,?,?,?,?,?)",
                       (cid, c["key"], c["label"], c["status"], c["weight"], c["why"], J(c["evidence"]), J(c["statements"])))
        for sid, res in r["vector"]["results"].items():
            if not res:
                continue
            for row in res["series"]:
                db.execute("INSERT INTO scenario_results VALUES (?,?,?,?,?,?,?,?,?)", (cid, sid, row["year"], row["price"], row["emissions"], row["cost_usd"],
                                                                                    row["pct_revenue"], row["pct_ebitda"], reference.assumptions()["version"]))
        s = r["cis"]
        cat = r["impact"]["category"]
        db.execute("INSERT INTO cis_scores VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (cid, s["score"], s["grade"], int(s["rated"]), s["rated_weight_pct"], s["confidence"],
                                                                         s["confidence_band"], s["version"], J(s["dimensions"]), r["impact"]["sector"]["key"],
                                                                         cat["category"], cat["basis"], NOW))
        for k, mt in r["impact"]["metrics"].items():
            for y, v in mt["series"].items():
                db.execute("""INSERT INTO impact_metrics (company_id, metric, fiscal_year, value, unit, kind, verification_status, value_as_reported, page, row_text, basis, note)
                              VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", (cid, k, int(y), v, mt["unit"], mt["kind"], mt["status"], mt["value_as_reported"] if int(y) == mt["year"] else None,
                                                                   mt["page"], mt["rows"][0]["row_text"], mt["method"], mt["note"]))
            db.execute("INSERT INTO audit_trail (ts, actor, action, entity, entity_id, detail) VALUES (?,?,?,?,?,?)",
                       (NOW, "analyst-review", "verify_impact_metric", "impact_metric", f"{cid}:{k}", f"{mt['value_as_reported']} p.{mt['page']} FY{mt['year']} ({len(mt['series'])} yr)"))
        for k, cv in r["impact"]["calc"].items():
            db.execute("""INSERT INTO impact_metrics (company_id, metric, fiscal_year, value, unit, kind, verification_status, basis, note) VALUES (?,?,?,?,?,?,?,?,?)""",
                       (cid, k, cv.get("year"), cv["value"], cv["unit"], cv["kind"], "calculated_from_verified", cv["basis"], cv.get("note")))
        for prod in ("impact", "orbit", "vector", "prism", "atlas", "signal", "ledger", "nexus"):
            db.execute("INSERT INTO product_outputs VALUES (?,?,?,?)", (cid, prod, J(r[prod]), NOW))
        for ln in r["nexus"]["lineage"]:
            for i, st in enumerate(ln["steps"]):
                db.execute("INSERT INTO data_lineage (company_id, metric, step_no, step, detail) VALUES (?,?,?,?,?)", (cid, ln["metric"], i + 1, st["step"], st["detail"]))
        db.execute("INSERT INTO audit_trail (ts, actor, action, entity, entity_id, detail) VALUES (?,?,?,?,?,?)",
                   (NOW, "sri.intel.build", "intel_score", "cis_score", cid, f"CIS {s['score']} ({s['grade']}), confidence {s['confidence']}, rated weight {s['rated_weight_pct']}%"))
    for sk, sec in sectors_out.items():
        for mt in sec["metrics"]:
            db.execute("INSERT INTO impact_benchmarks VALUES (?,?,?,?,?,?,?,?,?)", (sk, mt["key"], mt["unit"], mt["label"], mt["direction"], mt["n"], mt["adequacy"],
                                                                                 mt["median"], J(mt["values"])))
    for e in registry["external"]:
        db.execute("INSERT INTO reference_datasets VALUES (?,?,?,?,?,?,?,?,?)", (e["key"], e["name"], e["publisher"], e["url"], e["retrieved_at"], e["sha256"],
                                                                               e["size_bytes"], e["licence"], J(e["used_by"])))
    reg = reference.register()
    for it in reg["items"]:
        db.execute("INSERT INTO regulatory_register VALUES (?,?,?,?,?,?,?,?,?)", (it["id"], it["title"], it["instrument"], it["jurisdiction"], it["type"],
                                                                                it["status"], it["source"], reg["compiled"], J(it)))
    db.execute("INSERT INTO audit_trail (ts, actor, action, entity, entity_id, detail) VALUES (?,?,?,?,?,?)",
               (NOW, "sri.intel.build", "intel_build", "intelligence_layer", "all", f"{len(results)} companies; assumptions {reference.assumptions()['version']}; register {reg['version']}; CIS {cis.VERSION}"))
    db.commit()


# ── Exports ─────────────────────────────────────────────────────────────────

def write_changes(previous: dict, results: dict) -> None:
    """Record how each company's score moved when the methodology version changed.

    The baseline ('before') is captured once, from the database built under the previous methodology, and kept in
    cis_methodology_change_<version>.json; later builds refresh only the 'after' side."""
    f = OUT_DIR / f"cis_methodology_change_{cis.VERSION}.json"
    base = {}
    if f.exists():
        base = {r["id"]: r["before"] for r in json.loads(f.read_text())["companies"]}
    rows = []
    for cid, r in sorted(results.items()):
        old = base.get(cid) or ({"version": (previous.get(cid) or {}).get("version"), "score": (previous.get(cid) or {}).get("score"),
                                 "grade": (previous.get(cid) or {}).get("grade")} if (previous.get(cid) or {}).get("version") != cis.VERSION else {})
        s = r["cis"]
        rows.append({"id": cid, "name": r["name"], "impact_sector": r["impact"]["sector"]["label"], "before": old,
                     "after": {"version": s["version"], "score": s["score"], "grade": s["grade"], "not_rated_reason": s["not_rated_reason"],
                               "category": r["impact"]["category"]["category"]},
                     "change": None if old.get("score") is None or s["score"] is None else s["score"] - old["score"]})
    f.write_text(json.dumps({"about": f"Score changes from the previous methodology to {cis.VERSION} (impact-driven). Baseline captured at the first {cis.VERSION} build; "
                                      "'after' is refreshed by every build.", "generated": NOW, "companies": rows}, indent=1, ensure_ascii=False))


def compact_impact(r: dict) -> dict:
    im = r["impact"]
    mt = {k: {"label": v["label"], "value": v["value"], "unit": v["unit"], "year": v["year"], "series": v["series"], "reported": v["value_as_reported"],
              "page": v["page"], "pages": v["pages"], "row": _t(v["rows"][0]["row_text"], 200), "note": v["note"], "kind": v["kind"]} for k, v in im["metrics"].items()}
    bench = {}
    for k, b in im["benchmark"].items():
        bench[k] = {x: b.get(x) for x in ("value", "unit", "label", "direction", "group", "n", "adequacy", "median", "p25", "p75", "percentile", "position", "gap_pct", "summary", "external", "universe")}
        bench[k]["peers"] = [{"id": q["id"], "name": q["name"], "value": q["value"]} for q in b["peers"]]
    return {"sector": im["sector"], "metrics": mt, "calc": im["calc"], "financial": im["financial"], "target_pace": im["target_pace"],
            "coverage": im["coverage"], "ghg_series": im["ghg_series"], "benchmark": bench, "pathways": im["pathways"], "actions": im["actions"], "category": im["category"]}


def _t(s, n=260):
    if not s:
        return s
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def compact(r: dict, uni: dict) -> dict:
    p = r["profile"]
    pr = r["prism"]
    for c in pr["claims"]:
        c["statements"] = [{"page": s["page"], "kind": s["kind"], "text": _t(s["text"], 240)} for s in c["statements"][:3]]
    at = r["atlas"]
    for x in at["scope3"]["categories"]:
        x["text"] = _t(x.get("text"), 200)
    for st in at["stages"]:
        for x in st["referenced"]:
            x["text"] = _t(x.get("text"), 200)
    for x in at["suppliers"]:
        x["text"] = _t(x.get("text"), 240)
    vec = r["vector"]
    return {
        "id": r["id"], "name": r["name"], "sector": r["sector"], "sector_id": r["sector_id"], "subsector": p["subsector"], "archetype": p["archetype_label"],
        "country": p["country"], "iso3": p["iso3"], "hq": p["hq"], "financial_sector": p["financial_sector"],
        "report": {k: p["report"][k] for k in ("id", "type", "fy", "period_start", "period_end", "url", "pages", "sha256", "retrieved")},
        "scope": p["scope"], "sri": {k: p["sri"][k] for k in ("overall", "band", "confidence", "confidence_band", "completeness")},
        "targets": {"net_zero": p["targets"]["net_zero"], "net_zero_page": p["targets"]["net_zero_page"], "interim": p["targets"]["interim"][:4]},
        "ghg": {k: {"value": m["value"], "reported": f"{m['value_as_reported']} {m['unit_as_reported']}", "fy": m["fiscal_year"], "page": m["page"], "note": m.get("note"), "label": m["label"]} for k, m in p["ghg"].items()},
        "fin": {k: {"label": f["label"], "value": f["value"], "currency": f["currency"], "usd": f.get("usd"), "reported": f"{f['value_as_reported']} {f['unit_as_reported']}",
                    "fy": f["fiscal_year"], "basis": f["basis"], "page": f["page"], "note": f["note"], "fx": f.get("fx")} for k, f in (p.get("fin") or {}).items()},
        "rank": uni["ranks"].get(r["id"]), "sbti": r["sbti"],
        "cis": r["cis"], "impact": compact_impact(r), "orbit": r["orbit"],
        "vector": {"inputs": vec["inputs"], "notes": vec["notes"], "status": vec["status"],
                   "check": {sid: ({"cost_2030": res["snapshots"]["2030"]["cost_usd"], "cvar": res["cvar_pct_ebitda"]} if res else None) for sid, res in vec["results"].items()}},
        "prism": pr, "atlas": at, "signal": r["signal"], "ledger": {k: v for k, v in r["ledger"].items() if k not in ("carbon_liabilities", "operating_costs")},
        "nexus": r["nexus"],
    }


def write_files(profiles, results, uni, demo, registry, sectors_out) -> None:
    (OUT_DIR / "companies").mkdir(parents=True, exist_ok=True)
    for cid, r in results.items():
        full = {k: v for k, v in r.items() if k != "profile"}
        full["profile"] = {k: v for k, v in r["profile"].items() if k not in ("scan",)}
        (OUT_DIR / "companies" / f"{cid}.json").write_text(json.dumps(full, indent=1, ensure_ascii=False, default=str))
    pending = [{"id": p["id"], "name": p["name"], "sector": p["sector"], "country": p["country"], "reason": p["pending"],
                "report": {"type": p["report"]["type"], "fy": p["report"]["fy"], "url": p["report"]["url"]}} for p in profiles.values() if p.get("pending")]
    a = reference.assumptions()
    bundle = {
        "meta": {"generated": NOW[:10], "cis_version": cis.VERSION, "assumptions": a, "register": {"version": reference.register()["version"],
                 "compiled": reference.register()["compiled"], "note": reference.register()["_about"]},
                 "sector_profiles_version": reference.sectors()["version"], "sources": registry,
                 "cis_dimensions": [{"key": k, "name": n, "weight": w} for k, n, w in cis.DIMENSIONS],
                 "impact": {"version": impact.models()["version"], "about": impact.models()["_about"], "dimensions": impact.models()["dimensions"],
                            "frameworks": impact.models()["frameworks"], "anchors": {k: {"lo": a[0], "hi": a[1], "unit": a[2]} for k, a in cis.ANCHORS.items()},
                            "sectors": {k: {x: v.get(x) for x in ("label", "financial_sector", "operating_model", "material_impacts", "climate_vulnerabilities",
                                                                   "transition_challenges", "financial_channels", "activity", "kpi", "efficiency_kpi", "material",
                                                                   "weights", "sasb", "not_computed", "external_refs")} for k, v in impact.models()["sectors"].items()},
                            "benchmarks": sectors_out, "categories": benchmark.CATEGORIES,
                            "adequacy": {"full": benchmark.FULL, "provisional": benchmark.PROVISIONAL, "pairwise": benchmark.PAIR}},
                 "label": "Climactix analytical intelligence computed from companies' published reports, verified figures and dated reference datasets. Modelled values are labelled; not credit ratings, certifications or investment advice.",
                 "totals": {"companies": len(results), "pending": len(pending), "cis_rated": uni["rated"],
                            "vector_financial": sum(1 for r in results.values() if r["vector"]["status"] == "modelled"),
                            "vector_emissions_only": sum(1 for r in results.values() if r["vector"]["status"] == "emissions_only"),
                            "verified_financial": sum(len([f for f in (r["profile"].get("fin") or {}).values() if f["currency"] != "%"]) for r in results.values()),
                            "verified_ghg": sum(len(r["profile"]["ghg"]) for r in results.values()),
                            "claims": sum(len(r["prism"]["claims"]) for r in results.values()),
                            "impact_metrics": sum(len(r["impact"]["metrics"]) for r in results.values()),
                            "impact_series_points": sum(sum(len(m["series"]) for m in r["impact"]["metrics"].values()) for r in results.values()),
                            "ghg_trend": sum(1 for r in results.values() if r["impact"]["calc"].get("ghg_trend"))}},
        "universe": uni, "portfolio": {"note": pulse.DEMO_NOTE, "holdings": [{"id": h["id"], "weight": h["weight"]} for h in pulse.demo_holdings(results)], "result": demo},
        "pending": pending,
        "companies": {cid: compact(r, uni) for cid, r in sorted(results.items(), key=lambda kv: kv[1]["name"])},
    }
    STATIC.write_text(json.dumps(bundle, ensure_ascii=False, separators=(",", ":"), default=str) + "\n")
    print(f"wrote {STATIC.name} ({STATIC.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    run()
