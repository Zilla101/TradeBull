# TradeBull

**MT5 scalper** | [Start with the v2.37 handover](HANDOVER.md) | [Antigravity prompt](ANTIGRAVITY.md)

**Bullish crypto trading, ASAP.** Spot momentum, enter fast, ride the surge on Polymarket.

A hybrid system with:

- **Flutter app** (`tradebull_app/`) — beautiful cross-platform trading interface (iOS/Android/Web/Windows/macOS/Linux)
- **Python trading bot** (`tradebull_bot/`) — autonomous Polymarket CLOB bot with real data, Kelly + Bayesian logic, arbitrage detection, Telegram alerts, and demo runner

## Quick Start

### 1. Clone & Open
This repo is managed with GitHub Desktop. Open the folder in VS Code for the best experience:
```powershell
code TradeBull
```

### 2. Flutter App
```bash
cd tradebull_app
flutter pub get
flutter run
```

### 3. Python Bot
```bash
cd tradebull_bot

# Setup
python -m venv .venv
.\.venv\Scripts\activate          # Windows
pip install -r requirements.txt

# Configure keys (never commit real secrets)
cp .env.template .env
# edit .env with your Polymarket + Gemini (GEMINI_API_KEY) + Telegram credentials

# Run demo (paper trading)
python run_demo.py
```

## Project Structure

```
TradeBull/
├── tradebull_app/          # Flutter UI
│   ├── lib/
│   │   ├── core/           # services (Polymarket, Claude, wallets, theme)
│   │   └── features/       # dashboard, markets, scanner, wallet, ai, ...
│   └── ...
├── tradebull_bot/          # Python bot
│   ├── data_engine.py
│   ├── market_analyzer.py  # Kelly + Bayesian + AI
│   ├── trade_executor.py   # CLOB live orders
│   ├── demo_runner.py      # Paper trading + risk management
│   ├── telegram_alerter.py
│   ├── dashboard/          # Simple web UI
│   └── ALGO_STRATEGY.md    # Detailed v2 implementation plan + sprints
└── README.md
```

## Current Status (from ALGO_STRATEGY.md)

- Sprint 0 baseline: ✅ (demo works, data flows)
- Lots of Sprint 1–3 items already implemented in code (real CLOB history, Kelly sizing, stop-loss/trailing, macro RSS, guards, etc.)
- See `tradebull_bot/ALGO_STRATEGY.md` for the full prioritized roadmap.

## Collaboration Notes

- Use **GitHub Desktop** for all git operations (commit, push, pull, history).
- Use **VS Code** + its agent/chat for editing and code tasks.
- I (Grok) can read/edit files here, run commands, and coordinate with your VS Code agents.

## Next Work Ideas

From the strategy doc, high-value next steps:
- Hardening execution (limit orders, better sizing)
- Live dashboard upgrades (WebSocket + equity curve)
- Adding proper tests + CI
- Flutter polish / new features

What do you want to tackle first?
- Bot improvements (specific sprint item?)
- Flutter app features/UI
- Demo / testing workflow
- Something else?
