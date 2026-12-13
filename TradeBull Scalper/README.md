# TradeBull Scalper (MQL5)

Low-latency scalping EA for **BTCUSD** and **XAUUSD only** — MetaTrader 5, native MQL5, tick-driven (no `OnTimer` polling waste).

## Files

| File | Purpose |
|---|---|
| `TradeBullScalper.mq5` | EA — one chart/symbol per instance. Attach to BTCUSD and XAUUSD charts separately. |
| `README.md` | Setup, inputs, risk notes. |
| `BTCUSD.set` / `XAUUSD.set` | Strategy Tester presets (dry-run, real-ticks). Load in Tester or copy to `MQL5/Profiles/Tester/`. |
| `SOURCES.md` | mql5.com + X/social findings folded into defaults (spread caps, news-blackout gap). |

## Strategy (defaults, tunable in Inputs)

- Timeframe: **M1 signal bars**, decision on every tick, indicators recomputed only on new M1 bar (cached).
- Entry: fast EMA crosses slow EMA **with** short RSI confirmation, spread below cap, and no counter-trend exposure on that symbol.
- Exit: fixed TP/SL in points per symbol (separate for BTCUSD vs XAUUSD in code via `_Point` scaling), trailing stop, max-hold time exit, session close optional.
- One position per symbol per magic; magic auto-derived from symbol so BTCUSD/XAUUSD instances never collide.
- Default: **demo-safe** — `InpTradeMode = dry-run` sends no orders, logs signals only. Switch to live only after Strategy Tester / demo forward test.

## Install

1. MetaTrader 5 → File → Open Data Folder → `MQL5/Experts/`.
2. Copy `TradeBullScalper.mq5` there.
3. MT5 → Navigator → Expert Advisors → Refresh → drag onto BTCUSD M1 chart, then onto XAUUSD M1 chart.
4. Enable Algo Trading; set `InpTradeMode` + broker-specific symbol names if your broker suffixes symbols (e.g. `BTCUSDm`).

> Broker suffixes: this EA rejects any symbol that is not BTCUSD/XAUUSD (suffix-tolerant match on the name prefix + digit/dot checks). If your broker uses `XAUUSD-ECN` etc., edit `IsAllowedSymbol()`.

## Backtest first

Strategy Tester (Every tick based on real ticks), M1, BTCUSD then XAUUSD separately. Do not run live on untested settings.

> [!WARNING] Scalping is high-risk: spread, slippage, and news spikes dominate outcomes. Dry-run/demo first. No live trading is enabled by default.
