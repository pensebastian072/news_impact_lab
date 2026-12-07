"""Read headlines and 1-minute bars from the partitioned store.

Layout expected under config.SRC:
  news/year=YYYY/month=MM/news.parquet
      columns: id, created_at, headline, source, symbols (comma separated)
  bars_1Min/symbol=SYM/year=YYYY/month=MM/bars.parquet
      columns: timestamp (UTC, start of the minute), open, close, ...

Holdout years are skipped at the file level, so they are never opened.
"""
from __future__ import annotations

import pandas as pd

from . import config


def _year_of(path) -> int:
    for part in path.parts:
        if part.startswith("year="):
            return int(part.split("=")[1])
    raise ValueError(f"no year= partition in {path}")


def load_news(symbol: str) -> pd.DataFrame:
    """Headlines tagged with `symbol`, sorted by time. Columns: id, ts, headline, source."""
    files = sorted((config.SRC / "news").glob("year=*/month=*/news.parquet"))
    frames = [
        pd.read_parquet(f, columns=["id", "created_at", "headline", "source", "symbols"])
        for f in files
        if config.year_allowed(_year_of(f))
    ]
    if not frames:
        raise FileNotFoundError(f"no news files under {config.SRC / 'news'}")
    df = pd.concat(frames, ignore_index=True)
    df["ts"] = pd.to_datetime(df["created_at"], utc=True)
    tagged = df["symbols"].fillna("").str.split(",").map(lambda s: symbol in s)
    has_text = df["headline"].fillna("").str.strip().ne("")
    in_range = (df["ts"] >= pd.Timestamp(config.START, tz="UTC")) & (
        df["ts"] < pd.Timestamp(config.END, tz="UTC")
    )
    df = df[tagged & has_text & in_range].drop_duplicates("id")
    df = df.sort_values("ts", kind="stable").reset_index(drop=True)
    return df[["id", "ts", "headline", "source"]]


def load_copper_news() -> pd.DataFrame:
    """Round-2 copper set: news tagged with any copper symbol whose headline says copper.

    Read from the fetched cache (config.COPPER_NEWS) and from the round-1 archive
    (config.SRC/news), deduplicated on id. Same columns as load_news.
    """
    files = [f for root in (config.COPPER_NEWS, config.SRC / "news")
             for f in sorted(root.glob("year=*/month=*/news.parquet"))
             if config.year_allowed(_year_of(f))]
    frames = [pd.read_parquet(f, columns=["id", "created_at", "headline", "source", "symbols"])
              for f in files]
    if not frames:
        raise FileNotFoundError("no news files for the copper set")
    df = pd.concat(frames, ignore_index=True)
    df["id"] = df["id"].astype(str)
    df["ts"] = pd.to_datetime(df["created_at"], utc=True)
    wanted = set(config.COPPER_SYMBOLS)
    tagged = df["symbols"].fillna("").str.split(",").map(lambda s: bool(wanted & set(s)))
    copper = df["headline"].fillna("").str.contains(config.COPPER_PATTERN, case=False, regex=True)
    in_range = (df["ts"] >= pd.Timestamp(config.START, tz="UTC")) & (
        df["ts"] < pd.Timestamp(config.END, tz="UTC")
    )
    df = df[tagged & copper & in_range].drop_duplicates("id")
    df = df.sort_values("ts", kind="stable").reset_index(drop=True)
    return df[["id", "ts", "headline", "source"]]


def load_bars(symbol: str, src=None, start: str | None = None,
              day_tz: str | None = None) -> pd.DataFrame:
    """1-minute bars for `symbol`, sorted. Columns: timestamp (UTC), open, close.

    Round 1 calls this with the defaults. Round 2 passes its own store, its earlier
    start (for the baseline) and the New York clock for the corrupt-bar day.
    """
    src = config.SRC if src is None else src
    start = config.START if start is None else start
    base = src / "bars_1Min" / f"symbol={symbol}"
    files = sorted(base.glob("year=*/month=*/bars.parquet"))
    frames = [
        pd.read_parquet(f, columns=["timestamp", "open", "close"])
        for f in files
        if config.year_allowed(_year_of(f), start)
    ]
    if not frames:
        raise FileNotFoundError(f"no bar files under {base}")
    df = pd.concat(frames, ignore_index=True)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    in_range = (df["timestamp"] >= pd.Timestamp(start, tz="UTC")) & (
        df["timestamp"] < pd.Timestamp(config.END, tz="UTC")
    )
    df = df[in_range].drop_duplicates("timestamp").sort_values("timestamp")
    df = df.reset_index(drop=True)
    bad = corrupt_days(df, day_tz)
    df = df[~_day(df, day_tz).isin(bad)].reset_index(drop=True)
    df.attrs["corrupt_days"] = len(bad)
    return df


def _day(df: pd.DataFrame, tz: str | None) -> pd.Series:
    """Calendar day of each bar: UTC (round 1) or local to `tz` (round 2)."""
    if tz is None:
        return df["timestamp"].dt.floor("D")
    return df["timestamp"].dt.tz_convert(tz).dt.tz_localize(None).dt.normalize()


def corrupt_days(df: pd.DataFrame, tz: str | None = None) -> set:
    """Days whose bars cannot be trusted. Decided from prices alone.

    A day is dropped when, among bars one minute apart, it has
    config.CORRUPT_MISMATCH_BARS or more closes that sit more than
    config.CORRUPT_MISMATCH away from the next bar's open, or any one-minute
    move above config.CORRUPT_JUMP. Real fast markets do neither: the next
    trade prints near the last one, and a 5 percent minute is a broken print.
    The day is the UTC day (round 1) or the calendar day in `tz` (round 2).
    """
    nxt = (df["timestamp"].shift(-1) - df["timestamp"]).dt.total_seconds() == 60
    prv = (df["timestamp"] - df["timestamp"].shift(1)).dt.total_seconds() == 60
    close, open_next = df["close"], df["open"].shift(-1)
    mismatch = nxt & ((close / open_next - 1).abs() > config.CORRUPT_MISMATCH)
    jump = prv & ((close / close.shift(1) - 1).abs() > config.CORRUPT_JUMP)
    day = _day(df, tz)
    per_day = mismatch.groupby(day).sum()
    return set(per_day[per_day >= config.CORRUPT_MISMATCH_BARS].index) | set(day[jump])
