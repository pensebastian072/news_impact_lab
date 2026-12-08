# Pre-registration, round 2: prices that trade around the clock

Written and committed **before any round-2 price was downloaded or any round-2 outcome
computed**. Round 1 (`PREREG.md`) stays as it is and its outputs must not change.

What had been looked at when this was written: the London Strategic Edge catalogue, one
week of one-minute candles per candidate symbol (row counts, hours covered, size), a
timestamp check against the Alpaca SPY bars, and a count of copper headlines in the
archive. No headline was matched to any round-2 price.

## Why a second round

Round 1 measured the four funds in regular hours only, on one thin exchange, and its
Bitcoin bars were broken. The 08:30 inflation and jobs releases, results after the close
and everything overnight were outside it. Copper could not be measured at all.

## Question

The same five as round 1, on prices that trade about 23 hours a day, plus:

6. Is the reaction to a headline larger outside regular hours than inside?
7. How large is the reaction to the scheduled economic data headlines?

## Data

| Market | Headlines (Alpaca / Benzinga tag) | Price: London Strategic Edge 1-minute candles |
|---|---|---|
| ES | `SPY` | futures `SP500.F` |
| NQ | `QQQ` | futures `NASDAQ100.F` |
| GC | `GLD` | futures `GOLD.F` |
| CL | `USO` | futures `CRUDEOIL.F` |
| HG | copper set, below | futures `COPPER.F` |
| BTC | `BTCUSD` | crypto `BTC/USD` |

- Headline sample: 2022-01-01 to 2025-12-31, as in round 1. Prices are downloaded from
  2021-11-01 so that January 2022 has a baseline. **Nothing from 2026 is downloaded or
  read.**
- Copper headline set: Alpaca news for the symbols CPER, COPX, FCX, SCCO, TECK, BHP and
  RIO, 2022 to 2025, keeping only headlines that contain the word "copper". The 74
  copper headlines already in the archive are too few.
- Candles are stamped in UTC at the start of the minute (checked: against Alpaca SPY the
  one-minute returns correlate 0.93 at no shift and 0.29 at one minute either way).
- Every response is stored on disk and never requested twice.

## Definitions

Everything in `PREREG.md` holds, with these changes for round-2 markets only:

- **Clock.** The grid runs on New York time, 1,440 minutes per calendar day, days joined
  end to end. The scheduled releases and the exchange's daily break are fixed in New York
  time, so the "normal move for this minute" baseline stays aligned across clock changes.
- **Closed market.** A gap of up to 15 minutes without a bar is filled with the last
  price (thin trading). A longer gap is a closed market: the price is unknown, a headline
  published then is counted but not measured, and no window may cross it. The first move
  after a reopening is not a one-minute move and is left out.
- **Baseline.** Same rule (previous 60 rows of the same minute, at least 20, averaged
  over 5 minutes either side). A row is a calendar day, so for futures this is about 43
  trading days.
- **Later returns (H3).** "Next 1, 5, 20 days" count days that have prices. "Rest of the
  day" ends at the last price of that New York calendar day.
- **Placebo curve.** Same clock time one calendar day earlier; a Monday has none.
- **Corrupt-bar rule.** Same thresholds as round 1, applied to every round-2 market.
- **Time of day**, New York: regular 09:30 to 16:00, early 04:00 to 09:30, late 16:00 to
  04:00.
- **Scheduled data headline.** Topic `macro_data` and published in 08:30:00 to 08:34:59
  or 10:00:00 to 10:04:59 New York time.

## Tests

H1, H1b, H2, H3, H4 and H5 exactly as in round 1, on all measured headlines of each
market, with the same pass rules and the same six test blocks.

**H6, time of day.** The H1 statistic (move multiple in minutes 0 to 4 minus minutes -30
to -6, one number per day, t-test across days) separately for regular, early and late
headlines. Reported, not judged pass or fail.

**H7, scheduled data.** The H1 statistic for scheduled data headlines, with the number of
headlines and days. Reported, not judged.

**Checks that must pass before any round-2 number is read:**

- C0, inputs. The input sweep of each market (bars per day, share of unchanged minutes,
  largest one-minute move, baseline check). A baseline check above 1.5 means the market's
  prices are not usable as they are; stop and report.
- C1, alignment. On regular-hours minutes of 2024, the one-minute returns of `SP500.F`
  and of the Alpaca SPY bars must correlate above 0.8 at no shift and clearly less at one
  minute either way. If not, stop and report.
- C2, agreement with round 1. On regular-hours headlines, ES and CL should show the same
  sign of the H1 difference as SPY and USO did. If either does not, say so first, before
  any other result.

A market with fewer than 300 measured headlines or fewer than 100 days is marked thin
and is reported without a verdict.

## Count of looks

Six markets, five judged tests, plus the time-of-day and scheduled-data tables. Several
"significant" numbers are expected by chance. Round 2 does not rescue a round-1 failure:
a test that failed in round 1 and passes in round 2 is a new, single observation.

## What this is not

Not a trading system, as in round 1.

## Deviations

Written before any round-2 number was computed, unless stated otherwise.

**1. Copper headline set from the archive only.** The Alpaca news API answered every
request for 2022 to 2025 with zero items on 2026-12-07 (SPY and FCX across four test
months, through alpaca-py and through plain HTTP), so nothing could be fetched. The copper
set is therefore the same definition (tagged CPER, COPX, FCX, SCCO, TECK, BHP or RIO, the
word "copper" in the headline) applied to the round-1 archive, which holds the items
co-tagged with its own symbols: 46 headlines. Under the registered rule HG is thin
(fewer than 300 headlines) and is reported without a verdict. The loader also reads a
fetched cache, so a later successful fetch would add to it. While diagnosing, one query
without a date range returned five FCX items dated November 2026; only their timestamps
were displayed, nothing was stored or used.

**2. Clarifications, decided in code before any round-2 number:**

- *Windows across a closed market.* "No window may cross it" is applied to every
  window: a return, a z, and each H1 window mean (0..4, -5..-1, -30..-6) needs every
  minute in it known. Round 1 averaged whatever minutes were present.
- *Clock change in autumn.* The repeated New York hour maps two real minutes onto one
  slot; those bars are dropped, so that hour is a closed market. The missing hour in
  spring is closed by construction.
- *Corrupt-bar day.* Same thresholds; the day is the New York calendar day (a grid row),
  not the UTC day.
- *"Normal" (1.0).* The move multiple is scaled over the minutes of 2022 to 2025 only;
  November and December 2021 are baseline warm-up.
- *C1 "clearly less".* Both one-minute-shifted correlations below half the unshifted one.
- *C2.* Compares the H1 difference for all regular-hours headlines (H6 row "regular")
  with round 1's "all headlines" H1 difference.
- *H6 and H7.* Also reported for fresh headlines, and H7 also split into the 08:30 and
  10:00 windows. Descriptive, as registered.
- *Thin.* Counted on measured headlines and on days with a measured headline; a thin
  market's verdict fields are left empty.
- *Download.* The API's `end` is exclusive and takes a time of day, so each window asks
  for `end = <last day> 23:59:59`; no request names a 2026 date. The second of the two
  probes that settled this (end = 12:00) re-requested half of 1 November 2021, already
  held from the first probe: 720 rows, 89 KB paid twice. Nothing else was.

**3. Contract rolls: later returns leave out the move across a closed market.** Found in
the input checks, after C0 and C1 passed and before any result was computed. The
futures series are continuous contracts that are not back-adjusted. The ES / SPY price
ratio steps by +0.5 to +1.3 percent once a quarter, on the Tuesday of expiry week. In
the five such days examined minute by minute, the step is the Monday 18:00 reopening
move (+0.5 to +1.3 percent; on one of them the 08:30 release minute was larger). For
NQ / QQQ the largest futures move on 13 of the 16 step days is a reopening; the other 3
are days whose largest minute was a data release or an ordinary minute. CL
shows one large weekday reopening gap in most months, GC and HG near the end of the
months before their delivery months. GLD, USO and CPER trade too thinly on IEX to date
every roll. The registered rule already leaves the first move after a reopening out of
every minute measure (H1, H1b, H2, H4 to H7), so those are unaffected. The day-level
returns are not: "rest of the day" and "next 1, 5, 20 days" (H3, and the day columns of
the biggest-reaction table) would carry the roll jump. Rule, decided from prices alone:
in round 2 those returns are the sum of the known one-minute moves, so they leave out
the move across every closed market (the daily break, weekends, holidays, data gaps).
This also leaves out real weekend gaps; the table computed as registered, with those
moves, is kept as `drift_with_reopen_moves.csv`.
