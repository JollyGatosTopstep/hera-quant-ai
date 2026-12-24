# Contributing to Hera Quant AI

Thank you for considering a contribution. This project is an early-stage,
research-only futures backtesting prototype.

## Getting started

1. Check existing issues and open a focused issue for proposed changes.
2. Fork the repository and create a branch for your contribution.
3. Make small, reviewable changes and describe the purpose of each change.
4. Run `python -m unittest discover -s tests` from the `hera-quant-ai/`
   source directory using Python 3.10 or newer.
5. Open a pull request with the change summary, test results, and known
   limitations.

## Research integrity

- Use only historical data that you are authorized to use.
- Do not fabricate observations, execution fills, performance, or validation.
- Keep the final chronological 30% holdout untouched until an independent
  review. Log experiments and explain assumptions about fees, slippage,
  missing bars, and stop execution.
- Do not present hypothetical backtests as verified live performance.
- Keep the prototype research-only. Do not introduce live broker ordering,
  account credentials, or automated execution as part of a routine change.
- Include reproducible tests for new behavior where practical.

## Contribution rights

Only submit material that you have the right to share. Contributions to this
repository are made under its MIT License unless explicitly agreed otherwise.
Identify third-party dependencies and preserve applicable attribution and
license notices. Never commit API keys, access tokens, private account data,
or proprietary market datasets.

For suspected vulnerabilities, follow [SECURITY.md](SECURITY.md), rather than
posting sensitive technical details in a public issue.
