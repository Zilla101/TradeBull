# TradeBull Scalper 2.20 • Phase 1 validation

Base revision da3a032. Local candidate for controlled testing. Phase 2 remains on hold. No deployment, broker orders or changes to the running terminal. No third-party trading repositories installed.

## What changed

* OnTick and a one-second timer check risk before signal generation. At the lower of the two daily limits (3% in the supplied presets), shutdown is latched. The EA attempts to cancel owned pending orders and close owned positions on both symbols. Unresolved exposure is checked again on subsequent passes. This is the flattening policy specified in the EA. Actual exit prices and timing are not guaranteed.
* The first observed account equity of each broker day sets the baseline. An exclusive terminal file serializes chart instances. State is keyed by server hash, login, magic base and day. The consecutive-loss lock blocks entries independently of shutdown. History is rebuilt by position, aggregating closing deals, entry charges, fees and swap. Cooldown follows the final close on the same symbol.
* At 1.5% drawdown, sizing halves, buy/sell RSI gates tighten by five points and cooldown becomes at least 60 seconds and twice normal. Fixed lots are capped by the percentage budget before halving. OrderCalcProfit estimates stop loss in account currency. Step rounding rejects undersized orders. Commission, gaps and actual slippage can increase realized losses.
* Submission recalculates prices, stops, margin and volume. A single retry is allowed only for a requote, price change or missing quote without an order or deal ID. The EA records an account-wide Pending flag before submission. A confirmed deal plus a new position clears it. A definite retryable non-fill clears it too. Other outcomes, including partial or uncertain fills and some definitive rejections, intentionally block new entries across restarts. Review the journal, broker orders, positions and deal history before manually clearing the exact Pending key printed by the EA. Never clear it automatically on restart.
* Position management checks server responses, respects tick grids and keeps supervising time exits on indicator failures. Unavailable indicator data blocks new signals until refreshed. A calendar query error pauses XAU entries with the news filter enabled. Cost-aware stops use entry fees, swap, a configurable exit-cost estimate and a slippage allowance. Zero exit-cost input estimates the exit fee from the entry fee. Spread is already reflected by executable prices.

## Evidence

| Check | Outcome | Scope |
|---|---|---|
| MetaEditor final EA | 0 errors, 0 warnings | Compiled 75,100-byte EX5 |
| Native MQL5 TBTests | 1,221 passed, 0 failed | Six calculation and decision functions in an isolated portable MT5 script. 1,200 assertions cover lot rounding. The EURUSD chart hosted the script only. |
| Node regression harness | 1,060 passed | Selected MQL functions translated to JavaScript with mock terminal services. 1,000 assertions cover volume grids. Includes threshold and restart behaviour, delayed chart rollover, account separation, exit aggregation, lock contention, disabled execution, pending state, failed indicator refresh and retries. |
| BTCUSD and XAUUSD historical replay | Pending | Local broker cache contained EURUSD, GBPUSD, USDCHF and USDJPY only. |
| Two-chart demo execution | Pending | No order was submitted to a broker. |

The native script contains copies of the six tested functions. Refresh those copies if the EA changes. Compile TBTests.mq5 as a script and run it in a test terminal to produce MQL5/Files/TBTests.txt. Run `node phase1.test.cjs` alongside the EA source for the mock suite. The harness reads and executes translated source, so use it only with trusted code.

## Conditions for the next phase

1. Begin on a fresh broker day with no legacy TradeBull positions. Version 2.20 uses new keys and does not import an old intraday baseline. Use one terminal, a dedicated hedging demo account, and matching magic base and risk parameters across both charts. Another terminal cannot share this lock. Avoid unrelated EAs using these magic numbers and mixed ownership of netted positions.
2. Obtain the broker’s exact symbol names, contract settings and real tick history. Test both symbols in the MT5 Strategy Tester. The standard presets log signals only. Demo presets request actual demo orders. Use a tester-only configuration for simulated fills. If historical economic-calendar data is unavailable, document a separate run with the news filter disabled and validate the filter independently.
3. Verify no stale entries after data outages, no invalid lot steps and no duplicated orders. Test wide spreads, partial fills, disconnects, close rejection, commission schedules, minimum stops and freeze levels. Reconcile the journal against the deal ledger and inspect the Pending flag.
4. In one terminal with two charts, test the last available account slot, a partial exit, three losses, overnight positions, restarts, delayed rollover and a switch between demo accounts. Confirm drawdown behaviour at 1.49%, 1.50%, 2.99% and 3% without a new signal. Verify repeated shutdown supervision until all owned exposure is gone and unrelated tickets remain untouched.
5. Review the above evidence before Phase 2. These tests do not demonstrate profitability or suitability for live trading.
