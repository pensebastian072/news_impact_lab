# Handoff

## State (2026-12-07)

Round 1 (SPY, QQQ, GLD, USO, BTC funds/bars, regular hours) and round 2 (futures and
Bitcoin around the clock, New York clock) are done and committed, 2022 to 2025. 2026
has not been read or downloaded. Public on GitHub since 2026-12-07
(`pensebastian072/news_impact_lab`, full history, so the pre-registration order is visible).

Verdicts (decided in code, rules in `PREREG.md` and `PREREG_ROUND2.md`):

| | SPY | QQQ | GLD | USO | BTC |
|---|---|---|---|---|---|
| H1 price moves more right after a headline | holds | fails | fails | holds | fails |
| H4 words add to "market already moving" | fails | fails | fails | fails | fails |
| H5 words give the direction | fails | fails | too few rows | fails | fails |

| Round 2 | ES | NQ | GC | CL | HG | BTC |
|---|---|---|---|---|---|---|
| H1 | holds (t 6.9 / 4.3) | fails | fails | holds (9.1 / 7.8) | thin | fails |
| H4 | **holds** (5 of 6) | fails (4 of 6) | fails (2 of 5) | **holds** (5 of 6) | thin | fails (0 of 6) |
| H5 | fails | fails | fails | fails | thin | fails |

Checks C0, C1, C2 all passed (`out/round2/checks.csv`). The H4 passes on ES and CL
were not expected; on ES the words that carry it are scheduled-event words (Powell,
CPI, FOMC, payrolls), so it may be the release calendar, not the content. Read
`README.md` (Round 2 section) for the numbers and limits. Workbooks:
`out/news_impact.xlsx`, `out/news_impact_round2.xlsx`.

Deviations in round 2 (`PREREG_ROUND2.md`): 1 copper headlines from the archive only
(the news API serves no 2022-2025 history any more; HG thin, no verdict); 2 coding
clarifications; 3 futures roll at reopenings, so day-level returns leave out moves
across a closed market.

## Data on disk (not in git)

- `data/lse/raw/<symbol>/*.json.gz`: every paid London Strategic Edge response, 3,050
  calls, 1.20 GB of the month's 50 GB quota (week cap 12.5 GB). Never re-request:
  `python -m nil.lse download` skips every day already held. `data/lse/download.log`.
- `data/lse_bars/`: parquet built from the raw cache (`python -m nil.lse parquet`).
- `data/news_copper/`: empty; the fetch found no history (see Deviation 1).

## Open decisions

1. Published publicly on GitHub 2026-12-07. The result tables quote about 1,000
   headlines (biggest reactions and their neighbours); the full archive stays out.
2. Follow-ups the data can now answer (each needs its own pre-registration):
   - does the ES H4 pass survive a comparison model that knows the release calendar
     (time of day plus the scheduled flag) but not the words;
   - cross-market: does an 08:30 S&P reaction carry into gold, oil and Bitcoin, now
     that all six are on one clock;
   - copper headlines from another source (the archive holds 46).
3. Reading 2026 once, at the end (round 1 and round 2 would both need 2026 prices; round
   2 would need a new, paid download).

## How to resume

```
set NEWS_IMPACT_SRC=<round-1 bars and news folder, see CLAUDE.md>
.venv\Scripts\python.exe -m pytest tests -p no:cacheprovider
.venv\Scripts\python.exe run.py all            # round 1, about 30 seconds
.venv\Scripts\python.exe run.py round2 all     # round 2 from the parquet store, about 80 seconds
```

Round-1 outputs must stay byte-identical (`git status` clean for `out/<asset>/*.csv`).
Any change to the method goes under "Deviations" first.

## Known weak points

- Round 1: funds are regular hours only, on one thin exchange (IEX); BTC bars from that
  source are broken in stretches (20 days dropped by rule).
- Round 2: continuous futures are not back-adjusted (rolls at reopenings); the
  headline feed is often minutes late on the biggest news; copper unmeasured.
- The headline named for a large move is not always the cause; see the nearby column.
