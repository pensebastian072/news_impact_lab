# news_impact_lab

## Can you trade the news?

We tested it on the S&P 500, the Nasdaq 100, gold, oil, copper and Bitcoin.
About 54,000 time-stamped headlines from 2022 to 2025, lined up with one-minute prices.

**Short answer: not by reading headlines.**

News does move prices.
You just can't tell which way from the headline, the move is mostly over in a minute or
two, and it often starts before the headline reaches you.

![Size of the one-minute move around a headline, futures around the clock](out/impact_curves_round2.png)

*How large the one-minute price move is around a headline. 1.0 is a normal minute for
that time of day. Orange: headlines with no other headline in the half hour before.
Blue: all headlines. Grey: the same clock time one day earlier.*

## What we found

- **News moves prices, but only some markets, and only briefly.**
  S&P 500 and oil move more right after a headline.
  Nasdaq, gold and Bitcoin show nothing measurable on the average headline.
- **The real news is the scheduled economic data.**
  In the five minutes after an 08:30 economic-data headline, S&P futures move 1.66 times
  normal, against 1.03 in the half hour before.
- **The headline does not tell you the direction.**
  A model reading the words guessed up or down as well as a coin flip:
  0.46 to 0.51 on a scale where 0.50 is a coin flip, in every market with enough
  headlines to test (all but gold in round 1 and copper), in both rounds.
- **The first move does not keep going.**
  After a big first reaction, the rest of the day went the same way 47 to 57 percent of
  the time. Across every later window (rest of the day, next 1, 5 and 20 days; all, up
  and down moves), 6 of 128 averages passed two standard errors. Chance alone gives
  about 6.
- **The price often moves first.**
  The oil fund was already moving 1.5 times normal in the five minutes before its
  headlines. Copper futures were up about 12 percent in the half hour before the feed's
  headline about a 50 percent copper tariff (2025-07-08), almost all of it in the last
  four minutes.

What is left is a speed game.
Firms that read machine news feeds and trade in microseconds may get the first move.
We could not test that, and it is not open to someone reading headlines on a screen.

## How we did it

1. **Wrote the rules down first.** The questions, every definition and the pass or fail
   rule for each test are in [PREREG.md](PREREG.md) and
   [PREREG_ROUND2.md](PREREG_ROUND2.md). Each was committed before any result was
   computed, and the git history shows the order.
2. **Lined each headline up with the price.** One-minute prices from 30 minutes before
   the headline to 60 minutes after, on the exact minute it was published.
3. **Compared against normal.** A move is measured against the usual size of a move at
   that time of day over the previous 60 days, so a busy opening is not mistaken for news.
4. **Checked the inputs before reading any result.** That check caught broken Bitcoin
   prices in round 1 (moves of 33 percent in one minute). The fix is a rule decided from
   prices alone, written down as a deviation.
5. **Tested the words honestly.** Models were trained only on the past and tested on the
   next half-year, up to six times in a row (fewer where a market has fewer headlines). The words had to beat a simple rule: "was the
   market already moving?"
6. **Ran it twice.** Round 1: ETFs (SPY, QQQ, GLD, USO) in regular hours, and Bitcoin.
   Round 2: futures and Bitcoin around the clock, which brings in the 08:30 releases and
   overnight trading.
7. **Kept 2026 locked.** No 2026 headline or price was read. It is held back for one
   final check.

## What this does not show

- **No trading strategy was backtested.** "No edge" here means the ingredients a
  headline strategy would need (a known direction, a move that lasts, time to act) were
  not there.
- **Only the headline text was tested,** not the surprise in the data itself
  (actual against forecast). That is the obvious next test.
- **Not single stocks.** Earnings, guidance and "stopped reporting a number" stories are
  a different study.
- **One news feed** (Benzinga, through Alpaca), with its own delays.
- **The words do help a little to spot which headlines will be followed by a big move**
  (size, not direction): this passed in round 2 on S&P and oil, after failing in round 1.
  On S&P the words doing the work are "CPI", "payrolls", "FOMC", "Powell says": the
  model may simply be learning the release calendar.
- **Copper could not be measured**: only 39 usable headlines.
- Many markets and tests were run, so one or two "significant" numbers are expected by
  chance.

**This is research, not financial advice, and not a trading system.** Nothing here
places, sizes or blocks a trade.

**Data notice.** The MIT license covers the code and the written analysis only. Headlines
quoted in the result tables are the property of their publisher (Benzinga, received
through Alpaca) and are quoted for research commentary. Prices come from Alpaca and London
Strategic Edge. Neither the headline archive nor any price data is in this repository; to
run the study you need your own access to those sources.

The full results of each round follow.

## Round 1: ETFs in regular hours (2022 to 2025)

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
   the next day about half the time. Over all later windows and both rounds, the number
   of averages past two standard errors (6 of 128) is what chance alone gives.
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

## Round 2: around the clock (2022 to 2025)

Same questions, same headlines, same pass rules, on prices that trade around the clock:
S&P 500 futures (ES), Nasdaq 100 futures (NQ), gold (GC), oil (CL) and copper (HG)
futures, and Bitcoin (BTC), one-minute candles from London Strategic Edge. Minutes are
placed on the New York clock. A gap of more than 15 minutes without a trade counts as a
closed market, and nothing is measured across it. Written and committed in
[PREREG_ROUND2.md](PREREG_ROUND2.md) before any price was downloaded. 2026 has not been
read or downloaded.

![Round 2: size of the one-minute move around a headline](out/impact_curves_round2.png)

Checks before any result (all passed): every market's baseline check was between 1.09
and 1.17, under the 1.5 limit. ES and the SPY bars of round 1 move together minute by
minute (correlation 0.88; 0.10 and 0.01 when shifted one minute either way). On
regular-hours headlines, ES and CL show the same direction of effect as SPY and USO did
in round 1.

| | ES | NQ | GC | CL | HG | BTC |
|---|---:|---:|---:|---:|---:|---:|
| Headlines measured | 33,526 | 4,785 | 1,786 | 5,052 | 39 | 17,789 |
| Days | 1,076 | 1,015 | 776 | 992 | 35 | 1,437 |
| Move size in the first 2 minutes (1.0 = normal) | 1.26 | 1.08 | 1.12 | 1.35 | 2.43 | 1.21 |
| Move size in the half hour before | 1.11 | 1.06 | 1.09 | 1.15 | 1.32 | 1.20 |
| **H1** the price moves more right after a headline | **yes** (t 6.9 / 4.3) | no (-0.8 / -0.5) | no (0.9 / 1.0) | **yes** (9.1 / 7.8) | too few | no (-1.7 / -1.3) |
| Round 1, same headlines | SPY yes (7.6 / 3.5) | QQQ no | GLD no | USO yes (7.2 / 6.4) | not run | no |
| **H1b** the price was already moving in the 5 minutes before | no (2.2 / 0.1) | no | no | **yes** (8.9 / 8.2) | too few | no |
| **H4** the words add to "was the market already moving" | **yes** (5 of 6 blocks) | no (4 of 6) | no (2 of 5) | **yes** (5 of 6) | too few | no (0 of 6) |
| **H5** the words give the direction (AUC, 0.50 = coin flip) | no (0.50) | no (0.46) | no (0.48) | no (0.50) | too few | no (0.51) |

The two t-values are for all headlines and for fresh headlines, counted per day.
"Too few": copper had 39 measured headlines on 35 days, under the registered minimum of
300 headlines and 100 days, so it gets no verdict (see below).

**Time of day (H6)**, New York clock. Extra move size in the first five minutes over the
half hour before, all headlines (t per day in brackets):

| | ES | NQ | GC | CL | BTC |
|---|---:|---:|---:|---:|---:|
| Regular, 09:30 to 16:00 | +0.05 (8.5) | +0.02 (1.0) | 0.00 (0.0) | +0.14 (9.0) | 0.00 (-0.4) |
| Early, 04:00 to 09:30 | +0.10 (6.2) | -0.01 (-0.7) | +0.03 (1.6) | +0.04 (1.7) | -0.03 (-2.5) |
| Late, 16:00 to 04:00 | -0.05 (-2.5) | -0.07 (-2.1) | -0.07 (-1.3) | +0.15 (3.0) | -0.02 (-1.6) |

**Scheduled data (H7).** The 2,089 S&P headlines published in the first five minutes
after 08:30 or 10:00 with an economic-data topic are the strongest effect in the whole
study. In the five minutes after them, ES moves 1.57 times normal against 1.06 in the
half hour before (+0.36, t 7.7, 668 days). At 08:30 alone it is +0.39 (t 5.8), at 10:00
+0.24 (t 5.9). The other markets have almost no such headlines in this feed (NQ 27,
GC 2, CL 3, BTC 3, copper 0), so H7 is an S&P result only.

What the numbers say:

1. **Round 1 holds up on better prices.** S&P and oil move more right after a headline,
   Nasdaq, gold and Bitcoin do not, exactly as with the funds. On S&P the extra move is
   about the same as on SPY (+0.06 against +0.05). On oil it is about half of what USO
   showed (+0.12 against +0.23); the t-values are higher only because more headlines
   are measured.
2. **The scheduled data releases are where the news is.** An 08:30 or 10:00 data
   headline comes with an S&P move about half as large again as normal. That is why the
   early hours show the biggest effect on ES: 1,354 of its 8,235 early headlines are
   08:30 releases.
3. **Outside regular hours is not generally louder.** ES early is larger, ES late is
   smaller than the half hour before. Oil late is about as large as oil in regular hours.
   Nasdaq, gold and Bitcoin show nothing at any hour.
4. **Oil still moves before its headlines** (t 8.9 and 8.2 for the five minutes before).
   On S&P the fresh headlines show no lead at all (t 0.1).
5. **The words now pass H4 on S&P and oil, against expectation.** Model C (words plus
   the move before) beat model A (the move before only) in 5 of 6 half-years on both, by
   0.036 and 0.035 AUC on average. Three things to weigh against it. In round 1 the same
   test failed on SPY and USO (3 of 6 each), and a test that failed once and passes once
   is one new observation, not a confirmation. On S&P the words that carry it are
   "Powell says", "CPI", "FOMC", "nonfarm payrolls": the text may mostly be telling the
   model that a scheduled release or press conference is under way, which model A
   cannot know. That was not tested. And the margin shrinks: on S&P the last two
   half-years were -0.03 and +0.01; on oil one half-year was -0.14. On oil the words
   are about content: Iran, Israel, OPEC, missiles.
6. **No sign that the first move keeps going.** After a large first reaction, the rest
   of the day went the same way 47 to 53 percent of the time. No later-return average
   is more than 2 standard errors from zero in any market.
7. **The words do not give the direction.** As expected, in every market.

Examples of the largest reactions (all in `out/round2/<market>/top_events.csv`): ES fell
2.8 percent in 15 minutes during the tariff announcement after the close on 2025-04-02
(34 times normal) and rose 4.9 percent on the tariff pause on 2025-04-09. Oil fell 4.9
percent after a circulated tweet about an Iran nuclear deal on 2022-03-03. Bitcoin gave
back 4.7 percent after the false report of a fund approval on 2023-10-16. Copper was up
about 12 percent in the half hour before the feed's 13:00 headline about a 50 percent
copper tariff on 2025-07-08 (almost all of it from 12:56 to 12:59), then fell 2.5 percent
in the 15 minutes after it.

### What round 2 does and does not show

- **Copper is not measured.** The news API no longer serves 2022 to 2025 history, so the
  copper set is the 46 matching headlines already in the archive (39 measurable). The
  registered minimum is 300, so copper gets no verdict. Its prices are downloaded and
  passed the checks.
- **Futures change contract four to twelve times a year**, and these price series jump
  when they do. In every case checked the jump sits at the reopening after the daily
  break. Minute measures never use the first move after a reopening. Day-level returns
  (H3) leave out every move across a closed market, which also drops real weekend gaps.
  The as-registered version is in `drift_with_reopen_moves.csv`; it changes no
  conclusion (Deviation 3 in PREREG_ROUND2.md).
- **Headlines in closed hours are counted, not measured** (966 on ES). Headlines in the
  first half hour after a reopening have no "before" window, so they drop out of H1.
- **The H4 pass may be the clock, not the words.** See point 5. A model that knows only
  the release calendar is the obvious next check, and it would have to be registered
  first.
- **The feed's timestamp is late on the biggest news.** On the copper tariff and on many
  oil headlines the price moved first. A faster feed would show sharper reactions.
- **Six markets, five judged tests, plus the time-of-day and scheduled-data tables.**
  Several "significant" numbers are expected by chance. Nothing here is a trading rule.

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
