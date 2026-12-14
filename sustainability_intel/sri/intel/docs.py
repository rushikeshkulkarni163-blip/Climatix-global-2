"""Generated documentation: Climactix Score methodology, sector impact methodology, product integration matrix, data-gap report.

Coverage figures are computed from the build, so the documents always match the data.
Written to 13_Intelligence_OS/ and mirrored to sustainability_intel/docs/.
"""
from __future__ import annotations

from pathlib import Path

from . import cis, impact, reference
from .cis import NAMES

DOCS = Path(__file__).resolve().parents[2] / "docs"


def _n(results, pred):
    return sum(1 for r in results.values() if pred(r))


def methodology(results) -> str:
    a = reference.assumptions()
    M = impact.models()
    rated = _n(results, lambda r: r["cis"]["rated"])
    L = ["# Climactix Score — impact-driven methodology " + cis.VERSION, "",
         "The Climactix Score runs from 1 to 100; **higher means a better climate position**: lower environmental intensity, more efficient resource use, "
         "lower exposure, demonstrated progress, financial headroom and accountable governance. It maps to the platform's AAA → CCC scale. "
         f"In this build {rated} of {len(results)} companies are rated.", "",
         "It replaces cis-1.0 (December 2026); company-by-company changes are in `13_Intelligence_OS/cis_methodology_change_cis-2.0.json` and, for the cis-2.1 preparedness cap, `cis_methodology_change_cis-2.1.json`.", "",
         "## What the score answers", "",
         "| Question | Dimension |", "|---|---|",
         *[f"| {q} | {NAMES[k]} |" for k, q in (("env", "How environmentally intensive is the company?"), ("exposure", "What climate risks does it face?"),
                                                 ("efficiency", "How efficiently does it use energy and resources?"), ("transition", "What progress has it actually achieved, and how ready is it?"),
                                                 ("value_chain", "What does its value chain carry?"), ("financial", "What financial consequences could arise?"),
                                                 ("governance", "Who is accountable, and is the narrative credible?"))],
         "", "## Principles", "",
         "1. **Performance, not reporting.** Disclosure quality, evidence coverage and confidence are supporting measures with **zero weight**. A comprehensive report earns nothing by itself.",
         "2. **Absolute and relative.** Carbon, energy, water and Scope 3 intensity are scored on cross-sector log-scale anchors (how intensive the business is) *and* against sector peers (leader or laggard within the industry). A cement or coal-power company cannot score well on environmental performance because its peers are also intensive.",
         "3. **Achieved change before plans.** Transition Performance measures the change in verified Scope 1+2, the sector KPI and the renewable share across the years tabulated in the report. Disclosed readiness (targets, SBTi, plan, capex, carbon price) is capped at 35% of the dimension. Since cis-2.1 the cap is measured against the performance weight that is actually rated, and the same cap applies to disclosed supplier engagement in the value-chain dimension; Scope 3 transparency is shown as context with zero weight. For automotive and other product-led sectors, value-chain performance is the measured footprint of the products sold (Scope 3, dominated by category 11 use of sold products).",
         "4. **Performance evidence is required.** Environmental Performance, Efficiency, Transition and Value Chain are rated only if at least one performance indicator (a verified figure or a calculation on one) is available — disclosure-derived indicators cannot rate them alone.",
         "5. **Missing is never zero.** A dimension is rated if ≥ 50% of its applicable indicator weight has data. Relative indicators that cannot be computed because the sector has fewer than three comparable peers are a benchmark limitation: excluded from coverage, but counted as missing in confidence.",
         "6. **Publication rule.** The score is published only if rated dimensions carry ≥ 70% of the weight, Environmental Performance is rated, and Efficiency or Transition is rated. Otherwise the company receives a qualified assessment: the rated dimensions are shown, with the reasons the score is withheld.",
         "7. **Sector-specific weights.** Each of the 20 sector models sets its own dimension weights (see SECTOR_IMPACT_METHODOLOGY.md).",
         "8. **Data quality.** verified 1.0 · calculated on verified inputs 0.95 · report disclosure 0.8 · sensitivity 0.75 · modelled 0.7 · external dataset 0.6 · Climactix sector methodology 0.5. Confidence = weight-averaged quality, missing items contributing zero (High ≥ 70, Medium ≥ 50, Low < 50).", "",
         "## Default dimension weights", "", "| Dimension | Default weight | What it measures |", "|---|---|---|",
         *[f"| {n} | {int(round(100 * M['default_weights'][k]))}% | {why} |" for k, n, why in M["dimensions"]], "",
         "## Indicators", ""]
    sample = max(results.values(), key=lambda r: sum(len(d["indicators"]) for d in r["cis"]["dimensions"]))["cis"]["dimensions"]
    for d in sample:
        L += [f"### {d['name']}", "", "| Indicator | Weight in dimension | Type | Data quality | Source |", "|---|---|---|---|---|"]
        L += [f"| {x['label']} | {x['weight']:g} | {x['type']} | {x['quality']} | {x['source']} |" for x in d["indicators"]]
        L.append("")
    L += ["### Scoring functions", "", "| Indicator | Function |", "|---|---|",
          *[f"| {k.replace('_', ' ')} absolute | log scale: {lo:g} {u} scores 100, {hi:g} {u} scores 0 |" for k, (lo, hi, u) in cis.ANCHORS.items()],
          "| Relative to sector peers | Percentile among the sector's companies with a comparable verified value (100 = best); ≥ 3 peers, provisional below 5 |",
          "| Sector KPI vs published reference | ratio to reference: 0.5 → 100, 1.0 → 50, 1.5 → 0 (worldsteel, Ember, Uptime Institute; dated and cited) |",
          "| Renewable share, waste recycled | the percentage is the score |",
          "| Thermal substitution (cement) | 2 × TSR %, capped at 100 |",
          "| Scope 1+2 / sector-KPI trend | 50 − 5 × annualised % change (−10%/yr → 100, +10%/yr → 0) |",
          "| Renewable-share trend | 50 + 10 × percentage points per year |",
          "| Carbon-cost absorption | 100 − 2 × modelled 2030 carbon cost as % of EBITDA (VECTOR 1.5°C path) |",
          "| Energy-cost sensitivity | 100 − 10 × (energy GJ × US$1) as % of EBITDA |",
          "| Margin | EBITDA margin / 30% × 100 (EBIT margin / 20% when EBITDA is not reported) |",
          "| Physical / transition exposure | 100 − ORBIT exposure |",
          "| Readiness, supplier engagement, oversight | Weighted disclosure credits × 100 |", "",
          "## Benchmark categories", "",
          "Industry Leader (score percentile ≥ 80 within the sector and score ≥ 60) · Above Industry Average (≥ 60th percentile, score ≥ 45) · Industry Average (40–60th) · "
          "Below Industry Average (< 40th) · **High Impact / High Exposure** (Environmental Performance < 30 and Climate Risk Exposure < 40, regardless of peers). "
          "A relative category needs at least 3 rated sector peers and is provisional below 5.", "",
          "## Separation of evidence", "",
          "Every number in the impact layer carries its kind: **reported** (verified on the cited page), **calculated** (arithmetic on reported figures), "
          "**modelled** (VECTOR, under stated assumptions — never a forecast), **sensitivity** (per US$1/GJ, per US$10/tCO2e — no price assumption) or **external** (dated, cited reference). "
          "A modelled or calculated value is never presented as a realised outcome. PD, LGD, ECL, Climate VaR and asset impairment are not computed: the loan-, asset- and counterparty-level inputs are not available.", "",
          "## Data sources", "",
          "* Company reports: analyst-verified GHG (`ghg_verified.json`), financials (`financials_verified.json`) and operational performance figures with prior years (`impact_verified.json`) — each value verbatim on the cited row.",
          "* ECB euro reference rates (USD conversion over each fiscal period); ND-GAIN Country Index (domicile proxy).",
          "* Sector impact models (" + M["version"] + "); sector profiles (" + reference.sectors()["version"] + "); VECTOR assumptions (" + a["version"] + ", Climactix carbon-price paths, not NGFS output).",
          "* External sector references: worldsteel Sustainability Indicators 2025; Ember Global Electricity Review 2025; Uptime Institute Global Data Center Survey 2024.", "",
          "## Limitations", "",
          "* Sector peer groups are small (one to six companies); most comparisons are provisional or pairwise and are labelled so.",
          "* Physical exposure uses the domicile country, not asset locations (Low confidence).",
          "* Financed emissions for banks and insurers are rarely disclosed in a verifiable, isolated form, so their scores are withheld.",
          "* Targets used in the pace check are auto-extracted and not analyst-verified; the pace check is shown, never scored.",
          "* Score history needs prior-year reports; achieved change is measured from the multi-year tables in the current report.", ""]
    return "\n".join(L)


def sector_doc(results) -> str:
    M = impact.models()
    by = {}
    for r in results.values():
        by.setdefault(r["impact"]["sector"]["key"], []).append(r)
    L = ["# Sector impact methodology — " + M["version"], "", M["_about"], "",
         "## Framework mapping (evidence, not points)", "",
         "Frameworks tell Climactix what information is required. Their presence never generates performance points; disclosure quality is tracked separately (Module 11).", "",
         "| Topic | GRI | ESRS | IFRS S2 | BRSR | CDP |", "|---|---|---|---|---|---|"]
    for k, f in M["frameworks"].items():
        L.append(f"| {k.replace('_', ' ')} | {f.get('GRI', '—')} | {f.get('ESRS', '—')} | {f.get('IFRS S2', '—')} | {f.get('BRSR', '—')} | {f.get('CDP', '—')} |")
    L.append("")
    for k, s in M["sectors"].items():
        rs = sorted(by.get(k, []), key=lambda r: -(r["cis"]["score"] or 0))
        L += [f"## {s['label']}", "", f"**Operating model.** {s['operating_model']}", "",
              "**Material impacts:** " + "; ".join(s["material_impacts"]) + ".", "",
              "**Climate vulnerabilities:** " + "; ".join(s["climate_vulnerabilities"]) + ".", "",
              "**Transition challenges:** " + "; ".join(s["transition_challenges"]) + ".", "",
              "**Financial transmission:** " + "; ".join(s["financial_channels"]) + ".", "",
              f"**Denominator:** {s['activity']['label'] + ' (' + s['activity']['unit'] + ')' if s.get('activity') else 'revenue (US$m)'}"
              + (f" · **sector KPI:** {s['kpi']['label']}" if s.get("kpi") else "") + (f" · **efficiency KPI:** {s['efficiency_kpi']['label']}" if s.get("efficiency_kpi") else ""), "",
              "**Materiality:** water " + s["material"]["water"] + " · waste " + s["material"]["waste"] + " · Scope 3 " + s["material"]["scope3"] + f" · **SASB:** {s['sasb']}", "",
              "**Weights:** " + " · ".join(f"{NAMES[d]} {int(round(100 * w))}%" for d, w in s["weights"].items()), ""]
        if s.get("external_refs"):
            L += ["**External reference:** " + "; ".join(f"{x['label']}: {x['value']} {x['unit']} ({x['source']}, retrieved {x['retrieved']}). {x['note']}" for x in s["external_refs"]), ""]
        if s.get("not_computed"):
            L += ["**Not computed:** " + "; ".join(s["not_computed"]) + ".", ""]
        L += [f"**Companies ({len(rs)}):** " + (", ".join(f"{r['name']} ({int(r['cis']['score']) if r['cis']['rated'] else 'NR'}"
                                                         + (f", {r['impact']['category']['category']}" if r['impact']['category']['category'] else "") + ")" for r in rs) or "none in the repository yet"), ""]
    return "\n".join(L)


def matrix(results) -> str:
    N = len(results)
    fin = _n(results, lambda r: r["vector"]["status"] == "modelled")
    emis = _n(results, lambda r: r["vector"]["inputs"]["ready"])
    rev = _n(results, lambda r: (r["profile"].get("fin") or {}).get("revenue"))
    s3 = _n(results, lambda r: r["profile"]["ghg"].get("scope3"))
    rated = _n(results, lambda r: r["cis"]["rated"])
    named = 0
    rows = [
        ("ORBIT — Climate Risk", "Report hazards, transition drivers and preparedness disclosures; verified Scope 1+2 and revenue; ND-GAIN domicile-country indicators; sector profile",
         "Exposure, preparedness and residual risk kept separate; hazard heatmap; vulnerability quadrant",
         "Physical Risk Score, Transition Risk Score, Operational Exposure Score, Climate Risk Intelligence Score, risk heatmap",
         f"Physical: Low (domicile proxy, {N}/{N}). Transition: Medium where verified intensity exists ({_n(results, lambda r: r['orbit']['transition']['components']['intensity_percentile'] is not None)}/{N}), else Low"),
        ("VECTOR — Scenarios & Financial", "Verified Scope 1/2, verified revenue and EBITDA (ECB FX), net-zero year, Climactix carbon-price paths (4 scenarios)",
         "Gross carbon-cost transmission to revenue and EBITDA; commitment path; PV-based transition Climate VaR proxy",
         "Carbon cost exposure, % of revenue / EBITDA at risk, Climate VaR proxy, scenario comparison (interactive)",
         f"Modelled. Financial ratios for {fin}/{N}; emissions-only for {emis - fin}/{N}; not available for {N - emis}/{N}"),
        ("PRISM — Disclosure & Credibility", "Report text (claims), targets, verified GHG, assurance, framework crosswalk, disclosure indicators",
         "Claim-to-evidence status per claim type (6 statuses); consistency penalties; framework coverage",
         "Completeness, Consistency, Evidence-backed claims %, Greenwashing Risk, Narrative Credibility, gap analysis, traceability",
         f"Report-based for {N}/{N}; claim detection is automated and unreviewed"),
        ("ATLAS — Value Chain", "Verified Scope 3, Scope 3 categories referenced, supplier data points, operating geography, sector value-chain profile",
         "Value-chain stage map (sector estimate vs company evidence); Scope 3 profile",
         "Value Chain Risk Map, Scope 3 Risk Profile, supplier exposure, geographic exposure, concentration where disclosed",
         f"Verified Scope 3 for {s3}/{N}; named supplier relationships mapped: {named} (none evidenced)"),
        ("PULSE — Portfolio", "CIS, ORBIT, VECTOR outputs, sector classification, demonstration holdings",
         "Weighted CIS, WACI, scenario carbon cost, sector concentration, decarbonisation coverage",
         "Portfolio climate score, WACI, portfolio scenario analysis, high-risk names, rankings, sector comparison",
         f"Demonstration portfolio only (no real holdings); CIS rated for {rated}/{N}"),
        ("SIGNAL — Regulatory & Market", "Dated Climactix regulatory register (official sources), report findings, verified ETS coverage",
         "Applicability screening; modelled carbon-pricing impact; dated disclosure alerts",
         "Regulatory exposure alerts, corporate disclosure alerts (historical), potential financial impact",
         "Register: dated, not live. Live event / news feeds: not connected"),
        ("LEDGER — Financial", "Verified financial statement items, ECB FX, VECTOR outputs, capex disclosures",
         "Reported vs calculated vs modelled separation; materiality bands; ECL input availability",
         "Climate-adjusted exposure, carbon liability scenarios, operating-cost impact, transition capex, materiality, ECL inputs, insights",
         f"Reported figures verified for {rev}/{N}; no PD/LGD/ECL computed"),
        ("NEXUS — Infrastructure", "All of the above plus manifests, audit trail and API registry",
         "Unified company profile, lineage chains, data-quality status per field",
         "Data source registry, data quality dashboard, API status, evidence traceability, refresh status, audit history",
         f"Complete for {N}/{N}"),
        ("CIS — Climate Intelligence Score", "Outputs of all products", "Seven typed dimensions with coverage rules", "1–100 score, AAA–CCC grade, confidence, positives, risks, missing data",
         f"Rated {rated}/{N}; others shown as not rated with missing items"),
    ]
    L = ["# Product integration matrix", "", f"Generated from the build. Universe: {N} companies with a scored report ({rated} with a published CIS).", "",
         "| Product | Data Inputs | Intelligence Generated | Output | Data Confidence |", "|---|---|---|---|---|"]
    L += [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in rows]
    L += ["", "All products read the same unified company record (company ID = repository ID). Status vocabulary used across products: analyst_verified · auto_extracted · external · methodology · modelled · not_available.", ""]
    return "\n".join(L)


def gaps(results, profiles, registry) -> str:
    N = len(results)
    L = ["# Data gap report", "", "What the downloaded reports cannot support today, and what each product needs to become fully operational. Nothing below is estimated or filled in the Terminal; each gap is shown where it applies.", "",
         "## Product-level gaps", "",
         "| Product | Cannot currently generate | Why | External data required |", "|---|---|---|---|",
         "| ORBIT | Asset-level physical risk scores (flood, cyclone, wildfire, heat) | Reports do not give machine-readable asset coordinates; ND-GAIN is country-level | Asset registers or geolocated site lists; hazard layers (WRI Aqueduct, Copernicus, commercial cat models) |",
         "| ORBIT | Cyclone and wildfire exposure | No ND-GAIN indicator | Tropical-cyclone and wildfire hazard datasets |",
         "| VECTOR | NGFS-consistent carbon-price and macro paths | NGFS Phase V data not integrated; prices are Climactix assumptions | NGFS Phase V (IIASA) scenario data |",
         "| VECTOR | Revenue at risk from demand shifts; physical damage costs | No product-level revenue or asset values | Segment / product revenue; asset values by site; damage functions |",
         "| VECTOR | Plant-level carbon cost (free allocation, coverage) | Only 4 companies report ETS coverage share | ETS registry data (EUTL), CBAM import volumes |",
         "| PRISM | Verification of SBTi claims | SBTi dashboard not connected | SBTi target dashboard export |",
         "| PRISM | Multi-year consistency checks | One report per company | Prior-year reports |",
         "| ATLAS | Named supplier relationships, supplier-level risk | Reports rarely name suppliers with evidence | Supplier disclosures, procurement / customs data |",
         "| ATLAS | Scope 3 by category (values) | Category values not extracted / verified | Category-level table review (extension of the GHG review) |",
         "| PULSE | Real portfolio analytics, financed emissions | No holdings, EVIC or market data | Client holdings; EVIC / market capitalisation |",
         "| SIGNAL | Live regulatory, event and news monitoring | No live feeds connected; register is dated | Regulatory and news APIs; event databases (e.g. EM-DAT) |",
         "| LEDGER | PD, LGD, EAD, expected credit loss | Needs lender data | Institution's credit systems |",
         "| CIS | Changes over time | One period per company | Prior-year reports through the same pipeline |", "",
         "## Licensing to confirm before commercial launch", "",
         "* ND-GAIN Country Index: publicly downloadable, but the codebook has no licence statement; confirm terms with ND-GAIN.",
         "* ECB reference rates: reusable with attribution.", "",
         "## Company-level gaps", "",
         "| Company | Sector | Verified Scope 1+2 | Verified revenue | Verified EBITDA | Verified Scope 3 | CIS | Not rated because |", "|---|---|---|---|---|---|---|---|"]
    for r in sorted(results.values(), key=lambda r: r["name"]):
        p = r["profile"]
        fin = p.get("fin") or {}
        why = "" if r["cis"]["rated"] else "; ".join(sorted({d["name"] for d in r["cis"]["dimensions"] if not d["rated"]}))
        L.append(f"| {r['name']} | {r['sector']} | {'yes' if r['vector']['inputs']['ready'] else 'no'} | {'yes' if fin.get('revenue') else 'no'} | "
                 f"{'yes' if fin.get('ebitda') else ('EBIT only' if fin.get('operating_profit') else 'no')} | {'yes' if p['ghg'].get('scope3') else 'no'} | "
                 f"{int(r['cis']['score']) if r['cis']['rated'] else 'not rated'} | {why or '—'} |")
    pend = [p for p in profiles.values() if p.get("pending")]
    L += ["", f"## Reports pending retrieval ({len(pend)})", "", "| Company | Reason |", "|---|---|"]
    L += [f"| {p['name']} | {p['pending']} |" for p in pend]
    L += ["", "## Integrations not connected", "", "| Source | Provider | Purpose |", "|---|---|---|"]
    L += [f"| {i['name']} | {i['provider']} | {i['note']} |" for i in registry["integrations"] if i["status"] != "connected"]
    return "\n".join(L) + "\n"


def write(results, uni, demo, registry, profiles, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(exist_ok=True)
    for name, text in (("CIS_METHODOLOGY.md", methodology(results)), ("SECTOR_IMPACT_METHODOLOGY.md", sector_doc(results)), ("PRODUCT_INTEGRATION_MATRIX.md", matrix(results)),
                       ("DATA_GAP_REPORT.md", gaps(results, profiles, registry))):
        (out_dir / name).write_text(text)
        (DOCS / name).write_text(text)
