# hera-quant-ai
Hera Quant AI — Autonomous Futures Research, TBR Strategy, AI Agents, Backtesting and Risk Management.

## V2.0 Multi-Agent System

Offline futures research with seven deterministic Python agents. The original V1.2 TBR engine and archive remain under their original paths. V2 operates independently. No API keys, broker SDKs, live mode or outbound requests.

### Run

Use Python 3.11+ with venv and system tzdata. From the repository root run

```sh
./setup-cloud.sh
.venv/bin/python hera.py paper data/nq.csv NQ --strategy FVG --rules rules.json
.venv/bin/python hera.py backtest data/nq.jsonl NQ --strategy MACD
```

Supply your own chronological one-minute bars for one contract per file. CSV headers are `timestamp,open,high,low,close,volume`. JSON Lines uses one object with the same keys per line. Use ISO 8601 bar opening times with UTC offset. Optional symbol must match the CLI. Supported roots are NQ/MNQ, GC/MGC, YM/MYM and ES/MES. Validate feed licensing, tick alignment, session coverage and rolls before use. Missing minutes cancel pending signals and restart indicators.

Both commands replay history with identical simulated fills and distinct trial labels. Each invocation starts a fresh account. The last 30% of sessions (rounded up) are reserved after input validation. Keep the dataset fixed across experiments. Trading dates roll at 18:00 New York time. Entries are restricted to weekdays from 09:30 through 15:59 ET. No holiday calendar.

### Decision path

Commander processes bars in order. Market Scout tracks contiguous session volume and the Asia range. Quant Researcher calculates these selectable hypotheses.

- FVG uses a three-bar wick gap. IFVG triggers on a close through the latest gap's far edge.
- BOS breaks the previous 20-bar extreme on close. MSS reverses the last break direction. OTE uses a 62–79% retracement of the rolling range in that direction.
- AsiaSweep requires a sweep and close back inside the 20:00–00:00 ET range before noon.
- VWAP compares close with volume-weighted typical price. MACD uses EMA 14/53 with signal 5 and 57 observations of warmup.

Strategy Validator vetoes opposing MACD direction. Portfolio Manager sizes whole contracts by stop exposure including costs. Risk Officer checks projected loss before each fill. Paper Execution Trader enters at the following contiguous open and exits at the stop or that minute's close. Stops are measured from raw open. Both legs incur adverse slippage. No overlapping positions.

### Controls and audit

Edit rules.json for illustrative Topstep-style limits. Trade and daily budgets are USD, trailing is USD below peak end-of-session net equity (initially zero), contracts and trades cap size and session frequency. Fee is round trip USD per contract and slip_ticks applies per leg. Defaults may block a product entirely, including ES at a $200 trade budget. Confirm actual account terms independently. No funded-account eligibility, lock-at-balance rule, exchange fill guarantee or verified performance is implied.

Export variables from .env.example if desired. Create STOP in the working directory to halt before the next bar. Remove it manually before restarting. SQLite stores trial settings and status in trials and decisions, timestamps, prices, reasons and net USD in journal. Join journal.trial to trials.id. JSON stdout summarizes the run. A started trial without a final status indicates incomplete work.

```sh
docker build -t hera .
docker run --rm --network none -v "$PWD/data:/data:ro" -v hera-state:/state hera paper /data/nq.csv NQ
```

Container state and STOP live in /state. CI checks both test suites and container startup.

### Reference review

Reviewed [Grok-Bot-Trader at 09f091c](https://github.com/roan-maverick/Grok-Bot-Trader/tree/09f091c) before implementation. Its chief coordinates six agents through shared state. Its optional Alpaca paper adapter reads credentials and sends authenticated HTTP requests. That path adds credential handling and network trust requirements. MIT permits reuse with copyright and license notices. V2 independently implements the role pattern and imports no reference code, routines or dependencies. This was a source review, not a security audit.
