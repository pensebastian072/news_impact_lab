"""Collect every asset's tables into one workbook and draw the impact curves."""
from __future__ import annotations

import json

import pandas as pd

from . import config

SHEETS = ["inputs", "h1", "decay", "topics", "top_events", "drift",
          "model_big_move", "model_direction", "words", "curve"]

INK, MUTED, GRID_C = "#1a1a1a", "#6b6b6b", "#e4e4e4"
LINES = {
    "fresh headlines": ("#c2410c", 2.4),
    "all headlines": ("#1d4ed8", 1.8),
    "same clock time, day before": ("#9ca3af", 1.4),
}


def _done() -> list[str]:
    return [a for a in config.ASSETS if (config.OUT / a / "verdict.json").exists()]


def _stack(name: str, assets: list[str]) -> pd.DataFrame:
    frames = []
    for a in assets:
        df = pd.read_csv(config.OUT / a / f"{name}.csv")
        df.insert(0, "asset", a)
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def workbook(assets: list[str]) -> None:
    path = config.OUT / "news_impact.xlsx"
    summary = pd.DataFrame(
        [json.loads((config.OUT / a / "verdict.json").read_text(encoding="utf-8")) for a in assets]
    )
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        frames = {"summary": summary, **{s: _stack(s, assets) for s in SHEETS}}
        for name, df in frames.items():
            if name == "top_events":
                df["time_local"] = pd.to_datetime(df["time_local"])
            df.to_excel(xl, sheet_name=name, index=False)
            ws = xl.sheets[name]
            ws.freeze_panes = "B2"
            ws.auto_filter.ref = ws.dimensions
            for i, col in enumerate(df.columns, start=1):
                longest = max([len(str(col))] + [len(str(v)) for v in df[col].head(200)])
                ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = min(70, longest + 2)


def charts(assets: list[str]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    n = len(assets)
    cols = min(n, 3)
    rows = (n + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(5.6 * cols, 3.9 * rows), squeeze=False)
    for ax in axes.ravel()[n:]:
        ax.set_visible(False)
    for ax, a in zip(axes.ravel(), assets):
        c = pd.read_csv(config.OUT / a / "curve.csv")
        v = json.loads((config.OUT / a / "verdict.json").read_text(encoding="utf-8"))
        ax.axhline(1.0, color=GRID_C, lw=1)
        ax.axvline(0, color=MUTED, lw=1, ls=":")
        for name, (color, lw) in LINES.items():
            ax.plot(c["minute"], c[name], color=color, lw=lw, label=name)
        ax.set_title(f"{a}   (t = {v['H1_t_fresh']:.1f} fresh, {v['H1_t_all']:.1f} all)",
                     loc="left", fontsize=11, color=INK)
        ax.set_xlabel("minutes from the headline", color=MUTED, fontsize=9)
        ax.set_ylabel("size of 1-minute move (1 = normal)", color=MUTED, fontsize=9)
        ax.tick_params(colors=MUTED, labelsize=8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(GRID_C)
    axes.ravel()[0].legend(frameon=False, fontsize=8, loc="upper right")
    fig.suptitle("How much the price moves around a headline, minute by minute",
                 x=0.01, ha="left", fontsize=13, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(config.OUT / "impact_curves.png", dpi=170)
    plt.close(fig)


def build() -> None:
    assets = _done()
    if not assets:
        print("no finished assets under", config.OUT)
        return
    workbook(assets)
    charts(assets)
    print("report:", ", ".join(assets))
