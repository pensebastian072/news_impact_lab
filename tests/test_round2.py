"""Round-2 guards (PREREG_ROUND2.md), on made-up prices where the right answer is known."""
from __future__ import annotations

import sys
import tempfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from nil import config, lse, study  # noqa: E402
from nil.grid import build_grid, fill_short_gaps  # noqa: E402
from nil.load import corrupt_days  # noqa: E402

NY = "America/New_York"
JUMP = np.log(1.01)


def _bars(start_utc: str, days: int, drop=None, jumps=(), day_level=False, seed=0) -> pd.DataFrame:
    """One bar per UTC minute with small noise; `drop(local)` removes bars (closed market)."""
    n = days * 1440
    ts = pd.date_range(start_utc, periods=n, freq="min", tz="UTC")
    rng = np.random.default_rng(seed)
    steps = rng.normal(0, 0.0002, n)
    for j in jumps:
        steps[ts.get_loc(pd.Timestamp(j, tz="UTC"))] += JUMP
    close = 100 * np.exp(np.cumsum(steps))
    if day_level:                      # every bar of a New York day closes at 100 + its ordinal
        local_day = ts.tz_convert(NY).tz_localize(None).normalize()
        close = 100.0 + (local_day - pd.Timestamp("2024-01-01")).days.to_numpy()
    opn = np.r_[close[0], close[:-1]]
    df = pd.DataFrame({"timestamp": ts, "open": opn, "close": close})
    if drop is not None:
        df = df[~drop(df["timestamp"].dt.tz_convert(NY))].reset_index(drop=True)
    return df


def _futures_closed(local: pd.Series) -> np.ndarray:
    """CME-like hours: shut 17:00-18:00 daily, Friday 17:00 to Sunday 18:00."""
    h, wd = local.dt.hour.to_numpy(), local.dt.day_of_week.to_numpy()
    return (h == 17) | (wd == 5) | ((wd == 4) & (h >= 17)) | ((wd == 6) & (h < 18))


def _news(*local_times: str) -> pd.DataFrame:
    ts = [pd.Timestamp(t, tz=NY).tz_convert("UTC") for t in local_times]
    return pd.DataFrame({"id": [str(i) for i in range(len(ts))], "ts": ts,
                         "headline": ["Fed cuts rates"] * len(ts), "source": ["x"] * len(ts)})


def _events(bars: pd.DataFrame, news: pd.DataFrame):
    grid = build_grid(bars, "24h_ny", fill_limit=15)
    ev = study.add_round2_flags(study.build_events(news, grid))
    return grid, ev


def _slot(grid, local: str) -> int:
    t = pd.Timestamp(local)
    di = int(np.searchsorted(grid.days, np.datetime64(t.normalize().date(), "D")))
    return di * 1440 + t.hour * 60 + t.minute


# ------------------------------------------------------------------- fill limit
def test_fill_short_gaps_fills_up_to_the_limit_only():
    x = np.array([1.0] + [np.nan] * 15 + [2.0] + [np.nan] * 16 + [3.0, np.nan])
    y = fill_short_gaps(x, 15)
    assert np.all(y[1:16] == 1.0)                          # 15 missing: filled
    assert np.all(np.isnan(y[17:33]))                      # 16 missing: closed, all unknown
    assert y[33] == 3.0 and np.isnan(y[34])                # nothing after: unknown


def _between(local: pd.Series, a: str, b: str) -> np.ndarray:
    naive = local.dt.tz_localize(None)
    return ((naive >= pd.Timestamp(a)) & (naive < pd.Timestamp(b))).to_numpy()


def test_long_gap_is_a_closed_market_and_a_short_gap_is_filled():
    def drop(local):
        return (_between(local, "2024-02-05 12:00", "2024-02-05 12:10")      # 10 minutes
                | _between(local, "2024-02-05 14:00", "2024-02-05 14:20"))   # 20 minutes

    bars = _bars("2024-01-01 05:00", 40, drop=drop)
    news = _news("2024-02-05 12:05:10", "2024-02-05 14:05:10", "2024-02-05 13:50:10",
                 "2024-02-05 14:21:10", "2024-02-05 14:20:10")
    grid, ev = _events(bars, news)
    s = _slot(grid, "2024-02-05 11:59")
    assert np.all(grid.price[s + 1:s + 11] == grid.price[s])        # 10-minute gap filled
    g = _slot(grid, "2024-02-05 14:00")
    assert np.all(np.isnan(grid.price[g:g + 20]))                  # 20-minute gap unknown
    assert np.isfinite(grid.price[g + 20]) and np.isnan(grid.r[g + 20])   # first move dropped
    inside_short, inside_long, before_long, after_long, reopen = range(5)
    assert bool(ev["measured"].iloc[inside_short])
    assert not bool(ev["measured"].iloc[inside_long]) and np.isnan(ev["ret_1"].iloc[inside_long])
    assert np.isfinite(ev["z_5"].iloc[before_long])                 # 13:50-13:54 is open
    assert np.isnan(ev["z_15"].iloc[before_long])                   # 13:50-14:04 crosses it
    assert np.isnan(ev["ret_15"].iloc[before_long])
    assert np.isfinite(ev["z_1"].iloc[after_long])
    assert np.isnan(ev["ret_pre30"].iloc[after_long]) and np.isnan(ev["z_pre30"].iloc[after_long])
    assert np.isnan(ev["ret_1"].iloc[reopen])                       # the reopening move


def test_daily_break_and_weekend_are_closed():
    bars = _bars("2024-01-01 05:00", 45, drop=_futures_closed)
    news = _news("2024-02-07 17:30:10", "2024-02-07 18:00:10", "2024-02-07 18:01:10",
                 "2024-02-07 16:50:10", "2024-02-10 12:00:00", "2024-02-07 18:20:10")
    grid, ev = _events(bars, news)
    in_break, at_open, after_open, before_close, saturday, near_open = range(6)
    assert bool(ev["in_session"].iloc[in_break]) and not bool(ev["measured"].iloc[in_break])
    assert np.isnan(ev["ret_1"].iloc[at_open])
    assert np.isfinite(ev["ret_1"].iloc[after_open]) and np.isfinite(ev["z_1"].iloc[after_open])
    assert np.isfinite(ev["z_5"].iloc[before_close]) and np.isnan(ev["z_15"].iloc[before_close])
    assert not bool(ev["measured"].iloc[saturday])
    # H1 windows may not cross the break: the half hour before 18:20 does
    ref = study.reference(grid)
    h = study._h1_arrays(ev, grid, ref)
    assert np.isfinite(h["post"][near_open]) and np.isnan(h["pre"][near_open])
    assert np.isfinite(h["post"][before_close]) and np.isfinite(h["pre"][before_close])


def test_strict_window_mean_needs_every_minute():
    mat = np.array([[1.0, 2.0, np.nan], [1.0, 2.0, 3.0]])
    taus = np.array([0, 1, 2])
    loose = study._window_mean(mat, taus, 0, 2)
    strict = study._window_mean(mat, taus, 0, 2, strict=True)
    assert loose[0] == 1.5 and np.isnan(strict[0]) and strict[1] == 2.0


# ------------------------------------------------------------------- New York clock
def test_new_york_clock_across_the_spring_clock_change():
    # A 1 percent jump at 08:30 New York on Friday 8 March (EST, 13:30 UTC) and on
    # Monday 11 March 2024 (EDT, 12:30 UTC). Both land in the same slot of the day.
    bars = _bars("2024-01-20 05:00", 60, jumps=("2024-03-08 13:30", "2024-03-11 12:30"))
    news = _news("2024-03-08 08:30:20", "2024-03-11 08:30:20", "2024-03-11 09:30:20")
    grid, ev = _events(bars, news)
    assert list(ev["col"].iloc[:2]) == [510, 510]
    assert abs(ev["ret_1"].iloc[0] - JUMP * 1e4) < 15
    assert abs(ev["ret_1"].iloc[1] - JUMP * 1e4) < 15
    assert abs(ev["ret_1"].iloc[2]) < 15                    # 13:30 UTC on Monday is 09:30
    s = _slot(grid, "2024-03-10 02:00")                     # this hour does not exist
    assert np.all(np.isnan(grid.price[s:s + 60]))
    assert np.isfinite(grid.price[s - 1]) and np.isnan(grid.r[s + 60])


def test_repeated_hour_in_autumn_is_left_out():
    bars = _bars("2024-10-01 04:00", 40)
    grid = build_grid(bars, "24h_ny", fill_limit=15)
    s = _slot(grid, "2024-11-03 01:00")
    assert np.isfinite(grid.price[s - 1])
    assert np.all(np.isnan(grid.price[s:s + 60]))
    assert np.isfinite(grid.price[s + 60]) and np.isnan(grid.r[s + 60])
    assert len(grid.days) == len(pd.date_range(grid.days[0], grid.days[-1]))   # every day


def test_corrupt_day_follows_the_new_york_day():
    bars = _bars("2024-01-01 05:00", 4)
    late = bars["timestamp"].dt.tz_convert(NY)
    stretch = bars.index[_between(late, "2024-01-02 21:00", "2024-01-02 21:20")]
    bars.loc[stretch, "close"] = 140.0                       # 02:00-02:20 UTC on 3 January
    assert corrupt_days(bars, NY) == {pd.Timestamp("2024-01-02")}
    assert corrupt_days(bars) == {pd.Timestamp("2024-01-03", tz="UTC")}


# ------------------------------------------------------------------- forward returns
def test_next_days_count_only_days_with_prices():
    bars = _bars("2024-01-01 05:00", 50, drop=_futures_closed, day_level=True)
    grid = build_grid(bars, "24h_ny", fill_limit=15)
    fwd = study._forward(grid, reopen_moves=True)       # steps sit at reopenings here
    row = {str(d): i for i, d in enumerate(grid.days)}
    fri, sat, sun = row["2024-02-09"], row["2024-02-10"], row["2024-02-11"]
    c = grid.closes()
    assert np.isnan(c[sat]) and np.isfinite(c[sun])
    assert np.isclose(fwd[1][fri], np.log(c[sun] / c[fri]))            # skips Saturday
    assert np.isnan(fwd[1][sat])
    assert np.isclose(fwd[5][fri], np.log(c[row["2024-02-15"]] / c[fri]))   # Sun..Thu
    rank = study._price_day_rank(grid)
    assert rank[sun] - rank[fri] == 1


def test_roll_jump_at_a_reopening_stays_out_of_later_returns():
    # Flat prices, then a 1 percent step at the Monday 18:00 reopening (a contract roll).
    bars = _bars("2024-01-01 05:00", 50, drop=_futures_closed, day_level=True)
    bars["close"] = 100.0
    local = bars["timestamp"].dt.tz_convert(NY).dt.tz_localize(None)
    bars.loc[(local >= pd.Timestamp("2024-02-12 18:00")).to_numpy(), "close"] = 101.0
    grid = build_grid(bars, "24h_ny", fill_limit=15)
    row = {str(d): i for i, d in enumerate(grid.days)}
    mon = row["2024-02-12"]
    with_roll = study._forward(grid, reopen_moves=True)
    without = study._forward(grid)
    assert np.isclose(with_roll[1][row["2024-02-09"]], 0.0)          # Fri -> Sun: before it
    assert np.isclose(with_roll[1][row["2024-02-11"]], np.log(1.01))   # Sun -> Mon: Monday's close is after 18:00
    assert np.isclose(without[1][row["2024-02-11"]], 0.0)
    assert np.isclose(study._day_log_closes(grid)[mon], study._day_log_closes(grid)[mon - 1])


# ------------------------------------------------------------------- flags
def test_scheduled_flag_and_time_of_day():
    cases = [  # (UTC time, topic, scheduled, bucket)
        ("2024-03-08 13:30:30", "macro_data", True, "early"),     # 08:30:30 EST
        ("2024-03-11 12:34:59", "macro_data", True, "early"),     # 08:34:59 EDT
        ("2024-03-11 12:35:00", "macro_data", False, "early"),    # 08:35:00 EDT
        ("2024-03-11 14:04:59", "macro_data", True, "regular"),   # 10:04:59 EDT
        ("2024-03-11 13:30:30", "macro_data", False, "regular"),  # 09:30:30 EDT
        ("2024-03-08 13:30:30", "fed_rates", False, "early"),
        ("2024-03-11 20:00:00", "other", False, "late"),          # 16:00 EDT
        ("2024-03-12 07:59:59", "other", False, "late"),          # 03:59:59 EDT
        ("2024-03-12 08:00:00", "other", False, "early"),         # 04:00 EDT
    ]
    ev = pd.DataFrame({"ts": pd.to_datetime([c[0] for c in cases], utc=True),
                       "topic": [c[1] for c in cases]})
    ev = study.add_round2_flags(ev)
    assert list(ev["scheduled"]) == [c[2] for c in cases]
    assert list(ev["bucket"]) == [c[3] for c in cases]


def test_copper_word_rule():
    import re

    rx = re.compile(config.COPPER_PATTERN, re.IGNORECASE)
    assert rx.search("Copper hits record on supply fears")
    assert rx.search("Freeport: COPPER output falls")
    assert not rx.search("Coppermine Inc. files report")


# ------------------------------------------------------------------- downloader plan
def test_download_windows_cover_the_sample_and_never_2026():
    w = lse.windows()
    assert w[0][0] == date(2021, 11, 1) and w[-1][1] == date(2025, 12, 31)
    assert all(b.year < 2026 for _, b in w)
    assert all((b - a).days <= 2 for a, b in w)
    assert all((w[i + 1][0] - w[i][1]).days == 1 for i in range(len(w) - 1))


def test_covered_days_ignores_probes_and_truncated_responses():
    old = lse.RAW
    with tempfile.TemporaryDirectory() as tmp:
        lse.RAW = Path(tmp)
        try:
            d = lse.RAW / "SP500.F"
            d.mkdir()
            for name in ("2021-11-01_2021-11-02.json.gz", "2021-11-01_2021-11-01T120000.json.gz",
                         "2021-11-04_2021-11-06.truncated.json.gz"):
                (d / name).write_bytes(b"")
            assert lse.covered_days("SP500.F") == {date(2021, 11, 1), date(2021, 11, 2)}
        finally:
            lse.RAW = old
