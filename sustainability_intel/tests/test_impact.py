"""Impact layer tests — verification, impact-driven scoring rules, benchmarking and labelling.

Run after `python -m sri.intel.build`.
"""
import copy
import json
import os
from pathlib import Path

os.environ["SRI_AUTH_MODE"] = "none"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from sri import config  # noqa: E402
from sri.api import app  # noqa: E402
from sri.intel import benchmark, cis, impact  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EXPORT = ROOT / "terminal-intel-data.json"
COMPANIES = config.REPO_ROOT / "13_Intelligence_OS" / "companies"
pytestmark = pytest.mark.skipif(not (EXPORT.exists() and COMPANIES.exists()), reason="intelligence layer not built")
client = TestClient(app)
KINDS = {"reported", "calculated", "modelled", "sensitivity", "external"}


@pytest.fixture(scope="module")
def data():
    return json.loads(EXPORT.read_text())


def full(cid):
    return json.loads((COMPANIES / f"{cid}.json").read_text())


def rescore(r, mutate=None):
    p = copy.deepcopy(r["profile"])
    orb, pr, at = copy.deepcopy(r["orbit"]), copy.deepcopy(r["prism"]), copy.deepcopy(r["atlas"])
    if mutate:
        mutate(p, orb, pr, at)
    return cis.compute(p, orb, r["vector"], pr, at, r["impact"], r["impact"]["benchmark"])


# ── Verification ────────────────────────────────────────────────────────────

class _Row:
    def __init__(self, t):
        self.text = t


class _Page:
    def __init__(self, rows):
        self.rows = [_Row(t) for t in rows]


def test_verbatim_check_accepts_and_rejects():
    pages = {5: _Page(["Total energy consumed (A+B+C+D+E+F) 3,57,164.77 3,19,950.56"])}
    assert impact._match(pages, "x", "energy", 5, r"Total energy consumed \(A\+B", ["3,57,164.77", "3,19,950.56"])
    with pytest.raises(SystemExit):
        impact._match(pages, "x", "energy", 5, r"Total energy consumed \(A\+B", ["3,57,164.78"])
    with pytest.raises(SystemExit):  # prior-year value must be on the same row
        impact._match(pages, "x", "energy", 5, r"Total energy consumed \(A\+B", ["3,57,164.77", "9,99,999"])
    with pytest.raises(SystemExit):  # wrong page
        impact._match(pages, "x", "energy", 6, r"Total energy consumed", ["3,57,164.77"])


def test_every_review_entry_has_provenance():
    rv = impact.review()
    for cid, entries in rv.items():
        if cid.startswith("_"):
            continue
        for k, e in entries.items():
            assert k in rv["_metrics"], f"{cid}.{k} is not a declared metric"
            for part in e.get("parts") or [e]:
                assert isinstance(part["p"], int) and part["row"] and part["v"]
            assert e["scale"] > 0 and 2015 <= e["year"] <= 2027 and e.get("note")


def test_reported_metrics_carry_page_and_series(data):
    n = 0
    for c in data["companies"].values():
        for k, m in c["impact"]["metrics"].items():
            n += 1
            assert m["page"] and m["reported"] and m["kind"] in ("reported", "calculated")
            assert str(m["year"]) in m["series"] and m["series"][str(m["year"])] == pytest.approx(m["value"])
    assert n == data["meta"]["totals"]["impact_metrics"] >= 120


def test_cagr_by_hand():
    t = impact.cagr({"2023": 100.0, "2025": 121.0})
    assert t["annual_pct"] == pytest.approx(10.0) and t["total_pct"] == pytest.approx(21.0) and t["yoy_pct"] is None
    assert impact.cagr({"2025": 1.0}) is None


def test_tata_steel_energy_cross_checks_reported_intensity(data):
    c = data["companies"]["tata-steel"]["impact"]
    assert c["calc"]["energy_int_activity"]["value"] == pytest.approx(c["metrics"]["kpi_energy_intensity"]["value"], abs=0.02)


# ── Scoring rules ────────────────────────────────────────────────────────────

def test_disclosure_quality_has_zero_effect():
    r = full("tata-power")
    base = rescore(r)["score"]
    for v in (0, 100):
        assert rescore(r, lambda p, *_: p["sri"].__setitem__("overall", v))["score"] == base


def test_high_emitter_not_rewarded_for_an_attractive_report():
    """Max out every disclosure-derived input for a cement and a coal-power company: the score must stay low."""
    def perfect(p, orb, pr, at):
        for k in p["ind"]:
            p["ind"][k]["points"] = 1.0
        p["sri"]["overall"] = 100
        p["sri"]["dimensions"]["assurance"] = {"score": 100}
        orb["transition"]["preparedness"] = 100
        pr["scores"]["narrative_credibility"] = 100
        at["preparedness"] = 100
        at["transparency"] = 100
    for cid in ("ultratech-cement", "ntpc"):
        r = full(cid)
        s0, s1 = rescore(r)["score"], rescore(r, perfect)["score"]
        assert s1 is not None and s1 < 50, f"{cid}: perfect reporting lifted the score to {s1}"
        assert s1 - s0 <= 15


def test_readiness_is_capped_and_never_rates_alone(data):
    for c in data["companies"].values():
        dims = {d["key"]: d for d in c["cis"]["dimensions"]}
        for k in ("transition", "value_chain"):  # cis-2.1: capped against the performance weight that is actually rated
            ind = dims[k]["indicators"]
            perf = sum(x["weight"] for x in ind if x["performance"] and x["value"] is not None)
            prep = sum(x["weight"] for x in ind if x.get("capped") and x["value"] is not None)
            assert prep <= cis.READINESS_CAP / (1 - cis.READINESS_CAP) * perf + 1e-3, f"{c['id']}.{k}: preparedness exceeds the cap"
        assert all(x["weight"] == 0 for x in dims["value_chain"]["indicators"] if x["key"] == "s3_transp"), "Scope 3 transparency must carry no weight"
        for k in cis.PERF_REQUIRED:
            d = dims[k]
            if d["rated"]:
                assert any(x["performance"] and x["value"] is not None for x in d["indicators"]), f"{c['id']}.{k} rated without performance data"


def test_missing_is_never_zero_and_benchmark_limits_are_flagged(data):
    for c in data["companies"].values():
        for d in c["cis"]["dimensions"]:
            for x in d["indicators"]:
                if x["value"] is None:
                    assert x["basis"]
                if x.get("na"):
                    assert "benchmark limitation" in x["basis"]


def test_financial_sector_withheld_with_reason(data):
    for c in data["companies"].values():
        if c["financial_sector"]:
            assert not c["cis"]["rated"] and "financed" in c["cis"]["not_rated_reason"].lower()


# ── Benchmarking ─────────────────────────────────────────────────────────────

def test_benchmark_adequacy(data):
    for c in data["companies"].values():
        for k, b in c["impact"]["benchmark"].items():
            assert b["adequacy"] == benchmark.adequacy(b["n"])
            if b["n"] < benchmark.PROVISIONAL:
                assert b["percentile"] is None and b["median"] is None
            assert len(b["peers"]) == b["n"]
            if b.get("external"):
                assert b["external"]["value"] not in [q["value"] for q in b["peers"] if q["id"] != c["id"]] or b["n"] == 1


def test_external_refs_are_dated_and_cited():
    for s in impact.models()["sectors"].values():
        for r in s["external_refs"]:
            assert r["url"].startswith("https://") and r["source"] and r["year"] and r["retrieved"] and r["note"]


def test_categories(data):
    for c in data["companies"].values():
        cat = c["impact"]["category"]
        if cat["relative"]:
            assert c["cis"]["rated"] and cat["peers_rated"] >= benchmark.PROVISIONAL
            assert cat["provisional"] == (cat["peers_rated"] < benchmark.FULL)
            if cat["relative"] == "Industry Leader":
                assert c["cis"]["score"] >= benchmark.LEADER_FLOOR
        if cat["category"] == "High Impact / High Exposure":
            assert cat["high_impact_high_exposure"]


# ── Labelling ────────────────────────────────────────────────────────────────

def test_every_number_is_labelled_by_kind(data):
    for c in data["companies"].values():
        im = c["impact"]
        for pw in im["pathways"]:
            assert pw["frameworks"]
            for st in pw["steps"]:
                assert st["kind"] in KINDS and st["text"]
        for it in im["financial"]["items"]:
            assert it["kind"] in ("modelled", "sensitivity")
        for v in im["calc"].values():
            assert v["kind"] in ("calculated", "reported") and v["basis"]
        if im["target_pace"]:
            assert "not analyst-verified" in im["target_pace"]["caveat"]


def test_no_realised_loss_language(data):
    banned = ("will lose", "loss of us$", "realised loss", "impairment of", "credit loss of")
    blob = json.dumps([c["impact"]["pathways"] for c in data["companies"].values()]).lower()
    assert not any(b in blob for b in banned)


# ── API ──────────────────────────────────────────────────────────────────────

def test_api_impact_and_benchmarks(data):
    r = client.get("/api/v1/intel/impact/tata-steel")
    assert r.status_code == 200
    j = r.json()
    assert j["score"]["methodology_version"] == cis.VERSION and j["impact"]["pathways"] and j["metrics_table"]
    b = client.get("/api/v1/intel/benchmarks", params={"sector": "power"}).json()
    assert b["metrics"] and all(m["sector"] == "power" for m in b["metrics"])
    assert client.get("/api/v1/intel/benchmarks", params={"sector": "nope"}).status_code == 404
    assert len(client.get("/api/v1/intel/sector-models").json()["sectors"]) == 20


def test_product_use_phase_is_measured_for_mahindra(data):
    """Automotive: the product use phase (Scope 3 cat. 11) is verified and drives value-chain performance on a matched boundary."""
    c = data["companies"]["mahindra"]
    m, k = c["impact"]["metrics"], c["impact"]["calc"]
    assert m["scope3_cat11"]["value"] == 112531320 and m["scope3_cat11"]["page"] == 262
    assert c["ghg"]["scope3"]["value"] == 123705567 and c["ghg"]["scope2_market"]["value"] == 241210
    assert c["fin"]["revenue"]["basis"].startswith("standalone")  # same M&M Ltd. boundary as the GHG figures
    assert k["use_phase_share"]["value"] == pytest.approx(90.97, abs=0.05)
    assert k["use_phase_vs_ops"]["value"] > 300
    vc = {x["key"]: x for x in next(d for d in c["cis"]["dimensions"] if d["key"] == "value_chain")["indicators"]}
    assert vc["s3_abs"]["value"] is not None and vc["s3_abs"]["value"] < 20
    assert any(p["key"] == "products" for p in c["impact"]["pathways"])
