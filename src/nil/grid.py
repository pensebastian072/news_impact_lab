"""Minute price grid and the "normal size of a move" baseline.

The grid is a flat array: one row per trading day, one slot per minute.
For funds (regular hours) each day is padded with empty slots on both sides,
so a window around a headline can never reach into another day.
For a 24-hour asset the days join end to end with no padding.

Round 2 (session "24h_ny", PREREG_ROUND2.md): New York clock, 1,440 slots per
calendar day, every calendar day present. A gap of up to the fill limit without a
bar is filled with the last price; a longer gap is a closed market and every slot
of it stays unknown, so is the first move after it. The grid is "strict": a window
that contains an unknown minute has no return and no z. When clocks go back, the
repeated hour maps two real minutes onto one slot; those bars are dropped, so the
hour is a closed market.

Index convention: slot i holds the price at the END of minute i. A headline
that falls in minute m is measured from slot m-1, the last price before it.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import config


@dataclass
class Grid:
    days: np.ndarray       # datetime64[D], local session dates
    tz: str
    open_min: int          # minutes after local midnight of the first slot
    n_min: int             # real minutes per day
    pad_l: int
    pad_r: int
    price: np.ndarray      # flat, price at the end of each minute
    r: np.ndarray          # flat, one-minute log return
    sig2: np.ndarray       # flat, normal variance of that one-minute return
    strict: bool = False   # round 2: no window may contain an unknown minute
    sample_from: np.datetime64 | None = None   # round 2: first day of the sample
    has_bar: np.ndarray | None = None          # round 2: slot holds a real bar

    @property
    def width(self) -> int:
        return self.pad_l + self.n_min + self.pad_r

    def real_index(self) -> np.ndarray:
        """Flat indices of every real (non-padding) minute."""
        rows = np.arange(len(self.days))[:, None] * self.width
        cols = self.pad_l + np.arange(self.n_min)[None, :]
        return (rows + cols).ravel()

    def sample_rows(self) -> np.ndarray:
        """Day rows inside the sample (all rows unless sample_from is set)."""
        if self.sample_from is None:
            return np.ones(len(self.days), dtype=bool)
        return self.days >= self.sample_from

    def sample_index(self) -> np.ndarray:
        """real_index() restricted to the sample days."""
        idx = self.real_index()
        if self.sample_from is None:
            return idx
        return idx[self.sample_rows()[idx // self.width]]

    def locate(self, ts: pd.Series) -> tuple[np.ndarray, np.ndarray]:
        """Map UTC timestamps to (flat index of the minute, inside-session flag)."""
        local = ts.dt.tz_convert(self.tz)
        day = local.dt.tz_localize(None).dt.normalize().values.astype("datetime64[D]")
        col = (local.dt.hour * 60 + local.dt.minute - self.open_min).values
        di = np.clip(np.searchsorted(self.days, day), 0, len(self.days) - 1)
        ok = (self.days[di] == day) & (col >= 0) & (col < self.n_min)
        return di * self.width + self.pad_l + col, ok

    def day_of(self, e: np.ndarray) -> np.ndarray:
        return e // self.width

    def closes(self) -> np.ndarray:
        """Last available price of each day."""
        block = self.price.reshape(len(self.days), self.width)
        block = block[:, self.pad_l:self.pad_l + self.n_min]
        return pd.DataFrame(block).ffill(axis=1).iloc[:, -1].values


def build_grid(bars: pd.DataFrame, session: str, fill_limit: int | None = None,
               sample_from: str | None = None) -> Grid:
    if session == "24h_ny":
        limit = config.ROUND2_FILL_LIMIT_MIN if fill_limit is None else fill_limit
        return _build_grid_ny(bars, limit, sample_from)
    rth = session == "rth"
    if rth:
        tz, open_min, n_min = "America/New_York", 9 * 60 + 30, 390
        pad_l, pad_r = config.PRE_MIN + 1, config.POST_MIN + 1
    else:
        tz, open_min, n_min, pad_l, pad_r = "UTC", 0, 1440, 0, 0

    local = bars["timestamp"].dt.tz_convert(tz)
    day = local.dt.tz_localize(None).dt.normalize().values.astype("datetime64[D]")
    col = (local.dt.hour * 60 + local.dt.minute - open_min).values
    keep = (col >= 0) & (col < n_min)
    day, col = day[keep], col[keep]
    close_v = bars["close"].values[keep].astype(float)
    open_v = bars["open"].values[keep].astype(float)

    days = np.unique(day)
    if not rth:
        # every calendar day gets a row, so the flat array stays continuous in time
        days = np.arange(days[0], days[-1] + np.timedelta64(1, "D"), dtype="datetime64[D]")
    di = np.searchsorted(days, day)
    n_days = len(days)
    width = pad_l + n_min + pad_r

    close = np.full((n_days, n_min), np.nan)
    close[di, col] = close_v
    wide = np.full((n_days, width), np.nan)

    if rth:
        opn = np.full((n_days, n_min), np.nan)
        opn[di, col] = open_v
        has = ~np.isnan(close)
        first = has.argmax(axis=1)
        last = n_min - 1 - has[:, ::-1].argmax(axis=1)
        day_open = opn[np.arange(n_days), first]
        filled = pd.DataFrame(close).ffill(axis=1).to_numpy(copy=True)
        cols = np.arange(n_min)[None, :]
        before = cols < first[:, None]
        filled[before] = np.broadcast_to(day_open[:, None], filled.shape)[before]
        filled[cols > last[:, None]] = np.nan     # after the last print: unknown
        wide[:, pad_l:pad_l + n_min] = filled
        wide[:, pad_l - 1] = day_open             # price just before the first minute
    else:
        wide[:, :] = pd.Series(close.ravel()).ffill().to_numpy(copy=True).reshape(n_days, n_min)
        wide[np.isnan(close).all(axis=1)] = np.nan   # a day with no bars stays unknown

    price = wide.ravel()
    logp = np.log(price)
    r = np.full_like(price, np.nan)
    r[1:] = logp[1:] - logp[:-1]
    sig2 = _baseline(r, n_days, width, pad_l, n_min)

    return Grid(days=days, tz=tz, open_min=open_min, n_min=n_min, pad_l=pad_l,
                pad_r=pad_r, price=price, r=r, sig2=sig2)


def _baseline(r: np.ndarray, n_days: int, width: int, pad_l: int, n_min: int) -> np.ndarray:
    """Normal variance of each one-minute return, from earlier days only."""
    r2 = r.reshape(n_days, width)[:, pad_l:pad_l + n_min] ** 2
    base = (
        pd.DataFrame(r2)
        .rolling(config.VOL_LOOKBACK_DAYS, min_periods=config.VOL_MIN_DAYS)
        .mean()
        .shift(1)                                  # earlier days only
    )
    base = base.T.rolling(2 * config.TOD_SMOOTH_MIN + 1, center=True, min_periods=1).mean().T
    sig = np.full((n_days, width), np.nan)
    sig[:, pad_l:pad_l + n_min] = base.to_numpy()
    sig2 = sig.ravel()
    sig2[~(sig2 > 0)] = np.nan
    return sig2


def fill_short_gaps(x: np.ndarray, limit: int) -> np.ndarray:
    """Forward-fill runs of at most `limit` missing slots that sit between two prices.

    A longer run is left missing in full (closed market), and so is a run with no
    price after it (the end of the data) or before it.
    """
    out = x.copy()
    miss = np.isnan(out)
    if not miss.any():
        return out
    n = len(out)
    pos = np.arange(n)
    prev_ok = np.maximum.accumulate(np.where(~miss, pos, -1))
    next_ok = np.minimum.accumulate(np.where(~miss, pos, n)[::-1])[::-1]
    run = next_ok - prev_ok - 1
    fill = miss & (prev_ok >= 0) & (next_ok < n) & (run <= limit)
    out[fill] = out[prev_ok[fill]]
    return out


def _build_grid_ny(bars: pd.DataFrame, fill_limit: int, sample_from: str | None) -> Grid:
    tz, n_min = "America/New_York", 1440
    naive = bars["timestamp"].dt.tz_convert(tz).dt.tz_localize(None)
    # Clocks going back repeat one wall-clock hour: drop both copies of it.
    repeated = naive.dt.tz_localize(tz, ambiguous="NaT", nonexistent="NaT").isna().to_numpy()
    keep = ~repeated
    day = naive.dt.normalize().to_numpy().astype("datetime64[D]")[keep]
    col = (naive.dt.hour * 60 + naive.dt.minute).to_numpy()[keep]
    close_v = bars["close"].to_numpy(dtype=float, copy=True)[keep]

    days = np.arange(day.min(), day.max() + np.timedelta64(1, "D"), dtype="datetime64[D]")
    n_days = len(days)
    flat = (day - days[0]).astype(np.int64) * n_min + col
    raw = np.full(n_days * n_min, np.nan)
    raw[flat] = close_v
    price = fill_short_gaps(raw, fill_limit)

    logp = np.log(price)
    r = np.full_like(price, np.nan)
    r[1:] = logp[1:] - logp[:-1]                   # NaN after any unknown slot
    sig2 = _baseline(r, n_days, n_min, 0, n_min)
    sig2[np.isnan(r)] = np.nan                     # an unknown minute ends every window
    start = None if sample_from is None else np.datetime64(sample_from, "D")
    return Grid(days=days, tz=tz, open_min=0, n_min=n_min, pad_l=0, pad_r=0,
                price=price, r=r, sig2=sig2, strict=True, sample_from=start,
                has_bar=~np.isnan(raw))


def take(arr: np.ndarray, idx: np.ndarray) -> np.ndarray:
    """arr[idx] with NaN where idx is out of range."""
    out = np.full(idx.shape, np.nan)
    ok = (idx >= 0) & (idx < len(arr))
    out[ok] = arr[idx[ok]]
    return out


class Windows:
    """Returns and standardised returns over minute windows around an index."""

    def __init__(self, grid: Grid):
        self.logp = np.log(grid.price)
        s = grid.sig2
        self._c = np.concatenate([[0.0], np.cumsum(np.nan_to_num(s))])
        self._n = np.concatenate([[0], np.cumsum(np.isnan(s))])
        self.strict = grid.strict
        if self.strict:
            self._nr = np.concatenate([[0], np.cumsum(np.isnan(grid.r))])

    def ret(self, e: np.ndarray, a: int, b: int) -> np.ndarray:
        """Log return over minutes e+a .. e+b-1 (b exclusive)."""
        out = take(self.logp, e + b - 1) - take(self.logp, e + a - 1)
        if self.strict:                            # no return across an unknown minute
            lo, hi = e + a, e + b
            ok = (lo >= 0) & (hi < len(self._nr))
            bad = ~ok
            bad[ok] = (self._nr[hi[ok]] - self._nr[lo[ok]]) > 0
            out[bad] = np.nan
        return out

    def var(self, e: np.ndarray, a: int, b: int) -> np.ndarray:
        lo, hi = e + a, e + b
        ok = (lo >= 0) & (hi < len(self._c))
        out = np.full(e.shape, np.nan)
        out[ok] = self._c[hi[ok]] - self._c[lo[ok]]
        gaps = np.zeros(e.shape, dtype=bool)
        gaps[ok] = (self._n[hi[ok]] - self._n[lo[ok]]) > 0
        out[gaps] = np.nan
        return out

    def z(self, e: np.ndarray, a: int, b: int) -> np.ndarray:
        return self.ret(e, a, b) / np.sqrt(self.var(e, a, b))
