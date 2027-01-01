# Hera Quant AI · Research Terminal v0.2.0

Original research-only terminal. Inspired by Tick Stock Panel's modular workflow; no TSP code, artwork or Tivelo component is copied.

## Changes in V0.2
- Preserves the original frozen BTC TRB (Pine script 04b6dbf717b3) and SPX PO3 v1.0 (Python) rules; no replacement strategy engine or trading execution.
- Real-data coverage: preserves interpolation flags, excludes marked synthetic bars from coverage and sweep calculations, validates timestamp/OHLC, audits exact 390 SPX/NDX paired regular-session minutes and 60-minute BTC ranges. Older V0.1 cached candles are not eligible for coverage until reimported (V0.1 discarded the interpolation flag).
- Independent modes and distinct units: BTC Both/3CR/OB/IFVG/CISD (USD gross), SPX Both/REV/FVG (index points); no aggregation across modules or overlapping independent modes.
- Private cloud report archive: the latest canonical report per module, content SHA-256 revision, timestamp, provenance and engine; guards against stale/older snapshots, duplicates, demo writes and wrong units; optimistic R2 conditional writes. Raw market bars remain in the local browser.
- MCP status and sync tools intended for future authenticated automatic report synchronization. The private Site dispatch authorization is required; do not change access to public or share with other viewers without revisiting archive authorization. No external trading tools, balances, credentials or orders.
- The dashboard is a review/validation interface, not a 24/7 feed or a new trading strategy. Hosted direct Robinhood/DM integration is not available in this build. The scheduled audit job remains independent.

## Local development
Node 22+; no dependencies:
```sh
npm test
npm run build
npm run dev
```
Preview uses an in-memory R2 test double (not persistent). Production requires Sites' private authorization and R2 binding `BUCKET`; the generated Worker embeds the web assets. Source is `web/`, `worker/index.js`, and `scripts/`; generated `dist/` is not tracked.

## Report import schema
Native SPX cumulative files with `mode_results.Both`, `Reversal`, `Continuation` and `data_audit` continue to work. Robinhood structured response wrappers containing `results[].bars` and `interpolated` are supported, as is plain OHLC CSV with optional interpolated flag.

Canonical audit archive export:
```json
{"format":"hera-audit-v2","strategy":"BTC_TRB","demo":false,"report":{"unit":"USD","asOf":"2026-12-29","provenance":"Your verified frozen engine audit","engine":"04b6dbf717b3","status":"Imported historical simulation","modes":{"Both":[{"date":"2026-12-29","side":"long","model":"3CR","session":"NY","entry_min":600,"entry":100,"sl":95,"tp":110,"exit":101,"reason":"target","pnl":1}],"3CR":[]},"audit":[]}}
```
The numerical example is synthetic. Never treat it as market data. Use only verified results; raw P&L is not independently re-derived from price or contract quantity. Report archives are private user data and must never be committed to GitHub.
