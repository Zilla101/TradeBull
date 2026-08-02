"""
Polymarket CLOB market WebSocket skeleton.

- Subscribes to /ws/market style feeds
- Maintains LocalOrderBook in memory
- Heartbeat / stale detection (dead-man's switch hook)
- REST snapshot resync via CLOB V2 client when sequence gaps appear

Notes:
  Polymarket WS payloads can evolve; parsers accept common shapes and log unknowns.
  JSON parsing runs in the receive loop; heavy strategy work should be offloaded later.
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set

from config import config
from local_order_book import LocalOrderBook, OrderBookRegistry

logger = logging.getLogger("tradebull.market_ws")

try:
    import websockets
    from websockets.exceptions import ConnectionClosed

    WEBSOCKETS_AVAILABLE = True
except ImportError:  # pragma: no cover
    websockets = None  # type: ignore
    ConnectionClosed = Exception  # type: ignore
    WEBSOCKETS_AVAILABLE = False


BookUpdateCallback = Callable[[LocalOrderBook], None]
DeadManCallback = Callable[[str], None]


class MarketWSClient:
    """
    Async market-data client.

    Usage:
        registry = OrderBookRegistry()
        client = MarketWSClient(registry, token_ids=["..."])
        await client.run_forever()
    """

    def __init__(
        self,
        registry: Optional[OrderBookRegistry] = None,
        token_ids: Optional[List[str]] = None,
        *,
        ws_url: Optional[str] = None,
        rest_client: Any = None,
        on_book_update: Optional[BookUpdateCallback] = None,
        on_dead_man: Optional[DeadManCallback] = None,
        shadow_store: Any = None,
        heartbeat_timeout_s: float = 15.0,
        stale_book_ms: int = 5000,
        ping_interval_s: float = 10.0,
        reconnect_delay_s: float = 2.0,
        log_snapshots: bool = True,
    ):
        self.registry = registry or OrderBookRegistry()
        self.token_ids: Set[str] = set(str(t) for t in (token_ids or []))
        self.ws_url = ws_url or config.CLOB_WS_URL
        self.rest_client = rest_client
        self.on_book_update = on_book_update
        self.on_dead_man = on_dead_man
        self.shadow_store = shadow_store
        self.heartbeat_timeout_s = heartbeat_timeout_s
        self.stale_book_ms = stale_book_ms
        self.ping_interval_s = ping_interval_s
        self.reconnect_delay_s = reconnect_delay_s
        self.log_snapshots = log_snapshots

        self._stop = asyncio.Event()
        self._last_msg_at = 0.0
        self._connected = False
        self._dead_man_fired = False
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    # ── public API ───────────────────────────────────────────────────────

    def subscribe(self, token_id: str) -> None:
        self.token_ids.add(str(token_id))
        self.registry.get_or_create(str(token_id))

    def unsubscribe(self, token_id: str) -> None:
        self.token_ids.discard(str(token_id))

    @property
    def connected(self) -> bool:
        return self._connected

    def request_stop(self) -> None:
        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._stop.set)
        else:
            self._stop.set()

    async def run_forever(self) -> None:
        if not WEBSOCKETS_AVAILABLE:
            raise RuntimeError("websockets package not installed. pip install websockets")

        self._stop.clear()
        while not self._stop.is_set():
            try:
                await self._session()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("Market WS session error: %s", exc)
                self._connected = False
                self._fire_dead_man(f"session_error:{exc}")
            if self._stop.is_set():
                break
            await asyncio.sleep(self.reconnect_delay_s)

    def start_background(self) -> threading.Thread:
        """Run the asyncio loop in a daemon thread (sync-friendly)."""

        def _runner():
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            try:
                self._loop.run_until_complete(self.run_forever())
            finally:
                self._loop.close()

        self._thread = threading.Thread(target=_runner, name="market-ws", daemon=True)
        self._thread.start()
        return self._thread

    def stop_background(self, timeout: float = 5.0) -> None:
        self.request_stop()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)

    async def resync_token(self, token_id: str) -> bool:
        """REST snapshot resync for one token via CLOB V2 client."""
        if self.rest_client is None:
            logger.debug("No REST client configured for resync of %s", token_id)
            return False
        try:
            summary = self.rest_client.get_order_book(str(token_id))
            book = self.registry.get_or_create(token_id)
            book.load_clob_summary(summary)
            self._emit_book(book, source="rest_resync")
            logger.info("Resynced book for %s (seq=%s)", token_id, book.sequence)
            return True
        except Exception as exc:
            logger.warning("REST resync failed for %s: %s", token_id, exc)
            return False

    # ── session internals ────────────────────────────────────────────────

    async def _session(self) -> None:
        logger.info("Connecting market WS: %s", self.ws_url)
        async with websockets.connect(
            self.ws_url,
            ping_interval=None,  # we manage application-level health
            max_size=8 * 1024 * 1024,
        ) as ws:
            self._connected = True
            self._dead_man_fired = False
            self._last_msg_at = time.time()
            await self._send_subscribe(ws)

            # Initial REST snapshots when available
            for tid in list(self.token_ids):
                await self.resync_token(tid)

            consumer = asyncio.create_task(self._consume(ws))
            watchdog = asyncio.create_task(self._watchdog(ws))
            stop_waiter = asyncio.create_task(self._stop.wait())

            done, pending = await asyncio.wait(
                {consumer, watchdog, stop_waiter},
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()
            self._connected = False

    async def _send_subscribe(self, ws: Any) -> None:
        """
        Send a subscribe payload. Polymarket has used several shapes; we send a
        tolerant multi-format message so one is accepted.
        """
        assets = list(self.token_ids)
        if not assets:
            logger.warning("No token_ids subscribed — WS will idle until subscribe()")
            return

        # Common Polymarket market channel subscription shape
        payload = {
            "type": "market",
            "assets_ids": assets,
            "asset_ids": assets,
            "markets": assets,
        }
        await ws.send(json.dumps(payload))
        logger.info("Subscribed to %d asset(s)", len(assets))

    async def _consume(self, ws: Any) -> None:
        async for raw in ws:
            self._last_msg_at = time.time()
            try:
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8", errors="replace")
                # Ignore pure ping/pong text frames if any
                if raw in ("PONG", "pong", "PING", "ping"):
                    if raw.lower() == "ping":
                        await ws.send("pong")
                    continue
                msg = json.loads(raw)
            except Exception as exc:
                logger.debug("WS parse skip: %s", exc)
                continue

            await self._handle_message(msg)

    async def _handle_message(self, msg: Any) -> None:
        # List of events
        if isinstance(msg, list):
            for item in msg:
                await self._handle_message(item)
            return

        if not isinstance(msg, dict):
            return

        event_type = (
            msg.get("event_type")
            or msg.get("type")
            or msg.get("channel")
            or ""
        )
        event_type = str(event_type).lower()

        # Heartbeat / server ping
        if event_type in ("ping", "heartbeat", "keep_alive"):
            return

        token_id = (
            msg.get("asset_id")
            or msg.get("assetId")
            or msg.get("token_id")
            or msg.get("tokenId")
            or msg.get("market")
        )

        # Book snapshot
        if event_type in ("book", "orderbook", "agg_orderbook", "snapshot") or (
            "bids" in msg and "asks" in msg
        ):
            if not token_id:
                return
            book = self.registry.get_or_create(str(token_id))
            book.load_clob_summary(msg)
            self._emit_book(book, source="ws_snapshot")
            return

        # Price level change
        if event_type in ("price_change", "price_changes", "l2update", "book_update"):
            changes = msg.get("price_changes") or msg.get("changes") or msg.get("data") or []
            if isinstance(changes, dict):
                changes = [changes]
            tid = token_id
            for ch in changes:
                if not isinstance(ch, dict):
                    continue
                c_tid = ch.get("asset_id") or ch.get("token_id") or tid
                if not c_tid:
                    continue
                book = self.registry.get_or_create(str(c_tid))
                side = ch.get("side") or ""
                price = ch.get("price") or ch.get("p")
                if "size" in ch and ch.get("size") is not None:
                    size = ch.get("size")
                elif "quantity" in ch and ch.get("quantity") is not None:
                    size = ch.get("quantity")
                else:
                    size = 0
                seq = ch.get("sequence") or msg.get("sequence")
                ok = book.apply_delta(
                    side=str(side or "BUY"),
                    price=float(price),
                    size=float(size or 0),
                    sequence=int(seq) if seq is not None and str(seq).isdigit() else None,
                )
                if not ok:
                    await self.resync_token(str(c_tid))
                else:
                    self._emit_book(book, source="ws_delta")
            return

        # Last trade
        if event_type in ("last_trade_price", "trade", "trades"):
            if not token_id:
                return
            book = self.registry.get_or_create(str(token_id))
            px = msg.get("price") or msg.get("last_trade_price")
            if px is not None:
                book.apply_trade(float(px))
                self._emit_book(book, source="ws_trade")
            return

        logger.debug("Unhandled WS event type=%s keys=%s", event_type, list(msg.keys())[:12])

    async def _watchdog(self, ws: Any) -> None:
        while not self._stop.is_set():
            await asyncio.sleep(self.ping_interval_s)
            # Application-level keepalive if server expects client pings
            try:
                await ws.send(json.dumps({"type": "ping", "timestamp": int(time.time() * 1000)}))
            except Exception:
                self._fire_dead_man("ping_send_failed")
                return

            age = time.time() - self._last_msg_at
            if age > self.heartbeat_timeout_s:
                self._fire_dead_man(f"heartbeat_timeout:{age:.1f}s")
                try:
                    await ws.close()
                except Exception:
                    pass
                return

            # Stale books → resync
            for book in self.registry.all_books():
                if not book.is_fresh(self.stale_book_ms):
                    await self.resync_token(book.token_id)

    def _fire_dead_man(self, reason: str) -> None:
        if self._dead_man_fired:
            return
        self._dead_man_fired = True
        logger.error("DEAD MAN SWITCH: %s — cancel quotes / halt quoting", reason)
        if self.on_dead_man:
            try:
                self.on_dead_man(reason)
            except Exception as exc:
                logger.warning("on_dead_man callback error: %s", exc)

    def _emit_book(self, book: LocalOrderBook, source: str) -> None:
        if self.log_snapshots and self.shadow_store is not None:
            try:
                top = book.top(5)
                self.shadow_store.insert_market_snapshot(
                    token_id=book.token_id,
                    market_id=book.market_id,
                    best_bid=top.best_bid,
                    best_ask=top.best_ask,
                    mid=top.mid,
                    spread=top.spread,
                    bid_depth=top.bid_depth,
                    ask_depth=top.ask_depth,
                    imbalance=top.imbalance,
                    last_trade_px=book.last_trade_px,
                    sequence=book.sequence,
                    book=book.to_snapshot_dict(5),
                    source=source,
                )
            except Exception as exc:
                logger.debug("shadow snapshot write failed: %s", exc)

        if self.on_book_update:
            try:
                self.on_book_update(book)
            except Exception as exc:
                logger.warning("on_book_update error: %s", exc)


async def demo_run(token_ids: List[str], seconds: float = 15.0) -> None:
    """Manual smoke test helper: python -c "import asyncio; from market_ws import demo_run; ..."."""
    from clob_v2_client import create_clob_client
    from shadow_store import get_shadow_store

    rest = create_clob_client(require_auth=False) or create_clob_client(require_auth=True)
    store = get_shadow_store()
    registry = OrderBookRegistry()
    client = MarketWSClient(
        registry,
        token_ids=token_ids,
        rest_client=rest,
        shadow_store=store,
    )

    def _on_update(book: LocalOrderBook):
        top = book.top()
        print(
            f"[BOOK] {book.token_id[:12]}... bid={top.best_bid} ask={top.best_ask} "
            f"spread={top.spread} stale={book.stale}"
        )

    client.on_book_update = _on_update
    task = asyncio.create_task(client.run_forever())
    try:
        await asyncio.sleep(seconds)
    finally:
        client.request_stop()
        task.cancel()
        try:
            await task
        except Exception:
            pass


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(
        "Market WS skeleton ready.\n"
        "Usage:\n"
        "  from market_ws import MarketWSClient, demo_run\n"
        "  asyncio.run(demo_run(['<token_id>'], seconds=20))\n"
    )
