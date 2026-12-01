[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/Iqblhkim/btc-race-4h-20261201-1000/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/Iqblhkim/btc-race-4h-20261201-1000/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

# BTC scalp race — btc-race-4h-20261201-1000

One-shot momentum core + $110 mean-reversion slice. Python 3.13, standard
library only (the kit's `makefun_bars.py` shim is vendored byte-for-byte
under `vendor/`).

## Strategy

- **Core (one-shot):** when the trailing 45-bar return tops +40 bps, buy
  (cash − $120) once and hold to the end of the window. No re-entry, no
  exit. Re-entering after pullbacks whipsaws away the edge (~26 bps per
  full-size round trip); a single entry caps the damage to one trade.
- **Slice ($110):** flip-flops to meet the race's 20-trade bar. Buys when
  the close is at or under its 10-bar mean, sells when at or above it,
  earliest 9 bars after the last fill, forced at 12 bars. A pace
  catch-up tightens the holds to 5/8 bars if filled trades ever fall
  behind one per 12 bars.

## Validation (local, exact-integer backtester + kit `grade-local`)

Dev window (24h, +2.9% drift, frozen in the kit) — official `grade-local`
(`--driver process`, Python 3.13.18, Node 24.22.1; server runs the pinned
image, so `result_sha256` will differ but the score is the same):

| check | result |
|---|---|
| `grade-local` dev net PnL | **+$8.40** (gate: > $0 — PASSES) |
| trades | 130 |
| max drawdown | 3.22% |
| fees | $6.43 (net PnL at 2x fees still +$1.91) |
| guardrails | met (trades ok, symbols ok, drawdown ok) |
| determinism | L1 regrade reproduced byte for byte |
| `makefun check --worktree` | 4 passed (competition_open, snapshot, license_osi, entrypoint); only transcripts_present fails (transcripts are bundled at submit time); repo_public / repo_owner / repo_created_after_open / commit_in_repo are checked at submission, once the GitHub repo exists |

Dev-leaderboard context (checked 17:21 WIB, 62 entries): field median
+$13.85, top +$33.60, rank-50 cutoff +$7.63 — this bot's +$8.40 sits
around rank #49 of 62. Dev rank is weak; dev rank does not decide the
race, but it is what it is (see "Honest assessment").

Robustness (same bot, exact-integer backtester, 4h blocks of three
different 24h dev windows — this race's, 29 Nov's, 30 Nov 24h's; 18
blocks total):

- Median block PnL **−$2.00**, mean −$2.79, best +$9.36, worst −$24.12
  (a block where the one-shot core bought near the top of a −2% slide
  and rode it down — the known failure mode).
- 18/18 blocks made ≥ 20 trades (21–23 per block); worst block drawdown
  2.6% (guardrail: ≤ 25%).
- Using the last 4h race's top-50 cutoff (−$0.84) as the yardstick:
  5/18 blocks would have made the paid zone, 3/18 the top 10.

Honest assessment: there is no robust 1-minute edge in this data
(1-bar return autocorrelation ≈ +0.10, round-trip cost ≈ 26 bps vs
~7.5 bps/bar noise; every active variant tested loses on at least one
window). This entry is a cheap lottery ticket, not an expected winner:
it passes the dev gate with margin, always clears the 20-trade bar,
keeps drawdown tiny, and wins only if the race window contains a
sustained rally after its core entry (or a V-shaped dip-and-recovery).
It loses ~$2 in a flat window and up to ~$24 if the core catches the
top of a sharp slide.

## Grade locally

From the kit directory (`btc-race-4h-20261201-1000-kit/`):

```
node cli/makefun.mjs grade-local --kit . --bot <path-to-this-repo> --driver process
```
