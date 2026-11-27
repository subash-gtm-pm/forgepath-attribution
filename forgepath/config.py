"""Paths, fiscal calendar, and the knobs the warehouse and the dashboard share."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("FORGEPATH_DATA", ROOT / "data"))
RAW_DIR = Path(os.environ.get("RAW_DIR", DATA_DIR / "raw"))
DERIVED_DIR = Path(os.environ.get("DERIVED_DIR", DATA_DIR / "derived"))
WAREHOUSE_PATH = Path(os.environ.get("DUCKDB_PATH", DATA_DIR / "warehouse.duckdb"))
CREDITS_PATH = DERIVED_DIR / "channel_credits.parquet"

SEED = int(os.environ.get("FORGEPATH_SEED", "42"))

# Fiscal window the simulator and the dbt vars both use. Dates are UTC, naive.
FY_START = datetime(2025, 10, 1, 0, 0, 0)
AS_OF = datetime(2026, 10, 15, 12, 0, 0)
AS_OF_DATE = "2026-10-15"

DEFAULT_LOOKBACK_DAYS = 180
LOOKBACK_DAYS = (90, 180, 365)
DEFAULT_HALF_LIFE_DAYS = 14
HALF_LIFE_DAYS = (7, 14, 30)
GROSS_MARGIN = 0.78

# Annual media budgets. Click counts times CPC are exact dollars.
MEDIA_BUDGET = {
    "srch_brand": 90_000.0,
    "srch_nonbrand_workflow": 280_000.0,
    "srch_competitor": 70_000.0,
    "li_awareness_vp_ops": 220_000.0,
    "li_retarget_demo": 80_000.0,
    "li_thought_leadership": 30_000.0,
}

# Monthly program cost, outside the ad platforms. Twelve fiscal months.
OPEX_MONTHLY = {
    "sdr": ("people", 58_000.0),
    "outbound_email": ("program", 4_500.0),
    "webinar": ("program", 12_000.0),
    "content": ("program", 15_000.0),
    "partner": ("program", 3_000.0),
}
