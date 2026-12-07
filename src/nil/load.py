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


def load_bars(symbol: str) -> pd.DataFrame:
    """1-minute bars for `symbol`, sorted. Columns: timestamp (UTC), open, close."""
    base = config.SRC / "bars_1Min" / f"symbol={symbol}"
    files = sorted(base.glob("year=*/month=*/bars.parquet"))
    frames = [
        pd.read_parquet(f, columns=["timestamp", "open", "close"])
        for f in files
        if config.year_allowed(_year_of(f))
    ]
    if not frames:
        raise FileNotFoundError(f"no bar files under {base}")
    df = pd.concat(frames, ignore_index=True)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    in_range = (df["timestamp"] >= pd.Timestamp(config.START, tz="UTC")) & (
        df["timestamp"] < pd.Timestamp(config.END, tz="UTC")
    )
    df = df[in_range].drop_duplicates("timestamp").sort_values("timestamp")
    df = df.reset_index(drop=True)
    bad = corrupt_days(df)
    df = df[~df["timestamp"].dt.floor("D").isin(bad)].reset_index(drop=True)
    df.attrs["corrupt_days"] = len(bad)
    return df


def corrupt_days(df: pd.DataFrame) -> set:
    """UTC days whose bars cannot be trusted. Decided from prices alone.

    A day is dropped when, among bars one minute apart, it has
    config.CORRUPT_MISMATCH_BARS or more closes that sit more than
    config.CORRUPT_MISMATCH away from the next bar's open, or any one-minute
    move above config.CORRUPT_JUMP. Real fast markets do neither: the next
    trade prints near the last one, and a 5 percent minute is a broken print.
    """
    nxt = (df["timestamp"].shift(-1) - df["timestamp"]).dt.total_seconds() == 60
    prv = (df["timestamp"] - df["timestamp"].shift(1)).dt.total_seconds() == 60
    close, open_next = df["close"], df["open"].shift(-1)
    mismatch = nxt & ((close / open_next - 1).abs() > config.CORRUPT_MISMATCH)
    jump = prv & ((close / close.shift(1) - 1).abs() > config.CORRUPT_JUMP)
    day = df["timestamp"].dt.floor("D")
    per_day = mismatch.groupby(day).sum()
    return set(per_day[per_day >= config.CORRUPT_MISMATCH_BARS].index) | set(day[jump])
