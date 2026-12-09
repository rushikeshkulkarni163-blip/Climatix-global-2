"""Run the extraction engine over every downloaded report (process pool; PyMuPDF is not thread-safe).

Usage: python -m sri.run_extract [--only id1,id2] [--workers 6]
Output: 04_ESG_Disclosure_Data/raw/<id>.json
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from . import config
from .extract import process
from .fetch import load_manifest, load_sources

RAW = config.DISCLOSURES / "raw"


def _one(src: dict, stored_as: str) -> tuple[str, float, str]:
    t = time.time()
    res = process(src, config.REPO_ROOT / stored_as)
    (RAW / f"{src['id']}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    return src["id"], time.time() - t, f"{res['meta']['page_count']}p values={sorted(res['values'])}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    man = load_manifest()
    only = set(a.only.split(",")) if a.only else None
    jobs = [(s, man[s["id"]]["stored_as"]) for s in load_sources()
            if man.get(s["id"], {}).get("status") == "downloaded" and (not only or s["id"] in only)]
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(_one, s, p) for s, p in jobs]
        for f in as_completed(futs):
            try:
                i, dt, info = f.result()
                print(f"{i:<24} {dt:6.1f}s {info}", flush=True)
            except Exception as e:  # surface, don't hide
                print("FAILED", repr(e), flush=True)


if __name__ == "__main__":
    main()
