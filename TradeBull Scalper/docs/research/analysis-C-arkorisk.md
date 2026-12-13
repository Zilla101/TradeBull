# Analysis C — ArkoRisk (roseshayan/ArkoRisk) — Rev 2

**Verdict: ADAPT the execution/risk helpers. No strategy core to adopt.**

> [!IMPORTANT] Corrections to Rev 1 (superseded)
> Rev 1 of this file (37 lines) contained two inaccuracies, corrected here from actual source reading:
> 1. **ArkoRisk has NO martingale/recovery/grid logic.** It is a manual-panel risk-management tool. The Rev-1 "C4 REJECT recovery logic" verdict was wrong — no such code exists.
> 2. **`ArkoRisk.mq5` is a 4-line stub** — the "main loop" doesn't exist. Runtime controls live in `ArkoRiskCore.mqh` (4,008 lines) and `ArkoRiskV150.mqh`.

Sources read: `ArkoRiskCore.mqh` (4008 lines, all key paths), `ArkoRiskV150.mqh`, `docs/V150_RUNTIME_CONTROLS_FA.md`, `CHANGELOG.md`, compared against `TradeBullScalper.mq5` (468 lines).

## Top 5 findings

### C1. Smart Break-even — ADOPT (TEST FIRST on XAUUSD)
- **File:** `ArkoRiskV150.mqh` ~L595–630 (`VSmartBreakEvenOffset`)
- **Mechanism:** BE offset = configured buffer + **live spread** + accrued commission/fees (`HistorySelectByPosition`, `abs(DEAL_COMMISSION+DEAL_FEE)`) + estimated exit-side commission (30-day history cache, one-way heuristic) + manual round-turn floor + negative swap, converted money→price via tick value (`VMoneyToPriceDistance`).
- **Solves:** "BE exit still loses money to costs" — real on XAUUSD (wide spread) and BTCUSD (commission). TradeBull moves SL to entry only (ATR BE, `InpATRMode==1`).
- **Fit:** both symbols (XAUUSD most). **Complexity:** Low–Med. **Failure modes:** gap/slippage not covered. **Testable:** yes — MFE/MAE study; needs real commission data.

### C2. Check-then-retry execution loop — ADOPT
- **File:** `ArkoRiskCore.mqh` ~L2700–2760
- **Mechanism:** `OrderSend` → `TradeRetcodeOK()` accepts only DONE/PLACED/DONE_PARTIAL; on `TRADE_RETCODE_INVALID_STOPS` retries **once** with fresh tick and 2× safety cushion; every rejection surfaced with `ResultRetcodeDescription()`.
- **Solves:** broker dynamic-stops-level rejections (common on BTCUSD/XAUUSD CFDs). TradeBull fires without retcode verification. **Complexity:** Low. **Testable:** yes.

### C3. Stop-safety distance math — ADAPT
- **File:** `ArkoRiskV150.mqh` ~L381–660 (`VStopSafetyDistance`/`VPrepareMarketStops`/`VValidatePending`); `Core` `MarketStopSafetyDistance` ~L2557
- **Mechanism:** safety = max(stops_level, freeze_level, tick_size)·_Point + 2·tick rounding; side-aware checks (Buy SL vs Bid, Buy TP vs Ask); pending type auto-selects LIMIT vs STOP by distance; partial-close skipped-and-marked when broker volume step makes it impossible.
- **Solves:** the 10004/10016/10019 rejection class. TradeBull checks stops level only. **Complexity:** Low. **Testable:** yes.

### C4. Restart-safe per-position state via GlobalVariables — ADOPT
- **File:** `ArkoRiskCore.mqh` ~L2851 (`StateKey`/`StateGetOrCreate`), used in `ManageOpenPositions` ~L2928
- **Mechanism:** per-position initial risk (R denominator), initial volume, partial-close-done flag persisted keyed by `POSITION_IDENTIFIER`.
- **Solves:** after terminal restart, R-multiples/BE/partial logic keep working instead of re-deriving risk from a moved SL. **Biggest gap in TradeBull's `ManageOpen()`** — BE/trail recompute from current SL, so after restart the BE trigger baseline is wrong.
- **Complexity:** Low–Med. **Testable:** highly.

### C5. Max open-risk governor — ADAPT
- **File:** `ArkoRiskCore.mqh` L2463–2483 (`CheckOpenRiskGuard` + `OpenRiskMoney`; `InpMaxOpenRiskPercent=2.0`)
- **Mechanism:** before each entry, sums money-at-risk of all open positions (SL-to-entry distance × volume; flags unprotected positions) and rejects new trade if current+new > equity×cap%.
- **Fit:** equity-based **portfolio** risk cap — complements TradeBull's daily-loss Shield (caps simultaneous exposure, not daily P&L). **Complexity:** Low. **Testable:** yes.

## Remaining techniques (verdicts)

| Technique | Location | Verdict | Note |
|---|---|---|---|
| Daily guard close+cancel | `EnforceDailyGuard` Core L2151 / V150 L355; GlobalVariables lock keyed login+magic+day; 5 s retry throttle | ADAPT (partial) | Our halt-on-breach Shield is equivalent for entries; ArkoRisk additionally **closes positions + cancels pendings** — we halt entries but leave open trades running. |
| `CalculateVolume` | Core L1847–1915 | ADAPT | Floor-normalizes lots (never rounds up past risk unless explicit opt-in); refuses below broker min; margin-caps at 98 % free margin. Our sizer lacks margin check + min-lot refusal. |
| Max daily trades / open / pendings caps | `InpMaxDailyTrades=20`, Core L2353 | ADAPT | Count-based overtrading guard; we have neither. |
| Spread filter | Core `InpMaxSpreadPoints` L2321 | REDUNDANT | Entries-only block; we already have it (L385). |
| News auto-pause | `CalendarValueHistory`, minute windows + importance filter | ADAPT | We have HIGH-only calendar gate; add before/after minute windows. |
| Hedge policy WARN→confirm→BLOCK | Core ~L2440 | REJECT | We never hedge. |
| 30-day commission estimate | `VEstimateOneWayCommissionPerLot`, 300 s cache | ADAPT | Feeds C1; also useful for net-risk sizing. |
| Runtime panel toggles | V150 L82–115 | REJECT | UI, not safety. |
| "Kill switch"/panic close | `EnforceDailyGuard` close-and-cancel | covered above | No dedicated button beyond guard close + `BreakEvenAll` + reverse. |

## Redundant vs genuinely new for TradeBull

**REDUNDANT:** daily-loss % guard, basic spread filter, magic/symbol filtering, Tehran-day math (use server day).

**GENUINELY NEW:** cost-aware smart BE (C1), retcode verification + single retry (C2), stops/freeze/tick-size safety margins (C3), GlobalVariable per-position restart state (C4), open-risk equity governor (C5), min-lot refusal/margin cap in sizing, count-based overtrading caps, guard close-and-cancel behaviour.

**Adoption priority:** C4 (restart-state, fixes a live correctness bug) → C2 (retry discipline, trivial) → C1 (cost-aware BE, TEST FIRST on XAUUSD) → C3 → C5.

`TradeBullScalper.mq5` was NOT modified.
