"""Sector benchmarking on actual performance.

Peers are the companies in the same Climactix impact sector (sector_impact_models.json) with a
comparable verified value: same metric, same unit, same denominator. Sample adequacy is explicit:

    n ≥ 5   full         — median, quartiles, percentile and benchmark category
    n = 3–4 provisional  — median and percentile, labelled provisional
    n = 2   pairwise     — direct comparison with the one peer, no median or percentile
    n ≤ 1   none         — no peer benchmark

Published sector references (worldsteel, Ember, Uptime Institute) are shown as a separate gap
and never enter peer medians. Cross-sector ("universe") positions are reported separately and
labelled — they answer "how intensive is this business in absolute terms", not "how does it
compare with its industry".
"""
from __future__ import annotations

from statistics import median

from . import impact

FULL, PROVISIONAL, PAIR = 5, 3, 2
METRICS = [
    # key, label, direction, source ("calc" | "kpi" | "eff")
    ("ghg_int_activity", "Scope 1+2 per unit of activity", "lower", "calc"),
    ("kpi", "Reported sector GHG intensity", "lower", "kpi"),
    ("eff_kpi", "Reported sector efficiency KPI", None, "eff"),
    ("ghg_int_rev", "Scope 1+2 per US$m revenue", "lower", "calc"),
    ("s3_int_rev", "Scope 3 per US$m revenue", "lower", "calc"),
    ("energy_int_rev", "Energy per US$m revenue", "lower", "calc"),
    ("renewable_share", "Renewable share of energy", "higher", "calc"),
    ("water_withdrawal_int_rev", "Water withdrawal per US$m revenue", "lower", "calc"),
    ("waste_int_rev", "Waste per US$m revenue", "lower", "calc"),
    ("ghg_trend", "Scope 1+2 annual change", "lower", "calc"),
]
UNIVERSE = ("ghg_int_rev", "s3_int_rev", "energy_int_rev", "water_withdrawal_int_rev", "waste_int_rev", "renewable_share", "ghg_trend")


def adequacy(n: int) -> str:
    return "full" if n >= FULL else "provisional" if n >= PROVISIONAL else "pairwise" if n == PAIR else "none"


def _value(x: dict, key: str, src: str, mdl: dict):
    """(value, unit, direction, label) of a metric for one company, or None."""
    if src == "calc":
        c = x["calc"].get(key)
        return (c["value"], c["unit"], None, c.get("label")) if c else None
    spec = mdl.get("kpi") if src == "kpi" else mdl.get("efficiency_kpi")
    if not spec or spec["metric"] not in x["metrics"]:
        return None
    m = x["metrics"][spec["metric"]]
    return m["value"], m["unit"], spec.get("direction"), spec["label"]


def percentile(vals: list[float], v: float, direction: str) -> float:
    """0 = worst, 100 = best among the group (ties count half)."""
    others = list(vals)
    others.remove(v)
    if not others:
        return 50.0
    worse = sum(1 for o in others if (o > v if direction == "lower" else o < v))
    tie = sum(1 for o in others if o == v)
    return round(100 * (worse + 0.5 * tie) / len(others), 1)


def _fmt(v: float, unit: str) -> str:
    a = abs(v)
    d = 0 if a >= 100 else 1 if a >= 10 else 2 if a >= 0.1 else 4
    return f"{v:,.{d}f} {unit}".strip()


def build(entries: dict) -> dict:
    """entries: cid -> {"name", "p", "mdl", "calc", "metrics"}. Returns {"companies": {cid: {...}}, "sectors": {...}}."""
    groups: dict = {}
    for cid, x in entries.items():
        for key, label, direction, src in METRICS:
            v = _value(x, key, src, x["mdl"])
            if v is None:
                continue
            val, unit, d, lab = v
            d = d or direction
            g = groups.setdefault((x["mdl"]["key"], key, unit), {"direction": d, "label": lab or label, "values": {}})
            g["values"][cid] = val
    uni: dict = {}
    for cid, x in entries.items():
        if x["p"].get("financial_sector"):
            continue
        for key in UNIVERSE:
            c = x["calc"].get(key)
            if c:
                uni.setdefault((key, c["unit"]), {})[cid] = c["value"]

    out = {cid: {} for cid in entries}
    for cid, x in entries.items():
        mdl = x["mdl"]
        for key, label, direction, src in METRICS:
            v = _value(x, key, src, mdl)
            if v is None:
                continue
            val, unit, d, lab = v
            g = groups[(mdl["key"], key, unit)]
            d = g["direction"]
            vals = list(g["values"].values())
            n = len(vals)
            ad = adequacy(n)
            rec = {"value": val, "unit": unit, "label": lab or label, "direction": d, "group": f"{mdl['label']} peers", "n": n, "adequacy": ad,
                   "median": None, "p25": None, "p75": None, "percentile": None, "position": None, "gap_pct": None,
                   "peers": sorted([{"id": k, "name": entries[k]["name"], "value": vv} for k, vv in g["values"].items()],
                                   key=lambda r: r["value"], reverse=(d == "higher"))}
            if n >= PROVISIONAL:
                s = sorted(vals)
                med = median(s)
                rec.update({"median": med, "p25": s[max(0, round(0.25 * (n - 1)))], "p75": s[min(n - 1, round(0.75 * (n - 1)))],
                            "percentile": percentile(vals, val, d)})
                rel = (val / med - 1) * 100 if med else None
                rec["gap_pct"] = None if rel is None else round(rel, 1)
                if key == "ghg_trend" or key == "renewable_share":
                    diff = val - med
                    better = diff < -0.5 if d == "lower" else diff > 0.5
                    worse = diff > 0.5 if d == "lower" else diff < -0.5
                else:
                    better = rel is not None and (rel < -5 if d == "lower" else rel > 5)
                    worse = rel is not None and (rel > 5 if d == "lower" else rel < -5)
                rec["position"] = "better" if better else "worse" if worse else "in line"
                tag = " (provisional — fewer than 5 peers)" if ad == "provisional" else ""
                rec["summary"] = (f"{_fmt(val, unit)} vs a median of {_fmt(med, unit)} across {n} {mdl['label']} companies{tag}: "
                                  + {"better": "better than", "worse": "worse than", "in line": "in line with"}[rec["position"]] + " the peer median"
                                  + (f" ({rec['gap_pct']:+.0f}%)." if rec["gap_pct"] is not None and key not in ("ghg_trend", "renewable_share") else "."))
            elif n == PAIR:
                other = next(r for r in rec["peers"] if r["id"] != cid)
                better = val < other["value"] if d == "lower" else val > other["value"]
                rec["position"] = "better" if better else "worse" if val != other["value"] else "in line"
                rec["summary"] = f"{_fmt(val, unit)} vs {other['name']} {_fmt(other['value'], unit)} — the only comparable peer; no median with two companies."
            else:
                rec["summary"] = f"{_fmt(val, unit)}. No other {mdl['label']} company in the repository has a comparable verified value."
            for ref in mdl.get("external_refs") or []:
                spec = mdl.get("kpi") if src == "kpi" else mdl.get("efficiency_kpi") if src == "eff" else None
                if spec and ref["metric"] == spec["metric"] and ref["unit"].replace(" ", "").lower() == unit.replace(" ", "").lower():
                    gap = round((val / ref["value"] - 1) * 100, 1)
                    better = gap < 0 if d == "lower" else gap > 0
                    rec["external"] = {"value": ref["value"], "unit": ref["unit"], "year": ref["year"], "label": ref["label"], "source": ref["source"], "url": ref["url"],
                                       "retrieved": ref["retrieved"], "note": ref["note"], "gap_pct": gap if d == "lower" else -gap,
                                       "text": f"{_fmt(val, unit)} vs {impact.lc(ref['label'])} of {_fmt(ref['value'], ref['unit'])} ({ref['source']}): "
                                               f"{abs(gap):.0f}% {'lower' if gap < 0 else 'higher'} — {'better' if better else 'worse'} than the reference. {ref['note']}"}
            if key in UNIVERSE and not x["p"].get("financial_sector") and (key, unit) in uni:
                uv = list(uni[(key, unit)].values())
                rec["universe"] = {"n": len(uv), "median": median(uv), "percentile": percentile(uv, val, d),
                                   "note": "Cross-sector position among all non-financial companies with verified data — " +
                                           ("annualised change, not an industry comparison." if key.endswith("_trend") else "absolute intensity, not an industry comparison.")}
            out[cid][key] = rec

    sectors = {}
    for (sk, key, unit), g in groups.items():
        s = sectors.setdefault(sk, {"key": sk, "label": impact.models()["sectors"][sk]["label"], "metrics": []})
        vals = sorted(g["values"].values())
        s["metrics"].append({"key": key, "label": g["label"], "unit": unit, "direction": g["direction"], "n": len(vals), "adequacy": adequacy(len(vals)),
                             "median": median(vals) if len(vals) >= PROVISIONAL else None,
                             "values": sorted([{"id": k, "name": entries[k]["name"], "value": v} for k, v in g["values"].items()],
                                              key=lambda r: r["value"], reverse=(g["direction"] == "higher"))})
    for s in sectors.values():
        order = [m[0] for m in METRICS]
        s["metrics"].sort(key=lambda m: order.index(m["key"]))
    return {"companies": out, "sectors": sectors}


LEADER_FLOOR, ABOVE_FLOOR = 60, 45
CATEGORIES = ["Industry Leader", "Above Industry Average", "Industry Average", "Below Industry Average", "High Impact / High Exposure"]


def categorize(results: dict) -> dict:
    """Benchmark category from the impact score within the impact sector, plus the High Impact / High Exposure flag.

    High Impact / High Exposure = Environmental Performance < 30 and Climate Risk Exposure < 40 (absolute, not peer-relative).
    A relative category needs ≥ 3 rated peers; 3–4 is provisional."""
    by_sector: dict = {}
    for cid, r in results.items():
        if r["cis"]["rated"]:
            by_sector.setdefault(r["impact"]["sector"]["key"], []).append((cid, r["cis"]["score"]))
    out = {}
    for cid, r in results.items():
        s = r["cis"]
        dims = {d["key"]: d for d in s["dimensions"]}
        env, exp = dims["env"]["score"], dims["exposure"]["score"]
        hihe = env is not None and exp is not None and env < 30 and exp < 40
        peers = by_sector.get(r["impact"]["sector"]["key"], [])
        n = len(peers)
        rel, pct, floored = None, None, False
        if s["rated"] and n >= PROVISIONAL:
            pct = percentile([v for _, v in peers], s["score"], "higher")
            rel = CATEGORIES[0] if pct >= 80 else CATEGORIES[1] if pct >= 60 else CATEGORIES[2] if pct >= 40 else CATEGORIES[3]
            # absolute floors: a relative leader in a high-impact sector is not called an industry leader
            if rel == CATEGORIES[0] and s["score"] < LEADER_FLOOR:
                rel, floored = (CATEGORIES[1] if s["score"] >= ABOVE_FLOOR else CATEGORIES[2]), True
            elif rel == CATEGORIES[1] and s["score"] < ABOVE_FLOOR:
                rel, floored = CATEGORIES[2], True
            else:
                floored = False
        cat = CATEGORIES[4] if hihe else rel
        basis = []
        if hihe:
            basis.append(f"Environmental Performance {env:.0f} and Climate Risk Exposure {exp:.0f} are both in the high-impact range (< 30 and < 40).")
        if rel:
            basis.append(f"Score percentile {pct:.0f} among {n} rated {r['impact']['sector']['label']} companies" + (" (provisional)." if n < FULL else "."))
            if floored:
                basis.append(f"Capped: '{CATEGORIES[0]}' needs a score of at least {LEADER_FLOOR} and '{CATEGORIES[1]}' at least {ABOVE_FLOOR}, so a relative leader in a high-impact sector is not presented as a leader.")
        elif s["rated"]:
            basis.append(f"Only {n} rated {r['impact']['sector']['label']} compan{'y' if n == 1 else 'ies'} — no relative category.")
        else:
            basis.append("Score not published — no category.")
        out[cid] = {"category": cat, "relative": rel, "high_impact_high_exposure": hihe, "percentile": pct, "peers_rated": n,
                    "provisional": bool(rel) and n < FULL, "basis": " ".join(basis)}
    return out
