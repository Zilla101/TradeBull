# TradeBull 2.26 | Offline comparison
December 12–20, 2026. BTCUSDm and XAUUSDm, fixed 0.01 lot. No deployment or trading.
The numbered CSVs show approximate historical fills in UTC.
Case | BTC trades | Gold trades | Combined USD
---|---:|---:|---:
0 v2.25 |115|21|-6.56
1 All quoted gold hours |115|39|-8.23
2 Also remove normal wait |115|39|-8.24
3 Add reclaim signals on both |135|28|-18.54
4 v2.26 presets, reclaim on BTC only |189|36|5.42
5 Case 2 with 1 ATR target subject to existing caps and 180s hold |88|22|-30.13

The replay uses recorded bids and asks as a proxy for available sessions, without historical news, commissions, swaps, execution delays or additional slippage. It models a shared three-loss daily halt and one position per symbol. Changing one symbol can change the other symbol's trades. It approximates stops and early entries and does not emulate the terminal or all risk checks. The same sample was used to choose the variant, so the outcome is exploratory. Seven of nine days were negative in case 4. Compare the CSVs before drawing conclusions.
The demo and dry presets enable broker hours for gold and disable ordinary cooldown. Defensive cooldown, position limits, signal checks, SL and TP remain. The source defaults to dry-run. No live preset is supplied.
Run node phase1.test.cjs for mocked checks. The replay scripts require NumPy and the original work/history arrays, which are not bundled.
