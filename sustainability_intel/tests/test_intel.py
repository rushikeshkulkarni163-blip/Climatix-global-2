"""Climate Intelligence OS — integrity, model and API tests.

Run after `python -m sri.build` and `python -m sri.intel.build`.
"""
import json
import os
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path

os.environ["SRI_AUTH_MODE"] = "none"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from sri import config  # noqa: E402
from sri.api import app  # noqa: E402
from sri.intel import cis, reference, vector  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EXPORT = ROOT / "terminal-intel-data.json"
HOME = os.path.expanduser("~")
built = config.DB_PATH.exists() and EXPORT.exists()
pytestmark = pytest.mark.skipif(not built, reason="intelligence layer not built")
client = TestClient(app)


@pytest.fixture(scope="module")
def db():
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    yield c
    c.close()


@pytest.fixture(scope="module")
def data():
    return json.loads(EXPORT.read_text())


# ── Data integrity ──────────────────────────────────────────────────────────

def test_every_financial_figure_is_verified_with_page(db):
    rows = db.execute("SELECT * FROM financial_metrics").fetchall()
    review = json.loads((Path(__file__).resolve().parents[1] / "sri/review/financials_verified.json").read_text())
    expected = sum(len(v) for k, v in review.items() if not k.startswith("_"))
    assert len(rows) == expected, "every reviewed figure must be applied (and nothing else)"
    for r in rows:
        assert r["verification_status"] == "analyst_verified"
        assert r["page"] and r["value_as_reported"] and r["row_text"]
        assert r["value_as_reported"] in r["row_text"].replace(" ", " ") or r["value_as_reported"].replace(",", "") in r["row_text"].replace(",", "")
        if r["currency"] != "%":
            assert r["value_usd"] and r["usd_per_unit"] and r["fiscal_year"]


def test_usd_conversion_matches_fx(db):
    for r in db.execute("SELECT value, value_usd, usd_per_unit, currency FROM financial_metrics WHERE currency != '%'"):
        assert r["value_usd"] == pytest.approx(r["value"] * r["usd_per_unit"], rel=1e-9)
        if r["currency"] == "USD":
            assert r["usd_per_unit"] == 1.0


def test_no_paths_or_third_party_index_in_export():
    body = EXPORT.read_text()
    assert HOME not in body and "/Desktop/" not in body and "stored_as" not in body
    assert "sustainabilityreports" not in body.lower(), "the discovery index must not be named in public exports"


def test_missing_data_is_never_zero(data):
    for c in data["companies"].values():
        inp = c["vector"]["inputs"]
        if not inp["ready"]:
            assert c["vector"]["status"] == "not_available"
            assert c["orbit"]["transition"]["components"]["intensity_t_per_usd_m"] is None
        for d in c["cis"]["dimensions"]:
            for i in d["indicators"]:
                if i["value"] is None:
                    assert i["basis"], "a missing indicator must say why"
        if c["atlas"]["scope3"]["status"] != "verified":
            assert c["atlas"]["scope3"]["value"] is None


def test_no_supplier_relationships_invented(data):
    for c in data["companies"].values():
        assert c["atlas"]["named_suppliers"] == []


def test_signal_is_dated_and_historical(data):
    for c in data["companies"].values():
        for a in c["signal"]["alerts"]:
            assert a["historical"] is True and a["dated"].startswith("Report ")
        for r in c["signal"]["regulatory"]:
            assert r["source"].startswith("https://")
        assert c["signal"]["events"]["status"] == "not_connected"


def test_demo_portfolio_is_labelled(data):
    assert "Demonstration portfolio" in data["portfolio"]["note"] and "Not real holdings" in data["portfolio"]["note"]
    assert all(h["id"] in data["companies"] for h in data["portfolio"]["holdings"])


# ── Models ──────────────────────────────────────────────────────────────────

def test_vector_formula_by_hand():
    scn = {"id": "t", "prices": [100, 100, 100, 100, 100, 100]}
    years = [2026, 2030, 2035, 2040, 2045, 2050]
    inp = {"ready": True, "s1": 1_000_000.0, "s2": 500_000.0, "s12": 1_500_000.0, "combined_only": False, "ghg_fy": 2025, "net_zero": 2045,
           "revenue_usd": 1e9, "ebitda_usd": 3e8}
    p = {"coverage_pct": 100, "pass_through_pct": 0, "include_scope2": True, "emissions_path": "flat", "discount_rate_pct": 0, "horizon_end": 2050}
    r = vector.run(inp, scn, years, p)
    s = r["snapshots"]["2030"]
    assert s["cost_usd"] == pytest.approx(1.5e8) and s["direct_usd"] == pytest.approx(1e8) and s["indirect_usd"] == pytest.approx(5e7)
    assert s["pct_ebitda"] == pytest.approx(50.0) and s["pct_revenue"] == pytest.approx(15.0)
    assert r["cvar_pct_ebitda"] == pytest.approx(50.0)  # flat costs and flat EBITDA, no discounting
    half = vector.run(inp, scn, years, {**p, "pass_through_pct": 50})
    assert half["snapshots"]["2030"]["cost_usd"] == pytest.approx(7.5e7)
    commit = vector.run(inp, scn, years, {**p, "emissions_path": "commitment"})
    assert commit["snapshots"]["2030"]["cost_usd"] == pytest.approx(1.5e8 * (1 - 5 / 20))
    assert commit["snapshots"]["2050"]["cost_usd"] == 0


def test_vector_refuses_without_verified_emissions():
    assert vector.run({"ready": False}, {"id": "x", "prices": [1] * 6}, [2026, 2030, 2035, 2040, 2045, 2050], {}) is None


def test_price_path_interpolates():
    pp = vector.price_path({"prices": [10, 50, 100, 150, 200, 250]}, [2026, 2030, 2035, 2040, 2045, 2050])
    assert pp[2026] == 10 and pp[2028] == pytest.approx(30) and pp[2050] == 250


def test_cis_rules(data):
    assert sum(w for _, _, w in cis.DIMENSIONS) == pytest.approx(1.0)
    rated = 0
    for c in data["companies"].values():
        s = c["cis"]
        assert sum(s["weights"].values()) == pytest.approx(1.0)
        dims = {d["key"]: d for d in s["dimensions"]}
        if s["rated"]:
            rated += 1
            assert 1 <= s["score"] <= 100 and s["grade"]
            assert s["rated_weight_pct"] >= 70
            assert dims["env"]["rated"], "the score needs Environmental Performance"
            assert dims["efficiency"]["rated"] or dims["transition"]["rated"]
        else:
            assert s["score"] is None and s["not_rated_reason"]
        if c["financial_sector"]:
            assert not s["rated"], "banks/insurers: no verifiable financed-emissions intensity in the repository"
        assert s["confidence_band"] in ("High", "Medium", "Low")
    assert rated == data["meta"]["totals"]["cis_rated"]


def test_disclosure_is_a_minor_input():
    assert "disclosure" not in dict((k, w) for k, _, w in cis.DIMENSIONS), "disclosure quality is a supporting measure with zero weight"


def test_prism_missing_is_not_greenwashing(data):
    for c in data["companies"].values():
        P = c["prism"]
        made = [x for x in P["claims"] if x["risk"] is not None]
        for x in P["claims"]:
            if x["status"] in ("not_disclosed", "not_applicable"):
                assert x["risk"] is None
        assert P["claims_made"] == len(made)
        if made:
            gw = 100 * sum(x["weight"] * x["risk"] for x in made) / sum(x["weight"] for x in made)
            assert P["scores"]["greenwashing_risk"] == pytest.approx(round(gw, 1))


def test_orbit_preparedness_cap(data):
    for c in data["companies"].values():
        for k in ("physical", "transition"):
            e = c["orbit"][k]
            assert e["risk"] >= e["exposure"] * 0.6 - 0.11, "preparedness may reduce risk by at most 40%"
            assert e["risk"] <= e["exposure"] + 0.11


def test_physical_risk_is_never_high_confidence(data):
    assert all(c["orbit"]["physical"]["confidence"] == "Low" for c in data["companies"].values())


# ── JavaScript / Python parity (VECTOR in the browser) ─────────────────────

@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_vector_matches_python(data):
    script = r"""
      const fs = require('fs'), vm = require('vm');
      const ctx = { window: {}, fetch: null, console };
      vm.createContext(ctx);
      vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx);
      const M = ctx.window.CXOS, d = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
      const a = d.meta.assumptions, out = {};
      for (const id in d.companies) {
        const c = d.companies[id];
        const p = Object.assign({}, a.defaults);
        out[id] = {};
        for (const s of a.scenarios) { const r = M.run(c.vector.inputs, s, a.years, p); out[id][s.id] = r ? { cost_2030: r.at[2030].cost_usd, cvar: r.cvar_pct_ebitda } : null; }
      }
      console.log(JSON.stringify(out));
    """
    res = subprocess.run(["node", "-e", script, str(ROOT / "terminal-os-model.js"), str(EXPORT)], capture_output=True, text=True, check=True)
    js = json.loads(res.stdout)
    n = 0
    for cid, c in data["companies"].items():
        for sid, py in c["vector"]["check"].items():
            if py is None:
                assert js[cid][sid] is None
                continue
            n += 1
            assert js[cid][sid]["cost_2030"] == pytest.approx(py["cost_2030"], rel=1e-9)
            if py["cvar"] is None:
                assert js[cid][sid]["cvar"] is None
            else:
                assert js[cid][sid]["cvar"] == pytest.approx(py["cvar"], rel=1e-9)
    assert n > 100


# ── API ─────────────────────────────────────────────────────────────────────

def get(path, status=200, **kw):
    r = client.get(path, **kw)
    assert r.status_code == status, (path, r.status_code, r.text[:300])
    assert HOME not in r.text and "/Desktop/" not in r.text
    return r.json()


def test_api_company_and_products(data):
    lst = get("/api/v1/intel/companies")
    assert lst["total"] == len(data["companies"]) + len(data["pending"])
    rec = get("/api/v1/intel/companies/tata-steel")
    assert rec["cis"]["methodology_version"] == cis.VERSION and set(rec["products"]) >= {"orbit", "vector", "prism", "atlas", "signal", "ledger", "nexus"}
    assert all(f["verification_status"] == "analyst_verified" for f in rec["financials"])
    v = get("/api/v1/intel/companies/tata-steel/vector")
    assert v["inputs"]["ready"] is True
    get("/api/v1/intel/companies/tata-steel/nonsense", status=404)
    get("/api/v1/intel/companies/no-such-co", status=404)
    assert get("/api/v1/intel/lineage/tata-steel")["lineage"]


def test_api_simulate_matches_stored(data):
    r = client.post("/api/v1/intel/vector/simulate", json={"company_id": "holcim", "scenario": "nz15"})
    assert r.status_code == 200, r.text
    assert r.json()["result"]["snapshots"]["2030"]["cost_usd"] == pytest.approx(data["companies"]["holcim"]["vector"]["check"]["nz15"]["cost_2030"])
    bad = client.post("/api/v1/intel/vector/simulate", json={"company_id": "holcim", "coverage_pct": 140})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "validation_error"
    nodata = next(cid for cid, c in data["companies"].items() if not c["vector"]["inputs"]["ready"])
    assert client.post("/api/v1/intel/vector/simulate", json={"company_id": nodata}).status_code == 422


def test_api_portfolio(data):
    h = [{"company_id": x["id"], "weight": x["weight"]} for x in data["portfolio"]["holdings"]]
    r = client.post("/api/v1/intel/portfolio", json={"holdings": h})
    assert r.status_code == 200, r.text
    assert r.json()["weighted_cis"] == pytest.approx(data["portfolio"]["result"]["weighted_cis"], abs=0.05)


def test_api_methodology_and_sources():
    m = get("/api/v1/intel/methodology")
    assert m["cis"]["rules"]["performance_required"] == ["env", "efficiency", "transition", "value_chain"] and m["cis"]["rules"]["disclosure_weight"] == 0
    s = get("/api/v1/intel/sources")
    assert {e["key"] for e in s["external"]} == {"ecb_fx", "ndgain"} and all(re.fullmatch(r"[0-9a-f]{64}", e["sha256"]) for e in s["external"])
