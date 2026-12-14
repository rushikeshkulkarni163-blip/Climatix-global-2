# Validation report — Climate Intelligence OS

Run 2026-12-11 00:06 UTC by `python -m sri.intel.validate` over the repository database and the Terminal export.

Each check is re-done independently of the build where possible: the PDF hash is recomputed, verified values are searched again in the raw page text, USD conversions are recomputed from ECB rates, the 2030 scenario cost is recomputed by hand, and UI results come from a browser run over every product page.

| Check | What is verified |
|---|---|
| report | Official PDF present; SHA-256 recomputed and equal to the registry; source URL recorded |
| extraction | Every analyst-verified GHG and financial value appears in the raw text of its cited page |
| impact | Every reported operational value (energy, water, waste, production, KPIs, prior-year GHG) — its table row's numbers re-found in the raw text of the cited page |
| metrics | value = reported × unit scale; USD = value × ECB rate (recomputed for the fiscal period); intensity = Scope 1+2 ÷ revenue |
| evidence | Every cited page exists in the document |
| products | ORBIT, VECTOR, PRISM, ATLAS, SIGNAL, LEDGER, NEXUS, IMPACT outputs present for the company ID (PULSE runs on these) |
| scoring | CIS within 1–100 with a grade, ≥ 70% rated weight, Environmental Performance rated and Efficiency or Transition rated — or not rated with no score |
| scenarios | 1.5°C 2030 gross cost = verified Scope 1+2 × price; nothing modelled when emissions are not verified |
| ui | All ten product pages render for the company with no script error, no undefined/NaN, and the company context carried |

## Deep validation — 22 companies across all sectors

| Company | Sector | report | extraction | impact | metrics | evidence | products | scoring | scenarios | ui | Verified values | CIS | VECTOR |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tata Steel | Manufacturing | pass | pass | pass | pass | pass | pass | pass | pass | pass | 3 | 32 CCC | modelled |
| Holcim | Manufacturing | pass | pass | pass | pass | pass | pass | pass | pass | pass | 4 | not rated | modelled |
| UltraTech Cement | Manufacturing | pass | pass | pass | pass | pass | pass | pass | pass | pass | 5 | 24 CCC | modelled |
| NTPC | Energy & Power | pass | pass | pass | pass | pass | pass | pass | pass | pass | 4 | 25 CCC | modelled |
| Enel | Energy & Power | pass | pass | pass | pass | pass | pass | pass | pass | pass | 5 | 71 A | modelled |
| Reliance Industries | Energy & Power | pass | pass | pass | pass | pass | pass | pass | pass | pass | 3 | 43 B | modelled |
| Rio Tinto | Mining & Metals | pass | pass | pass | pass | pass | pass | pass | pass | pass | 6 | 52 BB | modelled |
| Vedanta Limited | Mining & Metals | pass | pass | pass | pass | pass | pass | pass | pass | pass | 4 | 27 CCC | modelled |
| AstraZeneca | Pharmaceuticals & Healthcare | pass | pass | pass | pass | pass | pass | pass | pass | pass | 6 | 88 AAA | modelled |
| HDFC Bank | Banking & Financial Services | pass | pass | pass | pass | pass | pass | pass | pass | pass | 3 | not rated | not_available |
| Allianz Group | Banking & Financial Services | pass | pass | pass | pass | pass | pass | pass | pass | pass | 5 | not rated | modelled |
| Apple | Technology & Telecommunications | pass | pass | pass | pass | pass | pass | pass | pass | pass | 3 | not rated | modelled |
| Wipro | Technology & Telecommunications | pass | pass | pass | pass | pass | pass | pass | pass | pass | 5 | 81 AA | modelled |
| H&M Group | Consumer & Retail | pass | pass | pass | pass | pass | pass | pass | pass | pass | 4 | not rated | modelled |
| Nestlé | Consumer & Retail | pass | pass | pass | pass | pass | pass | pass | pass | pass | 3 | not rated | emissions_only |
| DHL Group | Transportation & Logistics | pass | pass | pass | pass | pass | pass | pass | pass | pass | 5 | 66 A | modelled |
| Adani Ports and SEZ | Transportation & Logistics | pass | pass | pass | pass | pass | pass | pass | pass | pass | 5 | 52 BB | modelled |
| Lufthansa Group | Transportation & Logistics | pass | pass | pass | pass | pass | pass | pass | pass | pass | 5 | 37 B | modelled |
| Yara International | Agriculture & Food Production | pass | pass | pass | pass | pass | pass | pass | pass | pass | 6 | 41 B | modelled |
| Olam Group | Agriculture & Food Production | pass | pass | pass | pass | pass | pass | pass | pass | pass | 2 | not rated | not_available |
| Skanska | Infrastructure & Real Estate | pass | pass | pass | pass | pass | pass | pass | pass | pass | 5 | 67 A | modelled |
| Godrej Properties | Infrastructure & Real Estate | pass | pass | pass | pass | pass | pass | pass | pass | pass | 1 | not rated | not_available |

Sectors covered by the sample: 10 (Agriculture & Food Production, Banking & Financial Services, Consumer & Retail, Energy & Power, Infrastructure & Real Estate, Manufacturing, Mining & Metals, Pharmaceuticals & Healthcare, Technology & Telecommunications, Transportation & Logistics).

## Full repository

| Check | Companies passing |
|---|---|
| report | 55 / 55 |
| extraction | 55 / 55 |
| impact | 55 / 55 |
| metrics | 55 / 55 |
| evidence | 55 / 55 |
| products | 55 / 55 |
| scoring | 55 / 55 |
| scenarios | 55 / 55 |
| ui | 55 / 55 |

Failures: 0.

UI run: 2026-12-09T16:39:45.536Z · Chromium (Playwright) · 1440x1000 · 550 of 550 pages passed.

## Module 11 score changes from this build

Analyst verification of Scope 1/2 figures added for eight high-emitting companies (needed by VECTOR). Verified figures earn full indicator credit and raise the confidence component for verified core metrics.

| Company | Before | After | Confidence before → after |
|---|---|---|---|
| BASF | 68.9 (A) | 70.0 (A) | 53.8 → 81.6 |
| DHL Group | 66.1 (A) | 67.1 (A) | 60.7 → 88.7 |
| Hindalco Industries | 42.7 (B) | 43.7 (B) | 59.9 → 89.6 |
| Holcim | 77.5 (AA) | 79.0 (AA) | 63.1 → 91.9 |
| Lufthansa Group | 65.2 (A) | 66.2 (A) | 61.4 → 89.3 |
| Tata Steel | 64.8 (BBB) | 65.8 (A) | 52.6 → 81.0 |
| Yara International | 68.1 (A) | 69.1 (A) | 59.9 → 87.8 |

## Automated tests

`python -m pytest -q tests` — repository API and scoring tests plus the intelligence-layer suite (`tests/test_intel.py`): verified-figure integrity, USD conversion, no paths or third-party index names in exports, missing data never zero, no invented suppliers, dated/historical SIGNAL, labelled demonstration portfolio, VECTOR formula by hand, price interpolation, CIS rules, PRISM missing ≠ greenwashing, ORBIT preparedness cap, JavaScript ↔ Python VECTOR parity for every company and scenario, and the /api/v1/intel endpoints.
