# Analysis A — Nyao Scalper MT5 (elrizwiraswara/nyao_scalper_mt5)

**Verdict: ADOPT (gated) for state architecture, backtest methodology, and several execution/risk techniques; TEST FIRST for signal scoring and adaptive exits; REJECT martingale hedge chains.**

> [!NOTE] Revision 2 — this supersedes the earlier pass. Corrected facts: main file is **8,186 lines** (not 5,299); `nyao_straddle.mq5` (986 L, BSD-3-Clause, © Elriz Wiraswara) is a **gold M1 buy-stop/sell-stop straddle**, not an options bot. Signal architecture detailed below.

## 1. Inventory
- `nyao_scalper.mq5` — 8,186 L main EA. `nyao_straddle.mq5` — 986 L companion straddle (v1.6). BSD-3-Clause. 12 backtest report folders (usdjpy/xauusd × default/high-risk/straddle × 2022–24/2025/2026).

## 2. Core signal — continuous 0–10 "trend score" (`ReadTrend`, ~L2020–2100; calibrated XAUUSDm M5 2024–25)
Four readings each −1..+1, averaged into `s`:

| Component | Formula |
|---|---|
| Range position | close position in `TrendRangeBars` H-L range |
| EMA distance | `tanh((close−EMA)/(4·ATR))` |
| Directional efficiency | `tanh(net move / path / 0.25)` over `TrendERBars` |
| Momentum | `tanh(net move / (12·ATR))` over `TrendROCBars` |

Buy score = 5+5s, Sell = 5−5s (always sum to 10). **The score is an entry/exit trigger, NOT a calibrated win probability** — the code never treats it as one, and neither should we. **Dead-market gate:** ATR vs N-bar average below `MinVolRatioToTrade` → score 0 — entry gate only, deliberately NOT folded into final score so it can't force exits. **Smoothing:** linearly weighted average of last N closed candles (weights N..1, N clamped 1–10) + optional `CurrentCandleBlend` of the forming bar; new-bar entry mode scores closed candles only. Closed-bar readings cached (`trendCache[16]`).

## 3. Entry gates (`EntryConditionsBlock`, L1817–1932)
Per-candle trade cap; no opposite trade same bar; **signal dampening** (block at `MaxLosingPositionsSameDir` open losers + post-loss cooldown bars); opt-in directional-efficiency range filter (net/path ≥ `MinEfficiencyToTrade`); **HTF trend filter** (last CLOSED HTF bar vs rising/falling EMA, optional min distance % + slope %, fails closed if data not ready); duplicate-distance filter (`ZonePoints` × per-side multiplier); spread filter (fixed points or **auto 0.25×ATR**).

## 4. Position management pipeline (`ManagePositions`, L1963)
Order: sync → hedge-chain mgmt → graduated hedge protection → virtual TP checkpoints → **trend-flip exit** (losing while opposite score ≥ `TrendFlipExitScore`, closed-candle only) → loss-streak resolution → **adaptive trailing TP/SL** → losing-position mgmt → pending expiry.

- **Adaptive trailing** (`ManageTrailingTPSL`, L3080): `scoreDelta = current − entry score`; TP/SL distance shifted by delta × `TrailingValueMultiplier`. Trailing starts on profit threshold and/or `TrailStartATR` favorable move; ratchets favorably only; BE lock.
- **Losing positions** (`ManageLosingPositions`, L2440): weighted PositionHealth model (trend/RSI/ATR/swing, normalized weights, grace period); break-even lock (spread×mult or ATR trigger); **scaled partial closes** at signal ≤50% (close 50%) then ≤25% (close 25% or full exit), evaluated deepest-first so a final exit is never blocked; virtual-SL re-entry with thesis check.

## 5. Risk controls
Basket stop (close all at 8% floating loss; hard stop 12% incl. chains); `MinEquityPercent` 70 (pause at −30% from peak, capped triggers); per-direction loser caps + cooldowns; **martingale hedge chains** as loss recovery — **REJECT for TradeBull** (tail risk; also violates "never trade to recover losses" policy; hard 12% stop is mitigation, not a fix).

## 6. Execution techniques worth adopting
- CTrade with `deviation=10` everywhere.
- **Per-bar retry (max 3) ONLY for price retcodes** (REQUOTE / PRICE_CHANGED / PRICE_OFF) — timeouts/connection errors never blindly resent (may have filled).
- **Order-send mutex** (`LockOrderSend`).

## 7. Straddle EA (`nyao_straddle`) — REJECT for TradeBull
Gold M1 buy-stop/sell-stop straddle \$1 either side, extreme-regime only: H1 ATR ≥ \$34 (top ~10% of 2026) AND last-7-min ATR ≥ 2× its 288-bar average; first fill cancels other; \$1 trail + \$0.20 BE lock; pause 30 min after 10 straight losses. Notable: includes **coin-flip control modes** for research validity — a methodology practice we should copy. Irrelevant to our EMA/RSI scalper; concept only.

## 8. Backtest results (from reports/*, non-compounded monthly)

| Set | 2022–24 | 2025 | 2026 (real ticks) |
|---|---|---|---|
| USDJPY default M5 | +96.0%, PF 1.40, DD 10.8% | −6.8%, PF 0.91 | −5.2%, PF 0.87 |
| XAUUSD default | −13.4%, PF 0.92 | +65.3%, PF 1.37 | M1 +24.1%, PF 1.05, DD 31.4% |
| XAUUSD high-risk | −30.8%, PF 0.90 | +95.4%, DD 21.7% | M1 +20.9%, PF 1.02, DD 47.4% |
| XAUUSD straddle M1 | 0 trades | +37.6%, PF 41.8 | +239.0%, PF 2.02, 9,985 trades, DD 2.7% |

> [!WARNING] Edge is regime-dependent: default gold config is **negative 2022–24** (PF 0.92) and USDJPY degrades after 2024. Straddle's 2025 PF 41.8 is extreme-volatility regime luck, not a stable edge. Do not treat any Nyao figure as transferable to TradeBull — use only as a warning that our own candidates must pass multi-regime backtests.

## 9. Assessment
**Strengths:** genuinely novel continuous-score signal; honest research (coin-flip controls, dead-market gate excluded from exit logic, fails-closed filters, careful retry semantics); layered risk gates.
**Weaknesses:** regime-dependent edge (see §8); high-risk variant DD 47%; martingale chains carry tail risk.

## Summary table

| Capability | Verdict | Complexity | Testable |
|---|---|---|---|
| Restart-safe daily state (persist anchor/day-of-year) | ADOPT | Med | Yes — restart mid-day, assert baseline unchanged |
| Continuous trend-score signal (replaces binary EMA/RSI?) | TEST FIRST | Med | Yes — MAE/MFE + win rate at fixed R vs baseline |
| Score-based signal dampening (block after losers) | TEST FIRST | Low | Yes |
| HTF trend filter on closed bar, fails-closed | ADAPT | Low | Yes |
| Auto spread filter (0.25×ATR) | ADAPT | Low | Yes |
| Trend-flip exit (opposite score ≥ threshold) | TEST FIRST | Med | Yes |
| PositionHealth + scaled partial closes (deepest-first) | TEST FIRST | High | Yes |
| Adaptive trailing via scoreDelta | TEST FIRST | Med | Yes |
| Regime avoidance (stand aside, don't re-rule) | ADOPT | Low | Yes — PnL by regime bucket |
| Retry only on price retcodes; order-send mutex | ADOPT | Low | Yes |
| Coin-flip control mode in backtests | ADOPT (methodology) | Low | — |
| Martingale hedge chains | REJECT | — | — |
| Straddle EA | REJECT (out of scope) | — | — |