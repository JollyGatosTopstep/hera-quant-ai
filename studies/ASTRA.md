# Session Range + Astra C1 · MNQ paper study

We interpret TRB as the existing New York TBR reclaim. This tests the session logic and a Python implementation of the score and raw setup crossings in the user's saved Astra Close v1. It does not reproduce the author's separate trade tracker or webhook. The range, fills, fees, kill switch and risk limits use Hera. No chart data or customer scripts are uploaded.

## Protocol

* Data from [Branden Morris, MNQ 1m Q4 2022–Q4 2025](https://www.kaggle.com/datasets/brandenmorris/mnq-1m-q4-2022-q4-2025-ts-ohlcv-sym), listed CC BY 4.0. Keep overnight minutes for EMA and volatility calculations. Select the outright by the prior session's volume. Use unadjusted prices. Rolls can affect indicators. Exclude early closes from trading, warm up each year, use 150 full sessions from each year's first 70%, leave the remaining 30% out of signals and rankings. The 2024 development slice overlaps earlier studies.
* The C1 score combines EMA 20/50/200, RSI 14 and MACD 12/26/9, DMI/ADX 14, volume relative to 20 bars and previous completed four-hour direction against EMA 50. Four-hour buckets anchored at 18:00 ET. Exclude ATR 14 at or above the 90th percentile of 100 prior observations and opposing trends. Feed, session and initialization differences can change scores relative to Pine.
* Build the 08:12–09:12 box. Watch from 09:12. A reclaim confirms on a close strictly inside after a sweep. Ignore simultaneous sweeps. Fill at the next contiguous open before 10:00 with room to cover costs. At most one trade per day, 3 MNQ, $300 initial risk, $300 trail, $5 round-trip per contract and two ticks per leg. Exit at the opposite boundary, stop, data gap or session end. Standalone C1 uses the same window and costs but the preset $1,520 profit target since no box is required. This is not an isolated entry comparison.
* Initial variants used the session alone, raw C1 crossing alone, synchronous crossing or same-bar eligible directional scores of 50/60/70. No combined variant qualified for the initial 10-trade minimum in 2023. After reviewing results, test a regime-only veto and waits of 5/10 additional bars at 60/70. The clock starts at reclaim. A fresh sweep cancels the previous candidate and may start another. These are exploratory, without an independent out-of-sample claim.
* Per-year numbers concatenate three independent 50-session accounts. The continuous section carries the same risk account across all 450 sampled sessions with no resets between blocks. These are discontinuous calendar samples. No fee for replacing accounts is modeled. A trailing floor can prevent further trades even if subsequent signals occur. Rejection counts are signals, not days. Maximum drawdown uses closed equity.

## Key observations

| Continuous model | Trades | Net USD | Maximum drawdown USD |
|---|---:|---:|---:|
| Session alone | 24 | 364.50 | 834.00 |
| C1 crossing alone | 9 | -711.00 | 751.50 |
| Session and crossing together | 3 | 675.00 | 0.00 |
| Session and score ≥60 on reclaim | 9 | 1350.00 | 354.00 |
| Session and score ≥70 within five additional minutes | 29 | 1126.50 | 691.50 |
| Session and score ≥70 within ten additional minutes | 6 | -535.50 | 991.50 |

The five-minute candidate has 18 wins, 11 losses and a mean win/loss size ratio of 0.907. By year its net was −463.50, +156 and +1434 USD. One 2025 block contributed +1188 USD, more than the entire net. Do not promote based on this sample. Freeze the candidate and collect independent paper observations before tuning again.

## Reproduce

Install requirements-web.txt, download the cited archive as mnq.zip and run from the repo root.

```sh
for y in 2023 2024 2025; do
  .venv/bin/python astra_data.py mnq.zip "$y" "mnq-$y.csv"
done
.venv/bin/python astra_study.py mnq-2023.csv mnq-2024.csv mnq-2025.csv > study.json
```

The default local astra-trades.jsonl contains the block ledger. [Aggregate results](astra_mnq.json) include the separate continuous test. The saved DM Charts indicator is a signal overlay only, with no execution or simulated account. It can show signals skipped by next-open, position or account checks.
