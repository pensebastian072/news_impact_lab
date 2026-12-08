"""Event table and the descriptive tests H1, H1b, H2 and H3 from PREREG.md."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from . import config
from .grid import Grid, Windows, take
from .topics import TOPIC_ORDER, classify

BP = 1e4


# --------------------------------------------------------------------------- events
def build_events(news: pd.DataFrame, grid: Grid) -> pd.DataFrame:
    """One row per headline with its topic and the moves around it."""
    ev = news.copy()
    labels = [classify(h) for h in ev["headline"]]
    ev["topic"] = [t for t, _ in labels]
    ev["reactive"] = [r for _, r in labels]
    gap = ev["ts"].diff().dt.total_seconds() / 60.0
    ev["fresh"] = gap.isna() | (gap > config.FRESH_GAP_MIN)

    e, ok = grid.locate(ev["ts"])
    win = Windows(grid)
    ev["in_session"] = ok
    ev["e"] = e
    ev["e_placebo"] = e - grid.width if grid.pad_l else e - grid.n_min
    ev["day"] = grid.days[np.clip(grid.day_of(e), 0, len(grid.days) - 1)]
    ev["col"] = (e % grid.width) - grid.pad_l
    for h in config.HORIZONS:
        ev[f"ret_{h}"] = np.where(ok, win.ret(e, 0, h) * BP, np.nan)
        ev[f"z_{h}"] = np.where(ok, win.z(e, 0, h), np.nan)
    ev["ret_pre30"] = np.where(ok, win.ret(e, -config.PRE_MIN, 0) * BP, np.nan)
    ev["z_pre30"] = np.where(ok, win.z(e, -config.PRE_MIN, 0), np.nan)
    ev["measured"] = ok & ev["z_15"].notna()
    return ev


def add_round2_flags(ev: pd.DataFrame) -> pd.DataFrame:
    """Round 2: time of day (`bucket`) and scheduled data headline (`scheduled`).

    New York clock. Regular 09:30 to 16:00, early 04:00 to 09:30, late 16:00 to 04:00.
    Scheduled: topic macro_data and published 08:30:00 to 08:34:59 or 10:00:00 to
    10:04:59 (PREREG_ROUND2.md).
    """
    local = ev["ts"].dt.tz_convert("America/New_York")
    minute = (local.dt.hour * 60 + local.dt.minute).to_numpy()
    second = minute * 60 + local.dt.second.to_numpy()
    bucket = np.full(len(ev), "late", dtype=object)
    for name, (lo, hi) in config.BUCKETS.items():
        bucket[(minute >= lo) & (minute < hi)] = name
    ev["bucket"] = bucket

    def sec(hms: str) -> int:
        h, m, s = (int(x) for x in hms.split(":"))
        return h * 3600 + m * 60 + s

    in_span = np.zeros(len(ev), dtype=bool)
    for lo, hi in config.SCHEDULED_SPANS:
        in_span |= (second >= sec(lo)) & (second <= sec(hi))
    ev["scheduled"] = in_span & (ev["topic"] == "macro_data").to_numpy()
    return ev


# ------------------------------------------------------------------------ reference
def reference(grid: Grid) -> dict:
    """What every minute of the sample looks like, headline or not."""
    win = Windows(grid)
    idx = grid.sample_index()
    a = np.abs(grid.r) / np.sqrt(grid.sig2)
    out = {"unit_abs": float(np.nanmean(a[idx])), "minutes": int(np.isfinite(a[idx]).sum())}
    for h in config.HORIZONS:
        z = win.z(idx, 0, h)
        ret = win.ret(idx, 0, h) * BP
        out[f"abs_z_{h}"] = float(np.nanmean(np.abs(z)))
        out[f"big_{h}"] = float(np.nanmean(np.abs(z[np.isfinite(z)]) >= config.BIG_Z))
        out[f"z2_{h}"] = float(np.nanmean(z ** 2))
        out[f"abs_bp_{h}"] = float(np.nanmean(np.abs(ret[np.isfinite(z)])))
    return out


def _multiple(grid: Grid, ref: dict) -> np.ndarray:
    """Size of each one-minute move as a multiple of normal (sample mean = 1)."""
    return np.abs(grid.r) / np.sqrt(grid.sig2) / ref["unit_abs"]


def _window_mean(mat: np.ndarray, taus: np.ndarray, lo: int, hi: int,
                 strict: bool = False) -> np.ndarray:
    sel = (taus >= lo) & (taus <= hi)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        out = np.nanmean(mat[:, sel], axis=1)
    if strict:                                     # round 2: no window across a closed market
        out[~np.isfinite(mat[:, sel]).all(axis=1)] = np.nan
    return out


# ------------------------------------------------------------------------ H1 / H1b
SUBSETS = {
    "all headlines": lambda d: np.ones(len(d), dtype=bool),
    "fresh headlines": lambda d: d["fresh"].values,
    "not price-describing": lambda d: ~d["reactive"].values,
    "fresh, not price-describing": lambda d: d["fresh"].values & ~d["reactive"].values,
}


def _h1_arrays(ev: pd.DataFrame, grid: Grid, ref: dict) -> dict:
    """Move multiples around every in-session headline and the H1 window means."""
    d = ev[ev["in_session"]].reset_index(drop=True)
    taus = np.arange(-config.PRE_MIN, config.POST_MIN + 1)
    mult = _multiple(grid, ref)
    mat = take(mult, d["e"].values[:, None] + taus[None, :])
    pl = take(mult, d["e_placebo"].values[:, None] + taus[None, :])
    s = grid.strict
    return {
        "d": d, "taus": taus, "mat": mat, "pl": pl,
        "post": _window_mean(mat, taus, *config.POST_WINDOW, strict=s),
        "near": _window_mean(mat, taus, *config.NEAR_WINDOW, strict=s),
        "pre": _window_mean(mat, taus, *config.PRE_WINDOW, strict=s),
        "pl_post": _window_mean(pl, taus, *config.POST_WINDOW, strict=s),
    }


def _day_test(a: np.ndarray, b: np.ndarray, m: np.ndarray, day: np.ndarray) -> dict:
    """Mean of a minus b per day, then a t-test across days."""
    ok = m & np.isfinite(a) & np.isfinite(b)
    daily = pd.Series((a - b)[ok]).groupby(day[ok]).mean()
    n = len(daily)
    sd = daily.std(ddof=1) if n > 1 else np.nan
    return {
        "level_a": float(np.mean(a[ok])) if ok.any() else np.nan,
        "level_b": float(np.mean(b[ok])) if ok.any() else np.nan,
        "diff_day_mean": float(daily.mean()) if n else np.nan,
        "t_days": float(daily.mean() / (sd / np.sqrt(n))) if n > 1 and sd > 0 else np.nan,
        "days": int(n), "headlines": int(ok.sum()),
    }


def impact(ev: pd.DataFrame, grid: Grid, ref: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (curve by minute offset, H1 / H1b test table)."""
    h = _h1_arrays(ev, grid, ref)
    d, taus, mat, pl = h["d"], h["taus"], h["mat"], h["pl"]

    curve = pd.DataFrame({"minute": taus})
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for name, pick in SUBSETS.items():
            curve[name] = np.nanmean(mat[pick(d)], axis=0)
        curve["same clock time, day before"] = np.nanmean(pl, axis=0)

    post, near, pre, pl_post = h["post"], h["near"], h["pre"], h["pl_post"]
    rows = []
    for name, pick in SUBSETS.items():
        m = pick(d)
        for test, a, b in (
            ("H1 after vs before (0..4 minus -30..-6)", post, pre),
            ("H1b just before vs before (-5..-1 minus -30..-6)", near, pre),
            ("placebo check: after vs day before (0..4)", post, pl_post),
        ):
            rows.append({"subset": name, "test": test, **_day_test(a, b, m, d["day"].values)})
    return curve, pd.DataFrame(rows)


def h1_groups(ev: pd.DataFrame, grid: Grid, ref: dict, groups: dict) -> pd.DataFrame:
    """The H1 statistic (0..4 minus -30..-6, per day, t across days) per group.

    `groups` maps a label to a function of the in-session event table returning a mask.
    Each group is reported for all its headlines and for its fresh headlines.
    """
    h = _h1_arrays(ev, grid, ref)
    d, day = h["d"], h["d"]["day"].values
    rows = []
    for label, pick in groups.items():
        m = np.asarray(pick(d), dtype=bool)
        for subset, sub in (("all headlines", m), ("fresh headlines", m & d["fresh"].values)):
            rows.append({"group": label, "subset": subset, "headlines_in_group": int(sub.sum()),
                         **_day_test(h["post"], h["pre"], sub, day)})
    return pd.DataFrame(rows)


def time_of_day(ev: pd.DataFrame, grid: Grid, ref: dict) -> pd.DataFrame:
    """H6: the H1 statistic for regular, early and late headlines (New York clock)."""
    groups = {b: (lambda d, b=b: d["bucket"].values == b) for b in ("regular", "early", "late")}
    return h1_groups(ev, grid, ref, groups)


def scheduled_data(ev: pd.DataFrame, grid: Grid, ref: dict) -> pd.DataFrame:
    """H7: the H1 statistic for scheduled data headlines (and the two release times)."""
    def at(hour: int):
        return lambda d: d["scheduled"].values & (
            d["ts"].dt.tz_convert("America/New_York").dt.hour.values == hour)

    groups = {"scheduled data headlines": lambda d: d["scheduled"].values,
              "of which 08:30 to 08:34": at(8), "of which 10:00 to 10:04": at(10)}
    return h1_groups(ev, grid, ref, groups)


def decay(curve: pd.DataFrame) -> pd.DataFrame:
    """Average move multiple in fixed windows around the headline."""
    spans = [("-30..-6", -30, -6), ("-5..-1", -5, -1), ("0..1", 0, 1), ("2..5", 2, 5),
             ("6..15", 6, 15), ("16..30", 16, 30), ("31..60", 31, 60)]
    cols = [c for c in curve.columns if c != "minute"]
    rows = []
    for label, lo, hi in spans:
        sel = (curve["minute"] >= lo) & (curve["minute"] <= hi)
        rows.append({"minutes": label, **{c: float(curve.loc[sel, c].mean()) for c in cols}})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------ H2
def topics(ev: pd.DataFrame, ref: dict) -> pd.DataFrame:
    d = ev[ev["measured"]]

    def row(label: str, g: pd.DataFrame, kind: str) -> dict:
        absz = g["z_15"].abs()
        daily = absz.groupby(g["day"]).mean()
        n = len(daily)
        sd = daily.std(ddof=1) if n > 1 else np.nan
        big = float((absz >= config.BIG_Z).mean()) if len(g) else np.nan
        return {
            "group": label, "kind": kind,
            "headlines": int(len(g)), "days": int(n),
            "abs_move_bp_5m": float(g["ret_5"].abs().mean()),
            "abs_move_bp_15m": float(g["ret_15"].abs().mean()),
            "abs_move_bp_60m": float(g["ret_60"].abs().mean()),
            "abs_z_15m": float(absz.mean()),
            "big_share": big,
            "big_vs_any_minute": big / ref["big_15"] if ref["big_15"] else np.nan,
            "abs_z_30m_before": float(g["z_pre30"].abs().mean()),
            "price_describing_share": float(g["reactive"].mean()) if len(g) else np.nan,
            "t_days_vs_any_minute": float((daily.mean() - ref["abs_z_15"]) / (sd / np.sqrt(n)))
            if n > 1 and sd > 0 else np.nan,
            "thin": bool(n < config.THIN_TOPIC_DAYS),
        }

    rows = [{
        "group": "any minute of the sample", "kind": "reference",
        "headlines": ref["minutes"], "days": np.nan,
        "abs_move_bp_5m": ref["abs_bp_5"], "abs_move_bp_15m": ref["abs_bp_15"],
        "abs_move_bp_60m": ref["abs_bp_60"], "abs_z_15m": ref["abs_z_15"],
        "big_share": ref["big_15"], "big_vs_any_minute": 1.0,
        "abs_z_30m_before": np.nan, "price_describing_share": np.nan,
        "t_days_vs_any_minute": np.nan, "thin": False,
    }]
    rows.append(row("all headlines", d, "subset"))
    rows.append(row("fresh headlines", d[d["fresh"]], "subset"))
    rows.append(row("price-describing", d[d["reactive"]], "subset"))
    rows.append(row("not price-describing", d[~d["reactive"]], "subset"))
    for t in TOPIC_ORDER:
        g = d[d["topic"] == t]
        if len(g):
            rows.append(row(t, g, "topic"))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- forward returns
def _day_path(grid: Grid, reopen_moves: bool = False) -> np.ndarray:
    """Log price path used for day-level returns.

    Round 1, and round 2 with reopen_moves=True: the log price. Round 2 by default
    (deviation 3 in PREREG_ROUND2.md): the running sum of known one-minute moves, which
    leaves out the move across every closed market. The continuous futures change
    contract at a reopening, so that move holds the roll jump.
    """
    if not grid.strict or reopen_moves:
        return np.log(grid.price)
    path = np.cumsum(np.nan_to_num(grid.r))
    path[np.isnan(grid.price)] = np.nan
    return path


def _day_log_closes(grid: Grid, reopen_moves: bool = False) -> np.ndarray:
    """Per day: the path at the last known price of the day."""
    if not grid.strict or reopen_moves:
        return np.log(grid.closes())
    block = _day_path(grid).reshape(len(grid.days), grid.width)
    return pd.DataFrame(block).ffill(axis=1).iloc[:, -1].to_numpy(copy=True)


def _forward(grid: Grid, reopen_moves: bool = False) -> dict[int, np.ndarray]:
    """Close-to-close log return over the next k trading days, per day index.

    Round 2 (strict grid, one row per calendar day): k counts days that have prices.
    """
    c = _day_log_closes(grid, reopen_moves)
    out = {}
    if grid.strict:
        pos = np.where(np.isfinite(c))[0]
        cc = c[pos]
        for k in (1, 5, 20):
            fk = np.full(len(cc), np.nan)
            fk[:-k] = cc[k:] - cc[:-k]
            f = np.full(len(c), np.nan)
            f[pos] = fk
            out[k] = f
        return out
    for k in (1, 5, 20):
        f = np.full(len(c), np.nan)
        f[:-k] = c[k:] - c[:-k]
        out[k] = f
    return out


def _price_day_rank(grid: Grid) -> np.ndarray:
    """Per day row: its position among days with prices (round 2), else the row itself."""
    if not grid.strict:
        return np.arange(len(grid.days))
    return np.cumsum(np.isfinite(grid.closes())) - 1


def top_events(ev: pd.DataFrame, grid: Grid, n: int = 60) -> pd.DataFrame:
    """Largest 15-minute reactions, at most one per half hour and three per day."""
    d = ev[ev["measured"]].copy()
    path = _day_path(grid)
    fwd = _forward(grid)
    logc = _day_log_closes(grid)
    di = grid.day_of(d["e"].values)
    d["abs_z"] = d["z_15"].abs()
    d["half_hour"] = d["col"] // 30
    near = d.groupby(["day", "half_hour"])["id"].transform("size")
    d["headlines_same_half_hour"] = near
    d["to_close_pct"] = (logc[di] - take(path, d["e"].values - 1)) * 100
    for k in (1, 5, 20):
        d[f"next_{k}d_pct"] = fwd[k][di] * 100
    everyone = d[["ts", "headline"]].sort_values("ts")
    d = d.sort_values("abs_z", ascending=False)
    d = d.drop_duplicates(["day", "half_hour"])
    d = d[d.groupby("day").cumcount() < 3].head(n)
    # The largest reaction in a burst is not always the headline that caused it,
    # so list what else was published within five minutes.
    span = pd.Timedelta(minutes=5)
    d["nearby"] = [
        " | ".join(
            h[:140] for h in everyone.loc[
                (everyone["ts"] >= t0 - span) & (everyone["ts"] <= t0 + span)
                & (everyone["headline"] != own), "headline"].head(5)
        )
        for t0, own in zip(d["ts"], d["headline"])
    ]
    out = pd.DataFrame({
        "time_local": d["ts"].dt.tz_convert(grid.tz).dt.tz_localize(None),
        "headline": d["headline"],
        "topic": d["topic"],
        "price_describing": d["reactive"],
        "headlines_same_half_hour": d["headlines_same_half_hour"],
        "other_headlines_within_5_min": d["nearby"],
        "move_1m_pct": d["ret_1"] / 100, "move_5m_pct": d["ret_5"] / 100,
        "move_15m_pct": d["ret_15"] / 100, "move_60m_pct": d["ret_60"] / 100,
        "times_normal_15m": d["z_15"],
        "move_30m_before_pct": d["ret_pre30"] / 100,
        "headline_to_close_pct": d["to_close_pct"],
        "next_1d_pct": d["next_1d_pct"], "next_5d_pct": d["next_5d_pct"],
        "next_20d_pct": d["next_20d_pct"],
    })
    if "bucket" in d.columns:                      # round 2 only
        out["time_of_day"] = d["bucket"].values
        out["scheduled_data"] = d["scheduled"].values
    return out.reset_index(drop=True)


# ------------------------------------------------------------------------------ H3
def _spaced(day_idx: np.ndarray, k: int) -> np.ndarray:
    """Greedy pick, in time order, of events at least k trading days apart."""
    keep = np.zeros(len(day_idx), dtype=bool)
    last = -10 ** 9
    for i, di in enumerate(day_idx):
        if di - last >= k:
            keep[i] = True
            last = di
    return keep


def drift(ev: pd.DataFrame, grid: Grid, reopen_moves: bool = False) -> pd.DataFrame:
    d = ev[ev["measured"] & (ev["z_15"].abs() >= config.BIG_Z)].copy()
    d = d[d["col"] <= grid.n_min - 30]             # leave room after the first 15 minutes
    d["abs_z"] = d["z_15"].abs()
    d = d.sort_values("abs_z", ascending=False).drop_duplicates("day").sort_values("ts")
    path = _day_path(grid, reopen_moves)
    fwd = _forward(grid, reopen_moves)
    logc = _day_log_closes(grid, reopen_moves)
    e = d["e"].values
    di = grid.day_of(e)
    rank = _price_day_rank(grid)[di]               # round 2: spacing in days with prices
    s = np.sign(d["ret_15"].values)
    later = {
        "rest of the day": (logc[di] - take(path, e - 1 + 15), 1),
        "next 1 day": (fwd[1][di], 1),
        "next 5 days": (fwd[5][di], 5),
        "next 20 days": (fwd[20][di], 20),
    }
    rows_in = grid.sample_rows()
    plain = {"rest of the day": np.nan, "next 1 day": np.nanmean(fwd[1][rows_in]),
             "next 5 days": np.nanmean(fwd[5][rows_in]),
             "next 20 days": np.nanmean(fwd[20][rows_in])}
    rows = []
    for subset, pick in (("all big reactions", s != 0), ("up moves", s > 0), ("down moves", s < 0)):
        for label, (raw, k) in later.items():
            ok = pick & np.isfinite(raw)
            if k > 1:
                idx = np.where(ok)[0]
                keep = _spaced(rank[idx], k)
                ok = np.zeros(len(ok), dtype=bool)
                ok[idx[keep]] = True
            x = (s * raw)[ok] * BP
            n = len(x)
            sd = x.std(ddof=1) if n > 1 else np.nan
            rows.append({
                "subset": subset, "later_window": label, "events": int(n),
                "same_direction_bp": float(x.mean()) if n else np.nan,
                "t": float(x.mean() / (sd / np.sqrt(n))) if n > 1 and sd > 0 else np.nan,
                "kept_going_share": float((x > 0).mean()) if n else np.nan,
                "asset_average_bp_any_day": float(plain[label] * BP)
                if np.isfinite(plain[label]) else np.nan,
            })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- inputs
def inputs(news: pd.DataFrame, bars: pd.DataFrame, grid: Grid, ev: pd.DataFrame, ref: dict) -> pd.DataFrame:
    """Range and coverage sweep of what goes into the study."""
    if grid.strict:
        return _inputs_round2(news, bars, grid, ev, ref)
    block = grid.r.reshape(len(grid.days), grid.width)[:, grid.pad_l:grid.pad_l + grid.n_min]
    bars_day = bars.groupby(bars["timestamp"].dt.tz_convert(grid.tz).dt.date).size()
    worst = np.nanmax(np.abs(block))
    rows = [
        ("first headline", str(news["ts"].min())),
        ("last headline", str(news["ts"].max())),
        ("headlines tagged to the asset", len(news)),
        ("headlines inside trading hours", int(ev["in_session"].sum())),
        ("headlines measured (15 minute move available)", int(ev["measured"].sum())),
        ("share measured", float(ev["measured"].mean())),
        ("days with a measured headline", int(ev.loc[ev["measured"], "day"].nunique())),
        ("fresh share of measured", float(ev.loc[ev["measured"], "fresh"].mean())),
        ("price-describing share of measured", float(ev.loc[ev["measured"], "reactive"].mean())),
        ("exact duplicate headline text share", float(news["headline"].duplicated().mean())),
        ("trading days in the price grid", len(grid.days)),
        ("days dropped for corrupt bars", int(bars.attrs.get("corrupt_days", 0))),
        ("first trading day", str(grid.days.min())),
        ("last trading day", str(grid.days.max())),
        ("median 1-minute bars per day", float(bars_day.median())),
        ("minutes per full day", grid.n_min),
        ("share of minutes with no change in price", float(np.nanmean(block == 0))),
        ("largest one-minute move, percent", float(worst * 100)),
        ("one-minute moves above 2 percent", int(np.nansum(np.abs(block) > 0.02))),
        ("baseline check: mean squared z at 1 minute (1.0 = calibrated)", ref["z2_1"]),
        ("baseline check: mean squared z at 15 minutes", ref["z2_15"]),
        ("any minute: share of big 15 minute moves", ref["big_15"]),
    ]
    return pd.DataFrame(rows, columns=["check", "value"])


def _inputs_round2(news: pd.DataFrame, bars: pd.DataFrame, grid: Grid, ev: pd.DataFrame,
                   ref: dict) -> pd.DataFrame:
    """Input sweep for a round-2 market (New York clock, calendar-day rows)."""
    rows_in = grid.sample_rows()
    shape = (len(grid.days), grid.n_min)
    r = grid.r.reshape(shape)[rows_in]
    price = grid.price.reshape(shape)[rows_in]
    has_bar = grid.has_bar.reshape(shape)[rows_in]
    known = np.isfinite(price)
    days_with_prices = known.any(axis=1)
    sample_days = grid.days[rows_in]
    local = bars["timestamp"].dt.tz_convert(grid.tz)
    in_sample = (local.dt.tz_localize(None) >= pd.Timestamp(str(grid.sample_from))).to_numpy() \
        if grid.sample_from is not None else np.ones(len(bars), dtype=bool)
    bars_day = bars[in_sample].groupby(local[in_sample].dt.date).size()
    rk = r[np.isfinite(r)]
    m = ev["measured"]
    in_closed = ev["in_session"] & ~np.isfinite(ev["ret_1"])
    weekday = pd.DatetimeIndex(sample_days[days_with_prices]).day_of_week
    rows = [
        ("first headline", str(news["ts"].min())),
        ("last headline", str(news["ts"].max())),
        ("headlines tagged to the asset", len(news)),
        ("headlines with no price at the minute (closed market or no data)", int(in_closed.sum())),
        ("headlines measured (15 minute move available)", int(m.sum())),
        ("share measured", float(m.mean())),
        ("days with a measured headline", int(ev.loc[m, "day"].nunique())),
        ("measured: regular hours (09:30-16:00 New York)", int((m & (ev["bucket"] == "regular")).sum())),
        ("measured: early (04:00-09:30)", int((m & (ev["bucket"] == "early")).sum())),
        ("measured: late (16:00-04:00)", int((m & (ev["bucket"] == "late")).sum())),
        ("measured: scheduled data headlines", int((m & ev["scheduled"]).sum())),
        ("fresh share of measured", float(ev.loc[m, "fresh"].mean())),
        ("price-describing share of measured", float(ev.loc[m, "reactive"].mean())),
        ("exact duplicate headline text share", float(news["headline"].duplicated().mean())),
        ("calendar days in the sample", int(rows_in.sum())),
        ("days with prices in the sample", int(days_with_prices.sum())),
        ("days with prices that are Saturdays", int((weekday == 5).sum())),
        ("days dropped for corrupt bars (whole grid, New York days)",
         int(bars.attrs.get("corrupt_days", 0))),
        ("first day with prices", str(sample_days[days_with_prices].min())),
        ("last day with prices", str(sample_days[days_with_prices].max())),
        ("last bar (UTC)", str(bars["timestamp"].max())),
        ("median 1-minute bars per day with bars", float(bars_day.median())),
        ("minutes per calendar day", grid.n_min),
        ("share of minutes with a known price", float(known.mean())),
        ("known minutes per day with prices", float(known.sum() / max(1, days_with_prices.sum()))),
        ("share of known minutes filled from the last price (gap up to 15)",
         float((known & ~has_bar).sum() / max(1, known.sum()))),
        ("share of known one-minute moves with no change in price", float(np.mean(rk == 0))),
        ("largest one-minute move, percent", float(np.max(np.abs(rk)) * 100)),
        ("one-minute moves above 2 percent", int(np.sum(np.abs(rk) > 0.02))),
        ("baseline check: mean squared z at 1 minute (1.0 = calibrated)", ref["z2_1"]),
        ("baseline check: mean squared z at 15 minutes", ref["z2_15"]),
        ("any minute: share of big 15 minute moves", ref["big_15"]),
    ]
    return pd.DataFrame(rows, columns=["check", "value"])
