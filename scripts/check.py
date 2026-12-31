#!/usr/bin/env python3
"""Score a cross-venue arbitrage before committing capital to it.

Stdlib only, no network, no API key.
Usage: python3 scripts/check.py examples/sample-execute.json
Input: one JSON snapshot (see reference/arbitrage-rules.md).
Output: JSON report, score 0-100, EXECUTE / ADJUST FIRST / DO NOT ARB.

A quoted spread is not profit: both legs pay fees, the transfer
pays a withdrawal/network fee, slippage eats both books, and the
price can move against you while the asset is in transit. This
checker prices all of that, plus the adverse move expected over
the transfer window, before any capital moves.
"""
import json
import math
import sys

FORBIDDEN = ("seed", "private_key", "api_key", "api_secret", "password", "mnemonic")


def num(d, k, default=0.0):
    v = d.get(k, default)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def main():
    if len(sys.argv) != 2:
        print(json.dumps({"error": "usage: check.py <snapshot.json>"}))
        return 2
    with open(sys.argv[1]) as f:
        s = json.load(f)
    for k in s:
        if any(bad in k.lower() for bad in FORBIDDEN):
            print(json.dumps({"error": f"refusing credential-shaped field: {k}"}))
            return 2

    buy_price = num(s, "buy_price")
    sell_price = num(s, "sell_price")
    capital = num(s, "capital_usd")
    portfolio = num(s, "portfolio_usd")
    buy_fee_pct = num(s, "buy_fee_pct")
    sell_fee_pct = num(s, "sell_fee_pct")
    transfer_fee = num(s, "transfer_fee_usd")       # withdrawal + network, flat USD
    slippage_pct = num(s, "slippage_pct")           # total, both legs, % of capital
    transfer_min = num(s, "transfer_minutes")
    vol_per_hour = num(s, "price_volatility_pct_per_hour")
    sell_liquidity = num(s, "sell_liquidity_usd")   # depth available near sell_price
    prefunded = bool(s.get("pre_funded_both_sides", False))
    withdrawal_open = bool(s.get("withdrawal_open", False))
    network_verified = bool(s.get("same_asset_network_verified", False))

    notes, blockers = [], []

    qty = capital / buy_price if buy_price > 0 else 0
    gross_spread_pct = (sell_price - buy_price) / buy_price * 100 if buy_price > 0 else 0
    gross_profit = qty * (sell_price - buy_price)
    buy_fee = capital * buy_fee_pct / 100
    sell_value = qty * sell_price
    sell_fee = sell_value * sell_fee_pct / 100
    slippage_cost = capital * slippage_pct / 100
    total_costs = buy_fee + sell_fee + slippage_cost + transfer_fee
    net_profit = gross_profit - total_costs
    net_pct = net_profit / capital * 100 if capital > 0 else 0
    cost_share = total_costs / gross_profit * 100 if gross_profit > 0 else 100
    # Sell price at which net profit is exactly zero.
    breakeven_sell = None
    if qty > 0 and sell_fee_pct < 100:
        breakeven_sell = (capital + buy_fee + slippage_cost + transfer_fee) / (
            qty * (1 - sell_fee_pct / 100))
    # Expected adverse move while the asset is in transit (sqrt-of-time).
    # Pre-funded inventory on both venues removes the transit window.
    adverse_pct = 0.0
    if not prefunded and transfer_min > 0 and vol_per_hour > 0:
        adverse_pct = vol_per_hour * math.sqrt(transfer_min / 60)
    risk_adjusted_net_pct = net_pct - adverse_pct
    liquidity_coverage = sell_liquidity / sell_value if sell_value > 0 else 0
    share = capital / portfolio * 100 if portfolio > 0 else 100

    # --- hard blockers ---
    if buy_price <= 0 or sell_price <= 0 or capital <= 0 or portfolio <= 0:
        blockers.append("buy_price, sell_price, capital_usd and portfolio_usd must be positive")
    if 0 < sell_price <= buy_price:
        blockers.append("sell price is not above buy price — there is no spread to capture")
    if capital > 0 and net_profit <= 0:
        blockers.append("net profit is zero or negative after fees, slippage and transfer cost")
    if not prefunded and not withdrawal_open:
        blockers.append("withdrawals are closed or unverified on the buy venue and inventory is not pre-funded — the asset cannot reach the sell venue")
    if not prefunded and not network_verified:
        blockers.append("same asset/network on both venues is not verified — a wrong-network transfer can lose the whole amount")
    if sell_value > 0 and liquidity_coverage < 1:
        blockers.append("sell-side liquidity near the quoted price is below the trade value — the exit cannot fill at that price")
    if share > 50:
        blockers.append("capital committed is over 50% of the portfolio for a single arbitrage")

    # --- component 1: net edge after all costs (35) ---
    c1 = 0
    if net_pct >= 2:
        c1 += 22
    elif net_pct >= 1:
        c1 += 17
    elif net_pct >= 0.5:
        c1 += 12
    elif net_pct >= 0.2:
        c1 += 7
        notes.append("net edge is thin — a small price move during execution erases it")
    elif net_pct > 0:
        c1 += 3
        notes.append("net edge is near zero after costs")
    else:
        notes.append("the spread does not survive its own costs")
    if gross_profit > 0:
        if cost_share <= 25:
            c1 += 13
        elif cost_share <= 50:
            c1 += 9
        elif cost_share <= 75:
            c1 += 5
            notes.append("costs consume over half the gross spread")
        elif cost_share < 100:
            c1 += 2
            notes.append("costs consume almost the entire gross spread")

    # --- component 2: transfer & timing risk (25) ---
    c2 = 0
    if prefunded:
        c2 += 15
        notes.append("pre-funded on both venues — no transit window, but capital sits idle on two venues")
    elif transfer_min <= 15:
        c2 += 12
    elif transfer_min <= 60:
        c2 += 8
    elif transfer_min <= 240:
        c2 += 4
        notes.append("transfer takes hours — the spread can close before the asset arrives")
    else:
        notes.append("transfer takes over four hours — this is a directional bet, not an arbitrage")
    if adverse_pct <= 0:
        c2 += 10
    elif net_pct > 0 and adverse_pct <= net_pct * 0.25:
        c2 += 8
    elif net_pct > 0 and adverse_pct <= net_pct * 0.5:
        c2 += 5
        notes.append("expected adverse move in transit eats a large share of the net edge")
    elif net_pct > 0 and adverse_pct <= net_pct:
        c2 += 2
        notes.append("expected adverse move in transit nearly equals the whole net edge")
    else:
        notes.append("expected adverse move in transit exceeds the net edge")

    # --- component 3: liquidity & exit (20) ---
    c3 = 0
    if liquidity_coverage >= 5:
        c3 += 20
    elif liquidity_coverage >= 3:
        c3 += 16
    elif liquidity_coverage >= 2:
        c3 += 12
    elif liquidity_coverage >= 1.5:
        c3 += 8
        notes.append("sell-side depth is under 1.5x the trade — expect worse fills than quoted")
    elif liquidity_coverage >= 1:
        c3 += 4
        notes.append("sell-side depth barely covers the trade — your own sell moves the price")
    else:
        notes.append("sell-side depth does not cover the trade — see hard blockers")

    # --- component 4: sizing & readiness (20) ---
    c4 = 0
    if share <= 10:
        c4 += 10
    elif share <= 25:
        c4 += 7
    elif share <= 50:
        c4 += 3
        notes.append("a large share of the portfolio is locked in one arbitrage until it settles")
    if prefunded or withdrawal_open:
        c4 += 5
    else:
        notes.append("withdrawal status on the buy venue is closed or unverified")
    if prefunded or network_verified:
        c4 += 5
    else:
        notes.append("asset/network match between venues is unverified")

    score = c1 + c2 + c3 + c4
    if blockers:
        score = min(score, 20)
    verdict = ("EXECUTE" if score >= 80 and not blockers
               else "ADJUST FIRST" if score >= 50 and not blockers
               else "DO NOT ARB")

    report = {
        "pair": s.get("pair", ""),
        "buy_venue": s.get("buy_venue", ""),
        "sell_venue": s.get("sell_venue", ""),
        "score": score,
        "verdict": verdict,
        "components": {
            "net_edge_after_costs": c1,
            "transfer_and_timing_risk": c2,
            "liquidity_and_exit": c3,
            "sizing_and_readiness": c4,
        },
        "gross_spread_pct": round(gross_spread_pct, 6),
        "gross_profit_usd": round(gross_profit, 2),
        "total_costs_usd": round(total_costs, 2),
        "cost_share_of_gross_pct": round(cost_share, 4),
        "net_profit_usd": round(net_profit, 2),
        "net_profit_pct_of_capital": round(net_pct, 6),
        "breakeven_sell_price": round(breakeven_sell, 6) if breakeven_sell else None,
        "expected_adverse_move_pct_in_transit": round(adverse_pct, 6),
        "risk_adjusted_net_pct": round(risk_adjusted_net_pct, 6),
        "sell_liquidity_coverage_x": round(liquidity_coverage, 4),
        "portfolio_share_pct": round(share, 4),
        "pre_funded_both_sides": prefunded,
        "hard_blockers": blockers,
        "notes": notes,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
