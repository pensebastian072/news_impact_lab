"""Copper headline set for round 2 (PREREG_ROUND2.md): Alpaca news, cached per month.

Fetches every news item tagged with any of config.COPPER_SYMBOLS, one calendar month at
a time, into config.COPPER_NEWS/year=YYYY/month=MM/news.parquet with the archive's
columns (id, created_at, headline, source, symbols). A month already on disk is skipped,
so the job resumes where it stopped. The "copper" word filter is applied at load time
(nil.load.load_copper_news), which also takes the same symbols from the round-1 archive.

Status 2026-12-07: the news API answered every 2022 to 2025 range with zero items (SPY
included, through alpaca-py and plain HTTP), so nothing could be fetched. The copper set
then comes from the archive alone; see Deviations in PREREG_ROUND2.md.

Needs alpaca-py and the data keys in the environment (APCA_API_KEY_ID,
APCA_API_SECRET_KEY). Data client only. Nothing dated 2026 is requested: the last
window ends at 2025-12-31 23:59:59 UTC.

  python -m nil.copper_news
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

import pandas as pd

from . import config

COLUMNS = ["id", "created_at", "headline", "source", "symbols"]


def months(start: str, end_exclusive: str):
    cur = datetime.fromisoformat(start).replace(day=1, tzinfo=timezone.utc)
    stop = datetime.fromisoformat(end_exclusive).replace(tzinfo=timezone.utc)
    while cur < stop:
        nxt = cur.replace(year=cur.year + (cur.month == 12), month=cur.month % 12 + 1)
        yield cur, min(nxt, stop) - timedelta(seconds=1)       # end inclusive
        cur = nxt


def fetch_all() -> None:
    from alpaca.data.historical.news import NewsClient
    from alpaca.data.requests import NewsRequest

    key, sec = os.environ.get("APCA_API_KEY_ID"), os.environ.get("APCA_API_SECRET_KEY")
    if not key or not sec:
        sys.exit("APCA_API_KEY_ID / APCA_API_SECRET_KEY are not set")
    client = NewsClient(key, sec)
    hi = pd.Timestamp(config.HOLDOUT_START, tz="UTC")
    empty_run = 0
    for start, end in months(config.COPPER_NEWS_START, config.HOLDOUT_START):
        out = config.COPPER_NEWS / f"year={start.year}" / f"month={start.month:02d}" / "news.parquet"
        if out.exists():
            continue
        # No `limit`: alpaca-py treats it as a total cap and paginates when it is absent.
        req = NewsRequest(symbols=",".join(config.COPPER_SYMBOLS), start=start, end=end,
                          include_content=False)
        rows = []
        for item in client.get_news(req).data.get("news", []):
            d = item.model_dump() if hasattr(item, "model_dump") else dict(item)
            rows.append({"id": str(d.get("id")), "created_at": d.get("created_at"),
                         "headline": d.get("headline"), "source": d.get("source"),
                         "symbols": ",".join(d.get("symbols") or [])})
        df = pd.DataFrame(rows, columns=COLUMNS).drop_duplicates("id")
        if not len(df):
            # Not cached: an empty answer may be the API, not the month. Seven listed
            # miners never go three months without one news item, so three empty months
            # in a row mean the history is not being served (seen 2026-12-07).
            empty_run += 1
            print(f"{start:%Y-%m}: no items (not cached)", flush=True)
            if empty_run >= 3:
                sys.exit("three empty months in a row: news history is not being served")
            continue
        empty_run = 0
        df["created_at"] = pd.to_datetime(df["created_at"], utc=True)
        df = df[df["created_at"] < hi]
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        df.reset_index(drop=True).to_parquet(tmp, index=False)
        os.replace(tmp, out)
        print(f"{start:%Y-%m}: {len(df)} items", flush=True)


if __name__ == "__main__":
    fetch_all()
