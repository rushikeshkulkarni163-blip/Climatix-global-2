"""Validation of the intelligence layer (Phase 5) → VALIDATION_REPORT.md.

    python -m sri.intel.validate

Independent re-checks (not reusing the build's code paths where possible):
  report        PDF present, SHA-256 recomputed and equal to the registry
  extraction    every verified value found again in the raw page text (PyMuPDF get_text)
  impact        every reported operational value's row re-found in the raw text of its cited page
  metrics       value = reported × scale; USD = value × ECB rate; intensity recomputed
  evidence      every cited page within the document's page count
  products      all eight product outputs present for the company ID
  scoring       CIS rules (coverage, env + efficiency/transition rated, 1–100, grade) hold
  scenarios     2030 gross cost recomputed by hand = stored VECTOR result
  ui            Terminal pages rendered without errors (from 13_Intelligence_OS/ui_qa.json)
Deep validation for a sample of companies covering every sector, then the full repository.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone

import pymupdf as fitz

from .. import config
from . import docs, reference

OUT = config.REPO_ROOT / "13_Intelligence_OS"
SAMPLE = ["tata-steel", "holcim", "ultratech-cement", "ntpc", "enel", "reliance-industries", "rio-tinto", "vedanta", "astrazeneca", "hdfc-bank",
          "allianz", "apple", "wipro", "hm-group", "nestle", "dhl-group", "adani-ports", "lufthansa", "yara", "olam", "skanska", "godrej-properties"]
USP = re.compile(r"[  -  ]")
J = lambda s: json.loads(s) if s else None


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", USP.sub(" ", s or ""))


def check_company(db, cid: str, man: dict, ui: dict) -> dict:
    q = lambda sql, a=(): [dict(r) for r in db.execute(sql, a)]
    rep = q("SELECT * FROM sustainability_reports WHERE company_id=? AND is_primary=1", (cid,))[0]
    res = {"company_id": cid, "checks": {}, "notes": []}
    pdf = config.REPO_ROOT / man[cid]["stored_as"]
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest() if pdf.exists() else None
    res["checks"]["report"] = bool(sha and sha == rep["sha256"] and rep["source_url"])
    doc = fitz.open(pdf)
    pages = doc.page_count
    fin = q("SELECT * FROM financial_metrics WHERE company_id=?", (cid,))
    ghg = q("SELECT * FROM extracted_metrics WHERE company_id=? AND verification_status='analyst_verified'", (cid,))
    found = total = 0
    for m in fin + ghg:
        total += 1
        txt = _norm(doc[m["page"] - 1].get_text())
        v = m["value_as_reported"]
        if v in txt or v.replace(",", "") in txt.replace(",", "") or v.replace(" ", "") in txt.replace(" ", ""):
            found += 1
        else:
            res["notes"].append(f"{m.get('metric') or m.get('metric_key')}: '{v}' not found in raw text of p.{m['page']}")
    res["checks"]["extraction"] = found == total
    res["verified_values"] = total
    # impact layer: every reported operational value's row and number are re-found in the raw page text
    imp_ok, imp_n = True, 0
    for m in q("SELECT * FROM impact_metrics WHERE company_id=? AND kind='reported' AND page IS NOT NULL", (cid,)):
        imp_n += 1
        txt = _norm(doc[m["page"] - 1].get_text()).replace(",", "").replace(" ", "")
        nums = re.findall(r"\d[\d,]*\.?\d*", m["row_text"] or "")
        hit = all(n.replace(",", "") in txt for n in nums)
        if m["value_as_reported"]:
            hit &= m["value_as_reported"].replace(",", "").replace(" ", "") in (m["row_text"] or "").replace(",", "").replace(" ", "")
        if not hit:
            imp_ok = False
            res["notes"].append(f"impact {m['metric']} {m['fiscal_year']}: row not re-found on p.{m['page']}")
    res["checks"]["impact"] = imp_ok
    res["impact_values"] = imp_n
    ok = True
    for m in fin:
        if m["currency"] == "%":
            continue
        scale = {"crore": 1e7, "million": 1e6, "billion": 1e9}.get((m["unit_as_reported"] or "").split(" ")[-1], 1)
        val = float(USP.sub("", m["value_as_reported"]).replace(",", "").replace(" ", "")) * scale
        ok &= abs(val - m["value"]) <= 1e-6 * max(1, abs(val))
        ok &= abs(m["value"] * m["usd_per_unit"] - m["value_usd"]) <= 1e-6 * max(1, m["value_usd"])
        if m["currency"] != "USD":
            ps, pe = J(m["fx_period"])
            ok &= abs(reference.usd_per_unit(m["currency"], ps, pe)["rate"] - m["usd_per_unit"]) < 1e-12
    out = {r["product"]: J(r["output_json"]) for r in db.execute("SELECT product, output_json FROM product_outputs WHERE company_id=?", (cid,))}
    orb, vec = out.get("orbit"), out.get("vector")
    if orb and vec and vec["inputs"]["ready"] and vec["inputs"]["revenue_usd"] and orb["transition"]["components"]["intensity_t_per_usd_m"] is not None:
        ok &= abs(vec["inputs"]["s12"] / (vec["inputs"]["revenue_usd"] / 1e6) - orb["transition"]["components"]["intensity_t_per_usd_m"]) < 0.01
    res["checks"]["metrics"] = bool(ok)
    cited = [m["page"] for m in fin + ghg] + [p for p in (r["page"] for r in q("SELECT page FROM esg_disclosures WHERE company_id=? AND page IS NOT NULL", (cid,)))]
    res["checks"]["evidence"] = all(1 <= p <= pages for p in cited)
    res["pages_cited"] = len(cited)
    res["checks"]["products"] = set(out) == {"orbit", "vector", "prism", "atlas", "signal", "ledger", "nexus", "impact"} and all(out.values())
    s = q("SELECT * FROM cis_scores WHERE company_id=?", (cid,))[0]
    dims = {d["key"]: d for d in J(s["dimensions_json"])}
    if s["rated"]:
        rule = 1 <= s["score"] <= 100 and s["rated_weight_pct"] >= 70 and dims["env"]["rated"] and (dims["efficiency"]["rated"] or dims["transition"]["rated"]) and bool(s["grade"])
    else:
        rule = s["score"] is None
    res["checks"]["scoring"] = bool(rule) and len(dims) == 7
    res["cis"] = {"score": s["score"], "grade": s["grade"], "rated": bool(s["rated"]), "confidence": s["confidence"]}
    sc = q("SELECT * FROM scenario_results WHERE company_id=? AND scenario='nz15' AND year=2030", (cid,))
    if vec["inputs"]["ready"]:
        price = [x for x in reference.assumptions()["scenarios"] if x["id"] == "nz15"][0]["prices"][1]
        base = vec["inputs"]["s12"]
        res["checks"]["scenarios"] = bool(sc) and abs(sc[0]["cost_usd"] - base * price) <= 1e-6 * base * price
        res["scenario_2030_usd"] = sc[0]["cost_usd"] if sc else None
    else:
        res["checks"]["scenarios"] = not sc  # nothing modelled without verified emissions
        res["scenario_2030_usd"] = None
    u = ui.get("companies", {}).get(cid)
    res["checks"]["ui"] = bool(u and u["ok"] == u["routes"]) if ui else None
    if u and u["issues"]:
        res["notes"] += u["issues"]
    res["vector_status"] = vec["status"]
    return res


def run() -> None:
    db = sqlite3.connect(config.DB_PATH)
    db.row_factory = sqlite3.Row
    man = json.loads((config.AUDIT / "download_manifest.json").read_text())
    uif = OUT / "ui_qa.json"
    ui = json.loads(uif.read_text()) if uif.exists() else {}
    names = {r["company_id"]: (r["name"], r["sector"]) for r in db.execute("SELECT company_id, name, sector FROM company_master")}
    ids = [r[0] for r in db.execute("SELECT company_id FROM cis_scores ORDER BY company_id")]
    results = {cid: check_company(db, cid, man, ui) for cid in ids}
    keys = ["report", "extraction", "impact", "metrics", "evidence", "products", "scoring", "scenarios", "ui"]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    L = ["# Validation report — Climate Intelligence OS", "", f"Run {now} by `python -m sri.intel.validate` over the repository database and the Terminal export.", "",
         "Each check is re-done independently of the build where possible: the PDF hash is recomputed, verified values are searched again in the raw page text, USD conversions are recomputed from ECB rates, the 2030 scenario cost is recomputed by hand, and UI results come from a browser run over every product page.", "",
         "| Check | What is verified |", "|---|---|",
         "| report | Official PDF present; SHA-256 recomputed and equal to the registry; source URL recorded |",
         "| extraction | Every analyst-verified GHG and financial value appears in the raw text of its cited page |",
         "| impact | Every reported operational value (energy, water, waste, production, KPIs, prior-year GHG) — its table row's numbers re-found in the raw text of the cited page |",
         "| metrics | value = reported × unit scale; USD = value × ECB rate (recomputed for the fiscal period); intensity = Scope 1+2 ÷ revenue |",
         "| evidence | Every cited page exists in the document |",
         "| products | ORBIT, VECTOR, PRISM, ATLAS, SIGNAL, LEDGER, NEXUS, IMPACT outputs present for the company ID (PULSE runs on these) |",
         "| scoring | CIS within 1–100 with a grade, ≥ 70% rated weight, Environmental Performance rated and Efficiency or Transition rated — or not rated with no score |",
         "| scenarios | 1.5°C 2030 gross cost = verified Scope 1+2 × price; nothing modelled when emissions are not verified |",
         "| ui | All ten product pages render for the company with no script error, no undefined/NaN, and the company context carried |", "",
         f"## Deep validation — {len(SAMPLE)} companies across all sectors", "",
         "| Company | Sector | " + " | ".join(keys) + " | Verified values | CIS | VECTOR |", "|---|---|" + "---|" * (len(keys) + 3)]
    mark = lambda v: "pass" if v else ("n/a" if v is None else "**FAIL**")
    for cid in SAMPLE:
        r = results[cid]
        L.append(f"| {names[cid][0]} | {names[cid][1]} | " + " | ".join(mark(r["checks"][k]) for k in keys) +
                 f" | {r['verified_values']} | {int(r['cis']['score']) if r['cis']['rated'] else 'not rated'}{(' ' + r['cis']['grade']) if r['cis']['rated'] else ''} | {r['vector_status']} |")
    sectors = sorted({names[c][1] for c in SAMPLE})
    L += ["", f"Sectors covered by the sample: {len(sectors)} ({', '.join(sectors)}).", "", "## Full repository", ""]
    tot = {k: sum(1 for r in results.values() if r["checks"][k]) for k in keys}
    L += ["| Check | Companies passing |", "|---|---|"] + [f"| {k} | {tot[k]} / {len(results)} |" for k in keys]
    fails = [(cid, k) for cid, r in results.items() for k in keys if r["checks"][k] is False]
    L += ["", f"Failures: {len(fails)}." + ("" if not fails else " " + ", ".join(f"{c} ({k})" for c, k in fails)), ""]
    notes = [(cid, n) for cid, r in results.items() for n in r["notes"]]
    if notes:
        L += ["### Notes", ""] + [f"* {names[c][0]}: {n}" for c, n in notes] + [""]
    if ui:
        L += [f"UI run: {ui.get('run_at')} · {ui.get('browser')} · {ui.get('viewport')} · " + str(sum(c['ok'] for c in ui['companies'].values())) + f" of {sum(c['routes'] for c in ui['companies'].values())} pages passed.", ""]
    ch = OUT / "module11_score_changes_2026-12-09.json"
    if ch.exists():
        c = json.loads(ch.read_text())
        L += ["## Module 11 score changes from this build", "", c["cause"], "", "| Company | Before | After | Confidence before → after |", "|---|---|---|---|"]
        L += [f"| {names.get(x['company_id'], (x['company_id'],))[0]} | {x['before']['overall']} ({x['before']['band']}) | {x['after']['overall']} ({x['after']['band']}) | {x['before']['confidence']:.1f} → {x['after']['confidence']:.1f} |" for x in c["changes"]]
        L += [""]
    L += ["## Automated tests", "", "`python -m pytest -q tests` — repository API and scoring tests plus the intelligence-layer suite (`tests/test_intel.py`): verified-figure integrity, USD conversion, no paths or third-party index names in exports, missing data never zero, no invented suppliers, dated/historical SIGNAL, labelled demonstration portfolio, VECTOR formula by hand, price interpolation, CIS rules, PRISM missing ≠ greenwashing, ORBIT preparedness cap, JavaScript ↔ Python VECTOR parity for every company and scenario, and the /api/v1/intel endpoints.", ""]
    text = "\n".join(L)
    (OUT / "VALIDATION_REPORT.md").write_text(text)
    (docs.DOCS / "VALIDATION_REPORT.md").write_text(text)
    print(f"validated {len(results)} companies; failures {len(fails)}")
    for k in keys:
        print(f"  {k}: {tot[k]}/{len(results)}")


if __name__ == "__main__":
    run()
