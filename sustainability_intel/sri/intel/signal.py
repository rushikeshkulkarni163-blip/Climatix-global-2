"""SIGNAL — climate & regulatory intelligence.

Two clearly separated streams:
* Regulatory exposure: items from the dated Climactix regulatory register whose
  screening rule (country, sector archetype) matches the company. Status text is
  the register's, with its compilation date — not live monitoring.
* Corporate disclosure alerts: findings from the company's own report, dated by
  the report period and retrieval date. Historical, never presented as live.
Live news / event feeds are not connected; the module says so.
"""
from __future__ import annotations

from . import reference

DRIVER_FOR_TYPE = {"carbon_price": "carbon pricing", "disclosure": "policy / regulation"}


def applicable(p: dict) -> list[dict]:
    reg = reference.register()
    out = []
    for it in reg["items"]:
        a = it["applies"]
        if a.get("exclude_countries") and p["country"] in a["exclude_countries"]:
            continue
        ok_c = "countries" not in a or p["country"] in a["countries"]
        ok_a = "archetypes" not in a or p["archetype"] in a["archetypes"]
        if ok_c and ok_a:
            out.append(it)
    return out


def assess(p: dict, vec: dict, prism: dict) -> dict:
    reg = reference.register()
    items = []
    ets = (p.get("fin") or {}).get("ets_share_scope1")
    s1 = vec["inputs"]["s1"] if vec else None
    nz15 = (vec or {}).get("results", {}).get("nz15") if vec else None
    for it in applicable(p):
        impact = None
        if it["id"] == "eu-ets" and ets and s1:
            price = nz15["snapshots"]["2030"]["price"] if nz15 else None
            impact = {"kind": "modelled", "text": f"{ets['value']:g}% of Scope 1 is under regulated trading schemes (verified, p.{ets['page']}). "
                      + (f"At the 1.5°C scenario 2030 price (US${price:.0f}/t, Climactix assumption) that share would cost about US${s1 * ets['value'] / 100 * price / 1e6:,.0f} million a year before free allocation." if price else ""),
                      "page": ets["page"]}
        elif it["financial_link"] == "vector" and nz15:
            impact = {"kind": "modelled", "text": f"Carbon-pricing channel: see VECTOR — gross exposure at the 1.5°C 2030 price is US${nz15['snapshots']['2030']['cost_usd'] / 1e6:,.0f} million a year if all verified Scope 1+2 emissions were priced (upper bound; actual coverage under this instrument is not known from the report)."}
        items.append({"id": it["id"], "title": it["title"], "instrument": it["instrument"], "jurisdiction": it["jurisdiction"], "type": it["type"],
                      "status": it["status"], "key_dates": it["key_dates"], "source": it["source"], "source_2": it.get("source_2"),
                      "applies_note": it["applies_note"], "channel": it["channel"], "impact": impact})
    fy, retrieved = p["report"]["fy"], p["report"]["retrieved"]
    alerts = []
    for f in p["flags"]:
        if isinstance(f, dict):
            alerts.append({"severity": {"info": "info", "moderate": "moderate", "elevated": "elevated"}.get(f.get("severity"), "info"),
                           "text": f["text"], "source": "Climactix disclosure check", "code": f.get("code")})
    for cl in prism["claims"]:
        if cl["status"] in ("insufficient", "contradictory"):
            alerts.append({"severity": "moderate" if cl["status"] == "insufficient" else "elevated", "text": f"{cl['label']}: {cl['status_label'].lower()}. {cl['why']}", "source": "PRISM claim check", "code": "PRISM_" + cl["key"].upper()})
    for r in (p.get("recommendations") or [])[:12]:
        if isinstance(r, dict) and r.get("priority") == "High" and r.get("status") == "missing":
            alerts.append({"severity": "info", "text": f"Not disclosed: {r['indicator']} ({r['dimension']}).", "source": "Disclosure gap", "code": "GAP"})
    for a in alerts:
        a.update({"dated": f"Report {fy}", "retrieved": retrieved, "historical": True})
    counts = {}
    for it in items:
        k = DRIVER_FOR_TYPE.get(it["type"])
        counts[k] = counts.get(k, 0) + 1
    return {"regulatory": items, "register_version": reg["version"], "register_compiled": reg["compiled"], "register_note": reg["_about"],
            "alerts": alerts, "driver_counts": counts,
            "events": {"status": "not_connected", "note": "Live climate-event, news and regulatory feeds are not connected. Event intelligence requires a dated, attributable external feed (see DATA_GAP_REPORT)."}}
