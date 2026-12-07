"""London Strategic Edge one-minute candles: client, downloader, parquet conversion.

Round 2 only (PREREG_ROUND2.md). The source is metered by bytes, so a day is never paid
for twice: every raw response, empty ones included, is kept gzipped on disk under
data/lse/raw/<symbol>/<first day>_<last day>.json.gz (the UTC days it holds in full),
and the downloader only requests days no file holds yet. The job is resumable at window
granularity.

Key: NEWS_IMPACT_LSE_KEY (the key itself) or NEWS_IMPACT_LSE_KEY_FILE (a JSON file with
an `api_key` field). The key is sent as a header and never printed, logged or stored.

API facts this module relies on (checked by probe before the full download):
  GET /candles?dataset=&symbol=&timeframe=1m&start=&end=&limit=5000
  returns a JSON list of {ts, symbol, open, high, low, close, volume}, ascending from
  `start`. `ts` is UTC and marks the start of the minute. `end` is EXCLUSIVE and takes a
  time of day: start=2021-11-01, end=2021-11-03 returned 1 and 2 November only, and
  end="2021-11-01 12:00:00" returned 00:00 to 11:59. So a window asks for
  end="<last day> 23:59:59", which holds the 23:59 minute and never names a 2026 date.
  At most 5,000 rows per request: a response with 5,000 rows is treated as truncated,
  kept under a .truncated name, and its window is fetched again one day at a time.

  python -m nil.lse usage
  python -m nil.lse download [--probe N]      (sequential, resumable)
  python -m nil.lse parquet                   (raw cache -> partitioned parquet)
"""
from __future__ import annotations

import argparse
import gzip
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from . import config

BASE = "https://api.londonstrategicedge.com/vault"
MAX_ROWS = 5000
MIN_GAP_S = 0.35                 # at least this long between two calls
WINDOW_DAYS = 3                  # 4,320 minutes, under the 5,000-row cap
FIRST_DAY = date(2021, 11, 1)
LAST_DAY = date(2025, 12, 31)    # nothing dated 2026 is ever requested
MONTH_ABORT_BYTES = 10 * 1024 ** 3

RAW = config.ROOT / "data" / "lse" / "raw"
LOG = config.ROOT / "data" / "lse" / "download.log"
_FULL_SPAN = re.compile(r"^(\d{4}-\d{2}-\d{2})_(\d{4}-\d{2}-\d{2})\.json\.gz$")

_last_call = [0.0]


class LseError(RuntimeError):
    pass


def safe_name(symbol: str) -> str:
    """Folder-safe symbol name: 'BTC/USD' -> 'BTCUSD'."""
    return symbol.replace("/", "")


def _key() -> str:
    key = os.environ.get("NEWS_IMPACT_LSE_KEY", "").strip()
    if key:
        return key
    path = os.environ.get("NEWS_IMPACT_LSE_KEY_FILE", "").strip()
    if not path:
        raise LseError("set NEWS_IMPACT_LSE_KEY or NEWS_IMPACT_LSE_KEY_FILE")
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))["api_key"]
    except Exception as exc:  # noqa: BLE001 - never echo the file content
        raise LseError(f"key file not usable ({type(exc).__name__})") from None


def _get(path: str, params: dict | None = None) -> bytes:
    """One GET, paced, with a few retries on throttling and server errors."""
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"x-api-key": _key(),
                                               "Accept": "application/json",
                                               "User-Agent": "news-impact-lab"})
    last = ""
    for attempt in range(5):
        wait = MIN_GAP_S - (time.monotonic() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code == 429 or exc.code >= 500:
                last = f"HTTP {exc.code}"
                time.sleep(15 * (attempt + 1))
                continue
            raise LseError(f"HTTP {exc.code} on {path}") from None
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError,
                ConnectionError) as exc:
            last = type(exc).__name__
            time.sleep(10 * (attempt + 1))
            continue
    raise LseError(f"gave up on {path} after retries ({last})")


def usage() -> dict:
    d = json.loads(_get("/usage"))
    keep = ("bytes_used_month", "bytes_cap_month", "bytes_used_week", "bytes_cap_week")
    return {k: d.get(k) for k in keep}


# ----------------------------------------------------------------------- windows
def windows(first: date = FIRST_DAY, last: date = LAST_DAY,
            days: int = WINDOW_DAYS) -> list[tuple[date, date]]:
    """Fixed windows [start, end], end inclusive, never past `last`."""
    out, cur = [], first
    while cur <= last:
        end = min(cur + timedelta(days=days - 1), last)
        out.append((cur, end))
        cur = end + timedelta(days=1)
    return out


def raw_path(symbol: str, start: date, end: date, tag: str = "") -> Path:
    return RAW / safe_name(symbol) / f"{start.isoformat()}_{end.isoformat()}{tag}.json.gz"


def covered_days(symbol: str) -> set[date]:
    """UTC days held in full by a cached response (names <first>_<last>.json.gz)."""
    out: set[date] = set()
    for f in (RAW / safe_name(symbol)).glob("*.json.gz"):
        m = _FULL_SPAN.match(f.name)
        if not m:
            continue                     # probes and truncated responses do not count
        a, b = date.fromisoformat(m.group(1)), date.fromisoformat(m.group(2))
        d = a
        while d <= b:
            out.add(d)
            d += timedelta(days=1)
    return out


def _write_atomic(path: Path, body: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
    with gzip.open(tmp, "wb") as fh:
        fh.write(body)
    os.replace(tmp, path)


def read_raw(path: Path) -> list:
    with gzip.open(path, "rb") as fh:
        return json.loads(fh.read())


class Budget:
    """Counts bytes received and stops before the month's use would pass the limit."""

    def __init__(self, used_month: int):
        self.used0 = int(used_month or 0)
        self.bytes = 0
        self.calls = 0

    def check(self, next_bytes: int = 2 * 1024 ** 2) -> None:
        if self.used0 + self.bytes + next_bytes > MONTH_ABORT_BYTES:
            raise LseError("month use would pass the 10 GB abort line; stopping")


def fetch(dataset: str, symbol: str, start: date, end: date, budget: Budget,
          log=print) -> int:
    """Fetch the UTC days start..end (inclusive) into the cache. Returns rows."""
    if end.year >= 2026 or start > end:
        raise LseError(f"refusing window {start}..{end}")
    budget.check()
    body = _get("/candles", {"dataset": dataset, "symbol": symbol, "timeframe": "1m",
                             "start": start.isoformat(), "end": f"{end.isoformat()} 23:59:59",
                             "limit": MAX_ROWS})
    budget.bytes += len(body)
    budget.calls += 1
    rows = json.loads(body)
    if not isinstance(rows, list):
        raise LseError(f"unexpected response for {symbol} {start}..{end}: {type(rows).__name__}")
    if any(str(r.get("ts", ""))[:4] >= "2026" for r in rows):
        raise LseError(f"{symbol} {start}..{end}: a row dated 2026 came back; stopping")
    truncated = len(rows) >= MAX_ROWS
    # kept even when truncated: it was paid for. The tag keeps it out of covered_days.
    _write_atomic(raw_path(symbol, start, end, ".truncated" if truncated else ""), body)
    log(f"{symbol} {start}..{end} rows={len(rows)} bytes={len(body)}")
    if truncated:
        if start == end:
            raise LseError(f"{symbol} {start}: one day hit the row cap")
        log(f"{symbol} {start}..{end} truncated at {len(rows)} rows: one day at a time")
        total, d = 0, start
        while d <= end:
            total += fetch(dataset, symbol, d, d, budget, log)
            d += timedelta(days=1)
        return total
    return len(rows)


def _lock():
    """Keep a second copy of the downloader from paying for the same windows."""
    LOG.parent.mkdir(parents=True, exist_ok=True)
    fh = open(LOG.parent / "download.lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise LseError("another downloader is running") from None
    return fh


def download(markets: dict, probe: int | None = None) -> dict:
    """Fetch every window of every market, in order. Sequential by design."""
    lock = _lock()
    logf = open(LOG, "a", encoding="utf-8")

    def log(msg: str) -> None:
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    try:
        u0 = usage()
        log(f"usage before: {json.dumps(u0)}")
        budget = Budget(u0.get("bytes_used_month") or 0)
        plan = windows()
        t0 = time.monotonic()
        done = 0
        for spec in markets.values():
            have = covered_days(spec["symbol"])
            for start, end in plan:
                if probe is not None and budget.calls >= probe:
                    break
                need = [start + timedelta(days=i) for i in range((end - start).days + 1)]
                need = [d for d in need if d not in have]
                if not need:
                    continue
                n = fetch(spec["dataset"], spec["symbol"], need[0], need[-1], budget, log)
                have.update(need)
                if n >= 0:
                    done += 1
                    if done % 100 == 0:
                        rate = (time.monotonic() - t0) / done
                        log(f"progress: {done} calls, {budget.bytes / 1e6:.1f} MB, "
                            f"{rate:.2f} s per call")
                    if done % 500 == 0:
                        u = usage()
                        budget.used0 = int(u.get("bytes_used_month") or 0) - budget.bytes
                        log(f"usage now: {json.dumps(u)}")
        u1 = usage()
        log(f"usage after: {json.dumps(u1)}")
        log(f"calls this run: {budget.calls}, bytes this run: {budget.bytes}, "
            f"seconds: {time.monotonic() - t0:.0f}")
        return {"calls": budget.calls, "bytes": budget.bytes, "usage_before": u0,
                "usage_after": u1}
    finally:
        logf.close()
        lock.close()


# ----------------------------------------------------------------------- parquet
def to_parquet(symbol: str, out_root: Path | None = None) -> dict:
    """Every cached response of `symbol` -> bars_1Min/symbol=<safe>/year=/month= parquet."""
    import pandas as pd

    out_root = out_root or config.ROUND2_SRC
    files = sorted((RAW / safe_name(symbol)).glob("*.json.gz"))
    rows = [r for f in files for r in read_raw(f)]
    if not rows:
        raise LseError(f"no cached candles for {symbol}")
    df = pd.DataFrame(rows)[["ts", "open", "close"]]
    df["timestamp"] = pd.to_datetime(df["ts"], utc=True)
    df = df.drop(columns="ts").drop_duplicates("timestamp").sort_values("timestamp")
    lo = pd.Timestamp(FIRST_DAY.isoformat(), tz="UTC")
    hi = pd.Timestamp(config.HOLDOUT_START, tz="UTC")
    df = df[(df["timestamp"] >= lo) & (df["timestamp"] < hi)]
    df = df[["timestamp", "open", "close"]].astype({"open": float, "close": float})
    base = out_root / "bars_1Min" / f"symbol={safe_name(symbol)}"
    months = df["timestamp"].dt.strftime("%Y-%m")
    for ym, part in df.groupby(months):
        y, m = ym.split("-")
        p = base / f"year={y}" / f"month={m}" / "bars.parquet"
        p.parent.mkdir(parents=True, exist_ok=True)
        part.reset_index(drop=True).to_parquet(p, index=False)
    return {"symbol": symbol, "files": len(files), "bars": len(df),
            "first": str(df["timestamp"].min()), "last": str(df["timestamp"].max())}


def main(argv: list[str]) -> None:
    ap = argparse.ArgumentParser(prog="nil.lse")
    ap.add_argument("what", choices=["usage", "download", "parquet"])
    ap.add_argument("--probe", type=int, default=None, help="stop after N paid calls")
    a = ap.parse_args(argv)
    if a.what == "usage":
        print(json.dumps(usage()))
    elif a.what == "download":
        print(json.dumps(download(config.ROUND2, a.probe)))
    else:
        for spec in config.ROUND2.values():
            print(json.dumps(to_parquet(spec["symbol"])))


if __name__ == "__main__":
    main(sys.argv[1:])
