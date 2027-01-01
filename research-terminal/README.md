# Hera Quant AI · Research Terminal v0.1.0
An independent, static, research-only user interface for Hera Quant AI. It is inspired by the modular research workflows described by [Tick Stock Panel](https://github.com/shy3130/tick-stock-panel), not a fork. No third-party project code, brand assets or Tivelo components are included.

## Run
Open `dist/index.html` directly in a modern browser, or serve the directory:
```sh
python3 -m http.server 8080 --directory dist
```
Open http://127.0.0.1:8080. No npm dependencies, broker credentials or third-party network calls. Use the hosted private Site for device access. Data is stored in local browser storage, not synced between devices.

## Research modules
- BTC.PERP TRB cohort uses USD-denominated imported closed trades. NY 08:12–09:12 and London 01:12–02:12 ET. The range scan requires 60 distinct minute bars; after the range, it records the first breach of either extreme. It never declares a 3CR entry or places an order.
- SPX PO3 uses index points, not options or account USD. Supports importing the existing cumulative audit report with `mode_results.Both`, `Reversal`, and `Continuation`; the Both dataset is used directly instead of adding overlapping modes. NDX candles can be displayed separately.
- Replay displays historical candles at 1/5/15m, including an incomplete last aggregation bucket; the cursor limits what the range scan can observe.
- Closed-trade statistics are recomputed from the imported records. They are not an independent validation of strategy performance. The existing Python V1.2 engine remains unchanged and is not called from this build. Full 3CR and PO3 engines, scheduled connector refresh, cloud persistence, paper execution and online LLM analysis are not implemented.

## Data import
Use Data → select module for unlabeled files → Choose files.

CSV `timestamp,open,high,low,close`: timezone-aware ISO 8601 minute timestamps, unique timestamps, finite prices, valid OHLC. Plain unquoted CSV only. Robinhood historical JSON:
```json
{"results":[{"symbol":"SPX","interval":"minute","bars":[{"begins_at":"2026-12-29T14:30:00Z","open_value":"100","high_value":"102","low_value":"99","close_value":"101"}]}]}
```
Supports BTC.PERP aliases, SPX, NDX. Import replaces the existing symbol dataset. The example is synthetic and not a market quote.

For general trade import, provide:
```json
{"strategy":"BTC_TRB","unit":"USD","trades":[{"date":"2026-12-29","model":"TRB","side":"long","entry":100,"exit":101,"reason":"target","pnl":1}]}
```
BTC_TRB requires USD; SPX_PO3 requires pts. The cumulative SPX file has a native adapter. Optional data_audit is rendered as source-reported coverage. PnL is not recalculated from market prices because instrument quantities and costs are not specified. Demo is clearly labeled and cleared on the first real import. Backup/restore is browser-local; never commit proprietary historical data, identifiers, credentials or account data to GitHub.

## Verify
```sh
node --check dist/app.js
node tests/engine.test.js
```
Tests cover OHLC and timestamp validation, range completeness and look-ahead protection, source file schema, mode separation, unit separation, statistics and demo labeling.

## 中文
本版本为 Hera 原创研究终端，参考 TSP 的模块设计，不复制其界面或非商业引擎。支持历史行情文件导入、本地回放、TRB 区间检测、独立策略统计、数据来源标记与报告导出。数据不直接连接券商、不实盘下单；历史收益不代表未来结果。面板显示的预算仅用于研究展示。
