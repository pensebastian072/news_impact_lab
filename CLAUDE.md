# news_impact_lab

Pre-registered event study: what headlines do to markets, minute by minute. Round 1:
SPY, QQQ, GLD, USO, BTC (Alpaca bars). Round 2: ES, NQ, GC, CL, HG futures and BTC around
the clock (London Strategic Edge). Research only. Public on GitHub. Resume point:
`HANDOFF.md`. Method and pass rules: `PREREG.md`, `PREREG_ROUND2.md`.

## Rules

- **Nothing here feeds a trade.** No broker, no flag file read by another repo, no UI.
  A finding that becomes a rule with a profit and loss goes through the canonical gate
  first (`quant-research-gate`), on data not used here.
- **`PREREG.md` is the contract.** A change to a definition, window, rule or parameter in
  `src/nil/config.py` is written under "Deviations" with the reason, in the same commit.
  Pass or fail is decided by `run.py::verdicts`, never by eye.
- **2026 is not read.** The loader skips holdout years unless
  `NEWS_IMPACT_HOLDOUT_UNLOCK=yes`. Unlocking is the owner's decision, once, after the
  method is frozen. The same year is the locked holdout of `alpaca_gpu_lab`.
- **Round-1 data is read-only** from the Alpaca store that `NEWS_IMPACT_SRC` points at
  (on the owner's machine: the sibling repo's `alpaca_gpu_lab/market_data/raw`). Never write there.
- **Read `out/<asset>/inputs.csv` (round 2: `out/round2/<market>/inputs.csv`) before any
  result.** That sweep is what caught the
  broken Bitcoin bars (baseline check 2.84 where 1.0 is calibrated).
- **Public repo.** The headline archive and the price downloads are licensed data:
  `data/` and every `events.parquet` stay out of git; result tables may quote individual
  headlines (see the data notice in `README.md`). No machine paths, keys or account
  details in any file. Every London Strategic Edge response is cached in `data/lse/`:
  never request one twice.
- Results go in `out/news_impact.xlsx` (round 1) and `out/news_impact_round2.xlsx`. No
  dashboard.

## Gotchas

- Bars are stamped at the START of the minute. Slot `i` of the grid is the price at the
  END of minute `i`; a headline in minute `m` is measured from slot `m-1`. The tests in
  `tests/test_timing.py` pin this.
- Git Bash heredocs collapse backslashes: edit regex in `topics.py` with the Edit tool.
- Console is cp1252 and headlines carry odd characters: set `PYTHONUTF8=1` when printing.
- IEX is one exchange: GLD and USO print in about half and one third of minutes.
