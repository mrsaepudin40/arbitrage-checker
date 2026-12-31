# Arbitrage Checker — snapshot rules

One JSON object per opportunity. Numbers only: never include
keys, seed phrases, passwords, or account identifiers — the
checker refuses credential-shaped fields.

## Fields

| Field | Meaning |
|---|---|
| `pair` | Label only, e.g. `"TOKEN/USDT"` |
| `buy_venue` / `sell_venue` | Labels only, e.g. `"VenueA"` / `"VenueB"` |
| `buy_price` | Price per unit on the cheap venue |
| `sell_price` | Price per unit on the expensive venue |
| `capital_usd` | USD committed to the buy leg |
| `portfolio_usd` | Total portfolio value in USD |
| `buy_fee_pct` / `sell_fee_pct` | Trading fee percent on each leg at your tier |
| `transfer_fee_usd` | Flat withdrawal + network fee in USD to move the asset |
| `slippage_pct` | Expected slippage, total across both legs, % of capital |
| `transfer_minutes` | Realistic minutes from buy fill to sellable balance (confirmations included) |
| `price_volatility_pct_per_hour` | Typical absolute price move per hour, in percent |
| `sell_liquidity_usd` | Order-book depth in USD near `sell_price` on the sell venue |
| `pre_funded_both_sides` | `true` if you already hold inventory/cash on both venues, so no mid-trade transfer is needed |
| `withdrawal_open` | `true` only if withdrawals of this asset on this network are confirmed open on the buy venue right now |
| `same_asset_network_verified` | `true` only if both venues list the same asset on a compatible network (same contract/chain), verified by you |

## How the math works

- Quantity: `capital_usd / buy_price`.
- Gross profit: quantity × (`sell_price` − `buy_price`).
- Total costs: buy fee + sell fee + slippage + flat transfer fee.
- Net profit: gross profit − total costs, also as % of capital.
- Breakeven sell price: the sell price at which net profit is
  exactly zero after the sell fee — if the market falls to it
  during transit, the arbitrage made nothing.
- Expected adverse move in transit:
  `price_volatility_pct_per_hour × sqrt(transfer_minutes / 60)`
  (sqrt-of-time scaling). Zero when pre-funded on both sides.
- Risk-adjusted net %: net % of capital − adverse move %.
  Negative means the expected transit move alone outweighs
  the edge — a directional bet wearing an arbitrage costume.
- Sell liquidity coverage: `sell_liquidity_usd` divided by the
  trade's sell value. Below 1x the exit cannot fill at the
  quoted price; under 1.5x your own sell moves the price.

## Reading the verdict

- **EXECUTE** (>= 80, no blockers): the spread survives its
  costs with margin. Re-check both prices immediately before
  ordering; spreads decay in seconds.
- **ADJUST FIRST** (>= 50, no blockers): pre-fund both sides
  to kill transit risk, shrink size to fit the exit depth,
  or wait for a wider gap, then re-score.
- **DO NOT ARB**: a hard blocker fired or the score is under
  50. Negative net profit, closed/unverified withdrawals,
  unverified asset/network match, exit liquidity below the
  trade, and over half the portfolio in one arbitrage are
  blockers, not tuning problems.

## Caveats

Prices, depth, and withdrawal status are inputs, not facts
this checker can verify — a stale quote or a quietly paused
withdrawal turns a scored EXECUTE into a stuck position.
Pre-funding removes transit risk but parks capital on two
venues, doubling venue exposure. The adverse-move estimate
is a typical-move heuristic, not a worst case: news during
transit can move the price many times the hourly volatility.
This checker scores execution arithmetic only; it does not
judge venue solvency or whether the gap exists for a reason
(delisting, frozen deposits, a different asset with the
same ticker).
