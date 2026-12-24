# TradeBull Scalper 2.24 • BTCUSD and XAUUSD

This is the patched development build. It has not completed a separate two-hour forward test. The monitored trial used a time-limited 2.23 demo build. Keep Phase 2 on hold.

## Scope and safety

* The exact symbol list is BTCUSD, BTCUSDm, XAUUSD and XAUUSDm. Use the included presets only for Exness BTCUSDm with 0.01 point size and XAUUSDm with 0.001 point size. The gold ATR limits, ATR stop and target bounds and break-even buffer use the observed three-decimal contract. Gold’s 350-point spread cap is $0.35. USD news filtering stays enabled.
* **Load the matching .set file.** Without it, defaults use older point settings. The .dry.set presets log proposed entries. The .demo.set presets can submit to a demo account with a 0.01-lot maximum per trade. The EA defaults to dry run. None of the presets arms live trading.
* Use a dedicated hedging demo terminal and one M1 chart per symbol. Keep the same magic base on both charts. Do not run alongside an older build sharing the same magic numbers. These reusable presets do not contain the one-off test’s time limit or peer heartbeat. Attaching a demo preset allows ongoing execution until removed.
* SL and TP are included in the initial request. The EA verifies the filled position by identifier, symbol and magic. If either exit is absent it attempts closure, leaves the Pending entry lock in place and rechecks open positions on subsequent passes. If fill identity cannot be confirmed, reconcile broker history, positions and pending orders before manually clearing the matching Pending flag.
* The stop may move with ATR and break-even logic, but a stop price cannot guarantee an execution price. The ten-point slippage input remains an estimate. The test showed that actual adverse execution can exceed it. The maximum hold is 900 seconds. Daily risk limits use total equity, and a 3% shutdown attempts to flatten owned positions on both symbols.
* Calendar I/O is deferred until essential entry gates pass. The shared chart lock is released before the lookup. Execution requires another tick and fresh validation. An unavailable calendar or missing event metadata blocks gold entries. This avoids blocking Bitcoin while waiting on a calendar call, but the gold chart itself still waits for its result.

## Verification

The EA compiled with no errors or warnings. Stress224.mq5 runs 158 checks in an isolated MT5 script using synthetic state and a real terminal file lock. Run it only in a disposable offline terminal. Run node phase1.test.cjs to check selected translated MQL functions with mocked platform calls. Assertion count includes repeated volume-step tests.
