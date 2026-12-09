"""Report acquisition.

Downloads each report in sources.json from its official (company or stock
exchange) URL, and records full provenance. Rules enforced here:

* robots.txt of the hosting domain is honoured;
* one request every REQUEST_DELAY_S seconds; no retries against a refusal;
* no cookies, sessions, challenge solving or browser impersonation;
* a response that is not a PDF (e.g. a bot-challenge page) is rejected, the
  report is recorded as ``pending`` with the reason, never forced;
* the stored PDF is byte-for-byte what the publisher served (sha256 recorded);
* identity check: the company's name tokens must appear in the first pages.

Usage:  python -m sri.fetch [--only id1,id2] [--refetch]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path

import fitz  # PyMuPDF

from . import config

MANIFEST = config.AUDIT / "download_manifest.json"

_robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_sources() -> list[dict]:
    return json.loads(config.SOURCES_FILE.read_text())


def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text())
    return {}


def save_manifest(m: dict) -> None:
    MANIFEST.write_text(json.dumps(m, indent=2, ensure_ascii=False))


def robots_allows(url: str) -> bool:
    p = urllib.parse.urlparse(url)
    host = f"{p.scheme}://{p.netloc}"
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(host + "/robots.txt")
        try:
            req = urllib.request.Request(host + "/robots.txt", headers={"User-Agent": config.USER_AGENT})
            with urllib.request.urlopen(req, timeout=20) as r:
                rp.parse(r.read().decode("utf-8", "replace").splitlines())
            _robots[host] = rp
        except Exception:
            _robots[host] = None  # no readable robots.txt: allowed by convention
    rp = _robots[host]
    return True if rp is None else rp.can_fetch(config.USER_AGENT, url)


def sector_folder(sector: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", sector).strip("_")


def target_path(src: dict) -> Path:
    fname = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{src['id']}_{src['fy_label']}_{src['report_type']}.pdf")
    return config.ORIGINALS / sector_folder(src["sector"]) / src["id"] / fname


def identity_check(pdf: Path, src: dict) -> dict:
    doc = fitz.open(pdf)
    n = doc.page_count
    head = " ".join(doc[i].get_text() for i in range(min(n, 12)))
    doc.close()
    low = re.sub(r"\s+", " ", head.lower())
    tokens = [t.lower() for t in src.get("identity_tokens") or [src["company"].split()[0]]]
    found = [t for t in tokens if t in low]
    years = sorted(set(re.findall(r"20(?:2[2-6])", head)))
    # Document-type check: must read as a sustainability / annual / integrated disclosure,
    # not e.g. a quarterly results release that happens to name the company.
    front = re.sub(r"\s+", " ", " ".join(head.split()[:400]).lower())
    is_quarterly = bool(re.search(r"\b(?:first|second|third|fourth)\s+quarter\b.{0,40}(?:results|financial statements)|quarterly\s+report", front))
    type_ok = bool(re.search(r"sustainab|esg|annual report|integrated report|responsib|climate|impact|non-financial|brsr|databook|transition plan|difference", low)) and not is_quarterly
    found = found if type_ok else []
    return {"pages": n, "identity_tokens_found": found, "identity_ok": bool(found), "document_type_ok": type_ok,
            "years_seen_in_front_pages": years, "text_layer_chars_front": len(head.strip())}


def fetch_one(src: dict, manifest: dict, refetch: bool = False) -> dict:
    rec = manifest.get(src["id"], {})
    dest = target_path(src)
    if dest.exists() and not refetch and rec.get("status") == "downloaded":
        return rec
    url = src.get("url")
    base = {"id": src["id"], "company": src["company"], "url": url, "attempted_at": _now()}
    if not url:
        return {**base, "status": "pending", "reason": "No official direct PDF URL located"}
    if not robots_allows(url):
        return {**base, "status": "pending", "reason": "robots.txt disallows automated retrieval of this URL"}
    req = urllib.request.Request(url, headers={"User-Agent": config.USER_AGENT, "Accept": "application/pdf,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            ctype = r.headers.get("Content-Type", "")
            data = r.read()
            final_url = r.geturl()
    except Exception as e:  # HTTP refusal, timeout, TLS failure — recorded, not retried
        return {**base, "status": "pending", "reason": f"Retrieval refused or failed: {type(e).__name__}: {str(e)[:160]}"}
    finally:
        time.sleep(config.REQUEST_DELAY_S)
    if not data.startswith(b"%PDF"):
        return {**base, "status": "pending", "reason": f"Source did not return a PDF (content-type {ctype or 'unknown'}); likely an access-controlled or HTML page"}
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    ident = identity_check(dest, src)
    status = "downloaded" if ident["identity_ok"] else "rejected_identity"
    if status != "downloaded":
        dest.unlink()
    return {**base, "status": status, "final_url": final_url, "content_type": ctype,
            "size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "stored_as": str(dest.relative_to(config.REPO_ROOT)) if status == "downloaded" else None,
            "downloaded_at": _now(), **ident}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--refetch", action="store_true")
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None
    manifest = load_manifest()
    for src in load_sources():
        if only and src["id"] not in only:
            continue
        old = manifest.get(src["id"], {})
        rec = fetch_one(src, manifest, a.refetch)
        for keep in ("companions", "rejected", "earlier_attempts"):
            if old.get(keep):
                rec[keep] = old[keep]
        if old.get("status") == "pending" and rec is not old:
            rec.setdefault("earlier_attempts", []).append({k: old.get(k) for k in ("url", "attempted_at", "reason")})
        manifest[src["id"]] = rec
        save_manifest(manifest)
        extra = f"{rec.get('pages','')}p {rec.get('size_bytes',0)//1024}KB tokens={rec.get('identity_tokens_found')} yrs={rec.get('years_seen_in_front_pages')}" if rec["status"] == "downloaded" else rec.get("reason", "")
        print(f"{src['id']:<28} {rec['status']:<18} {extra}", flush=True)


if __name__ == "__main__":
    main()
