# Arbitrage Checker

[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE) [![Python 3](https://img.shields.io/badge/python-3-blue)](scripts/check.py) [![API key: not required](https://img.shields.io/badge/API%20key-not%20required-brightgreen)](reference/arbitrage-rules.md)

Score a cross-venue arbitrage **before** committing capital —
gross spread vs both legs' fees, slippage and transfer cost,
net profit and breakeven sell price, expected adverse move
while the asset is in transit, sell-side liquidity coverage
and sizing — with an **EXECUTE / ADJUST FIRST / DO NOT ARB**
verdict.

A quoted spread is not profit: both legs pay fees, the
transfer pays a withdrawal/network fee, slippage eats both
books, and a slow transfer lets the price move against you
until the gap is gone. This checker prices all of that from a
numbers-only snapshot — it never places an order and never
moves funds.

## Quick start

```bash
python3 scripts/check.py examples/sample-execute.json
python3 scripts/check.py examples/sample-adjust.json
python3 scripts/check.py examples/sample-do-not-arb.json
```

Python 3 standard library only. No network, no API key, nothing to install.

## How it scores (0-100)

| Component | Points |
|---|---|
| Net edge after costs (net % of capital, cost share of gross spread) | 35 |
| Transfer & timing risk (transit minutes or pre-funded, adverse move vs net edge) | 25 |
| Liquidity & exit (sell-side depth as a multiple of trade value) | 20 |
| Sizing & readiness (portfolio share, withdrawal open, network verified) | 20 |

**Hard blockers** force DO NOT ARB (score capped at 20):
non-positive prices/capital/portfolio, sell price not above
buy price, net profit zero or negative after all costs,
withdrawals closed/unverified or asset/network match
unverified without pre-funded inventory, sell-side liquidity
below the trade value, or capital over 50% of the portfolio.

## Snapshot format

One JSON object per opportunity — see
[reference/arbitrage-rules.md](reference/arbitrage-rules.md)
for every field, the math, and how to read the verdict.
Numbers only: the checker refuses credential-shaped fields.
