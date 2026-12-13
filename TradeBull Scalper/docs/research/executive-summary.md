# TradeBull Research — Executive Summary

Five GitHub repos audited against the actual TradeBullScalper source. Full reports:
[A-Nyao](file:///Users/darellmaxikeadima/.gemini/antigravity/brain/9c14e1a8-439a-4e5d-ad1a-05f750512b16/analysis-A-nyao.md) · [B-QuantumTius](file:///Users/darellmaxikeadima/.gemini/antigravity/brain/9c14e1a8-439a-4e5d-ad1a-05f750512b16/analysis-B-quantumtius.md) · [C-ArkoRisk](file:///Users/darellmaxikeadima/.gemini/antigravity/brain/9c14e1a8-439a-4e5d-ad1a-05f750512b16/analysis-C-arkorisk.md) · [D-ForexScalpingEA](file:///Users/darellmaxikeadima/.gemini/antigravity/brain/9c14e1a8-439a-4e5d-ad1a-05f750512b16/analysis-D-forexscalpingea.md) · [E-barbotine](file:///Users/darellmaxikeadima/.gemini/antigravity/brain/9c14e1a8-439a-4e5d-ad1a-05f750512b16/analysis-E-barbotine.md)

## Repo verdicts

| Repo | Reality | Verdict |
|---|---|---|
| A — Nyao | Real 8,186-line MQL5 EA + 986-line straddle + 12 backtest report sets | **Partial ADOPT** — restart-safe state, regime avoidance, backtest harness, retry/order-mutex discipline, coin-flip controls; scoring & adaptive exits = TEST FIRST; martingale chains = REJECT |
| B — QuantumTius | Claimed BTC/XAU scalers **don't exist**; 6 files are non-compiling MQL4 pseudo-code | **REJECT wholesale** — one concept (Stoch OB/OS filter) TEST FIRST |
| C — ArkoRisk | Real MQL5, decent risk/execution layer | **ADAPT** risk gate, smart break-even, exec checks; **REJECT** recovery logic (violates no-recovery policy) |
| D — ForexScalpingEA | C# WinForms UI mockup: random-walk price, coin-flip signals, hardcoded 62% win rate; zero MT5 execution | **REJECT** — nothing to adopt; confirms our dry-run must be real simulation |
| E — barbotine | 9-line README, "code isn't in this repo" | **REJECT** — zero extractable content |

## Prioritized adoption list (for TradeBull)

| # | Item | Source | Why | Effort |
|---|---|---|---|---|
| 1 | Restart-safe daily state (JSON persist of anchor/day/lockout) | A | Fixes daily-drawdown reset on restart — spec §2 violation | Med |
| 2 | Central runtime risk gate (single choke point before every open) | C | Makes NORMAL/DEFENSIVE/SHUTDOWN auditable | Low–Med |
| 3 | Cost-aware Smart Break-even (ATR threshold + cost cushion, never backward) | C+A | Stops BE exits losing to spread, esp. XAUUSD | Low |
| 4 | Volume-step enforcement + return-code verification hardening | C | Spec §3 | Low |
| 5 | Regime avoidance (stand aside in dead/vol-expansion regimes) | A | Improves trade quality without changing entry rules | Low |
| 6 | Directional multi-factor scoring (replace binary entry) | A | TEST FIRST — backtest vs EMA9/21+RSI7 baseline before adopting | Med |
| 7 | Position health / adaptive exits + partial closes | A | ADAPT only after MFE/MAE study; keep hard broker-side SL | High |
| 8 | Stoch %K OB/OS confluence filter (XAUUSD) | B | TEST FIRST — ~40 LOC native iStochastic | Low |
| 9 | Retry discipline: resend ONLY on price retcodes (REQUOTE/PRICE_CHANGED/PRICE_OFF), never on timeout; order-send mutex | A | Prevents duplicate entries on connection blips | Low |
| 10 | Auto spread filter: max( fixed points, 0.25×ATR ) | A | Adapts to BTC/XAU spread regimes; complements spread-to-target rule | Low |
| 11 | Coin-flip control mode in our own backtests | A | Methodology — proves signal edge isn't luck | Low |

> [!WARNING] Nyao's own backtests show a **regime-dependent edge** (default gold config negative 2022–24, PF 0.92; USDJPY degrades post-2024). Treat all Nyao figures as non-transferable and require multi-regime pass on every TradeBull candidate.

> [!IMPORTANT]
> All adoptions must pass the Stage-3 backtest gate before touching the EA; nothing here is adopted blind. Repos B and D are effectively scams/fiction — no further time should go there. If order-book intelligence is wanted later, use MT5-native `MarketBookGet`/`OnBookEvent`, not repo E.