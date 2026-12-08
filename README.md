# news_impact_lab

When a headline about a market is published, how much does the price move, how fast,
and does the move last?

A small, pre-registered event study on five markets: the S&P 500 (SPY), the Nasdaq 100
(QQQ), gold (GLD), oil (USO) and Bitcoin. Headlines are stamped to the second and
prices are one-minute bars, so the reaction is measured minute by minute.

The questions, definitions and pass rules were written and committed in
[PREREG.md](PREREG.md) before any result was computed. 2026 has not been read.

**This is research, not a trading system.** Nothing here places, sizes or blocks a trade.

## Results (2022 to 2025)

![Size of the one-minute move around a headline](out/impact_curves.png)

The chart shows the size of the one-minute price move around a headline, where 1.0 is a
normal minute for that time of day. Orange is headlines with no other headline in the
half hour before, blue is all headlines, grey is the same clock time one day earlier.

| | SPY | QQQ | GLD | USO | BTC |
|---|---:|---:|---:|---:|---:|
| Headlines measured | 22,001 | 2,282 | 858 | 3,386 | 17,296 |
| Days | 982 | 822 | 563 | 898 | 1,375 |
| Move size in the first 2 minutes (1.0 = normal) | 1.23 | 1.13 | 1.35 | 1.67 | 1.20 |
| Move size in the half hour before | 1.13 | 1.08 | 1.22 | 1.24 | 1.18 |
| **H1** the price moves more right after a headline | **yes** (t 7.6 / 3.5) | no (0.8 / 1.3) | no (0.3 / 0.6) | **yes** (t 7.2 / 6.4) | no (-0.2 / -0.3) |
| **H1b** the price was already moving in the 5 minutes before | partly (5.2 / 1.6) | no | no | **yes** (6.1 / 5.4) | no |
| **H4** the words add to "was the market already moving" | no (3 of 6 blocks) | no (3 of 5) | no (2 of 4) | no (3 of 6) | no (1 of 6) |
| **H5** the words give the direction (AUC, 0.50 = coin flip) | no (0.51) | no (0.51) | too few rows | no (0.50) | no (0.49) |

The two t-values are for all headlines and for fresh headlines, counted per day.

What the numbers say:

1. **The average headline is not news.** Where there is an effect it is small. On SPY a
   minute right after a headline is about 9 percent larger than a minute in the half
   hour before it. Oil is the exception: about 35 percent larger.
2. **Oil moves before the headline.** In the five minutes before an oil headline the
   price is already moving 1.5 times normal. With this news feed the headline reports
   the move as often as it causes it.
3. **Big reactions cluster in a few topics.** On SPY a Fed headline is followed by a
   large 15-minute move 2.5 times as often as an ordinary minute, a tariff headline 2.2
   times, an economic data headline 1.5 times. War, oil, politics, crypto and company
   headlines are no different from an ordinary minute. But for every topic the market
   was moving just as much in the half hour before, so the topic marks a busy period,
   not one clean shock.
4. **No sign that the first move keeps going.** After a large first reaction the rest of
   the day went the same way 47 to 57 percent of the time, depending on the market, and
   the next day about half the time. Nothing here is distinguishable from a coin flip.
5. **Headline words do not identify the big ones.** The best single predictor of a large
   move after a headline is that the market was already moving. On SPY the words alone
   scored 0.68 in 2023 and 0.55 by early 2025.
6. **Headline words do not give the direction.** As expected.

The largest reactions are in `out/<asset>/top_events.csv` and in the workbook. Examples:
the tariff pause on 2025-04-09 (SPY +4.9 percent in 15 minutes, 27 times normal), the
Fed decision on 2022-09-21, the ban on Russian oil imports on 2022-03-08 (USO), and the
false Bitcoin fund approval post on 2024-01-09.

## What this does and does not show

- It covers **regular trading hours only** for the four funds. The 08:30 inflation and
  jobs releases and company results after the close are outside it. That is likely where
  much of the real news is.
- The timestamp is when this feed published the headline. A faster feed would show a
  sharper reaction, so "the price moved first" is a statement about this feed.
- The gold and oil funds trade thinly on the one exchange used: about half and two
  thirds of their minutes show no price change. Their reactions are blurred.
- The Bitcoin bars were broken in stretches and 20 days were dropped (see Deviations in
  PREREG.md).
- The topic rules are keyword lists. They are crude and can be read in
  `src/nil/topics.py`.
- The headline shown for a large move is the one with the largest reaction in its burst,
  not always the cause. The table lists the others published within five minutes.
- Five markets and five tests were run. One or two "significant" numbers are expected by
  chance.
- Single stocks are not tested. "A company stops reporting a number and drifts for
  weeks" is a different study.

## Run it

```
uv venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
set NEWS_IMPACT_SRC=<folder with news/ and bars_1Min/>
.venv/Scripts/python.exe -m pytest tests
.venv/Scripts/python.exe run.py SPY       # one asset
.venv/Scripts/python.exe run.py all       # all five, then the workbook and chart
```

Data is not included. The loader expects the Alpaca partition layout:

```
news/year=YYYY/month=MM/news.parquet                      id, created_at, headline, source, symbols
bars_1Min/symbol=SYM/year=YYYY/month=MM/bars.parquet      timestamp (UTC), open, close
```

Output: `out/news_impact.xlsx` (one sheet per table, every asset stacked),
`out/impact_curves.png`, and the per-asset tables under `out/<asset>/`.

Round 2 (futures and Bitcoin around the clock, [PREREG_ROUND2.md](PREREG_ROUND2.md)):

```
set NEWS_IMPACT_LSE_KEY_FILE=<json file with an api_key field>
.venv/Scripts/python.exe -m nil.lse download      # with PYTHONPATH=src; resumable, cached
.venv/Scripts/python.exe -m nil.lse parquet       # raw cache -> data/lse_bars
.venv/Scripts/python.exe run.py round2 checks     # C0 and C1 only
.venv/Scripts/python.exe run.py round2 all        # checks, six markets, C2, workbook, chart
```

Output: `out/news_impact_round2.xlsx`, `out/impact_curves_round2.png`,
`out/round2/checks.csv` and the per-market tables under `out/round2/<market>/`.

## Layout

| | |
|---|---|
| `PREREG.md` | questions, definitions, pass rules, deviations |
| `PREREG_ROUND2.md` | round 2: what changes, the checks, deviations |
| `src/nil/config.py` | every fixed parameter (round 2 in its own block) |
| `src/nil/grid.py` | minute price grid, the "normal move" baseline, window maths |
| `src/nil/topics.py` | keyword topics |
| `src/nil/study.py` | event table, impact curve, topics, biggest reactions, drift, H6, H7 |
| `src/nil/model.py` | walk-forward text models |
| `src/nil/lse.py` | round 2: metered candle download, cache, parquet |
| `src/nil/copper_news.py` | round 2: copper headline fetch |
| `src/nil/checks.py` | round 2: checks C0, C1, C2 |
| `tests/test_timing.py` | timing and leak guards on made-up prices |
| `tests/test_round2.py` | round 2: closed markets, New York clock, days with prices, flags |
