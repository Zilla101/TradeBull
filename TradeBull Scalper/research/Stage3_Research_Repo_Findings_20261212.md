# Stage 3 Research: Repo Findings & Integration Plan
Date: 2026-12-12 · Target: TradeBull Scalper (BTCUSD/XAUUSD MQL5, EMA9/21 + RSI7 M1 entries, ATR SL/TP, 3-stage daily risk)
Baseline compared: `TradeBullScalper.mq5` v2.00 (468 lines) — already has: M1 EMA9/21+RSI7 w/ cross filter, M15 EMA50/200 HTF bias w/ ATR slope, ATR SL/TP + ATR BE (0.8×ATR) + ATR trail, daily equity-baseline shield (3% halt) persisted via GlobalVariables, consecutive-loss halt, cooldown, spread filter, stops/freeze min-distance on manage path, DRYRUN default, session window + news filter (XAU), per-symbol ATR vol gates.

---

## Repo A — elrizwiraswara/nyao_scalper_mt5 (Nyao Scalper v54.0)
Files inspected: `nyao_scalper.mq5` (8186 lines, git b7b5881), `settings/xauusd-default.set`, `reports/xauusd-default-2025-generated-ticks/summary.md`, `tools/backtest/nyao_backtest.py` (harness referenced). Real, documented, backtested XAUUSD hedge-mode scalper.

### A1. Multi-factor trend score (ReadTrend / ComputeTrendScore / GetSignalStrength, lines 2030–2200)
- **How**: per candle computes 4 normalized sub-scores each in [-1,+1]: (1) range position of close in 200-bar hi/lo, (2) tanh((close−EMA200)/(4×ATR)), (3) Kaufman directional efficiency = net move ÷ summed bar path over 100 bars, tanh-scaled /0.25, (4) ROC momentum tanh((c−c[192])/(12×ATR)). Mean `s`; score = clamp(5 + 5×side×s, 0..10). Dead-market gate: ATR(8) vs 10-bar avg ATR ratio < MinVolRatioToTrade ⇒ score 0 (entry gate only, not folded into score to avoid false "decay" exits).
- **Smoothing**: linearly-weighted avg of last N=2 closed candles, blended with dampened current candle (0.40) except new-bar entry mode (closed-only). Velocity (score delta) tracked for dashboard.
- **Solves**: single-indicator whipsaw; gives a 0–10 conviction scale usable for entry thresholds, exit thresholds (flip at opposite ≥6), and lot scaling (≥8).
- **BTC/XAU fit**: high — all factors are ATR-normalized so portable across instruments. Complexity: medium. **Failure mode**: tanh scales calibrated on XAUUSDm 2024-25; BTC needs recalibration. Testability: excellent (pure function of bars, cacheable — repo caches closed-bar readings in a 16-slot ring).
- **Recommendation: ADAPT** — replace/augment the binary EMA-cross+RSI gate with a 4-factor score; require score ≥ threshold instead of raw cross.

### A2. HTF trend filter + flip-exit (D1 EMA50 + 0.5% distance; TrendFlipExitScore=6)
Closing losers when opposite score ≥6 acts as signal-based stop. **ADAPT** for BTC/XAU (TradeBull's max-hold 900s is time-based; score-flip is condition-based and usually exits earlier). Complexity low. Failure: late flips in chop — gate with the efficiency-ratio component. **ADAPT**.

### A3. Checkpoint exits + never-worsen trailing + break-even lock
Profit checkpoints at fixed $ increments, lock 50% when score agrees, trail from +$10 that never moves back, BE lock at +$15. **TEST FIRST** — dollar-checkpoint logic assumes gold pip value; adapt to R-multiples. TradeBull already has ATR BE/trail; the "checkpoint + score-agreement lock" is the novel part. Complexity medium. **TEST FIRST**.

### A4. Restart-safe state (RegisterManagedPosition re-derives entry score/price on init; CP_HOLD_* enums)
**ADOPT** — TradeBull persists day-shield state via GlobalVariables but does not re-attach entry score/SL metadata to open positions after terminal restart. Low complexity, high robustness value.

### A5. Backtest methodology (`nyao_backtest.py`, reports/)
Monthly fresh $2,000 deposits, real ticks + generated ticks (2022–2026), per-month P&L/DD/PF tables, honest author notes (sideways years lose; 2026 in-sample). **ADOPT as methodology** for TradeBull validation: monthly-reset equity, PF + worst-month + DD reporting, out-of-sample year split. Complexity medium (python harness). 

### A6. Loss-streak pause → paper trade until paper win
**REJECT as-is** (novelty aside, halting live trading on 4 losses duplicates TradeBull's consecutive-loss shield); the "prove it in paper first" idea is interesting but adds state complexity.

Verified results (author-reported): M5 real ticks Jan–Sep 2026 +93.8% (PF 1.23, DD 19.2%); 57-month generated-tick test +145.8% (27/57 months up, worst −6.5%, DD 24%); 2025 M5 +65.3%, 538 trades, 42% WR, PF 1.37, DD 11.5%. M1 markedly worse (PF 1.05) — relevant caution since TradeBull trades M1.

---

## Repo B — Don-Gio/QuantumTius — VERDICT: REJECT ENTIRELY
- `experts_advisors/baki.mq5` and `yujiro.mq5` are byte-identical 69-line MQL4-API scripts (OrderSend/OP_BUY — won't compile in MQL5): buy SMA(14) rising + RSI<30, fixed 0.1 lot, 10-pip SL/TP. `signals/*.mq5` call OrderSend with no SL/TP. `indicators/retsu_kaioh.mq5` = SMA20+Stochastic. README claims BTC/XAU scalper files that don't exist; `TRAINING_PRICE_ACTION_BOT.md` is a pasted Perplexity answer.
- Nothing salvageable: no risk mgmt, no spread/slippage handling, no tests. **REJECT**.

---

## Repo C — roseshayan/ArkoRisk (v1.40 core / v1.50 runtime)
Files inspected: `ArkoRiskCore.mqh` (4008 lines), `ArkoRiskV150.mqh` (1419), `ArkoRisk.mq5` entry, CHANGELOG/docs. **Not a strategy EA** (explicitly "produces no trading signals") — a trade-management + risk-guard panel. MIT license. Complementary to TradeBull.

### C1. Smart break-even with full cost accounting (`VSmartBreakEvenOffset`, `VMoneyToPriceDistance`, `VEstimateOneWayCommissionPerLot`, `VPositionAccruedCosts` — ArkoRiskV150.mqh ~L589)
BE offset = live spread + round-turn commission (estimated from 30d history, cached 300s, or manual input) + negative swap + buffer, converted money→price. **ADOPT** — TradeBull's BE buffer is a flat points constant (100 BTC / 10 XAU) ignoring commission/swap; on some brokers BE-with-buffer still closes at a small loss. Medium complexity. Failure: commission estimate stale on exotic symbols.

### C2. Execution safety: stops-level/freeze-level cushion + single retry
`MarketStopSafetyDistance` = max(STOPS_LEVEL, FREEZE_LEVEL, tick) + 2×tick; on `TRADE_RETCODE_INVALID_STOPS` retry once with fresh prices + wider cushion (Core ~L2724); `TradeRetcodeOK` accepts DONE/PLACED/DONE_PARTIAL; `NormalizeVolumeFloor`. **ADOPT** — TradeBull checks minDist only on the manage path (L408-410); add cushion+retry to the entry/modify path. Low complexity, high value.

### C3. Daily loss/profit guard with custom day boundary + lock (`VEnforceDailyGuard`, `DailyGuardThresholdReached`, `VDailyLocked`; persists day-key via GlobalVariables)
Max daily loss (3% or $100) AND daily profit target; configurable timezone boundary (Tehran UTC+3:30); optional floating P&L inclusion; on breach closes positions, cancels pendings, locks until next day. **ADAPT** — TradeBull's 3% shield halts new entries only; ArkoRisk also flattens and adds a profit-target stop (prevents giving back). Adapt day boundary to server/day-choice explicitly. Medium complexity.

### C4. R-based trailing & save-profit partial close (`VManageOpenPositions`, 200ms throttle, ENUM_RP_TRIGGER_MODE, step-quantized SL improvement, never worsens)
Trail/partial-close triggered in R-multiples, SL only improves, quantized steps to avoid churn. **ADAPT** — TradeBull trails by ATR×mult already; the R-based trigger + min-step quantization + min-lot-remainder check for partials are worth adding. Partial close = TEST FIRST.

### C5. News guard (MT5 calendar high-impact pause), overtrading guard, hedge policy (WARN/ALLOW/BLOCK)
News guard overlaps TradeBull's existing filter (REJECT duplicate); overtrading guard (max trades/day) = ADAPT (cheap, complements loss-streak halt); hedge policy REJECT (single-position by design).

---

## Repo D — NulvexN/Forex-Scalping-EA-MT5-MT1 — VERDICT: REJECT (pure simulation)
Inspected `ScalpingBot/Form1.cs` (846 lines C# WinForms). **There is no MQL5 code**: the `MQL5/` folder contains unrelated MFC C++ headers and generic SQL logging classes. Everything is simulated: prices random-walk (`livePrice += (RNG.NextDouble()−.49)*.00007`, L793), candles generated (`RNG`, L673-675), signals random (`isBuy = RNG.NextDouble() > .5`, L808), wins forced 62% (`isWin = RNG.NextDouble() > .38`, L809). README badges even link to torvalds/linux. No broker integration, no OrderSend, no live data. **REJECT — do not cite as an MT5 execution reference.**

---

## Repo E — nelso0/barbotine-scalping-bot — NO CONTENT
Repo contains only LICENSE + 9-line README stating "⚠️ The code isn't in this repo ⚠️" + marketing website link. Zero extractable techniques. **REJECT (nothing to extract).**

---

## Prioritized Integration Plan for TradeBull

| # | Action | Source | What | Effort | Priority |
|---|--------|--------|------|--------|----------|
| 1 | ADOPT | ArkoRisk C2 | Stops/freeze cushion + INVALID_STOPS single retry on entry/modify path | Low | P0 (live-safety) |
| 2 | ADOPT | ArkoRisk C1 | Smart BE: spread+commission+swap+buffer instead of flat buffer | Med | P0 |
| 3 | ADOPT | Nyao A4 | Restart-safe position re-attach (re-derive entry score/SL from open positions on init) | Low | P1 |
| 4 | ADAPT | ArkoRisk C3 | Daily guard v2: flatten on halt + optional daily profit-target lock | Med | P1 |
| 5 | ADAPT | Nyao A1 | 4-factor ATR-normalized trend score (range/EMA/ER/ROC, tanh, 0–10) replacing binary EMA-cross+RSI gate; recalibrate tanh scales for BTC | Med | P1 |
| 6 | ADAPT | Nyao A2 | Score-flip exit for losers (close when opposite score ≥ threshold) | Low | P2 |
| 7 | ADAPT | ArkoRisk C4 | Trail min-step quantization + R-based trigger option; never-worsen guarantee | Low | P2 |
| 8 | ADOPT | Nyao A5 | Backtest methodology: monthly-reset equity harness, PF/DD/worst-month reporting, OOS year split | Med | P1 (validation) |
| 9 | TEST FIRST | Nyao A3 / ArkoRisk C4 | Checkpoint exits; partial close w/ min-lot check | Med | P3 |
| 10 | ADAPT | ArkoRisk C5 | Overtrading guard (max trades/day) | Low | P3 |
| 11 | REJECT | Everything in B, D, E | No value; D is a fake (RNG-driven "bot") | — | — |
| 12 | REJECT | Nyao A6, hedge policy, ArkoRisk news guard | Duplicates existing TradeBull shields | — | — |

### Key caveats
- Nyao's M1 results are poor (PF 1.05) — its edge is M5. TradeBull runs M1 entries; the score system should be adopted but validated at M1 before trusting it.
- Nyao backtests include 2026 in-sample data (author disclosed); treat +93.8% as optimistic.
- All tanh calibration constants (4×ATR, /0.25, 12×ATR) are XAUUSD-specific; BTCUSD needs its own calibration pass.
