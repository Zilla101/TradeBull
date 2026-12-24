# TradeBull Scalper 2.21 • validation build

This is the EA built for the December 2026 Exness demo tests. Do not deploy it live. The initial trade rules were retained, including the gold point thresholds that blocked all observed entries. Standard presets are dry run. Demo presets can send real demo requests. Do not load the diagnostic scaling as a production preset.

## Changes from 2.20

* CountMyPositions now walks down from the last position to zero. The previous increment could stall a tick while a position existed. Position selection failure blocks entry.
* A confirmed fill also requires matching deal history, symbol, magic and increased position count. An ambiguous outcome retains the Pending lock until reconciled.
* The translated test harness now exercises the source position-count function against mock position records. It checks empty, single, mixed, unmatched, wrong-symbol and failed-selection cases. The harness uses a restricted translation and does not replace MT5 integration tests.

## Reproduction

Run node phase1.test.cjs from this folder. TBTests.mq5 contains the earlier six isolated math functions for a separate script test. The tester trial used a USD 10,000 deposit, 1:2000 leverage and M1 on the Exness demo server, December 12 inclusive through December 21 exclusive, real ticks, no artificial network delay. Each instrument runs independently. A single-symbol tester does not validate two-chart locking or simultaneous risk.

Keep one dedicated hedging demo account per terminal. Never mix netted positions or reuse the magic number with another EA. Start on a fresh server day. On the first start the baseline is the current equity, not a reconstructed midnight equity. The normal trading gate is 0.5% with defensive mode at 1.5% day loss and shutdown at 3%. The risk thresholds do not guarantee a maximum realized loss. A pending entry lock requires broker-side reconciliation before clearing.
