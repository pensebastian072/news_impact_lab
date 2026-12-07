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


def year_allowed(year: int, start: str = START) -> bool:
    """True when a partition year may be read (holdout years are skipped)."""
    import pandas as pd

    if year < pd.Timestamp(start).year:
        return False
    return HOLDOUT_UNLOCK or year < pd.Timestamp(HOLDOUT_START).year


# ------------------------------------------------------------------------ round 2
# PREREG_ROUND2.md. Separate from the round-1 values above, which stay as they are.
# Prices: London Strategic Edge one-minute candles, converted by nil.lse into the same
# partition layout as round 1, under ROUND2_SRC. Copper headlines: nil.copper_news.
ROUND2_SRC = Path(os.environ.get("NEWS_IMPACT_ROUND2_SRC", str(ROOT / "data" / "lse_bars")))
COPPER_NEWS = Path(os.environ.get("NEWS_IMPACT_COPPER_NEWS", str(ROOT / "data" / "news_copper")))
OUT2 = OUT / "round2"

ROUND2_BARS_START = "2021-11-01"     # so January 2022 has a baseline; END still applies
ROUND2_FILL_LIMIT_MIN = 15           # a longer gap without a bar is a closed market
ROUND2_THIN_HEADLINES = 300          # fewer measured headlines: reported, no verdict
ROUND2_THIN_DAYS = 100
ROUND2_C0_MAX_BASELINE = 1.5         # baseline check above this: prices not usable
ROUND2_C1_MIN_CORR = 0.8             # SP500.F vs Alpaca SPY, regular hours of 2024
ROUND2_C1_SHIFT_RATIO = 0.5          # "clearly less": both one-minute shifts below half

COPPER_SYMBOLS = ("CPER", "COPX", "FCX", "SCCO", "TECK", "BHP", "RIO")
COPPER_PATTERN = r"\bcopper\b"
COPPER_NEWS_START = "2022-01-01"

ROUND2: dict[str, dict[str, str]] = {
    "ES": {"news": "SPY", "dataset": "futures", "symbol": "SP500.F", "session": "24h_ny"},
    "NQ": {"news": "QQQ", "dataset": "futures", "symbol": "NASDAQ100.F", "session": "24h_ny"},
    "GC": {"news": "GLD", "dataset": "futures", "symbol": "GOLD.F", "session": "24h_ny"},
    "CL": {"news": "USO", "dataset": "futures", "symbol": "CRUDEOIL.F", "session": "24h_ny"},
    "HG": {"news": "copper set", "dataset": "futures", "symbol": "COPPER.F", "session": "24h_ny"},
    "BTC": {"news": "BTCUSD", "dataset": "crypto", "symbol": "BTC/USD", "session": "24h_ny"},
}

# Time of day of a headline, New York clock, minutes after midnight [from, to).
BUCKETS = {"regular": (9 * 60 + 30, 16 * 60), "early": (4 * 60, 9 * 60 + 30)}  # rest = late
# Scheduled data headline: topic macro_data, published in one of these New York spans.
SCHEDULED_SPANS = (("08:30:00", "08:34:59"), ("10:00:00", "10:04:59"))
