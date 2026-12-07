"""Round-2 checks that must pass before any round-2 number is read (PREREG_ROUND2.md).

C0, inputs: a market whose baseline check (mean squared z at 1 minute) is above
    config.ROUND2_C0_MAX_BASELINE is not usable as it is.
C1, alignment: on regular-hours minutes of 2024 the one-minute returns of SP500.F and
    of the Alpaca SPY bars correlate above config.ROUND2_C1_MIN_CORR at no shift, and
    "clearly less" at one minute either way, read as: both shifted correlations below
    config.ROUND2_C1_SHIFT_RATIO times the unshifted one.
C2, agreement with round 1: on regular-hours headlines, the H1 difference of ES and CL
    has the same sign as round 1's SPY and USO. Reported first if it fails; it does not
    stop the run.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config

NY = "America/New_York"
COLUMNS = ["check", "market", "measure", "value", "rule", "passed"]


def c0(market: str, ref: dict, inputs: pd.DataFrame) -> list[dict]:
    val = dict(zip(inputs["check"], inputs["value"]))
    rows = [{"check": "C0 inputs", "market": market, "measure": k, "value": val.get(k),
             "rule": "reported", "passed": None}
            for k in ("median 1-minute bars per day with bars",
                      "share of known one-minute moves with no change in price",
                      "largest one-minute move, percent",
                      "days dropped for corrupt bars (whole grid, New York days)")]
    rows.append({"check": "C0 inputs", "market": market,
                 "measure": "baseline check: mean squared z at 1 minute", "value": ref["z2_1"],
                 "rule": f"<= {config.ROUND2_C0_MAX_BASELINE}",
                 "passed": bool(ref["z2_1"] <= config.ROUND2_C0_MAX_BASELINE)})
    return rows


def _rth_returns_2024(bars: pd.DataFrame) -> pd.Series:
    """One-minute log returns between bars exactly one minute apart, regular hours of 2024."""
    t = bars["timestamp"]
    lc = np.log(bars["close"].to_numpy(dtype=float, copy=True))
    r = np.full(len(lc), np.nan)
    r[1:] = lc[1:] - lc[:-1]
    one = (t.diff().dt.total_seconds() == 60).to_numpy()
    local = t.dt.tz_convert(NY)
    minute = (local.dt.hour * 60 + local.dt.minute).to_numpy()
    keep = one & (local.dt.year == 2024).to_numpy() & (minute >= 570) & (minute < 960)
    return pd.Series(r[keep], index=pd.DatetimeIndex(t[keep]))


def c1(spy_bars: pd.DataFrame, es_bars: pd.DataFrame) -> list[dict]:
    rs, rf = _rth_returns_2024(spy_bars), _rth_returns_2024(es_bars)

    def corr(shift: int) -> tuple[float, int]:
        """Correlation of the futures minute t with the SPY minute t + shift."""
        b = rs.copy()
        b.index = b.index - pd.Timedelta(minutes=shift)
        j = pd.concat([rf.rename("f"), b.rename("s")], axis=1, join="inner").dropna()
        return float(j["f"].corr(j["s"])), len(j)

    c0_, n0 = corr(0)
    cp, _ = corr(1)
    cm, _ = corr(-1)
    ratio = config.ROUND2_C1_SHIFT_RATIO
    ok = c0_ > config.ROUND2_C1_MIN_CORR and max(cp, cm) < ratio * c0_
    base = {"check": "C1 alignment", "market": "ES vs Alpaca SPY", "rule": "reported", "passed": None}
    return [
        {**base, "measure": "minutes compared (regular hours, 2024)", "value": n0},
        {**base, "measure": "correlation, futures minute t vs SPY minute t+1", "value": cp},
        {**base, "measure": "correlation, futures minute t vs SPY minute t-1", "value": cm},
        {**base, "measure": "correlation at no shift", "value": c0_,
         "rule": f"> {config.ROUND2_C1_MIN_CORR} and both shifts < {ratio} x this",
         "passed": bool(ok)},
    ]


def c2() -> list[dict]:
    rows = []
    for mkt, r1 in (("ES", "SPY"), ("CL", "USO")):
        p1, p2 = config.OUT / r1 / "h1.csv", config.OUT2 / mkt / "h6_time_of_day.csv"
        if not (p1.exists() and p2.exists()):
            continue
        h1 = pd.read_csv(p1)
        a = float(h1.loc[(h1["subset"] == "all headlines")
                         & h1["test"].str.startswith("H1 after"), "diff_day_mean"].iloc[0])
        h6 = pd.read_csv(p2)
        b = float(h6.loc[(h6["group"] == "regular") & (h6["subset"] == "all headlines"),
                         "diff_day_mean"].iloc[0])
        base = {"check": "C2 agreement with round 1", "market": mkt}
        rows.append({**base, "measure": f"round 1 {r1}: H1 difference, all headlines",
                     "value": a, "rule": "reported", "passed": None})
        rows.append({**base, "measure": f"round 2 {mkt}: H1 difference, regular-hours headlines",
                     "value": b, "rule": f"same sign as round 1 {r1}",
                     "passed": bool(np.sign(a) == np.sign(b) and np.isfinite(b))})
    return rows


def write(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=COLUMNS)
    config.OUT2.mkdir(parents=True, exist_ok=True)
    df.to_csv(config.OUT2 / "checks.csv", index=False)
    return df
