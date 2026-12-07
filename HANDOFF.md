# Handoff

## State (2026-12-07)

First registered run is done and committed for SPY, QQQ, GLD, USO and BTC, 2022 to 2025.
2026 has not been read. Copper is not started. Nothing is pushed to GitHub.

Verdicts (decided by `run.py::verdicts`, rules in `PREREG.md`):

| | SPY | QQQ | GLD | USO | BTC |
|---|---|---|---|---|---|
| H1 price moves more right after a headline | holds | fails | fails | holds | fails |
| H4 words add to "market already moving" | fails | fails | fails | fails | fails |
| H5 words give the direction | fails | fails | too few rows | fails | fails |

Read `README.md` for the numbers and the limits. Workbook: `out/news_impact.xlsx`.

## Open, his call

1. Push to GitHub: public or private. A public copy carries about 300 Benzinga headlines
   in the biggest-reaction tables (the full archive stays out).
2. Which follow-up to run (menu given in chat 2026-12-07):
   - prices that trade outside regular hours (futures from London Strategic Edge), which
     also brings in copper and the 08:30 data releases;
   - single-stock catalysts and the weeks after them;
   - cross-market: does an oil or Fed headline move the other markets.
3. Reading 2026 once, at the end.

## How to resume

```
set NEWS_IMPACT_SRC=D:/repos/alpaca_gpu_lab/market_data/raw
.venv\Scripts\python.exe -m pytest tests -p no:cacheprovider
.venv\Scripts\python.exe run.py all
```

A full run takes about two minutes. Any change to the method goes under "Deviations" in
`PREREG.md` first.

## Known weak points

- Funds are regular hours only, on one thin exchange (IEX).
- BTC bars from this source are broken in stretches; 20 days are dropped by rule.
- The headline named for a large move is not always the cause; see the nearby column.
- Copper: 68 headlines and about 7 one-minute bars a day in this store. Needs another
  price source and another news source.
