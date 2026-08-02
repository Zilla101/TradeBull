"""
Phase J — Production shadow market-making daemon.

Always shadow (never posts live orders). Long-running loop:

  market data (WS and/or REST) → LocalOrderBook
  → Avellaneda–Stoikov quotes + inventory clip
  → ExecutionGateway (shadow) cancel/replace
  → optional FillSimulator
  → ShadowStore / daily rollup
  → health JSON for ops + dashboard

Multi-market: up to SHADOW_MM_MAX_MARKETS token ids.

Usage:
  from shadow_mm_daemon import ShadowMMDaemon
  ShadowMMDaemon().run()
"""

from __future__ import annotations

import json
import logging
import os
import signal
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from config import config
from dead_man_switch import DeadManSwitch
from execution_gateway import ExecutionGateway
from fill_simulator import FillSimulator
from inventory_manager import InventoryManager, wire_quote_with_inventory
from local_order_book import LocalOrderBook, OrderBookRegistry
from quote_engine import QuoteEngine
from shadow_store import LatencySample, get_shadow_store

logger = logging.getLogger("tradebull.shadow_mm")


@dataclass
class MarketSpec:
    token_id: str
    market_id: str
    label: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "token_id": self.token_id,
            "market_id": self.market_id,
            "label": self.label or self.market_id,
        }


@dataclass
class DaemonStats:
    started_at: float = field(default_factory=time.time)
    cycles: int = 0
    quotes: int = 0
    fills_sim: int = 0
    book_fetches: int = 0
    book_failures: int = 0
    rest_resyncs: int = 0
    ws_connected: bool = False
    last_cycle_at: float = 0.0
    last_error: str = ""
    per_market: Dict[str, dict] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "started_at": self.started_at,
            "uptime_s": time.time() - self.started_at,
            "cycles": self.cycles,
            "quotes": self.quotes,
            "fills_sim": self.fills_sim,
            "book_fetches": self.book_fetches,
            "book_failures": self.book_failures,
            "rest_resyncs": self.rest_resyncs,
            "ws_connected": self.ws_connected,
            "last_cycle_at": self.last_cycle_at,
            "last_error": self.last_error,
            "per_market": self.per_market,
            "mode": "shadow",
            "label": "simulated_execution",
        }


def parse_market_universe(
    token_ids: Optional[List[str]] = None,
    market_ids: Optional[List[str]] = None,
    max_markets: Optional[int] = None,
) -> List[MarketSpec]:
    tokens = list(token_ids if token_ids is not None else config.SHADOW_MM_TOKEN_IDS)
    mids = list(market_ids if market_ids is not None else config.SHADOW_MM_MARKET_IDS)
    cap = int(max_markets if max_markets is not None else config.SHADOW_MM_MAX_MARKETS)

    if not tokens and config.SHADOW_MM_ALLOW_SYNTHETIC:
        tokens = ["synthetic-yes-1", "synthetic-yes-2"]
        if not mids:
            mids = ["shadow-demo-1", "shadow-demo-2"]

    specs: List[MarketSpec] = []
    for i, tok in enumerate(tokens[: max(0, cap)]):
        mid = mids[i] if i < len(mids) else f"shadow-mm-{i}"
        specs.append(MarketSpec(token_id=str(tok), market_id=str(mid), label=str(mid)))
    return specs


class ShadowMMDaemon:
    """
    24/7-capable shadow quoter. Never sets gateway mode to live.
    """

    def __init__(
        self,
        *,
        markets: Optional[List[MarketSpec]] = None,
        quote_interval_s: Optional[float] = None,
        use_ws: Optional[bool] = None,
        rest_fallback: Optional[bool] = None,
        sim_fills: Optional[bool] = None,
        max_cycles: Optional[int] = None,
        store: Any = None,
        rest_client: Any = None,
        registry: Optional[OrderBookRegistry] = None,
    ):
        self.markets = markets if markets is not None else parse_market_universe()
        self.quote_interval_s = float(
            quote_interval_s
            if quote_interval_s is not None
            else config.SHADOW_MM_QUOTE_INTERVAL_S
        )
        self.use_ws = config.SHADOW_MM_USE_WS if use_ws is None else bool(use_ws)
        self.rest_fallback = (
            config.SHADOW_MM_REST_FALLBACK if rest_fallback is None else bool(rest_fallback)
        )
        self.sim_fills = config.SHADOW_MM_SIM_FILLS if sim_fills is None else bool(sim_fills)
        self.max_cycles = (
            config.SHADOW_MM_MAX_CYCLES if max_cycles is None else int(max_cycles)
        )

        self.store = store or get_shadow_store()
        self.registry = registry or OrderBookRegistry()
        self.stats = DaemonStats()
        self._stop = threading.Event()
        self._lock = threading.RLock()

        # Optional public REST client (no auth required for books)
        self.rest_client = rest_client
        if self.rest_client is None:
            try:
                from clob_v2_client import create_clob_client

                # Prefer unauthenticated read client; fall back to authed if needed
                self.rest_client = create_clob_client(require_auth=False)
                if self.rest_client is None:
                    self.rest_client = create_clob_client(require_auth=True)
            except Exception as exc:
                logger.warning("REST client unavailable: %s", exc)
                self.rest_client = None

        self.gateway = ExecutionGateway(
            mode="shadow",
            client=None,  # never live
            shadow_store=self.store,
            max_batch=min(15, config.EXEC_MAX_BATCH_SIZE),
        )
        self.dead_man = DeadManSwitch(self.gateway, cooldown_s=0)
        self.inventory = InventoryManager(
            equity_usd=config.ACCOUNT_EQUITY_ESTIMATE_USD,
            shadow_store=self.store,
            mode="shadow",
        )
        self.engine = QuoteEngine(
            quote_size=min(config.AS_QUOTE_SIZE, config.SHADOW_MM_MAX_QUOTE_SIZE),
        )
        # Phase K: prefer calibrated fill model when fill_calibration.json exists
        try:
            self.fill_sim = FillSimulator.from_calibration(seed=None)
            logger.info(
                "FillSimulator source=%s flow=%.3f queue=%.3f",
                getattr(self.fill_sim, "calibration_source", "?"),
                self.fill_sim.maker_flow_frac,
                self.fill_sim.queue_ahead_frac,
            )
        except Exception:
            self.fill_sim = FillSimulator(seed=None)

        self._ws = None
        for m in self.markets:
            self.registry.get_or_create(m.token_id, market_id=m.market_id)
            self.inventory.ensure_market(m.market_id, yes_token_id=m.token_id)
            self.stats.per_market[m.market_id] = {
                "token_id": m.token_id,
                "cycles": 0,
                "quotes": 0,
                "last_mid": None,
                "last_spread": None,
                "errors": 0,
            }

        signal.signal(signal.SIGINT, self._on_signal)
        try:
            signal.signal(signal.SIGTERM, self._on_signal)
        except Exception:
            pass

    def _on_signal(self, *_args) -> None:
        logger.warning("Shutdown signal — stopping shadow MM daemon")
        self.request_stop()

    def request_stop(self) -> None:
        self._stop.set()
        if self._ws is not None:
            try:
                self._ws.request_stop()
            except Exception:
                pass

    # ── market data ──────────────────────────────────────────────────────

    def _start_ws(self) -> None:
        if not self.use_ws:
            return
        try:
            from market_ws import MarketWSClient, WEBSOCKETS_AVAILABLE

            if not WEBSOCKETS_AVAILABLE:
                logger.warning("websockets not installed — WS disabled")
                self.use_ws = False
                return

            tokens = [m.token_id for m in self.markets if not str(m.token_id).startswith("synthetic")]
            if not tokens:
                logger.info("No real tokens for WS subscribe — REST/synthetic only")
                return

            self._ws = MarketWSClient(
                self.registry,
                token_ids=tokens,
                rest_client=self.rest_client,
                shadow_store=self.store,
                log_snapshots=True,
                stale_book_ms=config.SHADOW_MM_STALE_BOOK_MS,
                heartbeat_timeout_s=config.DEAD_MAN_HEARTBEAT_TIMEOUT_S,
            )
            self.dead_man.wire_market_ws(self._ws)
            self._ws.start_background()
            logger.info("Market WS started for %d token(s)", len(tokens))
        except Exception as exc:
            logger.warning("WS start failed: %s — continuing with REST/synthetic", exc)
            self.use_ws = False
            self._ws = None

    def _fetch_book(self, market: MarketSpec) -> Optional[LocalOrderBook]:
        tid = market.token_id
        book = self.registry.get_or_create(tid, market_id=market.market_id)

        # Prefer fresh registry book (WS)
        if book.is_fresh(config.SHADOW_MM_STALE_BOOK_MS) and book.top().mid is not None:
            return book

        # REST resync
        if self.rest_fallback and self.rest_client is not None and not tid.startswith("synthetic"):
            try:
                summary = self.rest_client.get_order_book(str(tid))
                book.load_clob_summary(summary)
                self.stats.rest_resyncs += 1
                self.stats.book_fetches += 1
                return book
            except Exception as exc:
                self.stats.book_failures += 1
                logger.debug("REST book fail %s: %s", tid[:12], exc)

        # Synthetic for demo / offline
        if config.SHADOW_MM_ALLOW_SYNTHETIC and (
            tid.startswith("synthetic") or book.top().mid is None
        ):
            # gentle random walk around 0.45–0.55 using cycle entropy
            import random

            rng = random.Random(int(time.time()) ^ hash(tid) & 0xFFFFFFFF)
            mid = 0.45 + rng.random() * 0.10
            half = 0.01 + rng.random() * 0.02
            book.apply_snapshot(
                [[round(mid - half, 2), 80 + rng.randint(0, 40)], [round(mid - half - 0.01, 2), 40]],
                [[round(mid + half, 2), 70 + rng.randint(0, 40)], [round(mid + half + 0.01, 2), 35]],
                sequence=int(time.time()) % 1_000_000,
                last_trade_px=round(mid, 3),
            )
            self.stats.book_fetches += 1
            return book

        self.stats.book_failures += 1
        return None

    # ── sizing ───────────────────────────────────────────────────────────

    def _cap_sizes(self, bid: float, ask: float, size_bid: float, size_ask: float) -> Tuple[float, float]:
        max_sh = config.SHADOW_MM_MAX_QUOTE_SIZE
        max_n = config.SHADOW_MM_MAX_ORDER_NOTIONAL_USD

        def cap(sz: float, px: float) -> float:
            if sz <= 0 or px <= 0:
                return 0.0
            s = min(sz, max_sh)
            s = min(s, max_n / px)
            return max(0.0, s)

        return cap(size_bid, bid), cap(size_ask, ask)

    # ── quote cycle ──────────────────────────────────────────────────────

    def quote_market(self, market: MarketSpec) -> Dict[str, Any]:
        if self.dead_man.is_tripped():
            return {"skipped": True, "reason": "dead_man", "market_id": market.market_id}

        # Cap open orders per token
        open_for_token = [
            o for o in self.gateway.open_orders() if o.token_id == market.token_id
        ]
        if len(open_for_token) > config.SHADOW_MM_MAX_OPEN_ORDERS_PER_TOKEN:
            self.gateway.submit(
                [
                    __import__("execution_gateway", fromlist=["OrderAction"]).OrderAction.cancel(
                        o.order_id, client_tag="shadow_mm_open_cap"
                    )
                    for o in open_for_token
                ],
                allow_when_halted=True,
            )

        book = self._fetch_book(market)
        if book is None or book.top().mid is None:
            self.stats.per_market[market.market_id]["errors"] += 1
            return {"skipped": True, "reason": "no_book", "market_id": market.market_id}

        top = book.top()
        self.inventory.set_marks(market.market_id, mark_yes=top.mid)
        self.dead_man.touch_heartbeat()

        t0 = time.time()
        quote = wire_quote_with_inventory(
            self.engine,
            self.inventory,
            book,
            market.market_id,
            equity_usd=config.ACCOUNT_EQUITY_ESTIMATE_USD,
            time_to_resolution_hours=config.AS_HORIZON_HOURS,
        )
        if quote is None:
            return {"skipped": True, "reason": "no_quote", "market_id": market.market_id}

        sb, sa = self._cap_sizes(quote.bid, quote.ask, quote.size_bid, quote.size_ask)
        quote.size_bid, quote.size_ask = sb, sa
        if sb <= 0 and sa <= 0:
            return {"skipped": True, "reason": "zero_size", "market_id": market.market_id}

        batch = self.gateway.replace_two_sided(
            token_id=market.token_id,
            bid=quote.bid,
            ask=quote.ask,
            size_bid=sb,
            size_ask=sa,
            market_id=market.market_id,
            cancel_existing=True,
            post_only=True,
            meta={"shadow_mm": True, "quote": quote.as_dict()},
        )
        latency_ms = (time.time() - t0) * 1000
        self.stats.quotes += 1
        pm = self.stats.per_market[market.market_id]
        pm["cycles"] += 1
        pm["quotes"] += 1
        pm["last_mid"] = top.mid
        pm["last_spread"] = top.spread

        fill_info: Dict[str, Any] = {}
        if self.sim_fills:
            try:
                force = max(10.0, (top.ask_depth or 50) * 0.2)
                for side, price, size in (
                    ("BUY", quote.bid, sb),
                    ("SELL", quote.ask, sa),
                ):
                    if size <= 0:
                        continue
                    # Match gateway order for this side if present
                    order_uid = None
                    for r in batch.results:
                        if r.action.side == side and r.order_id:
                            order_uid = r.order_id
                            break
                    if not order_uid:
                        order_uid = self.store.insert_shadow_order(
                            token_id=market.token_id,
                            market_id=market.market_id,
                            side=side,
                            price=price,
                            size=size,
                            notional_usd=price * size,
                            status="shadow_open",
                            strategy="shadow_mm",
                            order_type="LIMIT",
                        )
                    fill = self.fill_sim.simulate_maker_order(
                        book,
                        side=side,
                        price=price,
                        size=size,
                        force_aggressor_size=force,
                    )
                    fill_uid = self.fill_sim.persist_fill(
                        self.store,
                        order_uid=order_uid,
                        token_id=market.token_id,
                        market_id=market.market_id,
                        fill=fill,
                    )
                    fill_info[side] = {
                        "fill_uid": fill_uid,
                        "filled": fill.filled,
                        "fill_size": fill.fill_size,
                        "fill_price": fill.fill_price,
                        "reason": fill.reason,
                    }
                    if fill.filled and fill.fill_size > 0:
                        self.stats.fills_sim += 1
                        self.inventory.apply_fill(
                            market.market_id,
                            outcome="YES",
                            side=side,
                            qty=float(fill.fill_size),
                            price=float(fill.fill_price),
                            token_id=market.token_id,
                            fee_usd=float(fill.fee_usd or 0),
                            rebate_usd=float(fill.rebate_usd or 0),
                        )
                        # Rough execution-aware pnl stub for gates/dashboard
                        slip_cost = 0.0
                        if fill.slip_bps:
                            slip_cost = abs(fill.slip_bps) / 10_000.0 * fill.notional_usd
                        self.store.insert_pnl(
                            market_id=market.market_id,
                            theoretical_pnl=0.0,
                            realized_pnl=0.0,
                            fees_usd=fill.fee_usd,
                            rebates_usd=fill.rebate_usd,
                            slippage_cost_usd=slip_cost,
                            note=f"shadow_mm {side} fill",
                        )
            except Exception as exc:
                logger.debug("sim fill failed: %s", exc)

        try:
            self.store.insert_latency_event(
                stage="shadow_mm_cycle",
                market_id=market.market_id,
                token_id=market.token_id,
                sample=LatencySample(
                    t_md_rx_ms=0,
                    t_process_ms=2,
                    t_decision_ms=5,
                    t_submit_ms=latency_ms,
                ),
                meta={"mid": top.mid, "spread": top.spread},
            )
            self.store.insert_market_snapshot(
                token_id=market.token_id,
                market_id=market.market_id,
                best_bid=top.best_bid,
                best_ask=top.best_ask,
                mid=top.mid,
                spread=top.spread,
                bid_depth=top.bid_depth,
                ask_depth=top.ask_depth,
                imbalance=top.imbalance,
                source="shadow_mm",
            )
        except Exception:
            pass

        return {
            "market_id": market.market_id,
            "token_id": market.token_id[:16],
            "mid": top.mid,
            "bid": quote.bid,
            "ask": quote.ask,
            "size_bid": sb,
            "size_ask": sa,
            "batch_ok": batch.ok,
            "latency_ms": latency_ms,
            "fills": fill_info,
        }

    def run_cycle(self) -> List[Dict[str, Any]]:
        """One full pass over all markets."""
        if self._ws is not None:
            self.stats.ws_connected = bool(getattr(self._ws, "connected", False))

        results = []
        for market in self.markets:
            if self._stop.is_set():
                break
            try:
                results.append(self.quote_market(market))
            except Exception as exc:
                self.stats.last_error = str(exc)
                self.stats.per_market[market.market_id]["errors"] += 1
                logger.exception("quote_market error %s: %s", market.market_id, exc)
                results.append(
                    {"market_id": market.market_id, "error": str(exc), "skipped": True}
                )

        self.stats.cycles += 1
        self.stats.last_cycle_at = time.time()

        if (
            config.SHADOW_MM_ROLLUP_EVERY_N > 0
            and self.stats.cycles % config.SHADOW_MM_ROLLUP_EVERY_N == 0
        ):
            try:
                summary = self.store.rollup_daily()
                logger.info(
                    "Daily rollup cycle=%s net_pnl=%s fill_rate=%s",
                    self.stats.cycles,
                    summary.get("net_pnl"),
                    summary.get("fill_rate"),
                )
            except Exception as exc:
                logger.warning("rollup failed: %s", exc)

        self._write_health()
        return results

    def _write_health(self) -> None:
        path = config.SHADOW_MM_HEALTH_PATH
        try:
            parent = os.path.dirname(os.path.abspath(path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            payload = {
                "ts": time.time(),
                "stats": self.stats.as_dict(),
                "markets": [m.as_dict() for m in self.markets],
                "dead_man": self.dead_man.state.as_dict(),
                "gateway_open_orders": len(self.gateway.open_orders()),
                "inventory": self.inventory.summary(),
                "disclaimer": "Shadow MM — simulated execution only. No live orders.",
            }
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, default=str)
        except Exception as exc:
            logger.debug("health write failed: %s", exc)

    def run(self) -> DaemonStats:
        logger.info(
            "Shadow MM daemon start markets=%d interval=%.1fs ws=%s max_cycles=%s",
            len(self.markets),
            self.quote_interval_s,
            self.use_ws,
            self.max_cycles or "∞",
        )
        if not self.markets:
            logger.error("No markets configured — set SHADOW_MM_TOKEN_IDS or enable synthetic")
            return self.stats

        self._start_ws()
        last_status = 0.0

        try:
            while not self._stop.is_set():
                if self.max_cycles > 0 and self.stats.cycles >= self.max_cycles:
                    logger.info("Reached max_cycles=%s — stopping", self.max_cycles)
                    break

                results = self.run_cycle()
                n_ok = sum(1 for r in results if not r.get("skipped") and not r.get("error"))
                logger.info(
                    "cycle=%s ok_markets=%s/%s quotes=%s fills_sim=%s",
                    self.stats.cycles,
                    n_ok,
                    len(self.markets),
                    self.stats.quotes,
                    self.stats.fills_sim,
                )

                now = time.time()
                if now - last_status >= config.SHADOW_MM_STATUS_EVERY_S:
                    last_status = now
                    logger.info("status %s", json.dumps(self.stats.as_dict(), default=str)[:500])

                if self.max_cycles > 0 and self.stats.cycles >= self.max_cycles:
                    break
                # Sleep in slices so stop is responsive
                end = time.time() + max(0.5, self.quote_interval_s)
                while time.time() < end and not self._stop.is_set():
                    time.sleep(0.25)
        finally:
            self._shutdown()

        return self.stats

    def _shutdown(self) -> None:
        logger.info("Shadow MM shutdown — cancel shadow orders + final rollup")
        try:
            self.gateway.cancel_all(reason="shadow_mm_shutdown")
        except Exception:
            pass
        if self._ws is not None:
            try:
                self._ws.stop_background(timeout=3)
            except Exception:
                pass
        try:
            self.store.rollup_daily()
        except Exception:
            pass
        self._write_health()
        logger.info("Final stats: %s", self.stats.as_dict())
