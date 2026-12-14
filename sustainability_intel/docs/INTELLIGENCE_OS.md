# Climactix Climate Intelligence OS — architecture and data mappings

The intelligence layer turns the Sustainability Report Intelligence Repository into one shared company record that powers eight products and the Climate Intelligence Score. It extends the repository; it does not replace it. Module 11 (Report Intelligence) is unchanged in purpose and still scores disclosure quality.

```
01_Original_Reports (official PDFs, SHA-256)            12_Reference_Data (ECB FX, ND-GAIN; manifest with SHA-256)
        │ sri.fetch / sri.run_extract                      │ sri.intel.reference fetch
        ▼                                                  ▼
sri.build ──► repository DB: companies, sustainability_reports, esg_disclosures, extracted_metrics (verified GHG),
               climate_risk_assessments, assurance_records, source_evidence, climactix_scores, audit_trail
        │
        ▼  sri.intel.build
profile.load_all()  ── unified company record (company ID = repository ID)
   │   + review/financials_verified.json  (verbatim-row check, ECB USD conversion)
   │   + evidence.scan_all()              (claims, Scope 3 categories, supplier data, capex, geography — page-referenced, unreviewed)
   │   + reference/*.json                 (regulatory register, scenario assumptions, sector profiles — versioned)
   │   + review/impact_verified.json      (operational metrics + prior-year GHG, verbatim-row check)
   │   + reference/sector_impact_models.json (20 sector impact models, dated external references)
   ▼
ORBIT · VECTOR · PRISM · ATLAS · SIGNAL · LEDGER · IMPACT (pathways, sector benchmarks)  ──►  CIS (cis-2.0)  ──►  PULSE (universe, demonstration portfolio)
   │                                                               │
   └──────────────► NEXUS (provenance, data quality, lineage, refresh, audit) ◄───────────────┘
        │
        ├─ SQLite tables: company_master, financial_metrics, reference_datasets, regulatory_register, intel_claims,
        │                 scenario_results, cis_scores, product_outputs, impact_metrics, impact_benchmarks, data_lineage (+ audit_trail events)
        ├─ 13_Intelligence_OS/companies/<id>.json + generated docs
        ├─ /api/v1/intel/* (sri.intel.api, mounted on the authenticated repository API)
        └─ terminal-intel-data.json → Terminal walkthrough modules 12–22 (terminal-os-model.js, terminal-walkthrough-os*.js)
```

## Run

```bash
cd sustainability_intel
.venv/bin/python -m sri.build                     # repository + disclosure score (after any review change)
.venv/bin/python -m sri.export_static             # Module 11 bundle (terminal-report-data.json)
.venv/bin/python -m sri.intel.reference fetch     # once, or to refresh ECB / ND-GAIN
.venv/bin/python -m sri.intel.build               # intelligence layer + terminal-intel-data.json + generated docs
.venv/bin/python -m sri.intel.validate            # VALIDATION_REPORT.md (reads 13_Intelligence_OS/ui_qa.json if present)
.venv/bin/python -m pytest -q tests
```

Bump `terminal-intel-data.json?v=` in `terminal-os-model.js` (and `terminal-report-data.json?v=` in `terminal-walkthrough-reports.js`) when the data changes, because the Terminal fetches with `force-cache`.

## Shared company intelligence database

| Structure (brief) | Where it lives | Key fields |
|---|---|---|
| Company master | `companies` + `company_master` | company_id, name, sector, subsector, archetype, country, ISO3, HQ, report_id, reporting period, FY label, report host, financial-sector flag |
| Report repository | `sustainability_reports` | report_id, company_id, type, period, source URL, local file (server-side only), SHA-256, pages, text-layer coverage, status |
| Extracted data | `extracted_metrics` (GHG, energy, water, waste), `financial_metrics` (revenue, EBITDA, operating profit, ETS share), `climate_risk_assessments` (targets, hazards, drivers, scenarios) | value, unit/currency, value as reported, fiscal year, basis, page |
| Evidence repository | `source_evidence`, `esg_disclosures`, `intel_claims`, `data_lineage` | company_id, report_id, metric/claim, page, excerpt/row text, confidence, verification status |
| Scenarios and outputs | `scenario_results`, `cis_scores`, `product_outputs` | per company and product, with assumptions version |

One company ID links every table; no product keeps its own company record.

## Product data mappings

| Product | Inputs (status) | Processing | Outputs |
|---|---|---|---|
| ORBIT | Hazards / drivers named in report (auto); disclosure credits (report); verified Scope 1+2 and revenue (verified); ND-GAIN domicile indicators (external); sector profile (methodology) | Exposure, preparedness and residual risk separately; preparedness reduces risk by at most 40% | Physical, Transition, Operational Exposure and Climate Risk Intelligence scores; hazard/driver heatmap; vulnerability quadrant |
| VECTOR | Verified Scope 1/2 (or combined 1+2), verified revenue/EBITDA in USD, net-zero year, scenario assumptions (user-editable) | cost = price × coverage × (S1 + S2) × path × (1 − pass-through); PV ratio for the Climate VaR proxy | Carbon cost, % revenue / % EBITDA at risk, Climate VaR proxy, scenario comparison |
| PRISM | Claim statements (auto), targets, verified GHG, assurance, framework crosswalk | Six-status claim-to-evidence assessment; greenwashing screen over claims made only | Completeness, consistency, evidence-backed %, greenwashing screen, narrative credibility, gaps, traceability |
| ATLAS | Verified Scope 3, Scope 3 categories referenced, supplier data points, operating geography, sector value-chain profile | Stage map pairing sector estimates with company evidence | Value-chain risk map, Scope 3 profile, supplier exposure, concentration / critical-supplier evidence, geography |
| PULSE | CIS, ORBIT, VECTOR per company; demonstration holdings | Weighted metrics over holdings with data; coverage reported | Portfolio CIS, WACI, Climate VaR proxy, scenario analysis, sector concentration, rankings |
| SIGNAL | Dated regulatory register (official sources), report findings, verified ETS share | Applicability screen by domicile and archetype | Regulatory exposure alerts, historical disclosure alerts, modelled impact for carbon-pricing instruments |
| LEDGER | Verified financial statement items, VECTOR outputs, capex excerpts | Reported / calculated / modelled separation; materiality bands | Statements, calculated metrics, carbon liability scenarios, operating-cost impact, materiality, ECL input availability, insights |
| IMPACT | Verified operational metrics and prior-year GHG (verified), verified revenue/EBITDA, sector impact model (methodology), dated sector references (external), VECTOR 1.5°C price | Intensities on activity and revenue denominators, annualised trends, unit sensitivities (per US$10/tCO2e, US$1/GJ, US$1/m³), sector peer positions with sample adequacy | Impact pathways (reported → operational → environmental → economic → financial → benchmark), sector benchmarks and category, target pace (indicative), priority actions — Terminal Module 22 |
| NEXUS | Everything above, manifests, audit trail | Lineage chains for verified figures; field-level status | Unified profile, data quality, lineage, source registry, API status, refresh status, audit history |

See `CIS_METHODOLOGY.md`, `SECTOR_IMPACT_METHODOLOGY.md`, `PRODUCT_INTEGRATION_MATRIX.md`, `DATA_GAP_REPORT.md` and `VALIDATION_REPORT.md` (generated by the build and validation steps).

## Integrity rules enforced in code

* Financial and GHG figures are used only when analyst-verified against the cited row; the build fails if a value is not on its row.
* Missing data is `not_available` / `not_disclosed`, never zero; banks and insurers are not compared on operational emissions.
* Modelled values carry the `modelled` label; scenario prices are Climactix assumptions, not NGFS output. Unit sensitivities carry the `sensitivity` label and are never presented as realised costs.
* The Climactix Score (`cis-2.0`) scores impact and performance; disclosure quality has zero weight. Benchmarks pool only comparable units; fewer than three peers is a labelled benchmark limitation, and categories are provisional below five rated peers.
* PRISM never treats absence as greenwashing; an extraction limit (“in report, not isolated”) counts as evidence in the report.
* No supplier relationship is mapped without evidence; physical exposure is a domicile proxy, never site exposure.
* SIGNAL items are dated; report findings are historical; live feeds are shown as not connected.
* The demonstration portfolio is labelled and never presented as real holdings.
* Public exports contain no local paths and do not name the third-party report index used for discovery.
