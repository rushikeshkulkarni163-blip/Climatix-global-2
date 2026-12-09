"""Repository configuration.

The data repository lives outside the code base (on the Desktop, as the brief
requires). Its location is configurable so the API never exposes or depends on
an absolute path in its responses.
"""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(os.environ.get(
    "SRI_REPO_ROOT",
    str(Path.home() / "Desktop" / "Climactix" / "Sustainability_Intelligence_Repository"),
))

ORIGINALS = REPO_ROOT / "01_Original_Reports"
TEXT = REPO_ROOT / "02_Extracted_Text"
PROFILES = REPO_ROOT / "03_Company_Profiles"
DISCLOSURES = REPO_ROOT / "04_ESG_Disclosure_Data"
SCORING = REPO_ROOT / "05_Climactix_Scoring"
BENCHMARKS = REPO_ROOT / "06_Sector_Benchmarks"
COMPARATIVE = REPO_ROOT / "07_Comparative_Analysis"
DASHBOARDS = REPO_ROOT / "08_Dashboards"
DATABASE = REPO_ROOT / "09_Database"
API_DIR = REPO_ROOT / "10_API_Integration"
AUDIT = REPO_ROOT / "11_Audit_Logs"

DB_PATH = Path(os.environ.get("SRI_DB_PATH", str(DATABASE / "climactix_sri.sqlite")))

SOURCES_FILE = Path(__file__).with_name("sources.json")

# Identifies the fetcher honestly; does not impersonate a browser.
USER_AGENT = "Mozilla/5.0 (compatible; ClimateDisclosureFetcher/1.0; research use)"
REQUEST_DELAY_S = 2.0

SOURCE_SITE = "https://www.sustainabilityreports.com"

ENGINE_VERSION = "sri-extract-1.0"
SCORING_VERSION = "climactix-disclosure-score-1.0"
