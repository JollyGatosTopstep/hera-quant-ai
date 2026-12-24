# Hera Quant AI

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Hera Quant AI is a research-only Python prototype for reproducible futures
strategy experiments, backtesting, and risk analysis. The current V1.2 source
contains an experimental TBR sweep/reclaim strategy and role specifications
for a proposed AI-assisted research workflow.

## Current status

- Python 3.10+; the backtesting prototype uses the standard library.
- One-minute OHLC CSV input, with timezone-aware timestamps and
  single-contract historical data.
- Provisional sweep/reclaim logic, next-bar entry, one trade per session, and
  conservative stop-first OHLC handling.
- Development-only chronological sample (70% of dates); retain the remaining
  holdout for independent review.
- Example configuration and smoke tests. Costs and risk parameters are
  illustrative, not broker quotes.

The project is an early research prototype, not a production trading system.
It has no verified performance, live broker connection, automated execution,
exchange calendar, rollover handling, portfolio-level risk engine, or
implemented independent verifier. The agent Markdown files are role
specifications, not deployed or independently validated agents.

## Quick start

Clone the repository and enter the source directory:

```sh
git clone https://github.com/JollyGatosTopstep/hera-quant-ai.git
cd hera-quant-ai/hera-quant-ai
python -m unittest discover -s tests
```

To run the development backtest, supply your own properly licensed historical
single-contract data:

```sh
python engine.py data/MNQ.csv
```

Required CSV columns: `timestamp,open,high,low,close`. Timestamps should be
timezone-aware ISO 8601 values representing the start of each one-minute bar.
Historical market data is not included. Do not mix contracts or commit API
keys, account data, or proprietary datasets.

For detailed implementation notes and research limitations, see the
[V1.2 project README](hera-quant-ai/README.md).

## Repository layout

- `hera-quant-ai/engine.py` — research backtesting prototype.
- `hera-quant-ai/config/settings.json` — example research configuration.
- `hera-quant-ai/tests/` — smoke tests.
- `hera-quant-ai/.codex/agents/` — proposed research role specifications.
- `hera-quant-ai-v1.2.zip` — legacy source snapshot; use the repository source
  for current documentation.

## Contribute

Issues and pull requests are welcome. Please review the
[contribution guidelines](CONTRIBUTING.md) and
[security reporting guidance](SECURITY.md).

## License and risk

The project is distributed under the [MIT License](LICENSE), subject to any
separate rights applicable to third-party materials. Historical market data
and external trading platforms are not included in the license grant.

This project is for education and research only. See the
[risk disclaimer](DISCLAIMER.md) before relying on any output.
