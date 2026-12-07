"""Timing and leak guards, on made-up prices where the right answer is known."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nil import config, study  # noqa: E402
from nil.grid import Windows, build_grid  # noqa: E402
from nil.topics import classify  # noqa: E402


def _fund_bars(n_days: int = 40, jump_day: int = 35, jump_minute: int = 120,
               jump: float = 0.01, seed: int = 0) -> pd.DataFrame:
    """Regular-hours bars with small noise and one known jump."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2024-01-02", periods=n_days)
    rows, price = [], 100.0
    for d_i, day in enumerate(days):
        start = pd.Timestamp(day.date(), tz="America/New_York") + pd.Timedelta(hours=9, minutes=30)
        for m in range(390):
            opn = price
            price *= float(np.exp(rng.normal(0, 0.0002)))
            if d_i == jump_day and m == jump_minute:
                price *= 1 + jump
            rows.append((start + pd.Timedelta(minutes=m), opn, price))
    df = pd.DataFrame(rows, columns=["timestamp", "open", "close"])
    df["timestamp"] = df["timestamp"].dt.tz_convert("UTC")
    return df


def _news(day, minute: int, second: int = 20) -> pd.DataFrame:
    ts = (pd.Timestamp(day.date(), tz="America/New_York")
          + pd.Timedelta(hours=9, minutes=30 + minute, seconds=second)).tz_convert("UTC")
    return pd.DataFrame({"id": ["1"], "ts": [ts], "headline": ["Fed cuts rates"], "source": ["x"]})


def test_jump_lands_in_the_headline_minute_not_before():
    bars = _fund_bars()
    grid = build_grid(bars, "rth")
    day = pd.bdate_range("2024-01-02", periods=40)[35]
    ev = study.build_events(_news(day, 120), grid)
    assert bool(ev["measured"].iloc[0])
    assert abs(ev["ret_1"].iloc[0] - np.log(1.01) * 1e4) < 15      # the jump, in basis points
    assert abs(ev["ret_pre30"].iloc[0]) < 40                       # nothing before it
    assert ev["z_15"].iloc[0] > 5


def test_headline_one_minute_late_sees_the_jump_as_earlier():
    bars = _fund_bars()
    grid = build_grid(bars, "rth")
    day = pd.bdate_range("2024-01-02", periods=40)[35]
    ev = study.build_events(_news(day, 121), grid)
    assert abs(ev["ret_1"].iloc[0]) < 15                           # jump is not in the reaction
    assert ev["ret_pre30"].iloc[0] > 80                            # it shows up as "before"


def test_baseline_uses_earlier_days_only():
    quiet = build_grid(_fund_bars(jump=0.0), "rth")
    loud = build_grid(_fund_bars(jump=0.05), "rth")
    width = quiet.width
    day35 = slice(35 * width, 36 * width)
    day36 = slice(36 * width, 37 * width)
    assert np.allclose(quiet.sig2[day35], loud.sig2[day35], equal_nan=True)
    assert np.nansum(loud.sig2[day36]) > np.nansum(quiet.sig2[day36])


def test_window_never_crosses_into_the_next_day():
    grid = build_grid(_fund_bars(), "rth")
    win = Windows(grid)
    day = pd.bdate_range("2024-01-02", periods=40)[30]
    ev = study.build_events(_news(day, 380), grid)                 # 10 minutes before the close
    assert np.isfinite(ev["z_5"].iloc[0])
    assert np.isnan(ev["z_15"].iloc[0]) and np.isnan(ev["z_60"].iloc[0])
    e = ev["e"].values
    assert np.isnan(win.ret(e, 0, 60)[0])


def test_first_minute_of_the_day_is_measured_from_the_open():
    grid = build_grid(_fund_bars(), "rth")
    day = pd.bdate_range("2024-01-02", periods=40)[30]
    ev = study.build_events(_news(day, 0), grid)
    assert np.isfinite(ev["ret_1"].iloc[0])
    assert np.isnan(ev["ret_pre30"].iloc[0])


def test_out_of_hours_headline_is_not_measured():
    grid = build_grid(_fund_bars(), "rth")
    day = pd.bdate_range("2024-01-02", periods=40)[30]
    ev = study.build_events(_news(day, -45), grid)                 # 08:45 New York
    assert not bool(ev["in_session"].iloc[0])
    assert not bool(ev["measured"].iloc[0])


def test_holdout_years_are_not_readable_by_default():
    assert not config.HOLDOUT_UNLOCK
    assert config.year_allowed(2025)
    assert not config.year_allowed(2026)
    assert not config.year_allowed(2021)


def test_topics():
    assert classify("Fed's Powell says rates will stay high") == ("fed_rates", False)
    assert classify("Oil jumps after Iran closes Strait of Hormuz") == ("geopolitics", True)
    assert classify("Stocks tumble into the close") == ("market_wrap", True)
    assert classify("A quiet afternoon") == ("other", False)


def test_corrupt_day_is_dropped_and_a_fast_real_day_is_kept():
    from nil.load import corrupt_days

    bars = _fund_bars(n_days=3, jump_day=1, jump_minute=100, jump=0.03)   # a real 3 percent minute
    assert corrupt_days(bars) == set()
    broken = bars.copy()
    day2 = broken["timestamp"].dt.floor("D") == broken["timestamp"].dt.floor("D").max()
    idx = broken.index[day2][50:70]
    broken.loc[idx, "close"] = 140.0                                      # closes stuck far from the opens
    assert len(corrupt_days(broken)) == 1
