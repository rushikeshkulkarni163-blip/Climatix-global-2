import json
import os

os.environ["SRI_AUTH_MODE"] = "none"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from sri import config  # noqa: E402
from sri.api import app  # noqa: E402

pytestmark = pytest.mark.skipif(not config.DB_PATH.exists(), reason="repository database not built")
c = TestClient(app)
HOME = os.path.expanduser("~")


def get(path, **kw):
    r = c.get(path, **kw)
    assert r.status_code == 200, (path, r.status_code, r.text[:300])
    body = r.text
    assert HOME not in body and "stored_path" not in body and "/Desktop/" not in body, f"filesystem path leaked by {path}"
    return r.json()


def test_overview_counts():
    o = get("/api/v1/intelligence/overview")
    t = o["totals"]
    assert t["companies_scored"] >= 50
    assert t["primary_reports"] >= 50
    assert t["sectors"] == 10
    assert sum(b["count"] for b in o["score_distribution"]) == t["companies_scored"]


def test_brief_paths_mirror_versioned_paths():
    assert get("/api/companies")["total"] == get("/api/v1/companies")["total"]
    assert get("/api/reports")["total"] == get("/api/v1/reports")["total"]


def test_reports_search_filter_pagination():
    allr = get("/api/v1/reports", params={"page_size": 200})
    assert allr["total"] >= 50
    p1 = get("/api/v1/reports", params={"page_size": 10, "page": 1})
    p2 = get("/api/v1/reports", params={"page_size": 10, "page": 2})
    assert len(p1["items"]) == 10 and {x["id"] for x in p1["items"]}.isdisjoint({x["id"] for x in p2["items"]})
    bank = get("/api/v1/reports", params={"sector": "banking-financial-services"})
    assert bank["total"] >= 5 and all(x["sector"]["id"] == "banking-financial-services" for x in bank["items"])
    assert get("/api/v1/reports", params={"q": "holcim"})["total"] == 1
    pending = get("/api/v1/reports", params={"status": "pending"})
    assert all(not x["downloadable"] and x["pending_reason"] for x in pending["items"])


def test_report_file_streams_original_pdf():
    rep = get("/api/v1/reports", params={"q": "wipro"})["items"][0]
    r = c.get("/api/v1" + rep["file_url"])
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    import hashlib
    assert hashlib.sha256(r.content).hexdigest() == rep["sha256"], "served file must be byte-identical to the downloaded original"


def test_file_access_rejects_unknown_and_traversal():
    assert c.get("/api/v1/reports/does-not-exist/file").status_code == 404
    assert c.get("/api/v1/reports/..%2F..%2Fetc%2Fpasswd/file").status_code == 404


def test_company_profile_has_evidence():
    p = get("/api/v1/companies/state-bank-of-india")
    assert p["score"]["overall"] > 0 and p["score_summary"]["label"].startswith("Climactix analytical assessment")
    for m in p["metrics"]:
        assert m["page"] and m["excerpt"], "every metric carries page + excerpt"
    verified = [m for m in p["metrics"] if m["verification_status"] == "analyst_verified"]
    assert {m["metric_key"] for m in verified} >= {"scope1", "scope2", "scope3"}


def test_pending_company_profile():
    p = get("/api/v1/companies/bhp")
    assert p.get("pending") and p["score"] is None and p["reports"][0]["pending_reason"]
    assert c.get("/api/v1/companies/bhp/score").status_code == 404


def test_score_and_disclosures():
    s = get("/api/v1/companies/holcim/score")
    assert 1 <= s["overall"] <= 100 and s["band"] in {"AAA", "AA", "A", "BBB", "BB", "B", "CCC"}
    assert abs(sum(d["weight"] for d in s["dimensions"].values()) - 1.0) < 1e-9
    d = get("/api/v1/companies/holcim/disclosures")
    assert d["total"] == len(s["indicators"])
    for i in d["items"]:
        if i["points"] > 0 and i["kind"] not in ("derived",):
            assert i["page"], f"{i['indicator_key']} scored without a page reference"


def test_sectors_and_benchmark():
    secs = get("/api/v1/sectors")["items"]
    assert len(secs) == 10
    b = get("/api/v1/sectors/manufacturing/benchmark")
    assert b["ranking"] and b["matrix"] and b["disclosure_gaps"]
    scores = [r["overall"] for r in b["ranking"]]
    assert scores == sorted(scores, reverse=True)


def test_compare_validation_and_payload():
    assert c.get("/api/v1/compare", params={"companies": "holcim"}).status_code == 400
    r = get("/api/v1/compare", params={"companies": "holcim,ultratech-cement,tata-steel"})
    assert len(r["companies"]) == 3 and all("dimensions" in x for x in r["companies"])
    assert c.get("/api/v1/compare", params={"companies": "holcim,nope"}).status_code == 404


def test_investor_screen_separates_reported_from_derived():
    s = get("/api/v1/investor/screen")
    assert s["total"] >= 50
    for x in s["items"]:
        assert set(x) >= {"reported", "derived"}
        assert "disclosure_quality" not in x["reported"]


def test_structured_errors():
    r = c.get("/api/v1/companies/unknown-co")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = c.get("/api/v1/companies", params={"sort": "bogus"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_audit_logging():
    get("/api/v1/companies/holcim")
    a = get("/api/v1/audit", params={"limit": 5})["items"]
    assert any(x["entity_id"] == "/api/v1/companies/holcim" for x in a)


def test_openapi_documented():
    spec = get("/openapi.json")
    assert "/api/v1/companies/{company_id}/score" in spec["paths"]
