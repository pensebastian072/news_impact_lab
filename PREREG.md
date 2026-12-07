# Pre-registration: do headlines move the market, how fast, and for how long?

Written and committed **before any outcome was computed**. At the time of writing, only
headline counts per symbol and the bar file schema had been looked at. Anything changed
after the first real run is listed under "Deviations" at the bottom, with the reason.

## Question

When a headline about an asset is published:

1. Does the price move more than usual, and how quickly does the extra movement fade?
2. Was the price already moving before the headline appeared?
3. Which kinds of news move it most?
4. After a large first reaction, does the price keep going the same way or come back?
5. Can the headline text alone tell a big-move headline from an ordinary one, and can it
   tell up from down?

## Data

| | |
|---|---|
| Headlines | Benzinga headlines from the Alpaca news API, each tagged with the symbols it is about and stamped to the second |
| Prices | Alpaca 1-minute bars, IEX feed |
| Assets, in order | SPY, QQQ, GLD, USO, BTC/USD |
| Sample | 2022-01-01 to 2025-12-31 |
| Held back | 2026 is not read. The loader skips it unless `NEWS_IMPACT_HOLDOUT_UNLOCK=yes`. It is read once, at the end, after the method is frozen |

Copper is left out of this round: the store holds 68 copper-fund headlines and about
7 one-minute bars a day, which is too little to measure anything.

## Known limits of the data, stated up front

- **Regular hours only for the four funds** (09:30 to 16:00 New York). News published
  outside those hours (the 08:30 inflation and jobs releases, company results after the
  close) is counted but not measured in this round. Bitcoin trades all day, so it has no
  such gap.
- **The timestamp is when the headline was published, not when the event happened.** A
  price that moves before the headline is expected and is measured (question 2).
- **Some headlines describe the price** ("stocks slide as..."). Those are caused by the
  move, not the other way round. They are flagged and reported separately.
- **Headlines are written more often on busy days.** Comparing headline minutes with all
  minutes therefore overstates the effect. The main test compares each headline with the
  minutes just before it on the same day.
- **IEX is one exchange.** Prices are fine for returns; volume is not used.

## Definitions (fixed)

- Minute grid: one price per minute, the close of that minute's bar. Gaps inside a day
  are filled with the last price. Fund days are separate; windows never cross a night.
- Event minute `m`: the minute that contains the headline's timestamp. The base price is
  the price at the end of minute `m-1`, so nothing after the headline is in the base.
- Normal size of a one-minute move: root mean square of that minute-of-day's return over
  the previous 60 trading days (at least 20), averaged over the 5 minutes either side.
  Only earlier days are used.
- `z_h`: the return over the `h` minutes starting at `m`, divided by the normal size for
  those minutes. Horizons: 1, 5, 15 and 60 minutes.
- Move multiple at minute offset `t`: the size of the one-minute move divided by its
  normal size, scaled so that the average over all minutes of the sample is 1.0.
- Fresh headline: no other headline for the same asset in the previous 30 minutes.
- Big reaction: `|z_15| >= 2`.
- Topics: the keyword rules in `src/nil/topics.py`, written before any return was
  looked at. First matching rule wins, in the order listed there.

## Tests

**H1, immediate impact.** Move multiple averaged over minutes 0 to 4 after the headline,
minus the same headline's average over minutes -30 to -6. One number per day (mean of
that day's headlines), t-test across days. Reported for all headlines and for fresh
headlines. Also shown: the full curve from -30 to +60 minutes and a placebo curve built
from the same clock times on the previous trading day.

**H1b, did the price lead the headline.** Same, for minutes -5 to -1 against -30 to -6.

**H2, which news moves it.** Per topic: number of headlines and of days, average absolute
move at 5, 15 and 60 minutes, average `|z_15|`, share of big reactions, and the average
`|z|` of the 30 minutes before. A topic seen on fewer than 30 days is marked thin and is
not ranked.

**H3, continuation or reversal.** Headlines with a big reaction, one per day (the
largest). Later return, signed by the direction of the first 15 minutes: to the close,
and close to close over 1, 5 and 20 trading days. For 5 and 20 days only events at least
that many days apart are kept. Reported for all, up-moves and down-moves.

**H4, does the text identify a big-move headline.** Target: big reaction yes or no.
Expanding walk-forward, six test blocks of half a year each (2023 H1 to 2025 H2), trained
on everything more than one day earlier. Three models, no tuning: (A) size of the move in
the 30 minutes before the headline only; (B) headline words only (TF-IDF, 1 and 2 word
phrases, logistic regression, C = 1); (C) both. Reported per block: AUC and the share of
big reactions in the top tenth of scores. The text earns credit only for what C adds
over A.

**H5, does the text give the direction.** Same blocks. Headlines with `|z_15| >= 1`,
target = up or down. Model B, with the sign of the previous 30 minutes as the comparison.
Expected result: no better than a coin flip.

## What counts as a result

- H1 holds for an asset if the day-level t-statistic is above 3 for all headlines **and**
  for fresh headlines.
- H4 holds if model C beats model A on AUC in at least five of six blocks.
- H5 holds if AUC is above 0.52 in at least five of six blocks.
- H2 and H3 are descriptive. No ranking or drift number is a trading rule.

Five assets and five tests are run. With that many looks, one or two "significant"
numbers are expected by chance.

## What this is not

Not a trading system. Nothing here places, sizes or blocks a trade. If any finding is
later turned into a rule with a profit and loss, it must first pass the usual overfit
checks (probability of backtest overfitting below 0.5 and deflated Sharpe ratio above 0)
on data not used here, with costs.

## Deviations

**1. Corrupt-bar rule (added after the first run, before any Bitcoin result was used).**
The input sweep of the first run showed that the Bitcoin bars are broken in stretches:
123 one-minute "moves" above 2 percent, the largest 33.6 percent, with closes stuck far
from the next bar's open (3,603 of the 3,757 such bars are in 2023). The baseline check
read 2.84 where 1.0 is calibrated. A rule decided from prices alone now drops a day when,
among bars one minute apart, 10 or more closes sit more than 0.5 percent from the next
open, or any one-minute move is above 5 percent. It is applied to every asset. It drops
20 Bitcoin days and no day of the four funds, whose results are identical to the first
run (commit `first registered run`). After it the Bitcoin baseline check reads 1.19.
The Bitcoin verdicts did not change: H1 failed before (t = -0.6) and after (t = -0.2).

**2. Reporting only: nearby headlines in the biggest-reaction table.** The headline with
the largest reaction in a burst is often not the one that caused the move (on
2025-04-09 the table first named a court ruling published in the same minute as the
tariff pause). The table now also lists the other headlines within five minutes. No
measured number changed.
