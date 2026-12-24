# TradeBull 2.27 | BTCUSDm and XAUUSDm
Offline development build, December 23, 2026. No EA was attached, deployed or run.

## Decision
Keep additional exposure disabled. The included demo and dry presets use 0.01 lots. The EA has no approved independent evidence for a higher limit. It cannot unlock itself from a winning streak. No percentage score guarantees profit.

## Paired tick replay
Saved Exness quotes, December 12–20, 2026 UTC. Gold starts December 13 at 23:01 UTC. Nominal USD 10,000, 0.01 lot per ticket, quoted spread. Results are approximate and observed in development data only.

Variant | BTC trades / USD | Gold trades / USD | Wins / total | Combined USD | Closed P&L drawdown USD
---|---:|---:|---:|---:|---:
2.26 reference | 189 / +1.02 | 36 / +4.40 | 127 / 225 | +5.42 | 19.32
2.27 guarded | 189 / +1.02 | 36 / +4.40 | 127 / 225 | +5.42 | 19.32
2.27 research only, evidence bypassed | 125 / −8.70 | 27 / +3.32 | 78 / 152 | −5.38 | 22.48
2.27 guarded plus $0.05 per closed 0.01 lot | 126 / −7.27 | 21 / +5.88 | 76 / 147 | −1.39 | 12.86

The replay matched all baseline entries and rounded P&L in the previous simulation. Both versions use the same first-entry generator. Identical outcomes are expected with the evidence gate closed. In the stress case, 17/39 BTC additions and 6/10 gold additions won, losing $6.21 and $1.42 respectively. Basket exits affected 26 tickets. More loss streaks can cut the trading day short, which helps explain the lower total trade count. Costs change which trades count as losses. No historical size increase occurred even when lowering the profit threshold to $1 in a stress test.

## Implementation decisions
- M1 demo and dry presets only for the new features. Unique magic base 22122707. Do not mix versions. One independent stop and target per ticket. Existing break-even, trailing, timeout, spread, volatility, calendar and daily risk logic retained.
- A 20-bar high and low plus 0.1 ATR define breakout levels. Setup points out of 100 reflect M15 agreement (25), M1 EMA alignment (15), closed RSI strength (15), ATR range (10), spread (10) and breakout (25). A score measures conditions, not empirical odds. First entries use the v2.26 signals.
- Research limits are three per symbol and six total on a hedging demo. Add only on a fresh same-direction breakout, at most once per minute, with full points and all earlier tickets profitable, at least 0.5 ATR ahead and stops at or beyond entry. No averaging down. The 0.01 add size stays fixed. The per-symbol basket exit attempts to close the group at 60% of combined individual target value with two or more positions. Floating P&L includes swaps, excludes commissions. This exit needs a connected terminal.
- A 0.02 initial order requires full points, validated larger-size evidence, no defensive state, daily realized net at least 0.5% of starting equity, and retained account gains. Modelled initial stop exposure capped at 0.5% per order and 1% across owned positions. Gaps, slippage and fees can exceed this estimate. At the fixed minimum lot defensive sizing may reject a trade.
- Proof() has empty compile-time evidence tables for each instrument, side and action. The chosen rule requires at least 100 independent outcomes, positive net and a 95% Wilson lower bound of at least 75%. A future reviewed rebuild with separate validation data is needed to enable either increase. Correlated tickets are not independent evidence. No stress bypass exists in the EA.
- Chart view uses MT5 objects. Offline images reproduce entry-time prices with a separate layout and a shaded 20-bar window. The native layout, broker fills, grouped exits, and connection recovery have not been forward tested.

## Verification
MetaEditor compilation, node phase1.test.cjs (1,304 checks on translated functions with mocks), and Python compare227.py (paired approximation). The replay uses tick bid and ask, closed-bar M15 bias, simplified SL/TP, trailing, and a shared three-loss lock. It omits news history, broker session metadata, margin, execution failures, swaps, commissions, latency, slippage and intratick ordering. It assumes available quoted hours and sufficient margin. Stress baskets are projected from their first signal and may differ from tick-by-tick account locks. These are not native Strategy Tester reports.
CSV timestamps ending in MS are Unix milliseconds. Guarded and stress ledgers show first/add, volume, exit reason and rounded USD results. The Python scripts use numpy, Pillow for previews, and the local work/history arrays which are not bundled. Keep the original 2.26 comparison CSV alongside the scripts. No order API is used by the replay.
