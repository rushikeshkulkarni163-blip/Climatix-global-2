"""Analyst review helper: show table rows matching a pattern, with the header rows above.

python -m sri.review_tool <company_id> "<row regex>" [pages e.g. 40-60] [max]
"""
from __future__ import annotations

import json
import re
import sys

from . import config
from .extract import load_pages


def rows(cid: str, rx: str, pages: str | None = None, mx: int = 8) -> None:
    man = json.loads((config.AUDIT / "download_manifest.json").read_text())
    pp, _ = load_pages(config.REPO_ROOT / man[cid]["stored_as"])
    lo, hi = (int(x) for x in pages.split("-")) if pages else (1, 10 ** 6)
    r = re.compile(rx, re.I)
    n = 0
    for p in pp:
        if not lo <= p.no <= hi:
            continue
        for i, row in enumerate(p.rows):
            if r.search(row.text) and len(re.findall(r"\d[\d,\.]{2,}", row.text)) >= 2:
                hdr = " / ".join(p.rows[k].text[:70] for k in range(max(0, i - 2), i))
                print(f"p{p.no}{' [IDX]' if p.is_index else ''}: {row.text[:170]}   <<hdr: {hdr[:150]}")
                n += 1
                if n >= mx:
                    return


if __name__ == "__main__":
    a = sys.argv[1:]
    rows(a[0], a[1], a[2] if len(a) > 2 and a[2] != "-" else None, int(a[3]) if len(a) > 3 else 8)
