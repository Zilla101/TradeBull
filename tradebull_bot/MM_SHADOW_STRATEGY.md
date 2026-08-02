# TradeBull Market-Making & Shadow Evaluation Strategy

**Status:** Phases A–K complete (… + **fill calibration + gate tuning**)  
**Default execution mode:** `BOT_EXECUTION_MODE=shadow` / shadow MM **always simulated**  
**CLOB generation:** **V2** (`py-clob-client-v2`) on `https://clob.polymarket.com`  
**Collateral:** pUSD (post April 28, 2026 cutover)

---

## 1. Purpose

Upgrade TradeBull from a 30s Gamma-poll → market-order bot into a microstructure-aware stack:

1. Stream market data over WebSocket and keep a local order book.
2. Quote as a **maker** with inventory-aware spreads (Avellaneda–Stoikov on log-odds).
3. Manage YES/NO inventory and CTF `mergePositions` for capital efficiency.
4. **Shadow-trade first** into SQLite under realistic execution assumptions.
5. Deploy capital only after execution-aware metrics clear operator-defined gates.

Shadow evaluation is an **approximation**, not a guarantee of live PnL. Queue priority, hidden toxic flow, and regime shifts cannot be fully simulated.

---

## 2. CLOB V2 baseline (done — Phase A)

| Item | TradeBull |
|------|-----------|
| SDK | `py-clob-client-v2==1.1.0` |
| Factory | `clob_v2_client.py` |
| Host | `CLOB_HOST` (default `https://clob.polymarket.com`) |
| Chain | `CLOB_CHAIN_ID` (137 Polygon) |
| Creds | L2 `ApiCreds` + L1 private key |
| Builder | optional `CLOB_BUILDER_CODE` |
| Modes | `shadow` (default) / `manual` / `live` |

Legacy `py-clob-client` (V1) **does not work** against production after the V2 cutover.

Official migration: [docs.polymarket.com/v2-migration](https://docs.polymarket.com/v2-migration)

---

## 3. Research pillars

### 3.1 WebSocket stream optimizations

| Practice | Implementation target |
|----------|----------------------|
| Use `/ws/market` events to drive updates | `market_ws.py` → `LocalOrderBook` |
| Maintain local L2 book in memory | `local_order_book.py` |
| Batch order actions (≤15 per request) | future `execution_gateway.py` via `post_orders` |
| Heartbeat / keepalive | WS watchdog + `post_heartbeat` for live sessions |
| Sequence gaps → REST resync | `MarketWSClient.resync_token()` |
| Dead man's switch | `on_dead_man` → cancel-all / halt quoting |
| Avoid sync-heavy work on the socket thread | strategy offloaded (later workers) |

**Pitfalls to avoid:** per-tick REST spam in volatility, ignoring sequence numbers, quoting on stale connections.

### 3.2 Maker rebates & dynamic spreads

- Polymarket redistributes a daily fee pool (research note: ~15–25%) by **time-weighted depth**.
- Adapt **Avellaneda–Stoikov**: map binary prices \(p \in (0,1)\) to log-odds  
  \(x = \log(p / (1-p))\) before reservation-price math; map quotes back to price space.
- **Inventory skew:** shift quote center to reduce risk when long/short YES or NO.
- Widen near extremes (\(p \approx 0.10\) or \(0.90\)), high toxic flow, and short time-to-resolution.

**Pitfalls:** symmetric spreads at extremes, chasing rebate markets with toxic flow, ignoring TTR.

### 3.3 Inventory risk & auto-hedging

- When YES + NO prices sum under ~$1 with two-leg capability, lock complementary value.
- Call CTF **`mergePositions`** to burn opposing shares and release **pUSD**.
- Hard cap e.g. **5% of capital per market** (`MAX_TRADE_FRACTION_OF_EQUITY`).
- Prefer time-weighted limit chase over panic market liquidations; account for gas.

---

## 4. Shadow evaluation (done — Phase B core)

### 4.1 SQLite tables

Implemented in `shadow_store.py` (default path: `data/shadow_trading.db`):

| Table | Role |
|-------|------|
| `market_snapshots` | Top-of-book, depth, imbalance, sequence, source |
| `shadow_orders` | Desired/posted quotes, status, queue estimate |
| `shadow_fills` | Simulated fills, slip, partials, adverse bps |
| `latency_events` | md_rx → process → decision → submit |
| `positions` | Per-market YES/NO inventory |
| `pnl` | Theoretical vs execution-aware components |
| `daily_statistics` | Rollup risk/execution metrics |

Helpers: `metrics.py` (Sharpe, drawdown, win rate, profit factor, slip bps, adverse selection).

### 4.2 Metrics to track

**Execution**

- Slippage & fill probability (depth, fill time, partials)
- Latency: mean / p50 / p95 / p99
- Avg spread captured, cancel rate, quote lifetime
- Adverse selection (mid move after fill)

**PnL**

- Theoretical vs realized vs execution-aware  
  (rebates − fees − slip − missed fills − inventory cost)

**Risk**

- Max drawdown, volatility, Sharpe, win rate, profit factor

**Market**

- Book imbalance, bid–ask spread, volatility, volume, depth by level

### 4.3 Dashboard visualizations (queued)

- PnL curve, fill-rate trends, latency histogram, slippage distribution  
- Drawdown chart, win/loss, exposure, spread capture, fill-probability heatmaps  

Label all views **“simulated execution”**.

---

## 5. Module map

```
clob_v2_client.py     CLOB V2 factory + market/limit helpers
config.py             CLOB_*, BOT_EXECUTION_MODE, SHADOW_DB_PATH, AS_*, FILL_*
trade_executor.py     Risk guards; shadow/live/manual; shadow_store hook
shadow_store.py       SQLite schema + writers + session rollup
metrics.py            Pure metric functions
local_order_book.py   In-memory L2 book + registry
market_ws.py          WS skeleton, heartbeat, resync, dead-man
quote_engine.py       Log-odds Avellaneda–Stoikov + inventory skew + wideners
fill_simulator.py     Depth-aware maker/taker shadow fills
execution_gateway.py  Batch place/cancel ≤15; shadow/live/manual; open-order registry
dead_man_switch.py    Trip → halt quoting + cancel_all; WS/heartbeat wiring
inventory_manager.py  YES/NO ledger, limits, CTF merge, overnight flatten plans
shadow_api.py         Read-only SQLite aggregations for charts
seed_shadow_demo.py   Synthetic shadow data for UI demos
dashboard_server.py   Flask `/api/shadow/*` + static UI
dashboard/shadow_charts.js  Chart.js PnL / DD / latency / fills / exposure
shadow_gates.py       Shadow metric gate evaluation
canary_runner.py      Dry-run / armed live canary with hard caps
shadow_mm_daemon.py   Production multi-market shadow loop (WS/REST → quote → sim)
run_shadow_mm.py      CLI entry for Phase J daemon
fill_calibration.py   Fit fill-sim params from paper SQLite
gate_tuner.py         Suggest gate thresholds + .env snippet
calibrate.py          Phase K CLI
MM_SHADOW_STRATEGY.md This document
```

---

## 6. Build phases

| Phase | Scope | Status |
|-------|--------|--------|
| **A** | CLOB V2 client + config | ✅ Done |
| **B** | SQLite shadow schema + metrics + basic logging | ✅ Done |
| **C** | Local order book + WS skeleton | ✅ Done |
| **D** | This design doc | ✅ Done |
| **E** | Fill simulator + quote engine (AS + skew) | ✅ Done |
| **F** | Batch gateway + dead-man cancel-all | ✅ Done |
| **G** | CTF inventory merge + limits | ✅ Done |
| **H** | Dashboard charts from SQLite | ✅ Done |
| **I** | Tiny live canary (strict caps) | ✅ Done |
| **J** | Production shadow daemon (24/7 multi-market) | ✅ Done |
| **K** | Calibrated fill sim + gate tuning from paper | ✅ Done |

### Phase K details

Fit execution model + gates from shadow logs (not vibes):

```bash
# After shadow_mm or seed has written SQLite
python calibrate.py
python calibrate.py --show
python calibrate.py --score
python calibrate.py --check-gates
```

Outputs:
- `data/fill_calibration.json` — latency, flow/queue, adverse, fees
- `data/gate_tuning.json` — suggested `GATE_*` + env snippet

`FillSimulator.from_calibration()` / daemon auto-load when `FILL_USE_CALIBRATION=true`.

**Still not live proof.** Calibration matches *your paper process*; live queue priority differs.

### Phase J details

Long-running **shadow-only** process:

```
WS and/or REST book → LocalOrderBook → AS quote + inventory
  → ExecutionGateway (shadow cancel/replace)
  → FillSimulator → SQLite → health JSON + daily rollup
```

```bash
# Demo / offline (synthetic books)
python run_shadow_mm.py --max-cycles 10 --no-ws

# Real tokens (REST; enable WS if available)
python run_shadow_mm.py --token <YES_TOKEN_ID> --interval 15

# Forever (Ctrl+C stops; cancel_all + rollup on exit)
python run_shadow_mm.py --token <T1> --token <T2>

# Health snapshot
python run_shadow_mm.py --status
```

Env: `SHADOW_MM_TOKEN_IDS`, `SHADOW_MM_QUOTE_INTERVAL_S`, `SHADOW_MM_USE_WS`,  
`SHADOW_MM_HEALTH_PATH`, `SHADOW_MM_MAX_CYCLES` (0=∞).

**Never posts live.** Pair with dashboard Shadow MM tab for charts.

### Phase I details

**Default = dry-run.** Live posts require every arm bit:

| Requirement | Value |
|-------------|--------|
| Env | `CANARY_ENABLED=true` |
| Env | `CANARY_ARM=ARMED` |
| CLI | `python canary_runner.py --live` |
| Creds | private key + Polymarket L2 API |
| Tokens | `CANARY_TOKEN_IDS=...` |
| Gates | shadow gates PASS (override **blocks live**) |

**Hard caps:** session notional (default $25), order notional ($5), quote size, open orders, cycles, session minutes, session loss halt, post-only, dead-man cancel_all.

```bash
# 1) Gates only
python canary_runner.py --check-gates

# 2) Dry-run (safe; synthetic book if no token)
python canary_runner.py --cycles 5

# 3) Live (only when fully armed)
# CANARY_ENABLED=true CANARY_ARM=ARMED CANARY_TOKEN_IDS=0x... \
python canary_runner.py --live --cycles 5
```

### Phase H details

| Chart / view | Source |
|--------------|--------|
| PnL curve (theo vs net) | `pnl` table |
| Drawdown | cumulative net equity |
| Fill rate trend | `shadow_orders` status rollup |
| Latency histogram | `latency_events.total_ms` |
| Slippage distribution | `shadow_fills.slip_bps` |
| Win/loss | `pnl.net_pnl` signs |
| Exposure by market | `positions` |
| Fill probability heatmap | prior model (refine later) |
| Fills + positions tables | recent rows |

```bash
# Seed demo data
python seed_shadow_demo.py --reset

# Start dashboard (port 8001)
python dashboard_server.py
# Open http://127.0.0.1:8001 → sidebar "Shadow MM"
```

API: `GET /api/shadow/bundle` (and granular `/api/shadow/pnl`, `/latency`, …).  
UI banner always says **SIMULATED EXECUTION**.

### Phase G details

| API | Role |
|-----|------|
| `apply_fill(outcome, side, qty, price)` | Update YES/NO qty + avg; optional auto-merge |
| `check_order` / `clip_quote_sizes` | 5% equity, max shares, max net, overnight |
| `merge_complementary` | Burn min(YES,NO); shadow or live `mergePositions` |
| `build_flatten_plans` / `execute_flatten_shadow` | Unhedged residual sells |
| `wire_quote_with_inventory` | AS quote + inventory size clip |
| `inventory_for_quote` | Net YES for AS skew |

```python
from inventory_manager import InventoryManager, wire_quote_with_inventory
from quote_engine import QuoteEngine
from local_order_book import LocalOrderBook

inv = InventoryManager(equity_usd=1000, mode="shadow")
inv.ensure_market("m1", yes_token_id="Y", no_token_id="N", condition_id="0x...")
inv.apply_fill("m1", outcome="YES", side="BUY", qty=10, price=0.40)
inv.apply_fill("m1", outcome="NO", side="BUY", qty=10, price=0.55)
print(inv.merge_complementary("m1").as_dict())  # releases ~$10 face, keeps PnL
print(inv.summary())
```

**Live merge requires:** `WEB3_*`, `CTF_COLLATERAL_TOKEN` (pUSD), `condition_id`, `CTF_ADDRESS`.  
Without collateral address, merge stays **shadow** (ledger only).

### Phase F details

| Module | Role |
|--------|------|
| `execution_gateway.py` | `OrderAction` PLACE/CANCEL/CANCEL_ALL; chunks of ≤15; open-order map |
| `dead_man_switch.py` | Trip → `set_quoting_halted` + `cancel_all`; cooldown/reset; WS callbacks |

```python
from execution_gateway import ExecutionGateway, OrderAction
from dead_man_switch import DeadManSwitch
from shadow_store import get_shadow_store

gw = ExecutionGateway(mode="shadow", shadow_store=get_shadow_store())
dms = DeadManSwitch(gw, cooldown_s=60)

# Batch places (auto-split if >15)
actions = [OrderAction.place_limit("tok", "BUY", 0.44, 10) for _ in range(20)]
print(gw.submit(actions).as_dict())

# Replace quotes
print(gw.replace_two_sided(token_id="tok", bid=0.43, ask=0.47, size_bid=10, size_ask=10).as_dict())

# Dead-man
dms.trip("heartbeat_timeout")   # cancels all + blocks new places
dms.reset("operator_ok")        # resume
```

**Live:** `BOT_EXECUTION_MODE=live` + authenticated V2 client → `create_order` + `post_orders` / `cancel_orders` / `cancel_all`.  
**Rule:** dead-man **always** allowed to cancel even while halted.

### Phase E details

| Module | Role |
|--------|------|
| `quote_engine.py` | Logit AS reservation + half-spread; inventory skew; extreme/toxic/TTR widen; tick round |
| `fill_simulator.py` | Book walk (taker/FOK); maker queue+flow; latency sample; adverse bps; fee/rebate |
| `post_quotes_to_shadow()` | Writes bid/ask shadow orders, optional fills, latency, pnl stubs |

**AS (log-odds):** \(x=\mathrm{logit}(p)\), reservation \(r=s-q\gamma\sigma^2\tau-\frac1\gamma\ln(1+\gamma/k)\),  
spread \(\delta=\gamma\sigma^2\tau+\frac2\gamma\ln(1+\gamma/k)\), map back with \(\mathrm{sigmoid}\).

**Fill model honesty:** queue is a fraction of size-at-price; aggressor flow defaults to  
`opposite_depth * FILL_MAKER_FLOW_FRAC`. Not live priority.

---

## 7. Operating rules

1. **Default is shadow.** Live requires `BOT_EXECUTION_MODE=live` and working V2 auth.
2. **No capital** until shadow shows positive *execution-aware* PnL under stress assumptions the operator accepts.
3. **Dead man > alpha.** Stale book or lost heartbeat → stop quoting / cancel.
4. **Sequence discipline.** Gap ⇒ REST snapshot; never invent book state.
5. **Honest labels.** Shadow is validation, not proof.

### Suggested shadow exit gates (operator-tunable)

| Gate | Example threshold |
|------|-------------------|
| Net execution-aware PnL | > 0 over ≥ N shadow days |
| Fill rate (maker) | within band for target markets |
| Adverse selection bps | below toxic threshold |
| Max drawdown | under session halt pct |
| Latency p99 | under `MAX_MARKET_LATENCY_MS` budget |

---

## 8. Configuration reference

```env
# CLOB V2
CLOB_HOST=https://clob.polymarket.com
CLOB_CHAIN_ID=137
CLOB_WS_URL=wss://ws-subscriptions-clob.polymarket.com/ws/market
CLOB_COLLATERAL=pUSD
CLOB_BUILDER_CODE=
CLOB_SIGNATURE_TYPE=
CLOB_FUNDER_ADDRESS=
CLOB_DEFAULT_TICK_SIZE=0.01

# Mode: shadow | manual | live
BOT_EXECUTION_MODE=shadow
SHADOW_DB_PATH=./data/shadow_trading.db

# Existing risk knobs still apply
MAX_TRADE_FRACTION_OF_EQUITY=0.05
DAILY_LOSS_LIMIT_PCT=10
SESSION_DRAWDOWN_HALT_PCT=15
MAX_TRADES_PER_HOUR=12
ABSOLUTE_MAX_SINGLE_TRADE_USD=200
```

---

## 9. How to smoke-test foundations

```bash
cd tradebull_bot
.\venv\Scripts\python.exe debug_deps.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```

Shadow store only:

```python
from shadow_store import get_shadow_store, LatencySample
s = get_shadow_store()
s.insert_market_snapshot(token_id="demo", best_bid=0.44, best_ask=0.46, bid_depth=10, ask_depth=10)
print(s.rollup_daily())
```

Local book:

```python
from local_order_book import LocalOrderBook
b = LocalOrderBook("tok")
b.apply_snapshot([[0.4, 5]], [[0.42, 5]], sequence=1)
print(b.top())
```

---

## 10. Relation to legacy ALGO_STRATEGY.md

Existing Kelly / Bayesian / timezone / regime filters remain a **signal & filter layer**.  
This document is the **microstructure & shadow-execution layer**.  
They combine as:

> filters decide *whether / how hard to quote* → AS engine decides *where to quote* → shadow/live gateway executes → SQLite scores truth under friction.

---

### Phase E quick demo

```python
from local_order_book import LocalOrderBook
from quote_engine import QuoteEngine, post_quotes_to_shadow
from fill_simulator import FillSimulator
from shadow_store import get_shadow_store

book = LocalOrderBook("tok")
book.apply_snapshot([[0.44, 100], [0.43, 50]], [[0.46, 90], [0.47, 40]], sequence=1)

engine = QuoteEngine()
quote = engine.compute_from_book(book, inventory=25, time_to_resolution_hours=12)
print(quote.as_dict())

store = get_shadow_store()
print(post_quotes_to_shadow(store, quote, token_id="tok", book=book, force_aggressor_size=80))
print(store.rollup_daily())
```

*Last updated: Phase A–K complete (fill calibration + gate tuning).*
