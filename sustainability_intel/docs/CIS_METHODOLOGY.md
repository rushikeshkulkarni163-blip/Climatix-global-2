# Climactix Climate Intelligence Score™ — methodology cis-1.0

The Climate Intelligence Score (CIS) is the consolidated output of the Climactix products. It runs from 1 to 100; **higher means a stronger climate position** (lower risk, better relative performance, better-managed exposure). It maps to the platform's AAA → CCC scale.

It is **not** an average of disclosure scores: disclosure quality carries 10% of the weight. A company does not score well on resilience because its report is comprehensive.

## Principles

1. Every indicator is typed — **performance**, **exposure**, **preparedness**, **capacity** or **disclosure** — so the Terminal can show which kind of evidence drives a score.
2. Every indicator carries a data-quality factor: verified 1.0 · report disclosure 0.8 · modelled 0.7 · external dataset 0.6 · Climactix sector methodology 0.5.
3. Missing data is never scored as zero. A dimension is rated only if at least 50% of its indicator weight has data; the overall score is published only if rated dimensions carry at least 70% of the weight. Otherwise the company is shown as *not rated* with the missing items listed.
4. Preparedness can reduce a risk score by at most 40% (ORBIT): a disclosed plan is not proof of effective action.
5. Confidence = weight-averaged data quality across all indicators, with missing indicators contributing zero (High ≥ 70, Medium ≥ 50, Low < 50).

## Dimensions, indicators and weights

### Disclosure Quality — 10%

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Climactix disclosure score (report quality) | 1 | disclosure | report | Module 11 — Report Intelligence |

### Environmental Performance — 15%

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Scope 1+2 carbon intensity vs peers | 0.7 | performance | verified | Verified GHG + verified revenue (ECB FX) |
| Scope 3 intensity vs peers | 0.3 | performance | verified | Verified Scope 3 + verified revenue |

### Physical Climate Risk — 15%

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Physical exposure (domicile country + sector) | 0.5 | exposure | external | ND-GAIN 2026 · Climactix sector profile |
| Physical-risk preparedness disclosed | 0.5 | preparedness | report | Report disclosures |

### Transition Risk — 20%

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Sector transition sensitivity | 0.3 | exposure | methodology | Climactix sector profile (sector-level estimate) |
| Carbon intensity vs universe | 0.35 | exposure | verified | Verified GHG + verified revenue |
| Transition preparedness disclosed | 0.35 | preparedness | report | Report disclosures |

### Financial Resilience — 15%

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Carbon-cost absorption (1.5°C, 2030, % of EBITDA) | 0.5 | exposure | modelled | VECTOR (modelled) |
| EBITDA margin | 0.3 | capacity | verified | Verified financials |
| Scale (revenue, USD) | 0.2 | capacity | verified | Verified financials (ECB FX) |

### Value Chain Exposure — 10%

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Sector value-chain exposure | 0.35 | exposure | methodology | Climactix sector profile (sector-level estimate) |
| Supplier engagement disclosed | 0.35 | preparedness | report | Report disclosures |
| Scope 3 transparency | 0.3 | disclosure | verified | Report + Climactix verification |

### Governance & Credibility — 15%

| Indicator | Weight in dimension | Type | Data quality | Source |
|---|---|---|---|---|
| Narrative credibility (PRISM) | 0.4 | disclosure | report | PRISM |
| External assurance | 0.3 | disclosure | report | Report disclosures |
| Board oversight & incentives | 0.3 | preparedness | report | Report disclosures |

### Scoring logic per indicator

| Indicator | Logic |
|---|---|
| Disclosure score | Module 11 disclosure score (0–100) as is. |
| Scope 1+2 / Scope 3 intensity vs sector | 100 − within-sector percentile of tCO2e per US$ million revenue; needs ≥ 3 sector peers with verified data. Not applicable to banks and insurers. |
| Physical exposure | 100 − ORBIT physical exposure (0.6 × ND-GAIN exposure percentile of the domicile country + 0.4 × sector physical level). |
| Physical / transition preparedness, supplier engagement, oversight | Weighted credits (0–1) of the named disclosure indicators × 100. |
| Sector transition sensitivity / value-chain exposure | 100 − (level − 1) / 4 × 100 from the Climactix sector profile (sector-level estimate). |
| Carbon intensity vs universe | 100 − percentile among non-financial companies with verified Scope 1+2 and revenue. |
| Carbon-cost absorption | 100 − 2 × gross carbon cost as % of EBITDA (VECTOR, 1.5°C scenario, 2030). 50% of EBITDA or more scores 0. |
| EBITDA margin | margin / 30% × 100 (EBIT margin / 20% where EBITDA is not reported). |
| Scale | (log10(revenue US$) − 9) / 2 × 100: US$1 bn = 0, US$100 bn = 100. |
| Scope 3 transparency | 100 verified figure · 50 disclosed but not isolated · 0 not disclosed. |
| Narrative credibility | PRISM: 0.5 × (100 − greenwashing risk) + 0.3 × assurance dimension + 0.2 × consistency. |

## Data sources

* Company reports (Module 11 repository): disclosures, analyst-verified GHG and financial figures, page references.
* ECB euro reference rates: USD conversion at the mean daily rate over each figure's fiscal period.
* ND-GAIN Country Index 2026: domicile-country climate exposure (proxy, not asset exposure).
* Climactix sector profiles (sector-profiles-1.0): sector-level transition, physical and value-chain levels.
* VECTOR scenario assumptions (vector-assumptions-1.0): Climactix carbon-price paths, not NGFS output.

## Limitations

* Physical risk uses the domicile country, not asset locations; confidence is Low for every company.
* Carbon-price paths are Climactix assumptions; replace with licensed NGFS data when integrated.
* Financial figures are verified for 41 companies (revenue) and 16 (EBITDA); others show as not available.
* Banks and insurers lack financed-emissions data, so performance and financial-resilience dimensions are typically not rated for them.
* One reporting period per company: score changes over time are not yet available.
* PRISM claim detection is pattern-based; statements are shown with page references for analyst review.
