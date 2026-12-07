"""Run the registered study for one asset, or rebuild the workbook and charts.

  python run.py SPY          study one asset, write out/SPY/*.csv
  python run.py all          every asset in config.ASSETS, in order
  python run.py report       rebuild out/news_impact.xlsx and the charts
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from nil import config, model, report, study  # noqa: E402
from nil.grid import build_grid  # noqa: E402
from nil.load import load_bars, load_news  # noqa: E402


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


def main(argv: list[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    what = argv[1] if len(argv) > 1 else "report"
    if what == "report":
        report.build()
        return
    for asset in (list(config.ASSETS) if what == "all" else [what.upper()]):
        v = run_asset(asset)
        print(json.dumps(v))
    report.build()


if __name__ == "__main__":
    main(sys.argv)
