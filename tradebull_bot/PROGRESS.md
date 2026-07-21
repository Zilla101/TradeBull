# TradeBull Bot Progress

**Date:** 2026-07-09  
**Focus:** Bot only (`tradebull_bot/`) — paper path hardened for deadline  
**GitHub push:** deferred until profitable / stable paper results

## Session fix summary (critical path)

Demo was broken / non-trading for structural reasons. Fixed:

| Bug | Fix |
|-----|-----|
| Markets API returned resolved 0/1 books | Fetch `/markets` by volume + filter tradeable prices |
| CLOB history used Gamma market id | Use `clobTokenIds` for history + execution |
| OpenClaw-only AI → permanent HOLD | Pure quant decision (arb + 35¢ + Kelly); AI optional |
| `entry_price` always ~0.50 | Attach live YES/NO + side entry on every analysis |
| Confidence gate = win probability | Gate uses **signal confidence** (edge strength); Kelly uses `estimated_p` |
| Live sizing `kelly * 1000` placeholder | `LIVE_BANKROLL_USD` + Kelly + caps |
| No risk caps | Max open positions, daily loss freeze, min Kelly, hunt band |
| Duplicate `scan_and_decide` | Removed |
| Missing `feedparser` | Added to requirements |
| Limit size as USD not shares | Convert notional → shares for limits |
| ClobAuth import fragility | Compatible init path for py-clob-client |

## Verified

```text
python run_demo.py --once
→ Loaded 8 tradeable markets
→ Paper entries fired (Kelly sized, capped at MAX_TRADE_AMOUNT_USD)
→ Logs written to dashboard/data.json
```

## How to run

```powershell
cd C:\Users\user\TradeBull\tradebull_bot
.\.venv\Scripts\activate
python run_demo.py --once    # single pulse
python run_demo.py           # continuous paper loop
python main.py               # live loop (still manual by default)
```

Keep `TRADE_ALLOCATION_MODE=manual` until paper edge is proven.

## Infrastructure upgrade (2026-07-09)

| Module | Role |
|--------|------|
| `orderbook.py` | REST CLOB book: spread + depth filter |
| `balance.py` | Live USDC / CLOB bankroll for sizing |
| `position_manager.py` | Open/mark/stop/trail/resolve + exposure gates |
| `sqlite_store.py` | signals / trades / fills / events DB |

Wired into `market_analyzer`, `main.py`, `demo_runner`, `trade_executor`.

## Next (cash path only)

1. Multi-session paper + score_accuracy.py hit-rate  
2. CLOB WebSocket (live book + fills)  
3. `derive_poly_keys.py` + auto mode only after paper green  
4. GitHub push  

## Strategy knobs (.env)

- `HUNT_PRICE_MIN` / `HUNT_PRICE_MAX` — 35¢ band (default 0.05–0.35)  
- `CONFIDENCE_THRESHOLD` — signal quality gate (default 0.70)  
- `ARB_SPREAD_THRESHOLD` — flash arb (default 0.99)  
- `MAX_OPEN_POSITIONS` / `MAX_DAILY_LOSS_PCT`  
- `MAX_TRADE_AMOUNT_USD` / `LIVE_BANKROLL_USD`  
