"""Evidence extraction for the intelligence layer.

1. Verified financial figures (review/financials_verified.json): each entry must
   appear verbatim on a row matching its pattern on the cited page — the same
   rule the GHG review uses. A failed check stops the build.
2. Page-level text scans over 02_Extracted_Text/<id>/pages.jsonl: environmental
   claims, Scope 3 category references, supplier data points, transition capex
   statements and operating geography. These are auto-extracted, page-referenced
   and labelled unreviewed; they never become reported figures.
"""
from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from .. import config
from ..extract import load_pages
from . import reference

REVIEW = Path(__file__).resolve().parents[1] / "review" / "financials_verified.json"
USP = re.compile(r"[  -  ]")
SCALE_NAME = {1: "", 1_000: "thousand", 1_000_000: "million", 1_000_000_000: "billion", 10_000_000: "crore"}


def _num(tok: str) -> float:
    return float(USP.sub("", tok).replace(",", "").replace(" ", ""))


def _clean(s: str, n: int = 320) -> str:
    s = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", s or "")
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


@lru_cache(maxsize=1)
def review() -> dict:
    return {k: v for k, v in json.loads(REVIEW.read_text()).items() if not k.startswith("_")}


CACHE = config.REPO_ROOT / "13_Intelligence_OS" / ".verified_financials_cache.json"


def verified_financials(cid: str, pdf: Path, sha256: str | None = None) -> dict:
    """Apply the analyst review for one company. Raises SystemExit if a value is not on its cited row.

    Results are cached per (review entries, PDF SHA-256); any change to either re-runs the check."""
    entries = review().get(cid, {})
    if not entries:
        return {}
    key = hashlib.sha256((json.dumps(entries, sort_keys=True) + sha256).encode()).hexdigest() if sha256 else None
    cache = json.loads(CACHE.read_text()) if key and CACHE.exists() else {}
    if key and cache.get(cid, {}).get("key") == key:
        return cache[cid]["out"]
    pages = {p.no: p for p in load_pages(pdf)[0]}
    out = {}
    for k, e in entries.items():
        p = pages.get(e["p"])
        rx = re.compile(e["row"], re.I)
        hit = None
        for i, row in enumerate(p.rows if p else []):
            if rx.search(USP.sub(" ", row.text)) and e["v"] in USP.sub(" ", row.text):
                hit = (i, row)
                break
        if not hit:
            raise SystemExit(f"FINANCIAL REVIEW CHECK FAILED: {cid}.{k}: '{e['v']}' not on a row matching /{e['row']}/ on p.{e['p']}")
        i, row = hit
        excerpt = " | ".join(p.rows[j].text for j in range(max(0, i - 2), i + 1))
        value = _num(e["v"]) * e["scale"]
        out[k] = {"metric": k, "label": e["label"], "value": value, "currency": e["cur"], "value_as_reported": e["v"],
                  "unit_as_reported": (e["cur"] + (" " + SCALE_NAME.get(e["scale"], f"x{e['scale']}") if e["scale"] != 1 else "")).strip(),
                  "fiscal_year": e["year"], "basis": e.get("basis"), "page": e["p"], "row_text": _clean(row.text, 300),
                  "excerpt": _clean(excerpt, 500), "note": e.get("note"), "verification_status": "analyst_verified",
                  "method": "table-row match + analyst verification against page"}
    if key:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
        cache[cid] = {"key": key, "out": out}
        CACHE.write_text(json.dumps(cache))
    return out


# ── Page text ───────────────────────────────────────────────────────────────

def pages_text(cid: str) -> list[dict]:
    f = config.TEXT / cid / "pages.jsonl"
    if not f.exists():
        return []
    return [json.loads(line) for line in f.read_text(encoding="utf-8").split("\n") if line.strip()]


def _content(pages: list[dict]) -> list[dict]:
    return [p for p in pages if not p.get("is_index") and not p.get("is_toc")]


def _sentence(text: str, a: int, b: int, width: int = 240) -> str:
    s = max(0, text.rfind(".", 0, a) + 1, a - width)
    e = text.find(".", b)
    e = len(text) if e == -1 else min(e + 1, b + width)
    return _clean(text[s:e], 360)


COMMIT_RX = re.compile(r"\b(?:aim|aims|aiming|target|targets|targeting|commit|committed|commitment|ambition|goal|plan|plans|strive|pledge|will|by\s+20[3-9]\d|roadmap|pathway|journey|towards)\b", re.I)

CLAIMS = [
    # key, label, regex, materiality weight
    ("carbon_neutral", "Carbon / climate neutrality claim", r"\b(?:carbon|climate|CO2)[- ]neutral(?:ity)?\b", 3),
    ("net_zero_statement", "Net-zero statement", r"\bnet[- ]?zero\b", 3),
    ("renewable_claim", "Renewable energy claim", r"(?:\b100\s?%\s+renewable|\bRE100\b|\b\d{1,3}(?:\.\d+)?\s?%\s+(?:of\s+(?:our|its|the)\s+)?(?:total\s+)?(?:electricity|energy|power)[^.]{0,50}renewable|renewable\s+(?:electricity|energy|power)[^.]{0,40}?\b\d{1,3}(?:\.\d+)?\s?%)", 2),
    ("reduction_achieved", "Emissions reduction achieved", r"(?:reduced|reduction\s+of|cut|lowered|decreased|decrease\s+of)\s+(?:our\s+|its\s+|the\s+)?(?:absolute\s+)?(?:scope\s*[123](?:\s*(?:and|&|\+)\s*[123])?\s+)?(?:ghg\s+|carbon\s+|co2e?\s+)?(?:emissions?|footprint)\s+(?:intensity\s+)?by\s+\d{1,3}(?:\.\d+)?\s?%", 2),
    ("sbti_validated", "Science-based target validation", r"(?:validated|approved)\s+by\s+(?:the\s+)?(?:SBTi|Science\s+Based\s+Targets)|SBTi[- ](?:validated|approved)", 1),
]
OFFSET_RX = re.compile(r"carbon\s+credits?|\boffset(?:s|ting)?\b|renewable\s+energy\s+certificates?|\bI-?RECs?\b|\bRECs\b|guarantees?\s+of\s+origin", re.I)
VAGUE_RX = re.compile(r"\beco[- ]friendly\b|\benvironmentally\s+friendly\b|\bgreen(?:er)?\s+(?:products?|future|planet)\b|\bplanet[- ]positive\b|\bclimate[- ]friendly\b", re.I)


def scan_claims(pages: list[dict]) -> dict:
    out = {}
    content = _content(pages)
    for key, label, rx, w in CLAIMS:
        r = re.compile(rx, re.I)
        hits, seen = [], set()
        for p in content:
            for m in r.finditer(p["text"]):
                sent = _sentence(p["text"], m.start(), m.end())
                sig = sent[:80].lower()
                if sig in seen:
                    continue
                seen.add(sig)
                hits.append({"page": p["page"], "text": sent, "kind": "commitment" if COMMIT_RX.search(sent) else "statement"})
                break
            if len(hits) >= 4:
                break
        out[key] = {"label": label, "weight": w, "hits": hits, "pages_mentioning": sum(1 for p in content if r.search(p["text"]))}
    offs = [p["page"] for p in content if OFFSET_RX.search(p["text"])]
    vague = sum(len(VAGUE_RX.findall(p["text"])) for p in content)
    return {"claims": out, "offset_pages": offs[:12], "offset_mentions": len(offs), "vague_terms": vague, "content_pages": len(content)}


def scan_scope3(pages: list[dict]) -> list[dict]:
    cats = reference.sectors()["scope3_categories"]
    content = _content(pages)
    out = []
    for n, label, rx in cats:
        r = re.compile(rx, re.I)
        hit = None
        for p in content:
            t = p["text"]
            for m in r.finditer(t):
                ctx = t[max(0, m.start() - 260): m.end() + 260]
                if re.search(r"scope\s*3|category\s*\d{1,2}|value\s+chain\s+emissions", ctx, re.I):
                    hit = {"page": p["page"], "text": _sentence(t, m.start(), m.end())}
                    break
            if hit:
                break
        out.append({"category": n, "label": label, "referenced": bool(hit), **(hit or {"page": None, "text": None})})
    return out


SUPPLIER_POINTS = [
    ("supplier_count", "Number of suppliers stated", r"\b(\d{1,3}(?:,\d{2,3})+|\d{2,6})\+?\s+(?:active\s+|tier[- ]?1\s+|direct\s+|critical\s+|key\s+|strategic\s+)?suppliers\b"),
    ("suppliers_assessed", "Suppliers / value-chain partners assessed", r"(?:suppliers?|value\s+chain\s+partners)[^.]{0,80}(?:assessed|audited|screened|evaluated)[^.]{0,60}?\d{1,3}(?:\.\d+)?\s?%|\d{1,3}(?:\.\d+)?\s?%\s+of\s+(?:our\s+)?(?:suppliers|value\s+chain\s+partners)[^.]{0,60}(?:assessed|audited|screened)"),
    ("local_sourcing", "Local / MSME sourcing share", r"(?:sourced\s+from\s+MSMEs|directly\s+sourced\s+from\s+MSMEs|local\s+(?:suppliers|sourcing|procurement))[^.]{0,120}?\d{1,3}(?:\.\d+)?\s?%"),
    ("purchase_concentration", "Concentration of purchases (BRSR)", r"concentration\s+of\s+purchases"),
    ("supplier_engagement", "Supplier climate engagement programme", r"(?:supplier|supply\s+chain)\s+(?:engagement|decarboni[sz]ation)\s+(?:programme|program|initiative)|suppliers?[^.]{0,60}(?:science[- ]based\s+targets|SBTi|CDP\s+supply\s+chain)"),
]


def scan_suppliers(pages: list[dict]) -> list[dict]:
    content = _content(pages)
    out = []
    for key, label, rx in SUPPLIER_POINTS:
        r = re.compile(rx, re.I)
        hit = None
        for p in content:
            m = r.search(p["text"])
            if m:
                hit = {"page": p["page"], "text": _sentence(p["text"], m.start(), m.end()), "match": _clean(m.group(0), 160)}
                break
        out.append({"key": key, "label": label, "found": bool(hit), **(hit or {})})
    return out


CAPEX_RX = re.compile(r"(?:specific\s+technologies\s+to\s+improve\s+the\s+environmental|(?:green|climate|low[- ]carbon|decarboni[sz]ation|transition|sustainab\w+)[- ](?:related\s+)?(?:capex|capital\s+expenditure|investments?))", re.I)


def scan_capex(pages: list[dict]) -> list[dict]:
    hits = []
    for p in _content(pages):
        for m in CAPEX_RX.finditer(p["text"]):
            ctx = p["text"][m.start(): m.end() + 260]
            if re.search(r"\d", ctx):
                hits.append({"page": p["page"], "text": _clean(_sentence(p["text"], m.start(), m.end()) + " " + p["text"][m.end(): m.end() + 260], 520)})
                break
        if len(hits) >= 3:
            break
    return hits


GEO_RX = [re.compile(r"International\s*\(No\.?\s*of\.?\s*Countries\)\s*(\d{1,3})", re.I),
          re.compile(r"(?:operations|presence|present|operate|operating|offices|customers)\s+(?:in|across)\s+(?:over\s+|more\s+than\s+|around\s+|about\s+|nearly\s+)?(\d{2,3})\+?\s+countries", re.I),
          re.compile(r"\b(\d{2,3})\+?\s+countries\s+(?:and\s+territories\s+)?(?:worldwide|globally|across\s+the\s+world)", re.I)]


def scan_geography(pages: list[dict]) -> dict | None:
    for rx in GEO_RX:
        for p in _content(pages):
            m = rx.search(p["text"])
            if m and 1 <= int(m.group(1)) <= 250:
                return {"countries": int(m.group(1)), "page": p["page"], "text": _sentence(p["text"], m.start(), m.end()),
                        "method": "BRSR locations table" if rx is GEO_RX[0] else "statement in report"}
    return None


def scan_all(cid: str) -> dict:
    pages = pages_text(cid)
    return {"claims": scan_claims(pages), "scope3": scan_scope3(pages), "suppliers": scan_suppliers(pages),
            "capex": scan_capex(pages), "geography": scan_geography(pages), "pages": len(pages)}
