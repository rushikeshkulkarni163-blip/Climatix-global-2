"""Scoring-rule tests (pure functions, no repository needed)."""
import copy

from sri.scoring import compute
from sri.taxonomy import IND, band

SRC = {"id": "x", "company": "X", "sector": "Manufacturing", "period_end": "2025-12-31"}


def _raw(found: set[str] | None = None, specific=True):
    inds = {}
    for d in IND:
        if d["kind"] == "derived":
            continue
        if found is None or d["key"] in found:
            inds[d["key"]] = {"status": "disclosed", "page": 10, "excerpt": "…", "quantitative_context": d["kind"] == "quant", "specific": specific, "page_count_hit": 1}
        else:
            inds[d["key"]] = {"status": "not_found", "page": None, "excerpt": None, "page_count_hit": 0}
    return {"indicators": inds, "targets": {"net_zero": None, "interim": [], "internal_carbon_price": None}, "frameworks": [],
            "assurance": {"level": None, "providers": []}, "meta": {"text_layer_coverage": 1.0, "page_count": 100}}


def test_missing_disclosure_is_a_penalty_not_zero_emissions():
    r = compute(SRC, _raw(found=set()), {})
    assert r["dimensions"]["environmental"]["score"] < 5
    # the missing-data penalty is itemised separately and accounts for the shortfall
    env = r["dimensions"]["environmental"]
    assert env["missing_penalty"] > 90 and env["partial_deduction"] >= 0
    assert all(m["key"] for m in r["missing_disclosures"])
    assert r["overall"] >= 1


def test_quantified_figure_outscores_mention():
    mention = compute(SRC, _raw(), {})
    with_value = compute(SRC, _raw(), {"scope1": {"value": 100.0, "unit": "tCO2e", "value_as_reported": "100", "unit_as_reported": "tCO2e", "page": 5, "verification_status": "analyst_verified"}})
    assert with_value["indicators"]["scope1"]["points"] > mention["indicators"]["scope1"]["points"]


def test_report_length_is_not_an_input():
    a = _raw()
    b = copy.deepcopy(a)
    b["meta"]["page_count"] = 900
    for v in b["indicators"].values():
        v["page_count_hit"] = 40  # topic mentioned on many more pages
    assert compute(SRC, a, {})["overall"] == compute(SRC, b, {})["overall"]


def test_generic_mention_earns_partial_credit():
    strong = compute(SRC, _raw(specific=True), {})
    weak = compute(SRC, _raw(specific=False), {})
    assert weak["indicators"]["biodiversity"]["points"] < strong["indicators"]["biodiversity"]["points"]


def test_rejected_value_not_used():
    r = compute(SRC, _raw(), {"scope1": {"value": 1.0, "unit": "tCO2e", "value_as_reported": "1", "unit_as_reported": "t", "page": 1, "verification_status": "rejected"}})
    assert r["indicators"]["scope1"].get("value") is None


def test_bands():
    assert band(90) == "AAA" and band(85) == "AAA" and band(70) == "A" and band(10) == "CCC" and band(None) is None


def test_flags_net_zero_without_scope3():
    raw = _raw(found=set())
    raw["targets"]["net_zero"] = {"target_year": 2050, "page": 3, "excerpt": "net zero by 2050"}
    codes = {f["code"] for f in compute(SRC, raw, {})["flags"]}
    assert {"NZ_WITHOUT_SCOPE3", "NZ_WITHOUT_INTERIM", "NO_ASSURANCE"} <= codes


def test_attribution_sums_to_score_gap():
    from sri.explain import build
    raw = _raw(found={"scope1", "physical_risk", "esg_committee", "net_zero"})
    raw["frameworks"] = [{"framework": "GRI", "label": "GRI", "points": 15, "page": 1, "evidence_type": "content"}]
    r = compute(SRC, raw, {})
    e = build("X", r)
    assert abs(e["attribution"]["check"] - r["overall"]) < 0.2          # 100 − Σ lost = overall
    assert e["attribution"]["lost"] == sorted(e["attribution"]["lost"], key=lambda x: -x["lost"])
    p = e["path"]
    assert p and p["steps"] and (p["reachable"] is False or p["gain"] >= p["points_needed"])
    assert set(e["frameworks"]) == {"TCFD", "IFRS S2", "ESRS", "GRI", "BRSR"} and len(e["frameworks"]["TCFD"]["recommended"]) == 11
    assert set(e["lenses"]) >= {"lender", "insurer", "investor", "note"}
    for lens in ("lender", "insurer", "investor"):
        assert all("question" in d for d in e["lenses"][lens]["diligence"])
