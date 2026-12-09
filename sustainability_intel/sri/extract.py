"""Document extraction engine.

Stage 1 — text layer: every page's text is written to 02_Extracted_Text/<id>/
           (pages.jsonl + full.txt with page markers). Pages without a text
           layer are flagged for OCR (no OCR engine is installed locally; such
           pages are reported, never silently skipped).
Stage 2 — disclosure detection: every taxonomy indicator is searched on
           content pages. Table-of-contents and GRI/SASB index pages are
           recognised and only count as "referenced", never as disclosure.
Stage 3 — quantitative extraction: table rows are rebuilt from word
           coordinates; a figure is attributed to the reporting year by
           matching its x-position to the year header of the table. Units are
           detected on the row, column header or page and normalised.

Nothing is inferred: a metric without a figure on the page is "not disclosed",
and every figure carries page number, excerpt, method and confidence.
"""
from __future__ import annotations

import json
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf as fitz

from . import config
from .taxonomy import ASSURANCE_PROVIDERS, FRAMEWORKS, IND, SECTOR_MODULES

FLAGS = re.I | re.S

# ── Page model ──────────────────────────────────────────────────────────────


@dataclass
class Row:
    y: float
    words: list  # (x0, x1, text)

    @property
    def text(self) -> str:
        return " ".join(w[2] for w in self.words)


@dataclass
class Page:
    no: int
    text: str
    rows: list = field(default_factory=list)
    is_index: bool = False
    is_toc: bool = False
    numeric_density: float = 0.0


def _rows(page) -> list[Row]:
    words = page.get_text("words")
    words.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    rows: list[Row] = []
    for w in words:
        yc = (w[1] + w[3]) / 2
        if rows and abs(rows[-1].y - yc) <= 2.8:
            rows[-1].words.append((w[0], w[2], w[4]))
        else:
            rows.append(Row(yc, [(w[0], w[2], w[4])]))
    for r in rows:
        r.words.sort(key=lambda t: t[0])
    return rows


INDEX_RX = re.compile(r"(?:GRI|SASB|ESRS|TCFD|BRSR)\s+(?:content\s+)?index|index\s+of\s+(?:GRI|ESRS)|content\s+index", re.I)
GRI_CODE = re.compile(r"\b(?:GRI\s*)?(?:2|3|20\d|30\d|40\d)-\d{1,2}\b")
TOC_RX = re.compile(r"\b(?:contents|table\s+of\s+contents|in\s+this\s+report)\b", re.I)


def load_pages(pdf: Path) -> tuple[list[Page], dict]:
    doc = fitz.open(pdf)
    pages: list[Page] = []
    no_text = []
    for i, p in enumerate(doc):
        t = p.get_text("text") or ""
        if len(t.strip()) < 40:
            no_text.append(i + 1)
        pg = Page(i + 1, t, _rows(p))
        toks = re.findall(r"\S+", t)
        nums = [x for x in toks if re.fullmatch(r"\(?-?\d[\d,\.]*%?\)?", x)]
        pg.numeric_density = len(nums) / max(1, len(toks))
        head = t[:600]
        pg.is_index = bool(INDEX_RX.search(t)) and len(GRI_CODE.findall(t)) >= 6 or len(GRI_CODE.findall(t)) >= 14
        pg.is_toc = bool(TOC_RX.search(head)) and len(re.findall(r"\n\s*\d{1,3}\s*\n", t)) >= 6
        pages.append(pg)
    meta = {"page_count": doc.page_count, "pages_without_text_layer": no_text,
            "text_layer_coverage": round(1 - len(no_text) / max(1, doc.page_count), 4),
            "pdf_metadata": {k: v for k, v in (doc.metadata or {}).items() if v and k in ("title", "author", "creationDate", "producer")}}
    doc.close()
    return pages, meta


def write_text(report_id: str, pages: list[Page], meta: dict) -> None:
    d = config.TEXT / report_id
    d.mkdir(parents=True, exist_ok=True)
    with (d / "pages.jsonl").open("w") as f:
        for p in pages:
            f.write(json.dumps({"page": p.no, "chars": len(p.text), "is_index": p.is_index, "is_toc": p.is_toc, "text": p.text}, ensure_ascii=False) + "\n")
    with (d / "full.txt").open("w") as f:
        for p in pages:
            f.write(f"\n\n===== PAGE {p.no} =====\n{p.text}")
    (d / "extraction_meta.json").write_text(json.dumps(meta, indent=2))


# ── Evidence helpers ────────────────────────────────────────────────────────


def _excerpt(text: str, start: int, end: int, width: int = 220) -> str:
    a = max(0, start - width // 2)
    b = min(len(text), end + width)
    s = re.sub(r"\s+", " ", text[a:b]).strip()
    return ("…" if a > 0 else "") + s + ("…" if b < len(text) else "")


NUM_RX = re.compile(r"\d[\d,\.]*")
SPECIFIC_RX = re.compile(r"\d+(?:\.\d+)?\s?%|\b(?!(?:19|20)\d{2}\b)\d[\d,\.]{2,}\b|(?:US\$|USD|EUR|€|₹|INR|CHF|£)\s?\d")


def find_indicator(pages: list[Page], patterns: list[str], units: str | None = None) -> dict:
    """Best evidence for an indicator across content pages."""
    best = None
    pages_hit, index_hit = [], []
    rx = [re.compile(p, FLAGS) for p in patterns]
    urx = re.compile(units, re.I) if units else None
    for p in pages:
        for r in rx:
            m = r.search(p.text)
            if not m:
                continue
            if p.is_index or p.is_toc:
                index_hit.append(p.no)
                break
            pages_hit.append(p.no)
            window = p.text[max(0, m.start() - 150): m.end() + 250]
            quant = bool(urx and urx.search(window) and NUM_RX.search(window))
            specific = bool(SPECIFIC_RX.search(window))
            score = (3 if quant else 0) + (1 if specific else 0) + min(2.0, p.numeric_density * 6)
            if best is None or score > best["_s"]:
                best = {"_s": score, "page": p.no, "excerpt": _excerpt(p.text, m.start(), m.end()), "quantitative_context": quant,
                        "specific": specific, "match": m.group(0)[:80]}
            break
    if best:
        best.pop("_s")
        return {"status": "disclosed", **best, "pages": sorted(set(pages_hit))[:25], "page_count_hit": len(set(pages_hit))}
    if index_hit:
        return {"status": "referenced_only", "page": index_hit[0], "pages": sorted(set(index_hit))[:10],
                "excerpt": None, "page_count_hit": 0}
    return {"status": "not_found", "page": None, "pages": [], "excerpt": None, "page_count_hit": 0}


# ── Quantitative extraction from table rows ─────────────────────────────────

YEAR_TOKEN = re.compile(r"^(?:FY\s?)?(?:20\d{2}(?:[-–/]\d{2,4})?|\d{2}[-–/]\d{2})$|^FY\d{2}(?:[-–/]\d{2})?$", re.I)
VALUE_TOKEN = re.compile(r"^\(?-?(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?\)?%?$")


def _year_key(tok: str) -> int | None:
    t = tok.upper().replace("FY", "").strip()
    m = re.match(r"^(20\d{2})[-–/](\d{2,4})$", t)
    if m:  # 2024-25 → fiscal year ending 2025
        end = m.group(2)
        return int(end) if len(end) == 4 else 2000 + int(end)
    m = re.match(r"^(\d{2})[-–/](\d{2})$", t)
    if m:
        return 2000 + int(m.group(2))
    m = re.match(r"^(20\d{2})$", t)
    if m:
        return int(m.group(1))
    m = re.match(r"^(\d{2})$", t)
    if m and tok.upper().startswith("FY"):
        return 2000 + int(m.group(1))
    return None


def _merge_fy(words: list) -> list:
    """Join split tokens like 'FY' '2024-25' or 'FY' '25' into one header token."""
    out = []
    i = 0
    while i < len(words):
        x0, x1, t = words[i]
        if t.upper() in ("FY", "FY'") and i + 1 < len(words) and re.match(r"^\d{2,4}(?:[-–/]\d{2,4})?$", words[i + 1][2]):
            out.append((x0, words[i + 1][1], "FY" + words[i + 1][2]))
            i += 2
            continue
        out.append((x0, x1, t))
        i += 1
    return out


def _row_years(row: Row) -> list[tuple[float, int]]:
    ws = _merge_fy(row.words)
    ys = [((w[0] + w[1]) / 2, _year_key(w[2])) for w in ws if YEAR_TOKEN.match(w[2])]
    return [(x, y) for x, y in ys if y and 2015 <= y <= 2027]


def _header_years(rows: list[Row], upto: int) -> list[tuple[float, int]] | None:
    """Year header of the table containing row `upto` → [(x_center, fiscal_year)].

    Headers are often split over several lines ("2023 2024" above "restated 2025"),
    so year tokens are pooled from the contiguous header block (rows within 30pt).
    """
    for j in range(upto - 1, max(-1, upto - 45), -1):
        ys = _row_years(rows[j])
        if not ys:
            continue
        pool = list(ys)
        for k in range(j - 1, max(-1, j - 4), -1):
            if rows[j].y - rows[k].y > 30:
                break
            pool += _row_years(rows[k])
        if len({y for _, y in pool}) >= 2:
            return pool
    return None


def _to_float(tok: str) -> float | None:
    t = tok.strip("()%")
    neg = tok.startswith("(") and tok.endswith(")")
    t = t.replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None
    return -v if neg else v


GHG_SCALE = [
    (re.compile(r"(?:million|mln|mn)\.?\s+(?:metric\s+)?(?:t(?:onnes?|ons?)?)\s*(?:of\s+)?CO|(?:million|mln)\s+tCO", re.I | re.S), 1e6),
    (re.compile(r"\bMt\s?CO|\bMtCO|\bMMT\b"), 1e6),
    (re.compile(r"\bkt\s?CO|\bktCO|thousands?\s+(?:of\s+)?(?:metric\s+)?t(?:onnes|ons)?|'000\s*t|000\s+tCO|\(\s*'?000\s*\)|1,000\s+t(?:onnes)?", re.I), 1e3),
    (re.compile(r"\bt\s?CO|tCO|tonnes?\s+(?:of\s+)?CO|\bMT\s?CO|metric\s+tonnes?|\btonnes\b", re.I), 1.0),
]
ENERGY_SCALE = [
    (re.compile(r"\bM\s?MWh\b|million\s+MWh|\bmn\s?MWh", re.I), 3.6e6), (re.compile(r"\bmillion\s+GJ|\bM\s?GJ\b|\bmn\s?GJ", re.I), 1e6),
    (re.compile(r"\bPJ\b"), 1e6), (re.compile(r"\bTJ\b|terajoule", re.I), 1e3), (re.compile(r"\bGJ\b|gigajoule", re.I), 1.0),
    (re.compile(r"\bTWh\b"), 3.6e6), (re.compile(r"\bGWh\b"), 3.6e3), (re.compile(r"\bMWh\b|megawatt[- ]hour", re.I), 3.6), (re.compile(r"\bkWh\b"), 0.0036),
]
WATER_SCALE = [
    (re.compile(r"million\s+(?:m3|m³|cubic)|\bMm3\b|\bMm³\b|mn\s*m3", re.I), 1e6),
    (re.compile(r"\bML\b|mega\s?lit|megalit", re.I), 1e3), (re.compile(r"thousand\s+(?:m3|m³|cubic)|'000\s*m3|000\s*m³", re.I), 1e3),
    (re.compile(r"\bKL\b|kilo\s?lit", re.I), 1.0), (re.compile(r"m3|m³|cubic\s+met", re.I), 1.0),
]
WASTE_SCALE = [
    (re.compile(r"\bkt\b|thousand\s+(?:metric\s+)?tonnes|'000\s*t", re.I), 1e3), (re.compile(r"million\s+tonnes|\bMt\b"), 1e6),
    (re.compile(r"\bMT\b|metric\s+tonnes?|\btonnes?\b|\bt\b", re.I), 1.0),
]
KIND_SCALE = {"ghg": (GHG_SCALE, "tCO2e"), "energy": (ENERGY_SCALE, "GJ"), "water": (WATER_SCALE, "m³"), "waste": (WASTE_SCALE, "t")}


def _detect_scale(context: str, kind: str) -> tuple[float, str, str] | None:
    scales, norm = KIND_SCALE[kind]
    for rx, f in scales:
        m = rx.search(context)
        if m:
            return f, m.group(0), norm
    return None


def extract_value(pages: list[Page], label_rx: str, kind: str, target_year: int, plausible: tuple[float, float],
                  exclude_rx: str | None = None) -> dict | None:
    """Find the reported figure for one metric. Returns the best candidate or None."""
    lrx = re.compile(label_rx, re.I)
    xrx = re.compile(exclude_rx, re.I) if exclude_rx else None
    cands = []
    for p in pages:
        if p.is_index or p.is_toc:
            continue
        rows = p.rows
        for i, r in enumerate(rows):
            rt = r.text
            m = lrx.search(rt)
            if not m or (xrx and xrx.search(rt)):
                continue
            # label end x-position
            acc, lab_end_x = "", None
            for w in r.words:
                acc = (acc + " " + w[2]).strip()
                if len(acc) >= m.end():
                    lab_end_x = w[1]
                    break
            lab_end_x = lab_end_x or r.words[0][1]
            vals = [((w[0] + w[1]) / 2, w[2]) for w in r.words if w[0] >= lab_end_x - 1 and VALUE_TOKEN.match(w[2])]
            vals = [(x, t) for x, t in vals if not (re.fullmatch(r"(?:19|20)\d{2}", t) and float(t) >= 1990)]
            vals = [(x, t) for x, t in vals if not re.fullmatch(r"\d", t) or len(vals) <= 2]
            if not vals:
                continue
            ctx_rows = " ".join(rows[k].text for k in range(max(0, i - 12), min(len(rows), i + 2)))
            sc = _detect_scale(rt, kind) or _detect_scale(ctx_rows, kind) or _detect_scale(p.text[:2500], kind)
            if not sc:
                continue
            header = _header_years(rows, i)
            chosen, year_basis, conf = None, None, 0.55
            if header:
                yrs = {}
                for x, t in vals:
                    nearest = min(header, key=lambda h: abs(h[0] - x))
                    if abs(nearest[0] - x) < 60:
                        yrs.setdefault(nearest[1], (x, t))
                if target_year in yrs:
                    chosen, year_basis, conf = yrs[target_year][1], target_year, 0.8
                elif yrs:
                    yb = max(yrs)
                    chosen, year_basis, conf = yrs[yb][1], yb, 0.6 if yb >= target_year - 1 else 0.4
            if chosen is None:
                chosen, conf = vals[0][1], 0.5
            v = _to_float(chosen)
            if v is None or v < 0:
                continue
            norm_v = v * sc[0]
            if not (plausible[0] <= norm_v <= plausible[1]):
                continue
            # prefer rows whose label is near the start (a true row header) and data-dense pages
            starts = 1.0 if m.start() <= 12 else 0.6
            score = conf * starts + min(0.3, p.numeric_density) + (0.15 if header else 0)
            cands.append({"score": round(score, 3), "page": p.no, "row_text": rt[:300], "value_as_reported": chosen,
                          "unit_as_reported": sc[1], "value": round(norm_v, 4), "unit": sc[2], "year_basis": year_basis,
                          "header_years": sorted({y for _, y in header}) if header else [], "confidence": round(conf * starts, 2),
                          "excerpt": re.sub(r"\s+", " ", " | ".join(rows[k].text for k in range(max(0, i - 2), min(len(rows), i + 2))))[:500]})
    if not cands:
        return None
    cands.sort(key=lambda c: -c["score"])
    best = cands[0]
    best["alternatives"] = [{k: c[k] for k in ("page", "value", "unit", "year_basis", "value_as_reported")} for c in cands[1:4]]
    return best


def extract_percentage(pages: list[Page], label_rx: str, window: int = 160) -> dict | None:
    """Percent figure stated next to a label (e.g. renewable share, women in workforce)."""
    rx = re.compile(label_rx, FLAGS)
    best = None
    for p in pages:
        if p.is_index or p.is_toc:
            continue
        for m in rx.finditer(p.text):
            seg = p.text[m.end(): m.end() + 90]
            pm = re.search(r"(\d{1,3}(?:\.\d+)?)\s?%", seg)
            if not pm or PCT_EXCLUDE.search(p.text[max(0, m.start() - 80): m.end() + 90]):
                continue
            v = float(pm.group(1))
            if not 0 <= v <= 100:
                continue
            cand = {"page": p.no, "value": v, "unit": "%", "value_as_reported": pm.group(0), "unit_as_reported": "%",
                    "excerpt": _excerpt(p.text, m.start(), m.end()), "confidence": 0.45, "year_basis": None}
            if best is None or p.numeric_density > best["_d"]:
                best = {**cand, "_d": p.numeric_density}
    if best:
        best.pop("_d")
    return best


# Labels for row-based extraction (must start the row, roughly) and kinds.
VALUE_SPECS = {
    "scope1": (r"^(?:\d+\.?\s*)?(?:total\s+)?(?:gross\s+)?(?:direct\s+)?(?:\(?scope\s*1\)?|scope\s*1\s+(?:ghg\s+)?emissions)(?!\s*(?:and|&|\+|,|/)\s*(?:scope\s*)?2)", "ghg", (1, 3e9), r"intensity|per\s|target|reduction|%|scope\s*1\s*(?:and|&|\+)\s*2"),
    "scope2_market": (r"^(?:\d+\.?\s*)?(?:total\s+)?(?:gross\s+)?(?:market[- ]based\s+(?:scope\s*2)|scope\s*2.{0,40}market[- ]based)", "ghg", (0, 3e9), r"intensity|per\s|target|location"),
    "scope2_location": (r"^(?:\d+\.?\s*)?(?:total\s+)?(?:gross\s+)?(?:location[- ]based\s+(?:scope\s*2)|scope\s*2.{0,40}location[- ]based)", "ghg", (0, 3e9), r"intensity|per\s|target|market"),
    "scope2": (r"^(?:\d+\.?\s*)?(?:total\s+)?(?:gross\s+)?(?:energy\s+indirect\s+)?(?:\(?scope\s*2\)?|scope\s*2\s+(?:ghg\s+)?emissions)", "ghg", (0, 3e9), r"intensity|per\s|target|reduction|%|scope\s*1"),
    "scope3": (r"^(?:\d+\.?\s*)?(?:total\s+)?(?:gross\s+)?(?:other\s+indirect\s+)?(?:\(?scope\s*3\)?|scope\s*3\s+(?:ghg\s+)?emissions)(?!\s*(?:category|cat\.?)\s*\d)", "ghg", (1, 5e10), r"intensity|per\s|target|reduction|category\s*\d|cat\.?\s*\d|%"),
    "total_ghg": (r"^(?:\d+\.?\s*)?total\s+(?:gross\s+)?(?:ghg|greenhouse\s+gas|carbon)?\s*emissions", "ghg", (1, 6e10), r"intensity|per\s|target|reduction|%"),
    "energy": (r"^(?:\d+\.?\s*)?(?:total\s+)?energy\s+(?:consum(?:ed|ption)|use)(?:\s+total)?", "energy", (10, 5e12), r"intensity|per\s|renewable|fossil|nuclear|%|electricity|fuel"),
    "water_withdrawal": (r"^(?:\d+\.?\s*)?total\s+(?:volume\s+of\s+)?(?:fresh\s*)?water\s+withdra", "water", (1, 1e12), r"intensity|per\s|%"),
    "water_consumption": (r"^(?:\d+\.?\s*)?total\s+(?:volume\s+of\s+)?water\s+consum", "water", (1, 1e12), r"intensity|per\s|%"),
    "waste_generated": (r"^(?:\d+\.?\s*)?total\s+(?:waste|amount\s+of\s+waste)(?:\s+generated)?\b", "waste", (0.1, 5e10), r"intensity|per\s|%|recycl|divert|hazardous\s+waste\s+generated"),
}
PCT_SPECS = {
    "renewable_share": r"(?:share|percentage|proportion)\s+of\s+renewable\s+(?:energy|electricity)|renewable\s+(?:energy|electricity)\s+(?:share|as\s+a\s+(?:%|percentage)\s+of)",
    "women_workforce": r"(?:women|female)\s+(?:in\s+(?:the\s+|our\s+)?(?:total\s+)?workforce|as\s+a\s+(?:%|percentage)\s+of\s+(?:total\s+)?(?:employees|workforce))|(?:%|percentage|share)\s+of\s+(?:women|female)\s+(?:employees|in\s+(?:the\s+)?workforce)",
    "waste_recycled_pct": r"(?:%|percentage|share)\s+of\s+waste\s+(?:recycled|diverted|recovered)|waste\s+diverted\s+from\s+(?:disposal|landfill)",
}
PCT_EXCLUDE = re.compile(r"\b(?:target|aim|aims|goal|ambition|aspire|commit\w*|by\s+(?:FY\s?)?20[2-5]\d)\b", re.I)


# ── Targets, frameworks, assurance ──────────────────────────────────────────

NZ_RX = re.compile(r"net[- ]zero[^.]{0,120}?\b(?:by|in|before)\s+(?:FY\s?)?(20[3-7]\d)|(20[3-7]\d)\s+net[- ]zero|net[- ]zero\s+(?:emissions\s+)?(?:target\s+)?(?:year\s+)?(?:of\s+)?(20[3-7]\d)|carbon[- ]neutral\w*[^.]{0,80}?\bby\s+(?:FY\s?)?(20[3-7]\d)", re.I | re.S)
INTERIM_RX = re.compile(r"(\d{1,3}(?:\.\d)?)\s?%[^.]{0,120}?(?:reduc|lower|cut|decreas)\w*[^.]{0,120}?\bby\s+(?:FY\s?)?(20[2-4]\d)|(?:reduc|cut|lower)\w*[^.]{0,80}?(\d{1,3}(?:\.\d)?)\s?%[^.]{0,120}?\bby\s+(?:FY\s?)?(20[2-4]\d)", re.I | re.S)
BASE_RX = re.compile(r"(?:compared\s+(?:to|with)|from|against|vs\.?|versus|relative\s+to)\s+(?:a\s+)?(?:FY\s?)?((?:19|20)\d{2})(?:[-/]\d{2})?\s*(?:base(?:line)?|levels?|base[- ]year)?|base[- ]?(?:line|year)\s*(?:of\s+)?(?:FY\s?)?((?:19|20)\d{2})", re.I)
CARBON_PRICE_RX = re.compile(r"internal\s+carbon\s+price[^.]{0,120}?((?:US\$|USD|\$|€|EUR|₹|INR|CHF|£|GBP)\s?\d[\d,\.]*)|((?:US\$|USD|\$|€|EUR|₹|INR|CHF|£|GBP)\s?\d[\d,\.]*)\s*(?:per|/)\s*(?:tonne|t)\s*(?:of\s+)?CO2[^.]{0,80}internal", re.I | re.S)


def find_targets(pages: list[Page]) -> dict:
    out = {"net_zero": None, "interim": []}
    nz = []
    for p in pages:
        if p.is_index or p.is_toc:
            continue
        for m in NZ_RX.finditer(p.text):
            yr = next(g for g in m.groups() if g)
            nz.append((int(yr), p.no, _excerpt(p.text, m.start(), m.end(), 160)))
        for m in INTERIM_RX.finditer(p.text):
            g = m.groups()
            pct, yr = (g[0], g[1]) if g[0] else (g[2], g[3])
            window = p.text[max(0, m.start() - 160): m.end() + 200]
            b = BASE_RX.search(window)
            base = next((x for x in b.groups() if x), None) if b else None
            scope = re.search(r"scope\s*[123](?:\s*(?:,|and|&|\+)\s*(?:scope\s*)?[123])*", window, re.I)
            if 1 <= float(pct) <= 100:
                out["interim"].append({"reduction_pct": float(pct), "target_year": int(yr), "base_year": int(base) if base else None,
                                       "scope": scope.group(0) if scope else None, "page": p.no, "excerpt": _excerpt(p.text, m.start(), m.end(), 160)})
    if nz:
        # most frequently stated year wins; ties → earliest page
        counts = {}
        for y, pg, ex in nz:
            counts.setdefault(y, []).append((pg, ex))
        y = max(counts, key=lambda k: (len(counts[k]), -counts[k][0][0]))
        out["net_zero"] = {"target_year": y, "page": counts[y][0][0], "excerpt": counts[y][0][1], "mentions": len(counts[y]),
                           "other_years_stated": sorted(k for k in counts if k != y)}
    # de-duplicate interim targets
    seen, uniq = set(), []
    for t in sorted(out["interim"], key=lambda t: (t["base_year"] is None, t["page"])):
        k = (t["reduction_pct"], t["target_year"])
        if k not in seen:
            seen.add(k)
            uniq.append(t)
    out["interim"] = uniq[:12]
    cp = None
    for p in pages:
        m = CARBON_PRICE_RX.search(p.text)
        if m:
            cp = {"price": next(g for g in m.groups() if g), "page": p.no, "excerpt": _excerpt(p.text, m.start(), m.end(), 160)}
            break
    out["internal_carbon_price"] = cp
    return out


def find_frameworks(pages: list[Page]) -> list[dict]:
    res = []
    for key, label, pats, pts in FRAMEWORKS:
        hit = find_indicator(pages, pats)
        if hit["status"] == "not_found":
            # framework names in an index page still evidence alignment (an index *is* the alignment artefact)
            continue
        res.append({"framework": key, "label": label, "points": pts, "page": hit["page"], "excerpt": hit.get("excerpt"),
                    "evidence_type": "content" if hit["status"] == "disclosed" else "index"})
    return res


ASSURANCE_LEVEL_RX = [
    ("reasonable", re.compile(r"reasonable\s+assurance", re.I)),
    ("limited", re.compile(r"limited\s+assurance", re.I)),
]


def find_assurance(pages: list[Page]) -> dict:
    out = {"level": None, "providers": [], "standards": [], "page": None, "excerpt": None, "scope_notes": []}
    asr_pages = [p for p in pages if re.search(r"assurance\s+(?:statement|report|engagement)|independent\s+(?:limited\s+|reasonable\s+)?assurance|ISAE\s?3000|ISAE\s?3410|AA1000", p.text, re.I)]
    if not asr_pages:
        return out
    levels = set()
    for p in asr_pages:
        for lv, rx in ASSURANCE_LEVEL_RX:
            m = rx.search(p.text)
            if m:
                levels.add(lv)
                if out["page"] is None or lv == "reasonable":
                    out["page"], out["excerpt"] = p.no, _excerpt(p.text, m.start(), m.end(), 240)
        for name, rx in ASSURANCE_PROVIDERS:
            if re.search(rx, p.text) and name not in out["providers"]:
                # provider must co-occur with assurance language on the same page
                out["providers"].append(name)
        for std in ("ISAE 3000", "ISAE 3410", "AA1000", "ISO 14064", "ISSA 5000"):
            if re.search(std.replace(" ", r"\s?"), p.text) and std not in out["standards"]:
                out["standards"].append(std)
    out["level"] = "reasonable" if "reasonable" in levels and "limited" not in levels else ("mixed (limited and reasonable)" if levels == {"reasonable", "limited"} else ("limited" if "limited" in levels else "unspecified"))
    if out["page"] is None:
        out["page"] = asr_pages[0].no
        m = re.search(r"assurance", asr_pages[0].text, re.I)
        out["excerpt"] = _excerpt(asr_pages[0].text, m.start(), m.end(), 240) if m else None
    out["assurance_pages"] = [p.no for p in asr_pages][:15]
    return out


def find_climate_detail(pages: list[Page]) -> dict:
    hazards = {"flood": r"flood", "heat stress": r"heat\s*(?:wave|stress)|extreme\s+heat", "water stress": r"water\s+(?:stress|scarcity)|drought",
               "cyclone / storm": r"cyclone|hurricane|typhoon|storm", "sea-level rise": r"sea[- ]level", "wildfire": r"wildfire|forest\s+fire"}
    drivers = {"carbon pricing": r"carbon\s+(?:pric|tax)|emissions?\s+trading|\bETS\b|CBAM", "policy / regulation": r"(?:climate|carbon|emissions?)\s+(?:policy|regulation|legislation)",
               "technology": r"technolog\w+\s+(?:risk|shift|change)|low[- ]carbon\s+technolog", "market / demand": r"(?:market|demand|customer)\s+(?:shift|preference|risk)",
               "reputation": r"reputation(?:al)?\s+risk", "stranded assets": r"stranded\s+assets?", "litigation": r"(?:climate\s+)?litigation"}
    scen = {"NGFS": r"\bNGFS\b", "IEA": r"\bIEA\b", "IPCC RCP/SSP": r"\bRCP\s?\d|\bSSP\s?\d", "1.5°C": r"1\.5\s?°\s?C", "2°C / well-below 2°C": r"(?:well[- ]below\s+)?2\s?°\s?C", "≥3°C / hot house": r"[34]\s?°\s?C|hot\s+house|current\s+policies"}
    risk_pages = [p for p in pages if not (p.is_index or p.is_toc) and re.search(r"climate|physical\s+risk|transition\s+risk", p.text, re.I)]
    blob = "\n".join(p.text for p in risk_pages)
    pick = lambda d: [k for k, rx in d.items() if re.search(rx + r"", blob, re.I)]
    return {"hazards_identified": [k for k, rx in hazards.items() if re.search(r"(?:" + rx + r")[^.]{0,80}(?:risk|exposure|impact|event)|(?:physical|acute|chronic)[^.]{0,120}(?:" + rx + ")", blob, re.I)],
            "transition_drivers": pick(drivers), "scenarios_referenced": pick(scen)}


def find_sector_module(pages: list[Page], sector: str) -> list[dict]:
    res = []
    for key, label, pats in SECTOR_MODULES.get(sector, []):
        h = find_indicator(pages, pats)
        res.append({"key": key, "label": label, "status": h["status"], "page": h["page"], "excerpt": h.get("excerpt")})
    return res


# ── Orchestration ───────────────────────────────────────────────────────────


def report_target_year(src: dict) -> int:
    return int(src["period_end"][:4])


def process(src: dict, pdf: Path) -> dict:
    pages, meta = load_pages(pdf)
    write_text(src["id"], pages, meta)
    ty = report_target_year(src)
    indicators = {}
    for d in IND:
        if d["kind"] == "derived":
            continue
        indicators[d["key"]] = find_indicator(pages, d["patterns"], d.get("units"))
    values = {}
    for k, (lab, kind, rng, excl) in VALUE_SPECS.items():
        v = extract_value(pages, lab, kind, ty, rng, excl)
        if v:
            values[k] = {**v, "metric": k, "method": "table-row extraction (word coordinates, year-column alignment)"}
    for k, lab in PCT_SPECS.items():
        v = extract_percentage(pages, lab)
        if v:
            values[k] = {**v, "metric": k, "method": "percentage adjacent to label"}
    return {
        "id": src["id"], "meta": meta, "target_year": ty,
        "indicators": indicators, "values": values,
        "targets": find_targets(pages), "frameworks": find_frameworks(pages),
        "assurance": find_assurance(pages), "climate_detail": find_climate_detail(pages),
        "sector_module": find_sector_module(pages, src["sector"]),
        "index_pages": [p.no for p in pages if p.is_index], "engine_version": config.ENGINE_VERSION,
        "median_numeric_density": round(statistics.median([p.numeric_density for p in pages]) if pages else 0, 4),
    }
