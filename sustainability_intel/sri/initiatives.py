"""Key sustainability projects and initiatives, as stated by the company in its report.

Selection logic (deterministic, no generation):
  a sentence qualifies when it names an initiative category (renewables, efficiency, low-carbon
  technology, circularity, water, nature, supply chain, sustainable finance, community), contains
  an action verb, and states a concrete quantity (MW, tonnes, tCO2e, %, ₹/US$ amount, kL, hectares…).
  Status is "delivered" for completed actions and "planned" for commitments and future-tense statements.
  Ranking prefers delivered, quantified, specific statements; at most two per category.

Output is quoted from the report with its page. It is company-reported and NOT verified by Climactix.
"""
from __future__ import annotations

import json
import re

from . import config

CATS = [
    ("Renewable energy", r"\b(?:solar|wind|renewable|hydro(?:power)?|rooftop|green (?:power|electricity|energy)|PPA|captive (?:solar|power))\b"),
    ("Energy efficiency", r"\b(?:energy efficien\w*|energy sav\w*|waste heat recovery|WHRS|(?-i:LED)s?|retrofit\w*|energy conservation)\b"),
    ("Circularity & waste", r"\b(?:recycl\w*|circular\w*|zero waste|waste|e-waste|reuse|re-use|refurbish\w*|plastics?|packaging)\b"),
    ("Low-carbon technology", r"\b(?:green hydrogen|hydrogen|electroly[sz]ers?|CCUS|carbon capture|electric vehicles?|EVs?|(?-i:SAF)|sustainable aviation fuel|bio-?fuels?|biogas|methanol|ammonia|e-fuels?|heat pumps?|battery electric)\b"),
    ("Water stewardship", r"\b(?:water (?:recycl\w*|harvest\w*|positive|neutral|sav\w*|conservation|replenish\w*)|rainwater|zero liquid discharge|ZLD|desalination)\b"),
    ("Nature & biodiversity", r"\b(?:biodiversity|afforestation|reforestation|trees? planted|plantation|mangrove|restoration|hectares|habitat)\b"),
    ("Supply chain", r"\b(?:suppliers?|supply chain|sourcing|procurement|smallholders?|farmers?)\b"),
    ("Sustainable finance", r"\b(?:green bonds?|green loans?|sustainability-linked|sustainable finance|green deposits?|climate finance|transition finance)\b"),
    ("Community & people", r"\b(?:communit\w+|beneficiar\w+|livelihood\w*|CSR|skill\w*|health camps?|education)\b"),
]
QTY = re.compile(r"\d[\d,\.]*\s?(?:MW[hp]?|GW[hp]?|kW[hp]?|TWh|tonnes?|tons?|t\b|tCO2e?|tCO₂e?|MT\b|Mt\b|kt\b|kL|KL|ML|m3|m³|%|crore|cr\b|lakh|million|mn|billion|bn|hectares?|ha\b|acres?|trees|saplings|vehicles|buses|chargers|sites|plants|villages|beneficiaries|farmers)"
                 r"|(?:₹|INR|Rs\.?|US\$|USD|\$|€|EUR|£|CHF)\s?\d[\d,\.]*", re.I)
DONE = re.compile(r"\b(?:commissioned|installed|launched|completed|achieved|implemented|deployed|inaugurated|introduced|added|set up|built|signed|operationali[sz]ed|reduced|avoided|recycled|planted|restored|diverted|saved|sourced|issued|raised|invested|replenished|reached|trained|benefit(?:ed|ted)|enabled)\b", re.I)
PLAN = re.compile(r"\b(?:will|plans? to|planned|aims? to|target(?:s|ing|ed)? to|committed to|intends? to|by (?:FY\s?)?20(?:2[6-9]|[3-5]\d)|under construction|under development|pipeline|upcoming|to be commissioned)\b", re.I)
JUNK = re.compile(r"(?:GRI|ESRS|SASB)\s?\d|\bpage\b|\bp\.\s?\d|cautionary|forward-looking|https?://|www\.", re.I)


def _sentences(text: str) -> list[str]:
    t = re.sub(r"-\n(\w)", r"\1", text)
    t = re.sub(r"\s*\n\s*", " ", t)
    t = re.sub(r"\s{2,}", " ", t)
    return re.split(r"(?<=[a-z0-9\)%][.!?])\s+(?=[A-Z₹$€])", t)


def extract(company_id: str, limit: int = 8) -> list[dict]:
    p = config.TEXT / company_id / "pages.jsonl"
    if not p.exists():
        return []
    cands, seen = [], set()
    for line in p.open():
        pg = json.loads(line)
        if pg.get("is_index") or pg.get("is_toc"):
            continue
        for s in _sentences(pg["text"]):
            s = s.strip(" •–-·")
            words = s.split()
            if not (60 <= len(s) <= 300 and len(words) >= 10) or JUNK.search(s):
                continue
            letters = sum(ch.isalpha() for ch in s)
            if letters / len(s) < 0.6 or sum(ch.isdigit() for ch in s) / len(s) > 0.15:
                continue
            cat = next((n for n, rx in CATS if re.search(rx, s, re.I)), None)
            qty = QTY.findall(s)
            if not cat or not qty:
                continue
            done, plan = bool(DONE.search(s)), bool(PLAN.search(s))
            if not (done or plan):
                continue
            key = re.sub(r"\W+", "", s.lower())[:70]
            nums = cat + "|" + " ".join(sorted(set(re.findall(r"\d[\d,\.]*\d|\d", s))))   # same fact restated elsewhere
            lead = cat + "|" + QTY.search(s).group(0).lower().replace(" ", "")          # same headline quantity
            if key in seen or nums in seen or lead in seen:
                continue
            seen.update((key, nums, lead))
            status = "planned" if plan and not (done and not re.search(r"\bwill\b", s, re.I)) else "delivered"
            score = 2 * min(len(qty), 3) + (3 if status == "delivered" else 1) + (1 if re.search(r"\b(?:FY\s?)?20(?:2[3-6])\b", s) else 0) - (2 if s.count(",") > 6 else 0)
            cands.append({"text": s if s.endswith((".", "!", "?")) else s + ".", "page": pg["page"], "category": cat, "status": status, "_s": score})
    cands.sort(key=lambda c: (-c["_s"], c["page"]))
    out, per = [], {}
    for c in cands:
        if per.get(c["category"], 0) >= 2:
            continue
        per[c["category"]] = per.get(c["category"], 0) + 1
        c.pop("_s")
        out.append(c)
        if len(out) >= limit:
            break
    return sorted(out, key=lambda c: (c["status"] != "delivered", c["category"]))
