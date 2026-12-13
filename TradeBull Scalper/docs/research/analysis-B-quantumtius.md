# Analysis B — QuantumTius (Don-Gio/QuantumTius)

Clone: `TradeBull-Research/QuantumTius` · Remote: `https://github.com/Don-Gio/QuantumTius` · MIT © Sergio Raoelinirina · single grafted commit `89ff496 "Create TRAINING_PRICE_ACTION_BOT.md"`

## Verdict (TL;DR)

> [!CAUTION]
> **The claimed files `experts_advisors/BTC_USD_Scalper.mq5` and `XAU_USD_Scalper.mq5` DO NOT EXIST.** None of the 6 `.mq5` files compile under MQL5. Zero martingale/grid/recovery logic (grep-verified). No symbol-specific BTC/XAU logic anywhere — everything trades generic `Symbol()`. **REJECT repo wholesale**; one concept (Stochastic OB/OS filter) merits TEST FIRST.

## 1. File existence verification

| Claimed (README/parent request) | Exists? | Reality |
|---|---|---|
| `experts_advisors/BTC_USD_Scalper.mq5` | ❌ | Only `baki.mq5` + `yujiro.mq5` (69 lines each, **byte-identical logic**, differ only in comments/Print strings) |
| `experts_advisors/XAU_USD_Scalper.mq5` | ❌ | same two files; BTC/XAU branding is print-string-only |
| `signals/` | ✅ | `kaku.mq5`, `doppo.mq5` (99 lines each, **near-identical**; doppo prints "Baki" in OnInit — copy-paste) |
| `indicators/` | ✅ | `biscuit_oliva.mq5` (72 lines), `retsu_kaioh.mq5` (89 lines) |
| `TRAINING_PRICE_ACTION_BOT.md` | ✅ | 50-line French Perplexity paste of generic price-action bot steps. Zero code, zero specifics. **No actual training content.** |

README's structure diagram (BTC_USD_Scalper.mq5, XAU_USD_Scalper.mq5, signaux/, EMA_Crossover.mq5, RSI_Indicator.mq5, scripts/Backtest_Script.mq5) is **entirely fictional** — none exist.

## 2. Per-file audit — are the .mq5 files real implementations or stubs?

**They are neither real nor stubs — they are broken pseudo-implementations (MQL4 API pasted into .mq5). 0 of 6 would compile in MT5 Strategy Tester.**

### A. `experts_advisors/baki.mq5` ≡ `yujiro.mq5` — 69 lines each (read fully)
- **Algorithm:** SMA(14) slope + RSI(14) mean-reversion, `OnTick` L38–67. BUY if SMA rising bar-over-bar AND RSI<30; SELL if falling AND RSI>70. Enter only when `PositionSelect(Symbol())==false`.
- **Compile-blockers:** `#property strict` (MQL4-only); `OrderSend(Symbol(), OP_BUY, ...)` + `OP_SELL` constants (MQL4 API — MQL5 needs `CTrade`/`TRADE_ACTION_DEAL`); `CopyBuffer(...)[0]` direct array indexing (invalid MQL5).
- **Logic defects:** contradictory rule (momentum filter demands rising MA while buying RSI weakness); SL/TP = ±10 × `_Point` mislabeled "pips" ≈ $0.10 gold / $0.01 BTC — effectively always-hit; no spread/session/new-bar filters; `OrderSend` return unchecked.
- **BTC/XAU content:** NONE. No per-symbol code; fixed 0.1 lot.
- Verdict: **REJECT.**

### B. `signals/kaku.mq5` ≡ `doppo.mq5` — 99 lines each (read fully)
- Same SMA+RSI rule, then executes orders directly.
- **Fatal:** defines `void OnTick()` (L36) **and** `int OnTick()` (L94) → duplicate symbol; calls undefined `CheckSignals()`; uses legacy 7-arg `iMA/iRSI(..., shift)` value form (MQL5 returns handles). **Cannot compile.**
- If it did run: `BuySignal/SellSignal` latch true → fresh 0.1-lot trade **every tick** while condition holds (no position check); **no SL/TP at all** (args = 0).
- Verdict: **REJECT** — zero salvageable content.

### C. `indicators/biscuit_oliva.mq5` — 72 lines (read fully)
- Old MQL4-style `OnCalculate` signature; per-bar `iMA()/iRSI()` value-form calls (invalid MQL5); incremental-update indexing bug. Plots EMA(14)+RSI(14) lines only — no signals, no alert buffers. Duplicates MT5 built-ins.
- Verdict: **REJECT.**

### D. `indicators/retsu_kaioh.mq5` — 89 lines (read fully)
- Intended Stochastic(14,3,3) OB/OS signal buffer (>80 sell / <20 buy), L67–85.
- **Fatal:** passes its own display buffers into `iStochastic(NULL,0,…,StochMainBuffer,StochSignalBuffer)` (L60) — illegal; computes an unused local SMA (L57). Won't produce correct output; misuses `iMA` too.
- **Only transferable idea:** Stochastic %K extreme as an extra oscillator confluence filter alongside RSI on XAUUSD intraday entries.
- Verdict: **TEST FIRST (concept only)** — evaluate adding Stoch %K filter to TradeBullScalper entries on XAUUSD; if validated, implement natively via `iStochastic` handle + `CopyBuffer` (~40 LOC). Test: backtest Δ PF/expectancy on XAUUSD vs current RSI7-only baseline. Do NOT touch this file.

### E. Docs (README.md, BAKI.md/YUJIRO.md/KAKU.md/DOPPO.md/BISCUIT_OLIVA.md/RETSU_KAIOH.md, experts_advisors/README.md — all read)
Anime-themed (Baki) marketing prose, TopiMaso Studio branding, French. Claims "high-frequency scalping" and BTCUSD/XAUUSD specialization — **contradicted by code**: no tick-frequency logic, no spread filters, no session logic, no per-symbol parameters anywhere.

## 3. BTCUSD/XAUUSD strategy content vs actual code

| README claim | Code reality |
|---|---|
| Dedicated BTC/USD scalper EA | Doesn't exist; `Symbol()`-agnostic MA+RSI skeleton |
| Dedicated XAU/USD scalper EA | Doesn't exist; same skeleton, different Print strings |
| High-frequency scalping | One trade attempt per tick-condition, no frequency/throttle logic |
| Backtesting suite / scripts | None; no scripts/ dir, no test files |

## 4. Summary table

| Item | Finding |
|---|---|
| Compilable MQL5 files | **0 of 6** |
| Unique strategy value | ~None; one concept (Stochastic filter) buried in broken code |
| Martingale/grid/recovery | Absent (grep: martingale\|recovery\|grid\|hedge → 0 hits) |
| External deps | None (no `#include`) |
| License | MIT — attribution required if anything derived |
| Docs vs code | Docs are marketing fiction; code doesn't match README structure at all |

**Overall verdict: REJECT repo wholesale.** TradeBullScalper.mq5 (EMA9/21 + RSI7, M15 HTF bias, ATR exits, spread caps, daily-loss shield, dry-run mode) already covers this domain with production hygiene. The only action item: *optionally* backtest a Stochastic OB/OS confluence filter for XAUUSD entries (TEST FIRST, concept-level only).
