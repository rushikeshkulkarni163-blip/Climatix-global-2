# sustainability_intel — Sustainability Report Intelligence pipeline and API

The pipeline builds the Climactix Sustainability Intelligence Repository and serves it to the Terminal's Report intelligence modules (`climactix-global/src/app/console/reports/`). Data lives outside the code base, at `SRI_REPO_ROOT` (default `~/Desktop/Climactix/Sustainability_Intelligence_Repository`).

```bash
/opt/homebrew/bin/python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m sri.fetch          # download sources.json reports (robots.txt, rate-limited, identity + doc-type checks)
.venv/bin/python -m sri.run_extract    # text, disclosures, figures → 04_ESG_Disclosure_Data/raw
.venv/bin/python -m sri.build          # apply review → score → benchmark → SQLite, CSV, Excel, scorecards
.venv/bin/python -m sri.export_static  # Module 11 bundle → terminal-report-data.json
.venv/bin/python -m sri.intel.reference fetch   # ECB FX + ND-GAIN → 12_Reference_Data (once / to refresh)
.venv/bin/python -m sri.intel.build    # Climate Intelligence OS → DB tables, 13_Intelligence_OS, terminal-intel-data.json
.venv/bin/python -m sri.intel.validate # → VALIDATION_REPORT.md
.venv/bin/python -m pytest -q tests    # 42 tests
SRI_AUTH_MODE=terminal .venv/bin/uvicorn sri.api:app --port 8200   # /api/v1/... and /api/v1/intel/...
```

The intelligence layer (`sri/intel/`, ORBIT · VECTOR · PRISM · ATLAS · PULSE · SIGNAL · LEDGER · NEXUS and the Climate Intelligence Score) is described in [docs/INTELLIGENCE_OS.md](docs/INTELLIGENCE_OS.md).

| Module | Role |
|---|---|
| `sri/sources.json` | Report sources: company metadata, official URL, reporting period |
| `sri/fetch.py` | Acquisition and provenance (`11_Audit_Logs/download_manifest.json`) |
| `sri/taxonomy.py` | 8 dimensions, 63 indicators, frameworks, sector materiality modules |
| `sri/extract.py` | PDF text, disclosure detection, year-aligned table extraction, targets, assurance |
| `sri/review/ghg_verified.json` | Analyst-verified GHG figures (the build fails if a value is not on the cited row) |
| `sri/review/auto_rejected.json` | Auto figures rejected in the unit/magnitude review |
| `sri/review_tool.py` | Shows table rows for a pattern, used when reviewing figures |
| `sri/scoring.py` | Climactix disclosure score (methodology in `05_Climactix_Scoring/`) |
| `sri/build.py` | Benchmarks, SQLite (12 tables), exports |
| `sri/api.py` | FastAPI read API (see `10_API_Integration/README.md`) |
| `sri/review/financials_verified.json` | Analyst-verified revenue, EBITDA, operating profit and ETS coverage (verbatim-row check) |
| `sri/reference/` | Regulatory register, VECTOR scenario assumptions, sector profiles (versioned Climactix references) |
| `sri/intel/` | Intelligence layer: profile, evidence, products, CIS, build, validate, API — see docs/INTELLIGENCE_OS.md |

To add a pending report: place the official PDF in the repository, or fix its URL in `sources.json`, then rerun fetch, run_extract and build. Review its GHG rows with `python -m sri.review_tool <id> "scope [123]"` and add verified entries to `ghg_verified.json`.
