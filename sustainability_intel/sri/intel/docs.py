"""Generated documentation: CIS methodology, product integration matrix, data-gap report.

Coverage figures are computed from the build, so the documents always match the data.
Written to 13_Intelligence_OS/ and mirrored to sustainability_intel/docs/.
"""
from __future__ import annotations

from pathlib import Path

from . import cis, reference

DOCS = Path(__file__).resolve().parents[2] / "docs"


def _n(results, pred):
    return sum(1 for r in results.values() if pred(r))


def methodology(results) -> str:
    a = reference.assumptions()
    L = ["# Climactix Climate Intelligence Score™ — methodology " + cis.VERSION, "",
         "The Climate Intelligence Score (CIS) is the consolidated output of the Climactix products. It runs from 1 to 100; **higher means a stronger climate position** (lower risk, better relative performance, better-managed exposure). It maps to the platform's AAA → CCC scale.",
         "", "It is **not** an average of disclosure scores: disclosure quality carries 10% of the weight. A company does not score well on resilience because its report is comprehensive.", "",
         "## Principles", "",
         "1. Every indicator is typed — **performance**, **exposure**, **preparedness**, **capacity** or **disclosure** — so the Terminal can show which kind of evidence drives a score.",
         "2. Every indicator carries a data-quality factor: verified 1.0 · report disclosure 0.8 · modelled 0.7 · external dataset 0.6 · Climactix sector methodology 0.5.",
         "3. Missing data is never scored as zero. A dimension is rated only if at least 50% of its indicator weight has data; the overall score is published only if rated dimensions carry at least 70% of the weight. Otherwise the company is shown as *not rated* with the missing items listed.",
         "4. Preparedness can reduce a risk score by at most 40% (ORBIT): a disclosed plan is not proof of effective action.",
         "5. Confidence = weight-averaged data quality across all indicators, with missing indicators contributing zero (High ≥ 70, Medium ≥ 50, Low < 50).", "",
         "## Dimensions, indicators and weights", ""]
    sample = next(iter(results.values()))["cis"]["dimensions"]
    for d in sample:
        L.append(f"### {d['name']} — {int(d['weight'] * 100)}%")
        L.append("")
        L.append("| Indicator | Weight in dimension | Type | Data quality | Source |")
        L.append("|---|---|---|---|---|")
        for x in d["indicators"]:
            L.append(f"| {x['label']} | {x['weight']:g} | {x['type']} | {x['quality']} | {x['source']} |")
        L.append("")
    L += ["### Scoring logic per indicator", "",
          "| Indicator | Logic |", "|---|---|",
          "| Disclosure score | Module 11 disclosure score (0–100) as is. |",
          "| Scope 1+2 / Scope 3 intensity vs sector | 100 − within-sector percentile of tCO2e per US$ million revenue; needs ≥ 3 sector peers with verified data. Not applicable to banks and insurers. |",
          "| Physical exposure | 100 − ORBIT physical exposure (0.6 × ND-GAIN exposure percentile of the domicile country + 0.4 × sector physical level). |",
          "| Physical / transition preparedness, supplier engagement, oversight | Weighted credits (0–1) of the named disclosure indicators × 100. |",
          "| Sector transition sensitivity / value-chain exposure | 100 − (level − 1) / 4 × 100 from the Climactix sector profile (sector-level estimate). |",
          "| Carbon intensity vs universe | 100 − percentile among non-financial companies with verified Scope 1+2 and revenue. |",
          "| Carbon-cost absorption | 100 − 2 × gross carbon cost as % of EBITDA (VECTOR, 1.5°C scenario, 2030). 50% of EBITDA or more scores 0. |",
          "| EBITDA margin | margin / 30% × 100 (EBIT margin / 20% where EBITDA is not reported). |",
          "| Scale | (log10(revenue US$) − 9) / 2 × 100: US$1 bn = 0, US$100 bn = 100. |",
          "| Scope 3 transparency | 100 verified figure · 50 disclosed but not isolated · 0 not disclosed. |",
          "| Narrative credibility | PRISM: 0.5 × (100 − greenwashing risk) + 0.3 × assurance dimension + 0.2 × consistency. |", "",
          "## Data sources", "",
          "* Company reports (Module 11 repository): disclosures, analyst-verified GHG and financial figures, page references.",
          "* ECB euro reference rates: USD conversion at the mean daily rate over each figure's fiscal period.",
          "* ND-GAIN Country Index 2026: domicile-country climate exposure (proxy, not asset exposure).",
          "* Climactix sector profiles (" + reference.sectors()["version"] + "): sector-level transition, physical and value-chain levels.",
          "* VECTOR scenario assumptions (" + a["version"] + "): Climactix carbon-price paths, not NGFS output.", "",
          "## Limitations", "",
          "* Physical risk uses the domicile country, not asset locations; confidence is Low for every company.",
          "* Carbon-price paths are Climactix assumptions; replace with licensed NGFS data when integrated.",
          "* Financial figures are verified for " + str(_n(results, lambda r: (r['profile'].get('fin') or {}).get('revenue'))) + " companies (revenue) and " + str(_n(results, lambda r: (r['profile'].get('fin') or {}).get('ebitda'))) + " (EBITDA); others show as not available.",
          "* Banks and insurers lack financed-emissions data, so performance and financial-resilience dimensions are typically not rated for them.",
          "* One reporting period per company: score changes over time are not yet available.",
          "* PRISM claim detection is pattern-based; statements are shown with page references for analyst review.", ""]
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
    for name, text in (("CIS_METHODOLOGY.md", methodology(results)), ("PRODUCT_INTEGRATION_MATRIX.md", matrix(results)),
                       ("DATA_GAP_REPORT.md", gaps(results, profiles, registry))):
        (out_dir / name).write_text(text)
        (DOCS / name).write_text(text)
