# Climactix Score — impact-driven methodology cis-2.1

The Climactix Score runs from 1 to 100; **higher means a better climate position**: lower environmental intensity, more efficient resource use, lower exposure, demonstrated progress, financial headroom and accountable governance. It maps to the platform's AAA → CCC scale. In this build 25 of 55 companies are rated.

It replaces cis-1.0 (December 2026); company-by-company changes are in `13_Intelligence_OS/cis_methodology_change_cis-2.0.json` and, for the cis-2.1 preparedness cap, `cis_methodology_change_cis-2.1.json`.

## What the score answers

| Question | Dimension |
|---|---|
| How environmentally intensive is the company? | Environmental Performance |
| What climate risks does it face? | Climate Risk Exposure |
| How efficiently does it use energy and resources? | Resource & Operational Efficiency |
| What progress has it actually achieved, and how ready is it? | Transition Performance & Readiness |
| What does its value chain carry? | Supply-Chain & Value-Chain Impact |
| What financial consequences could arise? | Financial Climate Resilience |
| Who is accountable, and is the narrative credible? | Governance & Accountability |

## Principles

1. **Performance, not reporting.** Disclosure quality, evidence coverage and confidence are supporting measures with **zero weight**. A comprehensive report earns nothing by itself.
2. **Absolute and relative.** Carbon, energy, water and Scope 3 intensity are scored on cross-sector log-scale anchors (how intensive the business is) *and* against sector peers (leader or laggard within the industry). A cement or coal-power company cannot score well on environmental performance because its peers are also intensive.
3. **Achieved change before plans.** Transition Performance measures the change in verified Scope 1+2, the sector KPI and the renewable share across the years tabulated in the report. Disclosed readiness (targets, SBTi, plan, capex, carbon price) is capped at 35% of the dimension. Since cis-2.1 the cap is measured against the performance weight that is actually rated, and the same cap applies to disclosed supplier engagement in the value-chain dimension; Scope 3 transparency is shown as context with zero weight. For automotive and other product-led sectors, value-chain performance is the measured footprint of the products sold (Scope 3, dominated by category 11 use of sold products).
4. **Performance evidence is required.** Environmental Performance, Efficiency, Transition and Value Chain are rated only if at least one performance indicator (a verified figure or a calculation on one) is available — disclosure-derived indicators cannot rate them alone.
5. **Missing is never zero.** A dimension is rated if ≥ 50% of its applicable indicator weight has data. Relative indicators that cannot be computed because the sector has fewer than three comparable peers are a benchmark limitation: excluded from coverage, but counted as missing in confidence.
6. **Publication rule.** The score is published only if rated dimensions carry ≥ 70% of the weight, Environmental Performance is rated, and Efficiency or Transition is rated. Otherwise the company receives a qualified assessment: the rated dimensions are shown, with the reasons the score is withheld.
7. **Sector-specific weights.** Each of the 20 sector models sets its own dimension weights (see SECTOR_IMPACT_METHODOLOGY.md).
8. **Data quality.** verified 1.0 · calculated on verified inputs 0.95 · report disclosure 0.8 · sensitivity 0.75 · modelled 0.7 · external dataset 0.6 · Climactix sector methodology 0.5. Confidence = weight-averaged quality, missing items contributing zero (High ≥ 70, Medium ≥ 50, Low < 50).

## Default dimension weights

| Dimension | Default weight | What it measures |
|---|---|---|
| Environmental Performance | 22% | How environmentally intensive is the company — absolute and relative GHG and water intensity. |
| Climate Risk Exposure | 15% | Physical and transition exposure of the business model (ORBIT). Higher score = lower exposure. |
| Resource & Operational Efficiency | 15% | Energy productivity, renewable share, sector efficiency KPIs and circularity. |
| Transition Performance & Readiness | 18% | Achieved change in emissions and energy mix; readiness from disclosed plans is capped at 35% of the dimension. |
| Supply-Chain & Value-Chain Impact | 10% | Scope 3 intensity and transparency; supplier engagement (ATLAS). |
| Financial Climate Resilience | 12% | Carbon-cost and energy-cost sensitivity relative to EBITDA, and margin buffer (VECTOR / LEDGER). |
| Governance & Accountability | 8% | Board oversight and incentives, external assurance, narrative credibility (PRISM). |

## Indicators

### Environmental Performance

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Carbon intensity — absolute (Scope 1+2 per US$m revenue) | 0.35 | performance | calculated | Verified GHG ÷ verified revenue |
| Carbon intensity — relative to sector peers | 0.3 | performance | calculated | Sector benchmark |
| CO2 intensity per tonne of crude steel vs published sector reference | 0.15 | performance | calculated | Reported KPI + external reference |
| Water withdrawal intensity (m³ per US$m revenue) | 0.2 | performance | calculated | Verified water ÷ verified revenue |

### Climate Risk Exposure

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Physical exposure (domicile country + sector) | 0.5 | exposure | external | ND-GAIN 2026 · Climactix sector profile |
| Transition exposure (sector sensitivity + carbon intensity) | 0.5 | exposure | calculated | ORBIT |

### Resource & Operational Efficiency

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Energy intensity — absolute (GJ per US$m revenue) | 0.3 | performance | calculated | Verified energy ÷ verified revenue |
| Energy intensity — relative to sector peers | 0.15 | performance | calculated | Sector benchmark |
| Renewable share of energy | 0.3 | performance | calculated | Verified energy figures |
| Energy intensity per tonne of crude steel | 0.15 | performance | verified | Reported sector KPI |
| Waste recycled or reused | 0.1 | performance | calculated | Verified waste figures |

### Transition Performance & Readiness

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Achieved change in Scope 1+2 (annualised) | 0.35 | performance | calculated | Verified multi-year GHG |
| Achieved change in CO2 intensity per tonne of crude steel | 0.15 | performance | calculated | Reported sector KPI series |
| Change in renewable share | 0.15 | performance | calculated | Verified energy series |
| Readiness: targets, SBTi, transition plan, capex, carbon price (disclosed) | 0.2692 | preparedness | report | ORBIT preparedness |

### Supply-Chain & Value-Chain Impact

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Scope 3 intensity — absolute (per US$m revenue) | 0.3 | performance | calculated | Verified Scope 3 ÷ revenue |
| Scope 3 intensity — relative to sector peers | 0.2 | performance | calculated | Sector benchmark |
| Scope 3 transparency (context, zero weight) | 0 | disclosure | report | Report + Climactix verification |
| Supplier engagement disclosed | 0 | preparedness | report | Report disclosures |

### Financial Climate Resilience

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Carbon-cost absorption (1.5°C path, 2030, % of profit) | 0.4 | exposure | modelled | VECTOR (modelled) |
| Energy-cost sensitivity (per US$1/GJ, % of profit) | 0.25 | exposure | sensitivity | Verified energy × unit cost |
| EBITDA margin | 0.35 | capacity | verified | Verified financials |

### Governance & Accountability

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Board oversight & climate-linked incentives | 0.35 | preparedness | report | Report disclosures |
| External assurance | 0.3 | disclosure | report | Report disclosures |
| Narrative credibility (PRISM) | 0.35 | disclosure | report | PRISM |

### Scoring functions

| Indicator | Function |
|---|---|
| ghg int rev absolute | log scale: 2 tCO2e/US$m scores 100, 5000 tCO2e/US$m scores 0 |
| s3 int rev absolute | log scale: 20 tCO2e/US$m scores 100, 20000 tCO2e/US$m scores 0 |
| energy int rev absolute | log scale: 20 GJ/US$m scores 100, 50000 GJ/US$m scores 0 |
| water withdrawal int rev absolute | log scale: 5 m³/US$m scores 100, 200000 m³/US$m scores 0 |
| Relative to sector peers | Percentile among the sector's companies with a comparable verified value (100 = best); ≥ 3 peers, provisional below 5 |
| Sector KPI vs published reference | ratio to reference: 0.5 → 100, 1.0 → 50, 1.5 → 0 (worldsteel, Ember, Uptime Institute; dated and cited) |
| Renewable share, waste recycled | the percentage is the score |
| Thermal substitution (cement) | 2 × TSR %, capped at 100 |
| Scope 1+2 / sector-KPI trend | 50 − 5 × annualised % change (−10%/yr → 100, +10%/yr → 0) |
| Renewable-share trend | 50 + 10 × percentage points per year |
| Carbon-cost absorption | 100 − 2 × modelled 2030 carbon cost as % of EBITDA (VECTOR 1.5°C path) |
| Energy-cost sensitivity | 100 − 10 × (energy GJ × US$1) as % of EBITDA |
| Margin | EBITDA margin / 30% × 100 (EBIT margin / 20% when EBITDA is not reported) |
| Physical / transition exposure | 100 − ORBIT exposure |
| Readiness, supplier engagement, oversight | Weighted disclosure credits × 100 |

## Benchmark categories

Industry Leader (score percentile ≥ 80 within the sector and score ≥ 60) · Above Industry Average (≥ 60th percentile, score ≥ 45) · Industry Average (40–60th) · Below Industry Average (< 40th) · **High Impact / High Exposure** (Environmental Performance < 30 and Climate Risk Exposure < 40, regardless of peers). A relative category needs at least 3 rated sector peers and is provisional below 5.

## Separation of evidence

Every number in the impact layer carries its kind: **reported** (verified on the cited page), **calculated** (arithmetic on reported figures), **modelled** (VECTOR, under stated assumptions — never a forecast), **sensitivity** (per US$1/GJ, per US$10/tCO2e — no price assumption) or **external** (dated, cited reference). A modelled or calculated value is never presented as a realised outcome. PD, LGD, ECL, Climate VaR and asset impairment are not computed: the loan-, asset- and counterparty-level inputs are not available.

## Data sources

* Company reports: analyst-verified GHG (`ghg_verified.json`), financials (`financials_verified.json`) and operational performance figures with prior years (`impact_verified.json`) — each value verbatim on the cited row.
* ECB euro reference rates (USD conversion over each fiscal period); ND-GAIN Country Index (domicile proxy).
* Sector impact models (sector-impact-1.0); sector profiles (sector-profiles-1.0); VECTOR assumptions (vector-assumptions-1.0, Climactix carbon-price paths, not NGFS output).
* External sector references: worldsteel Sustainability Indicators 2025; Ember Global Electricity Review 2025; Uptime Institute Global Data Center Survey 2024.

## Limitations

* Sector peer groups are small (one to six companies); most comparisons are provisional or pairwise and are labelled so.
* Physical exposure uses the domicile country, not asset locations (Low confidence).
* Financed emissions for banks and insurers are rarely disclosed in a verifiable, isolated form, so their scores are withheld.
* Targets used in the pace check are auto-extracted and not analyst-verified; the pace check is shown, never scored.
* Score history needs prior-year reports; achieved change is measured from the multi-year tables in the current report.
