# TradeBull: Core Strategy & Edge Mechanics

This document outlines the core mathematical and strategic logic powering the TradeBull OpenClaw Engine. It serves as the baseline learning architecture for the bot's artificial intelligence, prioritizing "Quality over Quantity".

## 1. High-Frequency Arbitrage Engine
- **The Spread Rule**: On volatile predictive markets (e.g., 5-minute BTC/ETH contracts), the absolute rule of probability dictates that `YES + NO = $1.00`.
- During sudden market flashes, this correlation temporarily breaks. The bot continuously hunts for conditions where `YES + NO < 0.99`.
- When observed, the bot initiates an immediate flash entry to snatch the arbitrage spread before human retail traders react.

## 2. Advanced Mathematical Filtering
No vibes. No human sentiment. Just raw arithmetic differential logic.
- **The 35¢ Hunt**: The bot is programmed to wait until an outcome drops under `$0.35` to maximize the upside multiple while keeping the average price low.
- **Kelly Criterion**: `f* = (p * b - q) / b`. Determines optimal bet sizing to ensure capital preservation over thousands of trades.
- **Bayesian Updating**: `P(H|E) = P(E|H) * P(H) / P(E)`. The engine dynamically adjusts its confidence probability based on rapidly updating real-time data evidence.

## 3. Timezone Discrepancy (Global Arbitrage)
World events do not operate on US Eastern Standard Time (EST). The bot capitalizes on this latency:
- It monitors international feeds (Japanese, European, Australian, Middle Eastern news).
- By spotting outcomes that have already resolved globally but are not yet priced-in by the 70% American trader majority on Polymarket, the bot executes trades on the price differential edge.

## 4. Security & Architecture
- **Non-Custodial Focus**: Employs read/trade-only API environments. 
- **Volatility Pause**: Integrated rate limiting ensures the bot does not overtrade during "Black Swan" level flashes unless an arbitrage gap explicitly forms.
- **Hybrid Oversight**: Clear logging of decisions on the Trading Terminal allows the operator to maintain human-in-the-loop oversight on pure AI quantitative signals.

## 5. Next Architectural Upgrades
- Cloud-scale Firebase backend integration to store historical model learnings and complete trade accountability logs.
- Multi-exchange expansion via the CCXT library for instantaneous hedging and spread calculations across Binance, Bybit, and OKX spot/derivative markets.

---

## 6. Implementation Plan — OpenClaw Engine v2

> **Objective**: Harden the existing bot into a production-grade, self-improving quantitative system. Every upgrade maps directly to a gap discovered in the codebase audit (March 2026).

### Phase 1 — Data Layer (Priority: Critical)
| ID | Gap | Fix |
|----|-----|-----|
| D1 | `DataEngine.fetch_historical_prices()` uses a flat linear simulation instead of real OHLCV data | Integrate **Polymarket CLOB `/prices-history`** endpoint; fall back to synthetic only on explicit network failure |
| D2 | `DataEngine.get_market_sentiment()` ignores volume and open interest | Add `volume_24h` + `open_interest` fields from the Gamma API `/markets/{id}` response |
| D3 | 7-day `history_7d` array is a single-variable linear extrapolation | Replace with real candlestick series: `[{t, open, high, low, close, vol}, ...]` |
| D4 | No macro feed integration | Pull daily economic calendar via `NewsAPI` / `Finnhub` free tier; tag events with `[MACRO]` flag |

### Phase 2 — Signal Engine (Priority: High)
| ID | Gap | Fix |
|----|-----|-----|
| S1 | Kelly Criterion is mentioned in the prompt string but **never computed in code** | Implement `kelly_fraction(p, b)` utility in `market_analyzer.py`; use result to gate `MAX_TRADE_AMOUNT_USD` per trade |
| S2 | Bayesian updating is prompt-level only — no iterative belief state | Add `BayesianBeliefTracker` class: stores `P(H)` per market ID, updates on each scan cycle |
| S3 | Timezone arbitrage module is conceptual only | Build `TimezoneScanner`: subscribes to RSS feeds (NHK World, DW, Al Jazeera); uses `feedparser` + timezone offset math to flag stale-priced markets |
| S4 | Arbitrage spread check uses a fixed `< 0.99` hard ceiling | Make threshold configurable via `.env` (`ARB_SPREAD_THRESHOLD=0.99`); log spread values for adaptive tuning |
| S5 | Confidence gate in `main.py` is `>= 0.70` but demo mode overrides to `> 0.40` | Unify: single `CONFIDENCE_THRESHOLD` env var used across both `main.py` and `demo_runner.py` |

### Phase 3 — Execution Layer (Priority: High)
| ID | Gap | Fix |
|----|-----|-----|
| E1 | `TradeExecutor` only supports market orders (FOK) with no limit-order logic | Add `create_limit_order()` path; default to limit at `ask - 0.001` for better fill pricing |
| E2 | No position sizing — every trade uses `MAX_TRADE_AMOUNT_USD` flat | Compute Kelly-sized `bet_amount = kelly_fraction * available_balance` capped at `MAX_TRADE_AMOUNT_USD` |
| E3 | No stop-loss or trailing-stop logic in `DemoRunner.calculate_live_pnl()` | Add configurable `STOP_LOSS_PCT` (default `5%`) and `TRAILING_STOP_PCT` (default `3%`) applied per open position |
| E4 | `TradeExecutor` crashes silently if `token_id` is `None` | Guard: validate `token_id` before order creation; log and skip |

### Phase 4 — Dashboard & Observability (Priority: Medium)
| ID | Gap | Fix |
|----|-----|-----|
| V1 | `dashboard/app.js` polls `data.json` from disk — no WebSocket, introduces latency | Add a lightweight **Flask-SocketIO** backend; push `data.json` updates via Socket.IO event `trade_update` |
| V2 | Dashboard has no live P&L chart — only a static table | Add **Chart.js** equity curve rendered from `history[]` trades in `data.json` |
| V3 | No Telegram alert on trade closure / take-profit | Hook `TelegramAlerter.send_alert()` into `calculate_live_pnl()` when status flips to `CLOSED` |
| V4 | Dashboard lacks a dark-mode toggle and mobile layout | Extend `styles.css` with media queries + CSS variable toggle (`--theme: dark/light`) |

### Phase 5 — Cloud & Persistence (Priority: Medium)
| ID | Gap | Fix |
|----|-----|-----|
| C1 | All trade logs live only in `dashboard/data.json` (volatile, single-file) | Add **Firebase Realtime Database** writer in `demo_runner.py` via `pyrebase4`; keep local JSON as cache |
| C2 | No model-learning persistence between sessions | Store per-market confidence history in Firebase; seed `BayesianBeliefTracker` from Firebase on startup |
| C3 | No CCXT multi-exchange support for hedging | Add `ccxt_hedger.py`: connects to Binance/Bybit via CCXT; performs spread hedge when arb gap > threshold |

### Phase 6 — Security & DevOps (Priority: Standard)
| ID | Gap | Fix |
|----|-----|-----|
| X1 | `.env` contains live private keys with no rotation mechanism | Add key rotation reminder in startup banner; document vault approach in README |
| X2 | No unit tests exist | Add `pytest` suite: `tests/test_kelly.py`, `tests/test_bayesian.py`, `tests/test_arb.py` |
| X3 | No CI pipeline | Add GitHub Actions workflow: lint (flake8) → unit tests → Docker build on push to `main` |
| X4 | Docker image not defined | Add `Dockerfile` + `docker-compose.yml` for the bot + dashboard + SocketIO server |

---

## 7. Execution Plan — Sprint Sequence

> **Method**: Each sprint targets one phase. Order is dependency-driven: data → signals → execution → viz → cloud → devops.

### ✅ Sprint 0 — Environment Baseline *(already done)*
- [x] `.env` configured with Polymarket, OpenAI, Telegram keys
- [x] Virtual environment (`venv`) created, `requirements.txt` installed
- [x] Demo run (`run_demo.py`) verified end-to-end
- [x] Dashboard (`dashboard/index.html`) rendering `data.json`

### 🔄 Sprint 1 — Real Data Layer `[NEXT]`

**Step 1.1** — Replace simulated history in `data_engine.py`
```python
# Target endpoint: GET https://clob.polymarket.com/prices-history?market={token_id}&interval=1d&fidelity=1
```
- Parse OHLCV response into `history_7d: [{t, c, v}, ...]`
- Log fetch errors; fall back to synthetic on `ConnectionError` only

**Step 1.2** — Add volume + open interest to `DataEngine.get_market_sentiment()`
```python
volume_24h  = data.get("volume24hr", 0)
open_interest = data.get("liquidity", 0)
```

**Step 1.3** — Wire macro news feed
```python
import feedparser
feeds = ["https://feeds.bbci.co.uk/news/world/rss.xml", "https://www3.nhk.or.jp/rss/news/cat0.xml"]
```
- Tag any market whose title matches a breaking-news keyword as `MACRO_RISK=True`

**Verify**: Run `python data_engine.py` standalone; assert `history_7d` contains dicts with `t`, `c`, `v` keys.

---

### 🔄 Sprint 2 — Signal Math Implementation

**Step 2.1** — `kelly_fraction()` utility in `market_analyzer.py`
```python
def kelly_fraction(p: float, b: float) -> float:
    """f* = (p*b - (1-p)) / b  — fractional Kelly"""
    q = 1 - p
    raw = (p * b - q) / b
    return max(0.0, min(raw * 0.5, 1.0))  # Half-Kelly cap
```

**Step 2.2** — `BayesianBeliefTracker` class (new file `bayesian_tracker.py`)
```python
class BayesianBeliefTracker:
    def __init__(self): self.beliefs: dict = {}
    def update(self, market_id, likelihood_yes, prior=0.5):
        prior = self.beliefs.get(market_id, prior)
        posterior = (likelihood_yes * prior) / (likelihood_yes * prior + (1-likelihood_yes)*(1-prior))
        self.beliefs[market_id] = posterior
        return posterior
```

**Step 2.3** — `TimezoneScanner` (new file `timezone_scanner.py`)
- Poll RSS every 5 minutes
- Score each active market against latest headlines using keyword overlap
- Return `timezone_edge_score: 0.0–1.0` injected into the AI prompt

**Verify**: Unit tests in `tests/test_kelly.py`, `tests/test_bayesian.py` — all pass before moving to Sprint 3.

---

### 🔄 Sprint 3 — Execution Hardening

**Step 3.1** — Limit order path in `trade_executor.py`
```python
signed_order = self.client.create_limit_order(LimitOrderArgs(
    token_id=token_id, price=ask - 0.001, size=bet_amount, side=BUY
))
```

**Step 3.2** — Kelly-based position sizing wired from `demo_runner.py`:
```python
bet_amount = kelly_fraction(confidence, 1.0) * self.balance
bet_amount = min(bet_amount, config.MAX_TRADE_AMOUNT_USD)
```

**Step 3.3** — Stop-loss + trailing stop in `calculate_live_pnl()`:
```python
STOP_LOSS_PCT = float(os.getenv("STOP_LOSS_PCT", "5"))
TRAILING_STOP_PCT = float(os.getenv("TRAILING_STOP_PCT", "3"))
```

**Verify**: Simulate 10 demo trades; confirm no trade exceeds `MAX_TRADE_AMOUNT_USD`; confirm stop-loss fires on a simulated 6% drawdown.

---

### 🔄 Sprint 4 — Live Dashboard

**Step 4.1** — Add `server.py` (Flask-SocketIO backend)
```python
from flask import Flask
from flask_socketio import SocketIO
app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")
```
- Watch `data.json` with `watchdog`; emit `trade_update` event on change

**Step 4.2** — Update `dashboard/app.js` to use Socket.IO client instead of polling

**Step 4.3** — Add Chart.js equity curve to `dashboard/index.html`
```html
<canvas id="equityCurve"></canvas>
```

**Step 4.4** — Dark/light mode toggle in `styles.css` using CSS variables

**Verify**: Open dashboard in browser; execute a demo trade; confirm equity chart updates within 1 second without page reload.

---

### 🔄 Sprint 5 — Firebase Persistence

**Step 5.1** — Install `pyrebase4`; add Firebase config to `.env`
**Step 5.2** — Add `firebase_logger.py`; write each trade to `/trades/{session_id}/{trade_id}`
**Step 5.3** — On startup, read last 7 days of trades from Firebase to seed `DemoRunner.trades[]`

**Verify**: Two separate bot runs; second run inherits trade history from first run.

---

### 🔄 Sprint 6 — DevOps & Hardening

**Step 6.1** — Add `Dockerfile` (Python 3.11-slim base, copy bot + dashboard)
**Step 6.2** — Add `docker-compose.yml` (bot service + nginx serving dashboard)
**Step 6.3** — Add `.github/workflows/ci.yml` (flake8 + pytest on push)
**Step 6.4** — Add `tests/` folder with 3 baseline test files

**Verify**: `docker compose up` starts bot; `pytest tests/` passes; GitHub Actions green.

---

### Milestone Summary

| Sprint | Focus | Key Deliverable | Status |
|--------|-------|-----------------|--------|
| 0 | Baseline | Working demo + dashboard | ✅ Done |
| 1 | Real Data | Live OHLCV + macro feed | 🔄 Next |
| 2 | Signal Math | Kelly + Bayesian + TZ Arb | ⬜ Queued |
| 3 | Execution | Limit orders + Kelly sizing + Stop-loss | ⬜ Queued |
| 4 | Dashboard | WebSocket + Chart.js equity curve | ⬜ Queued |
| 5 | Firebase | Cross-session persistence | ⬜ Queued |
| 6 | DevOps | Docker + CI/CD + Tests | ⬜ Queued |
