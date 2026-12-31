---
name: arbitrage-checker
description: Score a cross-venue arbitrage before committing capital — gross spread vs both legs' fees, slippage and transfer cost, net profit and breakeven sell price, expected adverse move while the asset is in transit, sell-side liquidity coverage, and sizing — with an EXECUTE, ADJUST FIRST, or DO NOT ARB verdict. No network, no API key.
summary: Check whether a quoted price gap survives fees, slippage, transfer time, and thin exit liquidity.
version: 1.0.0
tags: [trading, arbitrage, crypto, risk, execution, agent-tools]
keywords: [arbitrage, cross-exchange spread, net profit after fees, transfer risk, breakeven price]
use_cases:
  - Vet a price gap between two venues before buying on the cheap one
  - Decide whether to pre-fund both venues instead of transferring mid-trade
  - Reject spreads that fees, slippage, or a slow transfer quietly erase
  - Size an arbitrage against portfolio share and sell-side depth
docs_url: https://github.com/mrsaepudin40/arbitrage-checker
---

# Arbitrage Checker

Score a cross-venue arbitrage **before** committing capital:
the gross spread measured against both legs' fees, slippage,
and the flat transfer cost; net profit and the breakeven sell
price; the adverse price move expected while the asset is in
transit; sell-side liquidity coverage; and portfolio sizing —
scored 0 to 100, verdict **EXECUTE**, **ADJUST FIRST**, or
**DO NOT ARB**.

A quoted spread is not profit. Both legs pay fees, the
transfer pays a withdrawal/network fee, slippage eats both
books, and during a slow transfer the price can move against
you until the "risk-free" gap is gone. This checker prices
all of that from a numbers-only snapshot, including the
sqrt-of-time adverse move over the transfer window — unless
inventory is pre-funded on both venues, which removes the
transit window entirely.

## What this skill does NOT do

It never asks for keys, seed phrases, or exchange logins —
the snapshot carries setup numbers only, and the checker
refuses credential-shaped fields. It never places an order,
withdraws, or transfers anything; the user does that at
their venues. It does not verify that either venue is
solvent, that withdrawals really work, or that the two
venues list the same asset — those are inputs the user must
confirm (`withdrawal_open`, `same_asset_network_verified`),
and leaving them unverified is a hard blocker, not a detail.
Any hard blocker means DO NOT ARB, whatever the score says.

## Requirements

Python 3, terminal, read/write access. No network, no API
key, nothing to install. `scripts/check.py` is standard
library only.

## Workflow

### 1. Build the snapshot from the real quotes
Read both venues' actual prices, fee schedules, withdrawal
fee and status, and order-book depth near the sell price,
then build one JSON object per
`reference/arbitrage-rules.md`: `pair`, `buy_venue`,
`sell_venue`, `buy_price`, `sell_price`, `capital_usd`,
`portfolio_usd`, `buy_fee_pct`, `sell_fee_pct`,
`transfer_fee_usd`, `slippage_pct` (total, both legs),
`transfer_minutes`, `price_volatility_pct_per_hour`,
`sell_liquidity_usd`, `pre_funded_both_sides`,
`withdrawal_open`, and `same_asset_network_verified`.

### 2. Run the checker
`python3 scripts/check.py examples/sample-execute.json`

### 3. Act on the verdict
EXECUTE: the spread survives its costs with margin; still
re-check prices immediately before ordering — spreads decay
in seconds. ADJUST FIRST: apply the notes (pre-fund both
sides, shrink size to fit the exit depth, wait for a wider
gap) and re-score. DO NOT ARB: fix the hard blockers —
negative net profit, closed/unverified withdrawals,
unverified asset/network match, exit liquidity below the
trade, or over half the portfolio in one arbitrage cannot
be tweaked into a sound trade.

## Examples
`examples/sample-execute.json`, `sample-adjust.json`, and
`sample-do-not-arb.json`, each with its verified
`sample-report-*.json` output.
