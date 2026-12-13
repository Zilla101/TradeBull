# TradeBullScalper v2.00 — Stage 1 + Stage 2 Upgrade Summary

## File changed
`TradeBull Scalper/TradeBullScalper.mq5` (311 → ~470 lines), `BTCUSD.set`, `XAUUSD.set`

## Stage 1 (safety) applied
- 3-mode enum: MODE_DRYRUN / MODE_DEMO_PAPER / MODE_LIVE; `InpLiveArmed` latch; DEMO_PAPER blocked on real accounts.
- Shield risk authority: -3% daily DD halt, 3-consec-loss halt, max 1/symbol + 2/account, dynamic lot sizing from min(balance,equity) with TICK_VALUE_LOSS fallback, margin check, raw-lot < min rejection.
- GV persistence across reloads (daily baseline, day key, streak, halt flags, per-symbol last-close).
- OnTradeTransaction net P&L tracking; ManageOpen SelectByTicket + stops/freeze validation; trailing in demo+live.
- MaxSpread auto: BTC 3000 / XAU 35.

## Stage 2 (strategy/exit) applied
- Cached HTF (M15) EMA bias + slope filter (ATR-normalised) — M1 entries only with HTF momentum.
- ATR-based SL/TP with per-symbol clamps, stops-level floor; legacy fixed-points fallback.
- Break-even + ATR trailing in ManageOpen; one-way latch.
- XAU: session window + CalendarValueHistory high-impact USD news blackout (fail-open in Tester).
- BTC: 24/7 gated by spread + ATR bounds; XAU gets same ATR bounds.

## Push status
Committed locally in `TradeBullPush` (43 files). Run `git push origin main` with your GitHub credentials to publish.
