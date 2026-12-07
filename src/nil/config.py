"""Fixed study parameters.

Every value here is set in PREREG.md and was chosen before any outcome was
computed. Changing one is a new experiment and belongs under "Deviations".
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Folder that holds news/ and bars_1Min/ in the partition layout described in
# the README. Point NEWS_IMPACT_SRC at your own copy.
SRC = Path(os.environ.get("NEWS_IMPACT_SRC", str(ROOT / "data" / "raw")))
OUT = ROOT / "out"

START = "2022-01-01"
HOLDOUT_START = "2026-01-01"
HOLDOUT_UNLOCK = os.environ.get("NEWS_IMPACT_HOLDOUT_UNLOCK", "no").lower() == "yes"
END = "2100-01-01" if HOLDOUT_UNLOCK else HOLDOUT_START

ASSETS: dict[str, dict[str, str]] = {
    "SPY": {"news": "SPY", "bars": "SPY", "session": "rth"},
    "QQQ": {"news": "QQQ", "bars": "QQQ", "session": "rth"},
    "GLD": {"news": "GLD", "bars": "GLD", "session": "rth"},
    "USO": {"news": "USO", "bars": "USO", "session": "rth"},
    "BTC": {"news": "BTCUSD", "bars": "BTCUSD", "session": "24h"},
}

PRE_MIN = 30
POST_MIN = 60
HORIZONS = (1, 5, 15, 60)

VOL_LOOKBACK_DAYS = 60
VOL_MIN_DAYS = 20
TOD_SMOOTH_MIN = 5

# Corrupt-bar rule (deviation 1 in PREREG.md), decided from prices alone.
CORRUPT_MISMATCH = 0.005
CORRUPT_MISMATCH_BARS = 10
CORRUPT_JUMP = 0.05

BIG_Z = 2.0
FRESH_GAP_MIN = 30
THIN_TOPIC_DAYS = 30

# H1 windows, in minutes relative to the headline minute (inclusive).
POST_WINDOW = (0, 4)
NEAR_WINDOW = (-5, -1)
PRE_WINDOW = (-30, -6)

# H4 / H5 walk-forward test blocks: (start, end) half-years.
TEST_BLOCKS = [
    ("2023-01-01", "2023-07-01"),
    ("2023-07-01", "2024-01-01"),
    ("2024-01-01", "2024-07-01"),
    ("2024-07-01", "2025-01-01"),
    ("2025-01-01", "2025-07-01"),
    ("2025-07-01", "2026-01-01"),
]
EMBARGO_DAYS = 1
DIRECTION_MIN_Z = 1.0


def year_allowed(year: int) -> bool:
    """True when a partition year may be read (holdout years are skipped)."""
    import pandas as pd

    if year < pd.Timestamp(START).year:
        return False
    return HOLDOUT_UNLOCK or year < pd.Timestamp(HOLDOUT_START).year
