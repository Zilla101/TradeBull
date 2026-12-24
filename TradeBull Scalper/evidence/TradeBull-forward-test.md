# TradeBull • simultaneous Exness demo forward test

**December 22, 2026.** From 2026-12-22T07:04:27+00:00 to 2026-12-22T09:04:27+00:00. Both one-minute charts ran in the same MT5 hedging demo account. The EA required the other chart to be active for a new entry. The entry window closed 30 seconds before the deadline. Positions were capped at 0.01 lot per symbol. Natural signals only. Gold accepted entries from 08:00 UTC with the news filter enabled and three-decimal distances. The separate execution probes earlier in the day are excluded.

## Confirmed round trips

| Symbol | Side | Entry | Original SL | Original TP | Last observed SL | Fill on exit | Net USD |
|---|---|---:|---:|---:|---:|---:|---:|
| BTCUSDm | sell | 44840.58 | 44894.99 | 44768.04 | 44839.48 | 44847.7 | -0.07 |
| XAUUSDm | sell | 3594.784 | 3597.093 | 3591.505 | 3594.674 | 3594.674 | 0.11 |

Net demo result was **+0.04 USD**. Initial protective levels were taken from the entry orders and checked against position samples. Both charts ran concurrently. Their first trades occurred at different times. Reason code 4 in the exit records indicates a stop-loss execution. A take-profit was present on the orders, but this sample cannot validate a take-profit fill.

The first Bitcoin short's stop tightened to 44,839.48. Execution at 44,847.70 was $8.22 per BTC worse than that stop, turning a nominally profitable stop into a small loss. The gold stop filled at its last observed level. A stop price is not a guaranteed fill. Do not infer future profitability or estimate a typical slippage distribution from this small sample.

## Chart observations

| Contract | 10-second samples | Signals | Send attempts | Busy lock events |
|---|---:|---:|---:|---:|
| BTCUSDm | 720 | 3 | 1 | 20 |
| XAUUSDm | 720 | 6 | 1 | 5 |

The lock count measures callbacks that could not acquire the shared lock. It does not measure rejected orders. Nineteen Bitcoin callbacks coincided with a gold calendar request. The account was flat then. Position samples were polled every two seconds. A very short-lived update could fall between samples. The charts also supervised exits independently on ticks and timer events.

## Fixes and limits

* The trial used an account-bound, expiring build based on 2.22, labelled 2.23, with a peer heartbeat and a missing-exit check. Its account details are excluded from the download.
* Version 2.24 checks the actual position for both exit levels immediately following an accepted fill and during subsequent management. On missing protection, it attempts to flatten the affected trade and blocks new entries. If an entry lock remains, reconcile against the broker's open positions, pending orders and deal history before clearing it.
* The gold calendar call now happens outside the account lock and only after the other market gates pass. A new tick must revalidate entry. The lookup can still delay the gold chart itself. The exporter reads initial SL and TP from order history and matches them to deals. Raw deal history alone did not include those fields.
* The 2.24 build compiled without warnings. Its offline tests passed 158 native checks and 1,116 assertions on translated functions using mocks. It has not completed a separate broker forward trial. Its reusable presets have no two-hour cutoff and no peer heartbeat. The demo presets can trade whenever attached and enabled. Use the dry presets for observation.
* The end check showed zero open positions and zero pending orders. Algo Trading was restored to off. No real account was used.

Phase 2 remains on hold. Validate 2.24 across more sessions, including a TP exit, concurrent open positions, server-day rollover and connectivity recovery. The short trial established two-symbol execution only.
