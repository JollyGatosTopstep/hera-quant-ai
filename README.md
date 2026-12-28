# hera-quant-ai
Hera Quant AI — Autonomous Futures Research, TBR Strategy, AI Agents, Backtesting and Risk Management.

[Session Range + Astra C1 study and reproduction instructions](studies/ASTRA.md)

## V2.4 · TBR24 paper research

选择 TBR24 可测试扫单深度、二次确认、净盈亏比、保本和同步 SMT 对照。保留 TBR23 对照。每日任务仍运行原 TBR。此版本没有启用实盘。完整课程规则尚未核实。参数是可复现的研究假设。

Use the dashboard or `.venv/bin/python hera.py backtest data/mnq.csv MNQ --strategy TBR24 --research research24.json`. Each trial resets account equity and keeps the V2.3 chronological split. No parameters are learned during a run.

* The 08:12 box and 09:30 gate follow V2.3. Require two ticks beyond a boundary, ignore a dual sweep, then require a close inside. An outside close or another sweep invalidates a pending confirmation. Within three completed bars including the reclaim require a same-side MSS, IFVG or FVG. Choose one, any or off. The earliest fill is the next contiguous open. The opening reward after fees and slippage must be at least one planned loss (1R). The existing stop, opposite edge, trailing and one-fill rules apply.
* For MNQ the preset is three contracts, $300 planned total loss and $300 trail. At 1R favorable net excursion, tighten the following bar's stop to the first tick covering fees and modeled slippage unless already tighter. Set breakeven_r to 0 to disable. Gaps can still lose money. Break-even can be redundant with trailing.
* Optional futures SMT requires a synchronized second file with explicit symbol on every row. Enable smt and use --reference for MES against MNQ, ES against NQ, or the reverse. Each series builds its own box. The reference may not have swept the same side since the observation start. A missing reference minute blocks the session. The included study uses no reference.
* [Hera B 2.4](pine/HeraB24.pine) is a separate DM Charts overlay for BlackBull NAS100 1m and Pepperstone US500. SMT defaults on. Dashed lines connect range edges to sweep extremes. The setup labels and 15-bar zones use the confirming close and an illustrative chart stop outside the box by the sweep depth. This gross chart R differs from the net futures model. No orders are sent.

### Reproduce the historical comparison

Source [Branden Morris, MNQ 1m Q4 2022–Q4 2025](https://www.kaggle.com/datasets/brandenmorris/mnq-1m-q4-2022-q4-2025-ts-ohlcv-sym), listed CC BY 4.0. Download the archive separately. No raw quotes are redistributed. Conversion takes regular full CME equity calendar sessions in 2024 from 08:00 through 15:59 ET and uses the preceding session's highest-volume outright contract. Prices are unadjusted and vendor data quality is not independently certified.

```sh
.venv/bin/python -m pip install -r requirements-web.txt
.venv/bin/python prepare_mnq.py archive.zip mnq2024.csv
.venv/bin/python compare.py mnq2024.csv > results.json
```

[Recorded comparison](studies/mnq2024.json) uses 249 sessions. The final 75, starting 2024-09-12, were withheld from signals and performance. Five fixed variants were compared on 60 development sessions, ranked by net USD and evaluated on the subsequent 30. The selected 09:12 variant fell from +$897 to −$237. The validation slice is now observed. The 60 and 90 trailing windows overlap the validation window and are descriptive only. Each window starts fresh, so drawdown lockouts can reduce trades in longer runs. Payoff is mean winning amount divided by mean absolute loss. Maximum drawdown uses realized net equity. No claim of statistical significance or promotion to daily execution.

## V2.3 研究版 / Open research

选择 **TBR23** 对比 09:30 与 09:12 两种观察起点。区间最小和最大宽度分别按品种的指数点数填写，0 表示不限制。黄虚线为区间中点。可选中线过滤要求做多收回在下半区、做空收回在上半区。逐日检查表以纽约时间显示信号和成交。每日后台仍使用原版 TBR。

This is a testable interpretation of the course outline. The course thresholds, dealing-range definition and entry checklist remain unverified. No profitability or course fidelity is implied. The optional midpoint is a proxy based on the morning box. Choose NQ, MNQ, ES or MES. Unlike the original TBR, by default TBR23 ignores bars between 09:12 and 09:29 ET for sweep detection. The first eligible bar starts at 09:30 and can fill at 09:31. A wick beyond a boundary after the cutoff counts even if the open was outside. A close strictly inside and the following valid open are still required. Prior-year strategy settings and the reserved holdout remain separate. For ES, the original $200 risk limit blocks the default $205 modeled exposure. No automatic limit increases.

```sh
.venv/bin/python hera.py backtest data/mnq.csv MNQ --strategy TBR23 --research research.json
.venv/bin/python hera.py backtest data/mnq.csv MNQ --strategy TBR
```

The separate DM Charts file `pine/HeraB23.pine` runs on BlackBull NAS100 1m with Pepperstone US500 divergence enabled by default. Blue shading marks the build window, red indicates a failed width gate and orange indicates unavailable paired data or a chart mismatch. The Pine indicator marks setups only. The Python replay uses futures data without the cross-broker SMT filter. Their signals may differ.

## V2.2 每日模拟 / Daily paper service

用 Docker Compose 在持续运行的 Linux 主机上启动两个服务。浏览器可以关闭。打开控制台上方的「每日模拟」查看状态、账户累计、交易决定与日报。下方的历史回放结果与每日账户相互独立。没有实盘通道。

```sh
mkdir -p .state .feed
export HERA_UID="$(id -u)" HERA_GID="$(id -g)"
docker compose up -d --build
docker compose logs --tail 10 worker
```

Visit http://127.0.0.1:3000. Use a private authenticated proxy for remote access. Keep one worker and the same writable .state directory across restarts. Both containers share .state/hera.sqlite and .state/STOP. The web-only setup script runs no scheduler. The Docker restart policy requires the host and Docker daemon to be running.

* Default HERA_FEED=delayed polls the public Yahoo Finance MNQ=F one-day chart every 45 seconds during the active window. This unofficial source may be delayed, rate limited, revised or unavailable. Verify your rights to automated use. It is not exchange-certified. The worker drops the last potentially incomplete observation and rejects entries with bar lag over 20 minutes.
* For a separately licensed feed set HERA_FEED=file and run Compose again before a new session. An external publisher must atomically replace .feed/MNQ.jsonl with ordered, closed, one-minute bars for the current session, starting by 08:12 ET. Use the JSONL fields below including symbol MNQ. Polling interval 10 seconds, freshness limit 120 seconds. No subscriber or broker credentials are accepted. Keep one feed per account and session.
* The CME equity calendar handles holidays, early closes and New York daylight saving time. Verify exceptional exchange changes. Preflight starts at 08:00 ET. The worker uses the fixed MNQ TBR preset below with a separate persistent account and one entry per date. A signal must be observed on the latest completed minute and saved before the next bar is processed. The modeled fill uses the next bar open, recorded when that bar completes. Delayed or skipped signals are never backfilled. Wall clock and bar entry must both precede 10:00 ET. Delay reduces the usable window.
* A missing minute pauses processing until backfill. HTTP failures retry with up to 120 seconds of backoff. A prior unresolved position blocks new entries pending manual review. The emergency stop is shared with replay. Once observed by the worker during a session it latches for that day and marks open paper positions at the last processed close with costs. It cannot guarantee an executable fill.
* The daily pane polls every 10 seconds, shows heartbeat and status alerts, and lists the last 30 reports. No external messages are sent. Reports finalize at 16:00 ET or early close with up to 21 minutes allowed for delayed data. Interrupted or missed sessions are not proof of successful validation. The 20-session counter counts finalized monitored closed/no-trade days per source, excluding flagged partial sessions. It does not authorize live trading.
## V2.1 交易控制台 / Trading desk

### TBR · 08:12–09:12 ET

控制台默认策略。纽约时间 08:12 至 09:11 共 60 根完整的一分钟 K 线确定高低点。扫高后收回做空，扫低后收回做多，目标为区间另一端。每天每次回放至多成交一次。图上高低线回画至区间起点仅供查看。

Select TBR for NQ or MNQ, or run `.venv/bin/python hera.py paper data/mnq.csv MNQ --strategy TBR`. Require uninterrupted minute bars. After the hour, a strict sweep followed by a close strictly inside on the same or a later bar triggers a reversal without a MACD veto. Ignore dual sweeps. The next open must remain inside with room to cover modeled costs. Entry times are 09:13–09:59 ET inclusive on weekdays. One fill per session per replay. A data gap resets the setup. The chart extends completed levels backward for context only.

The opposite boundary replaces the fixed profit target. MNQ keeps its preset stop and trail. NQ defaults to a 12-tick stop without trailing. Stops, slippage, fees, gaps and existing account limits still apply. 10:00 ends entries only. Open trades can continue until an exit or the 15:59 close. Other strategies keep the original entry hours and exit models.
### MNQ paper preset

MNQ defaults to 3 fixed contracts, $300 net stop, $1,520 net profit target and a $300 trailing distance across the whole position. The CLI uses this preset when no explicit rules file is supplied. Other roots and the explicit legacy rules.json retain the one-minute model described below. In the web form, selecting another root resets its parameters.

With $5 round trip per contract and two ticks of slippage on each leg, planned costs total $21. Each tick is $1.50 across three contracts. The initial stop is 186 ticks from the raw opening price and the target rounds up to 1,028 ticks ($1,521 modeled net). The 200-tick trail tightens from favorable completed-bar extremes for the following bar. Stop takes priority on ambiguous bars after checking the open. Gaps can exceed planned loss. No overlapping positions. Exit at 15:59 ET close, first open after a data gap, or last processed close on halt or replay end. Account daily loss ($500) and trailing drawdown ($1,000) remain independent.


本地运行 `./setup-web.sh`，打开 http://127.0.0.1:3000 。选择「新建回放」，上传单品种、至少两个交易日的 1 分钟 CSV 或 JSONL，选择模拟交易或回测，核对品种、策略和风控参数。日期按纽约交易日筛选，图表为 UTC。点击日志中的交易可定位到相应 K 线。紧急停止会创建 STOP，解除后需重新开始回放。

Run `./setup-web.sh` with Python 3.11+, Node 24 and npm. Open http://127.0.0.1:3000 and select **New replay**. Upload a single instrument using the format below. The JSON request including the file must fit in 32 MiB. Select the matching root manually when symbol is absent. The optional date range uses New York trading dates after reserving the holdout. Charts display UTC. Select journal rows to locate fills. Arrows are strategy signals before risk and time filters. Agent counts describe the selected replay. WebSocket updates track processing and halt state. No market feed or brokerage connection.

For Docker use

```sh
docker build -f Dockerfile.web -t hera-web .
docker run --rm -p 127.0.0.1:3000:3000 -v hera-state:/state hera-web
```

Single user, one server worker. Use localhost or an authenticated private proxy only. The service has no built-in accounts. Anyone with access can read reports, run simulations and toggle STOP. SQLite retains development bars and decisions for web runs. The history menu shows the latest 50 web runs. Raw uploads are temporary. Keep the database private and check your data license. Each run resets account risk. Use the same complete source file to preserve the session split.

Charts use [TradingView Lightweight Charts™](https://www.tradingview.com/) under Apache 2.0.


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

Both commands replay history with identical simulated fills and distinct trial labels. Each invocation starts a fresh account. The last 30% of sessions (rounded up) are reserved after input validation. Keep the dataset fixed across experiments. Trading dates roll at 18:00 New York time. Except for TBR, entries are restricted to weekdays from 09:30 through 15:59 ET. No holiday calendar.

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

### Hera 3.0 Local Bridge preview (Windows + Chrome)

Only use authorized 1-minute OHLCV snapshots. This does not collect TopstepX pages, account data, cookies or orders. No API subscription is required for file processing. A permitted external source must supply and update the file. Trade history exports do not contain the required bars.

1. Extract the full repository. In Chrome open chrome://extensions, enable developer mode and load unpacked from the bridge directory. Click Hera. Alternatively with Python 3.12 installed run Start-Bridge.cmd and open http://127.0.0.1:38491/ in Chrome. Keep the bridge directory free of private files.
2. Pick MNQ or MES and choose a UTF-8 simple unquoted CSV or JSON Lines snapshot up to 25 MB. Required fields are timestamp,symbol,open,high,low,close,volume. Use ISO minute start times with UTC offset, increasing times, literal root symbols and quarter-point prices. Use a single contract per file. Do not relabel CFDs. Use only finalized data. The open minute is omitted. London and NY boxes use New York time. MES is view/export only.
3. For NY MNQ forward paper simulation choose a dedicated continuous snapshot starting at or before 08:12 ET that day. Keep Chrome active, system clock synchronized and the PC awake. Choose a new empty Hera-MNQ.jsonl at repository root as output. Never choose a personal document. After the first write run Start-Paper.cmd with Python 3.12 and the Windows py launcher installed. It installs dependencies and runs daily.py with a separate local-paper.sqlite. Only run one worker. The existing NY MorningRange rules apply. London is display only. No V2.9 CISD execution here.
4. Polling is best effort every 10 seconds. Stale data or gaps pause writes. Chrome may suspend background tabs. Check timestamps. Stop sync only stops file output. Create a STOP file in the repository root for the worker kill switch. Close the worker console to terminate it. Keep data and SQLite files private. To reconnect use a fresh empty output file after archiving previous data.

Run node test_bridge.cjs with an optional path to an authorized continuous historical MNQ JSONL with at least three consecutive final minutes.

### Hera 4.0 research preview

Use the annual development-only files prepared per studies/ASTRA.md with requirements-web.txt installed. Run
`python desk4.py /tmp/astra2023.csv /tmp/astra2024.csv /tmp/astra2025.csv`.
Open reports4/index.html locally. reports4/lab.sqlite appends trials including failed runs, hourly states, signals, rejections and fills. STOP aborts replay. This command never touches the daily worker.

Each of five independent MNQ accounts takes at most one trade per NY date. London and NY boxes start 01:12 and 08:12 ET and require 60 consecutive minutes. After a one-sided sweep use the latest extreme to anchor a 2x structure projection. CISD uses the open of the nearest directional run. MSS and CHoCH freeze the most recent strict confirmed pivot (radius 3 or 1) at the extreme. Only consider a closed bar beyond the level from 03:00 or 09:30. A prior crossing can still qualify. Use first signal per window, next open before 04:00 or 10:00. Dual sweep cancels remaining setups. Flatten by 08:00 or 16:00. Bracket clamps the sweep stop and projected target to MNQ defaults. Reserve the full $300 planned risk even with tighter stops. Costs, trailing rules and end-of-day peak per hera.py. Gaps during positions abort the trial.

C1 requires directional valid score >=70. The separate Mood variant requires two completed hours confirming RANGING and no latest severe state. Experimental thresholds in basis points per minute use sum <= -100 for FREE FALL, population SD >=8 for NERVOUS, absolute sum above 25% of total absolute moves for CALM, otherwise RANGING. Reset at NY midnight. These are research assumptions.

First 450-day replay reused 150 development dates per year. Continuous results in USD for CISD, MSS, CHoCH, CISD+C1, CISD+Mood were -783, -718.50, -736.50, +214.50 and -726 respectively. All lost sufficient drawdown headroom to prevent further fills by April 2023. Post hoc sensitivity check with fresh accounts every 50 dates yielded 0, 1, 1, 4 and 0 positive blocks out of nine. Neither a walk-forward optimization nor an independent validation. No deployment approval.

### Hera 4.1 walk-forward diagnostics

Run `python lab41.py /tmp/astra2023.csv /tmp/astra2024.csv /tmp/astra2025.csv` with the same prepared development files. Outputs reports4/lab41.sqlite (candidate simulations, independent account fills, rejected counts and fold selections) and reports4/lab41.html. STOP aborts a run. No model automatically enters the daily worker.

London and NY are separate alternatives. Each uses the first signal per day for CISD, CISD+C1, MSS, Break or Retest. Break requires two post-open closes outside the box with the second through the prior extreme. Retest requires a later directional bar reaching within 15% of box width and closing outside. A close back inside cancels the setup. Dual sweep cancels new signals. Entry is next open, still outside for continuation. Target is twice stop distance for continuation, original structure projection for reversals. Stop options are 25 MNQ points, sweep extreme (signal wick for continuation), or 1.5 times the arithmetic mean of 14 closed true ranges rounded up to tick. Test 1/2/3 contracts. Reject planned risk above $300 including costs. Unlike 4.0 reserve actual planned risk for drawdown checks. Gap losses can exceed the plan.

Each 100-day training slice ranks eligible configurations by net / (300 + realized maximum drawdown). Require positive net, 15+ trades and no drawdown blocks. Freeze one selection or abstain for the next 50 sessions. Show both independent fold resets and a continuous test account. Already seen annual development slices have gaps between years. Never use for promotion or as independent holdout evidence.

Optional `--mes PATH` accepts authorized MES 1m root CSV/JSONL per hera.load. Supply roll-aligned contracts yourself. Require exact timestamps from box start through signal. Reversals require MES not to sweep the corresponding edge, continuations require the same one-sided sweep. No MES feed was available for the reported study. No CFD substitution.

Research log: 450 reused days, 90 trials. First run and subsequent next-open recheck both returned -753 USD continuous, $995 drawdown, 19 fills, 162 drawdown rejections. No back-inside next opens occurred. One of seven independent folds positive. No approved strategy.

### Hera 4.2 NY budget experiment

Run `python lab42.py /tmp/astra2023.csv /tmp/astra2024.csv /tmp/astra2025.csv` after preparing the same development slices. See reports4/lab42.html and the append-only runs in reports4/lab42.sqlite. STOP interrupts research. No broker or worker changes.

NY-only 08:12 box and CISD projection as in 4.0. First eligible confirmation starting 09:30 ET, following open before 10:00. No second chance after invalid open. Keep the closer of sweep wick and cost-adjusted budget stop. Retain $300 trail and $1520 target cap with tick rounding. Each 1-contract $50/$75/$100 and 3-contract $300 account compares the baseline with one change at a time. Early and Late split fills before vs from 09:45. Narrow requires width <100 points. 3CR requires the sweep extreme as strict pivot between two neighbors, close through its opposite wick and inside the box. C60/C70/C80 require the corresponding valid directional score. Pause skips two sampled dates after three consecutive losses. BE tightens to cost-adjusted breakeven starting the minute after reaching one initial net risk unit. Scale exits one of three contracts at that level only if the final target is farther. ScaleBE adds BE. Intrabar stop conflicts resolve against the strategy. No fractional contracts.

Same 100/50 selector as 4.1 across these 42 alternatives. Only 3 of 7 folds selected a strategy, one profitable in isolation. Continuous development run across 450 sampled days yielded 47 trades, -$988 net, $988 realized drawdown and 37 drawdown blocks. Last fill 2024-08-13. 19 positive standalone accounts do not establish a validated edge. C60 examined after seeing the data. All studies reuse development history with annual gaps. No holdout or live approval.
