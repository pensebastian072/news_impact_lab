"""Run the registered study for one asset, or rebuild the workbook and charts.

  python run.py SPY            study one asset, write out/SPY/*.csv
  python run.py all            every asset in config.ASSETS, in order
  python run.py report         rebuild both workbooks and charts
  python run.py round2 checks  round 2: input sweep (C0) and alignment (C1) only
  python run.py round2 ES      round 2: checks, then one market (out/round2/ES)
  python run.py round2 all     round 2: checks, every market, C2, workbook, chart
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from nil import checks, config, lse, model, report, study  # noqa: E402
from nil.grid import build_grid  # noqa: E402
from nil.load import load_bars, load_copper_news, load_news  # noqa: E402

NY = "America/New_York"


def verdicts(asset: str, h1: pd.DataFrame, big: pd.DataFrame, direc: pd.DataFrame) -> dict:
    """Apply the pass rules written in PREREG.md. Nothing is decided by eye."""
    def t(subset: str, prefix: str) -> float:
        m = (h1["subset"] == subset) & h1["test"].str.startswith(prefix)
        return float(h1.loc[m, "t_days"].iloc[0])

    t_all, t_fresh = t("all headlines", "H1 after"), t("fresh headlines", "H1 after")
    c_wins = int((big.get("C_minus_A", pd.Series(dtype=float)) > 0).sum())
    blocks = int(big.get("C_minus_A", pd.Series(dtype=float)).notna().sum())
    d_auc = direc.get("auc_words", pd.Series(dtype=float))
    return {
        "asset": asset,
        "H1_t_all": t_all, "H1_t_fresh": t_fresh,
        "H1_holds": bool(t_all > 3 and t_fresh > 3),
        "H1b_t_all": t("all headlines", "H1b"), "H1b_t_fresh": t("fresh headlines", "H1b"),
        "H4_blocks_C_beats_A": c_wins, "H4_blocks": blocks,
        "H4_mean_C_minus_A": float(big["C_minus_A"].mean()) if blocks else float("nan"),
        "H4_holds": bool(blocks == len(config.TEST_BLOCKS) and c_wins >= 5),
        "H5_blocks_above_0.52": int((d_auc > 0.52).sum()), "H5_blocks": int(d_auc.notna().sum()),
        "H5_mean_auc": float(d_auc.mean()) if d_auc.notna().any() else float("nan"),
        "H5_holds": bool(d_auc.notna().sum() == len(config.TEST_BLOCKS) and (d_auc > 0.52).sum() >= 5),
    }


def run_asset(asset: str) -> dict:
    spec = config.ASSETS[asset]
    news = load_news(spec["news"])
    bars = load_bars(spec["bars"])
    grid = build_grid(bars, spec["session"])
    ev = study.build_events(news, grid)
    ref = study.reference(grid)

    curve, h1 = study.impact(ev, grid, ref)
    tables = {
        "inputs": study.inputs(news, bars, grid, ev, ref),
        "curve": curve,
        "decay": study.decay(curve),
        "h1": h1,
        "topics": study.topics(ev, ref),
        "top_events": study.top_events(ev, grid),
        "drift": study.drift(ev, grid),
        "model_big_move": model.big_move(ev),
        "model_direction": model.direction(ev),
        "words": model.words(ev),
    }
    out = config.OUT / asset
    out.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(out / f"{name}.csv", index=False)
    ev.drop(columns=["e", "e_placebo"]).to_parquet(out / "events.parquet", index=False)
    v = verdicts(asset, h1, tables["model_big_move"], tables["model_direction"])
    (out / "verdict.json").write_text(json.dumps(v, indent=2), encoding="utf-8")
    return v


# --------------------------------------------------------------------------- round 2
def _round2_inputs(market: str):
    """Load, build the New York grid and the event table, write inputs.csv."""
    spec = config.ROUND2[market]
    news = load_copper_news() if spec["news"] == "copper set" else load_news(spec["news"])
    bars = load_bars(lse.safe_name(spec["symbol"]), src=config.ROUND2_SRC,
                     start=config.ROUND2_BARS_START, day_tz=NY)
    grid = build_grid(bars, spec["session"], fill_limit=config.ROUND2_FILL_LIMIT_MIN,
                      sample_from=config.START)
    ev = study.add_round2_flags(study.build_events(news, grid))
    ref = study.reference(grid)
    out = config.OUT2 / market
    out.mkdir(parents=True, exist_ok=True)
    inputs = study.inputs(news, bars, grid, ev, ref)
    inputs.to_csv(out / "inputs.csv", index=False)
    return news, bars, grid, ev, ref, inputs


def round2_checks(markets: list[str]) -> tuple[list[dict], bool]:
    """C0 for each market and C1. Returns (rows, all passed)."""
    rows = []
    for m in markets:
        *_, ref, inputs = _round2_inputs(m)
        rows += checks.c0(m, ref, inputs)
    es = load_bars(lse.safe_name(config.ROUND2["ES"]["symbol"]), src=config.ROUND2_SRC,
                   start=config.ROUND2_BARS_START, day_tz=NY)
    rows += checks.c1(load_bars("SPY"), es)
    ok = all(r["passed"] for r in rows if r["passed"] is not None)
    return rows, ok


def run_market2(market: str) -> dict:
    news, bars, grid, ev, ref, inputs = _round2_inputs(market)
    curve, h1 = study.impact(ev, grid, ref)
    tables = {
        "inputs": inputs,
        "curve": curve,
        "decay": study.decay(curve),
        "h1": h1,
        "h6_time_of_day": study.time_of_day(ev, grid, ref),
        "h7_scheduled": study.scheduled_data(ev, grid, ref),
        "topics": study.topics(ev, ref),
        "top_events": study.top_events(ev, grid),
        "drift": study.drift(ev, grid),
        # as registered, before deviation 3: the move across a closed market (and the
        # contract roll inside it) is part of the later return
        "drift_with_reopen_moves": study.drift(ev, grid, reopen_moves=True),
        "model_big_move": model.big_move(ev),
        "model_direction": model.direction(ev),
        "words": model.words(ev),
    }
    out = config.OUT2 / market
    for name, df in tables.items():
        df.to_csv(out / f"{name}.csv", index=False)
    ev.drop(columns=["e", "e_placebo"]).to_parquet(out / "events.parquet", index=False)
    v = verdicts(market, h1, tables["model_big_move"], tables["model_direction"])
    measured = int(ev["measured"].sum())
    days = int(ev.loc[ev["measured"], "day"].nunique())
    thin = measured < config.ROUND2_THIN_HEADLINES or days < config.ROUND2_THIN_DAYS
    v = {"market": market, "round": 2, "headlines_measured": measured, "days": days,
         "thin": bool(thin), **{k: x for k, x in v.items() if k != "asset"}}
    if thin:                                       # reported, without a verdict
        for k in ("H1_holds", "H4_holds", "H5_holds"):
            v[k] = None
    (out / "verdict.json").write_text(json.dumps(v, indent=2), encoding="utf-8")
    return v


def round2(what: str) -> None:
    markets = list(config.ROUND2) if what in ("all", "checks") else [what.upper()]
    rows, ok = round2_checks(markets)
    checks.write(rows)
    for r in rows:
        if r["passed"] is not None:
            print(f"{r['check']:28s} {r['market']:18s} {r['measure']}: {r['value']:.4f} "
                  f"-> {'pass' if r['passed'] else 'FAIL'}")
    if not ok:
        print("A round-2 check failed: stopping before any result is computed.")
        sys.exit(1)
    if what == "checks":
        return
    for m in markets:
        print(json.dumps(run_market2(m)))
    rows += checks.c2()
    checks.write(rows)
    for r in rows:
        if r["check"].startswith("C2") and r["passed"] is not None:
            print(f"{r['check']} {r['market']}: {'pass' if r['passed'] else 'FAIL'} ({r['value']:.4f})")
    report.build()


def main(argv: list[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    what = argv[1] if len(argv) > 1 else "report"
    if what == "report":
        report.build()
        return
    if what == "round2":
        round2(argv[2] if len(argv) > 2 else "all")
        return
    for asset in (list(config.ASSETS) if what == "all" else [what.upper()]):
        v = run_asset(asset)
        print(json.dumps(v))
    report.build()


if __name__ == "__main__":
    main(sys.argv)
