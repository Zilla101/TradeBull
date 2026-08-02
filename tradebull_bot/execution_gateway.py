"""
Batch execution gateway for TradeBull (Phase F).

- Caps each wire batch at EXEC_MAX_BATCH_SIZE (default 15) — Polymarket batch limit
- Modes: shadow (default) | live | manual
- Actions: PLACE_LIMIT, CANCEL, CANCEL_ALL
- Tracks open orders in-memory; persists shadow rows via ShadowStore
- Live path uses CLOB V2 create_order + post_orders / cancel_orders / cancel_all

Does not place live orders unless BOT_EXECUTION_MODE=live and a V2 client is ready.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from config import config

logger = logging.getLogger("tradebull.execution_gateway")

try:
    from py_clob_client_v2 import OrderArgs, OrderType, PartialCreateOrderOptions, Side
    from py_clob_client_v2.clob_types import PostOrdersV2Args

    _V2_TYPES = True
except ImportError:  # pragma: no cover
    OrderArgs = None  # type: ignore
    OrderType = None  # type: ignore
    PartialCreateOrderOptions = None  # type: ignore
    Side = None  # type: ignore
    PostOrdersV2Args = None  # type: ignore
    _V2_TYPES = False


class ActionType(str, Enum):
    PLACE_LIMIT = "PLACE_LIMIT"
    CANCEL = "CANCEL"
    CANCEL_ALL = "CANCEL_ALL"


class ActionStatus(str, Enum):
    OK = "ok"
    SKIPPED = "skipped"
    REJECTED = "rejected"
    ERROR = "error"
    SHADOW = "shadow"
    MANUAL = "manual"
    BLOCKED = "blocked"  # dead-man or mode gate


@dataclass
class OrderAction:
    action: ActionType
    token_id: Optional[str] = None
    side: Optional[str] = None  # BUY | SELL
    price: Optional[float] = None
    size: Optional[float] = None
    order_id: Optional[str] = None  # exchange or shadow id for CANCEL
    order_type: str = "GTC"
    post_only: bool = True
    market_id: Optional[str] = None
    client_tag: Optional[str] = None
    tick_size: Optional[str] = None
    meta: Dict[str, Any] = field(default_factory=dict)

    @staticmethod
    def place_limit(
        token_id: str,
        side: str,
        price: float,
        size: float,
        *,
        market_id: Optional[str] = None,
        post_only: bool = True,
        order_type: str = "GTC",
        client_tag: Optional[str] = None,
        tick_size: Optional[str] = None,
        meta: Optional[dict] = None,
    ) -> "OrderAction":
        return OrderAction(
            action=ActionType.PLACE_LIMIT,
            token_id=str(token_id),
            side=side.upper(),
            price=float(price),
            size=float(size),
            market_id=market_id,
            post_only=post_only,
            order_type=order_type,
            client_tag=client_tag,
            tick_size=tick_size or config.CLOB_DEFAULT_TICK_SIZE,
            meta=meta or {},
        )

    @staticmethod
    def cancel(order_id: str, *, client_tag: Optional[str] = None) -> "OrderAction":
        return OrderAction(
            action=ActionType.CANCEL,
            order_id=str(order_id),
            client_tag=client_tag,
        )

    @staticmethod
    def cancel_all(*, client_tag: Optional[str] = None) -> "OrderAction":
        return OrderAction(action=ActionType.CANCEL_ALL, client_tag=client_tag)


@dataclass
class ActionResult:
    action: OrderAction
    status: ActionStatus
    order_id: Optional[str] = None
    response: Any = None
    reason: str = ""
    latency_ms: float = 0.0

    def as_dict(self) -> Dict[str, Any]:
        return {
            "action": self.action.action.value,
            "status": self.status.value,
            "order_id": self.order_id,
            "reason": self.reason,
            "latency_ms": self.latency_ms,
            "token_id": self.action.token_id,
            "side": self.action.side,
            "price": self.action.price,
            "size": self.action.size,
            "client_tag": self.action.client_tag,
        }


@dataclass
class BatchResult:
    results: List[ActionResult] = field(default_factory=list)
    batches_sent: int = 0
    mode: str = "shadow"
    blocked: bool = False
    reason: str = ""

    @property
    def ok(self) -> bool:
        if self.blocked:
            return False
        return all(
            r.status in (ActionStatus.OK, ActionStatus.SHADOW, ActionStatus.MANUAL)
            for r in self.results
        )

    def as_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "blocked": self.blocked,
            "reason": self.reason,
            "batches_sent": self.batches_sent,
            "results": [r.as_dict() for r in self.results],
            "ok": self.ok,
        }


@dataclass
class OpenOrder:
    order_id: str
    token_id: str
    side: str
    price: float
    size: float
    market_id: Optional[str] = None
    status: str = "open"
    shadow: bool = True
    client_tag: Optional[str] = None
    created_ms: int = 0


def _chunk(items: Sequence[Any], n: int) -> Iterable[List[Any]]:
    n = max(1, int(n))
    for i in range(0, len(items), n):
        yield list(items[i : i + n])


def _uid(prefix: str = "ord_") -> str:
    return f"{prefix}{uuid.uuid4().hex[:16]}"


def _resolve_order_type(name: str) -> Any:
    if not _V2_TYPES or OrderType is None:
        return name
    key = (name or "GTC").upper()
    return getattr(OrderType, key, OrderType.GTC)


class ExecutionGateway:
    """
    Central place/cancel path for shadow and live quoting.

    Thread-safe open-order registry. Dead-man can freeze placements via
    `set_quoting_halted(True)` or by injecting a trip checker.
    """

    def __init__(
        self,
        *,
        mode: Optional[str] = None,
        client: Any = None,
        shadow_store: Any = None,
        fill_simulator: Any = None,
        max_batch: Optional[int] = None,
        is_halted: Optional[Any] = None,  # callable () -> bool
    ):
        raw = (mode or config.BOT_EXECUTION_MODE or "shadow").lower()
        if raw in ("auto", "live"):
            raw = "live"
        elif raw not in ("shadow", "manual", "live"):
            raw = "shadow"
        self.mode = raw
        self.client = client
        self.store = shadow_store
        self.fill_sim = fill_simulator
        self.max_batch = int(max_batch or config.EXEC_MAX_BATCH_SIZE or 15)
        if self.max_batch > 15:
            logger.warning("EXEC_MAX_BATCH_SIZE=%s capped to 15 (exchange limit)", self.max_batch)
            self.max_batch = 15
        self._is_halted = is_halted  # optional DeadManSwitch.is_tripped
        self._quoting_halted = False
        self._lock = threading.RLock()
        self._open: Dict[str, OpenOrder] = {}
        self._stats = {
            "batches": 0,
            "places": 0,
            "cancels": 0,
            "cancel_alls": 0,
            "errors": 0,
        }

    # ── halt control ─────────────────────────────────────────────────────

    def set_quoting_halted(self, halted: bool, reason: str = "") -> None:
        with self._lock:
            self._quoting_halted = bool(halted)
            if halted:
                logger.error("Quoting HALTED: %s", reason or "unspecified")
            else:
                logger.info("Quoting resumed")

    def is_quoting_halted(self) -> bool:
        if self._quoting_halted:
            return True
        if self._is_halted is not None:
            try:
                return bool(self._is_halted())
            except Exception:
                return True
        return False

    def open_orders(self) -> List[OpenOrder]:
        with self._lock:
            return list(self._open.values())

    def open_order_ids(self) -> List[str]:
        with self._lock:
            return list(self._open.keys())

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._stats)

    # ── high-level helpers ───────────────────────────────────────────────

    def place_limit(
        self,
        token_id: str,
        side: str,
        price: float,
        size: float,
        **kwargs: Any,
    ) -> BatchResult:
        return self.submit([OrderAction.place_limit(token_id, side, price, size, **kwargs)])

    def cancel_order(self, order_id: str) -> BatchResult:
        return self.submit([OrderAction.cancel(order_id)])

    def cancel_all(self, *, reason: str = "cancel_all") -> BatchResult:
        """Cancel every tracked open order (and live cancel_all when live)."""
        return self.submit(
            [OrderAction.cancel_all(client_tag=reason)],
            allow_when_halted=True,  # dead-man must still cancel
        )

    def replace_two_sided(
        self,
        *,
        token_id: str,
        bid: float,
        ask: float,
        size_bid: float,
        size_ask: float,
        market_id: Optional[str] = None,
        cancel_existing: bool = True,
        post_only: bool = True,
        meta: Optional[dict] = None,
    ) -> BatchResult:
        """
        Cancel open orders for token (optional) then place new bid/ask.
        Split into ≤15-action batches automatically.
        """
        actions: List[OrderAction] = []
        if cancel_existing:
            with self._lock:
                for oid, oo in list(self._open.items()):
                    if oo.token_id == str(token_id) and oo.status == "open":
                        actions.append(OrderAction.cancel(oid))
        if size_bid > 0:
            actions.append(
                OrderAction.place_limit(
                    token_id,
                    "BUY",
                    bid,
                    size_bid,
                    market_id=market_id,
                    post_only=post_only,
                    meta=meta,
                    client_tag="bid",
                )
            )
        if size_ask > 0:
            actions.append(
                OrderAction.place_limit(
                    token_id,
                    "SELL",
                    ask,
                    size_ask,
                    market_id=market_id,
                    post_only=post_only,
                    meta=meta,
                    client_tag="ask",
                )
            )
        return self.submit(actions)

    # ── batch submit ─────────────────────────────────────────────────────

    def submit(
        self,
        actions: Sequence[OrderAction],
        *,
        allow_when_halted: bool = False,
    ) -> BatchResult:
        actions = list(actions)
        result = BatchResult(mode=self.mode)

        if not actions:
            result.reason = "empty"
            return result

        # Halt blocks new places unless allow_when_halted (cancel paths)
        halted = self.is_quoting_halted()
        if halted and not allow_when_halted:
            only_cancel = all(
                a.action in (ActionType.CANCEL, ActionType.CANCEL_ALL) for a in actions
            )
            if not only_cancel:
                result.blocked = True
                result.reason = "quoting_halted"
                for a in actions:
                    result.results.append(
                        ActionResult(
                            action=a,
                            status=ActionStatus.BLOCKED,
                            reason="quoting_halted",
                        )
                    )
                return result

        if self.mode == "manual":
            for a in actions:
                result.results.append(
                    ActionResult(
                        action=a,
                        status=ActionStatus.MANUAL,
                        reason="manual_mode_no_post",
                    )
                )
            return result

        # Process in exchange-sized chunks (places+cancels mixed carefully)
        # Strategy: expand CANCEL_ALL first, then chunk remaining by max_batch
        expanded = self._expand_actions(actions)
        for chunk in _chunk(expanded, self.max_batch):
            result.batches_sent += 1
            with self._lock:
                self._stats["batches"] += 1
            chunk_results = self._execute_chunk(chunk)
            result.results.extend(chunk_results)

        return result

    def _expand_actions(self, actions: Sequence[OrderAction]) -> List[OrderAction]:
        """CANCEL_ALL in shadow expands to per-order cancels; live keeps one CANCEL_ALL."""
        out: List[OrderAction] = []
        for a in actions:
            if a.action == ActionType.CANCEL_ALL and self.mode == "shadow":
                with self._lock:
                    ids = list(self._open.keys())
                if not ids:
                    out.append(a)  # still record empty cancel-all
                else:
                    for oid in ids:
                        out.append(OrderAction.cancel(oid, client_tag=a.client_tag or "cancel_all"))
            else:
                out.append(a)
        return out

    def _execute_chunk(self, chunk: List[OrderAction]) -> List[ActionResult]:
        if self.mode == "live":
            return self._execute_chunk_live(chunk)
        return self._execute_chunk_shadow(chunk)

    # ── shadow path ──────────────────────────────────────────────────────

    def _execute_chunk_shadow(self, chunk: List[OrderAction]) -> List[ActionResult]:
        results: List[ActionResult] = []
        t0 = time.time()
        for a in chunk:
            t_a = time.time()
            if a.action == ActionType.PLACE_LIMIT:
                results.append(self._shadow_place(a))
            elif a.action == ActionType.CANCEL:
                results.append(self._shadow_cancel(a))
            elif a.action == ActionType.CANCEL_ALL:
                # empty book after expand, or explicit
                results.append(
                    ActionResult(
                        action=a,
                        status=ActionStatus.SHADOW,
                        reason="shadow_cancel_all_empty",
                        latency_ms=(time.time() - t_a) * 1000,
                    )
                )
            else:
                results.append(
                    ActionResult(
                        action=a,
                        status=ActionStatus.ERROR,
                        reason=f"unknown_action:{a.action}",
                    )
                )
        # latency event
        if self.store is not None:
            try:
                from shadow_store import LatencySample

                self.store.insert_latency_event(
                    stage="exec_batch_shadow",
                    sample=LatencySample(
                        t_md_rx_ms=0,
                        t_process_ms=0,
                        t_decision_ms=0,
                        t_submit_ms=(time.time() - t0) * 1000,
                    ),
                    meta={"n": len(chunk), "mode": "shadow"},
                )
            except Exception:
                pass
        return results

    def _shadow_place(self, a: OrderAction) -> ActionResult:
        t0 = time.time()
        if not a.token_id or a.price is None or a.size is None or not a.side:
            return ActionResult(
                action=a,
                status=ActionStatus.REJECTED,
                reason="missing_fields",
                latency_ms=(time.time() - t0) * 1000,
            )
        oid = _uid("sh_")
        if self.store is not None:
            try:
                oid = self.store.insert_shadow_order(
                    token_id=a.token_id,
                    market_id=a.market_id,
                    side=a.side,
                    price=a.price,
                    size=a.size,
                    notional_usd=float(a.price) * float(a.size),
                    status="shadow_open",
                    order_type=a.order_type,
                    strategy="execution_gateway",
                    reason=a.client_tag or "place",
                    post_only=a.post_only,
                    meta=a.meta,
                    order_uid=oid,
                )
            except Exception as exc:
                with self._lock:
                    self._stats["errors"] += 1
                return ActionResult(
                    action=a,
                    status=ActionStatus.ERROR,
                    reason=f"store:{exc}",
                    latency_ms=(time.time() - t0) * 1000,
                )

        with self._lock:
            self._open[oid] = OpenOrder(
                order_id=oid,
                token_id=a.token_id,
                side=a.side,
                price=float(a.price),
                size=float(a.size),
                market_id=a.market_id,
                status="open",
                shadow=True,
                client_tag=a.client_tag,
                created_ms=int(time.time() * 1000),
            )
            self._stats["places"] += 1

        return ActionResult(
            action=a,
            status=ActionStatus.SHADOW,
            order_id=oid,
            reason="shadow_placed",
            latency_ms=(time.time() - t0) * 1000,
        )

    def _shadow_cancel(self, a: OrderAction) -> ActionResult:
        t0 = time.time()
        oid = a.order_id
        if not oid:
            return ActionResult(
                action=a,
                status=ActionStatus.REJECTED,
                reason="missing_order_id",
                latency_ms=(time.time() - t0) * 1000,
            )
        with self._lock:
            oo = self._open.pop(oid, None)
            self._stats["cancels"] += 1
        if self.store is not None:
            try:
                self.store.update_order_status(
                    oid, "shadow_cancelled", cancel_reason=a.client_tag or "cancel"
                )
            except Exception:
                pass
        if oo is None:
            return ActionResult(
                action=a,
                status=ActionStatus.SHADOW,
                order_id=oid,
                reason="not_tracked_still_marked",
                latency_ms=(time.time() - t0) * 1000,
            )
        return ActionResult(
            action=a,
            status=ActionStatus.SHADOW,
            order_id=oid,
            reason="shadow_cancelled",
            latency_ms=(time.time() - t0) * 1000,
        )

    # ── live path ────────────────────────────────────────────────────────

    def _execute_chunk_live(self, chunk: List[OrderAction]) -> List[ActionResult]:
        if not config.EXEC_LIVE_ENABLED:
            return [
                ActionResult(action=a, status=ActionStatus.BLOCKED, reason="EXEC_LIVE_ENABLED=false")
                for a in chunk
            ]
        if self.client is None:
            return [
                ActionResult(action=a, status=ActionStatus.ERROR, reason="no_clob_client")
                for a in chunk
            ]
        if not _V2_TYPES:
            return [
                ActionResult(action=a, status=ActionStatus.ERROR, reason="v2_types_missing")
                for a in chunk
            ]

        results: List[ActionResult] = []
        places = [a for a in chunk if a.action == ActionType.PLACE_LIMIT]
        cancels = [a for a in chunk if a.action == ActionType.CANCEL]
        cancel_alls = [a for a in chunk if a.action == ActionType.CANCEL_ALL]

        # Preserve approximate order: cancel_all → cancels → places
        for a in cancel_alls:
            results.append(self._live_cancel_all(a))
        if cancels:
            results.extend(self._live_cancel_many(cancels))
        if places:
            results.extend(self._live_place_many(places))
        return results

    def _live_cancel_all(self, a: OrderAction) -> ActionResult:
        t0 = time.time()
        try:
            resp = self.client.cancel_all()
            with self._lock:
                self._open.clear()
                self._stats["cancel_alls"] += 1
            if self.store is not None:
                try:
                    # best-effort mark
                    pass
                except Exception:
                    pass
            return ActionResult(
                action=a,
                status=ActionStatus.OK,
                response=resp,
                reason="live_cancel_all",
                latency_ms=(time.time() - t0) * 1000,
            )
        except Exception as exc:
            with self._lock:
                self._stats["errors"] += 1
            logger.exception("live cancel_all failed")
            return ActionResult(
                action=a,
                status=ActionStatus.ERROR,
                reason=str(exc),
                latency_ms=(time.time() - t0) * 1000,
            )

    def _live_cancel_many(self, actions: List[OrderAction]) -> List[ActionResult]:
        t0 = time.time()
        hashes = [a.order_id for a in actions if a.order_id]
        try:
            resp = self.client.cancel_orders(hashes)
            latency = (time.time() - t0) * 1000
            out: List[ActionResult] = []
            with self._lock:
                for a in actions:
                    if a.order_id:
                        self._open.pop(a.order_id, None)
                    self._stats["cancels"] += 1
                    out.append(
                        ActionResult(
                            action=a,
                            status=ActionStatus.OK,
                            order_id=a.order_id,
                            response=resp,
                            reason="live_cancelled",
                            latency_ms=latency,
                        )
                    )
            return out
        except Exception as exc:
            with self._lock:
                self._stats["errors"] += 1
            logger.exception("live cancel_orders failed")
            return [
                ActionResult(
                    action=a,
                    status=ActionStatus.ERROR,
                    order_id=a.order_id,
                    reason=str(exc),
                    latency_ms=(time.time() - t0) * 1000,
                )
                for a in actions
            ]

    def _live_place_many(self, actions: List[OrderAction]) -> List[ActionResult]:
        t0 = time.time()
        signed_args = []
        prepared: List[Tuple[OrderAction, Any]] = []
        errors: List[ActionResult] = []

        for a in actions:
            try:
                if not a.token_id or a.price is None or a.size is None or not a.side:
                    errors.append(
                        ActionResult(action=a, status=ActionStatus.REJECTED, reason="missing_fields")
                    )
                    continue
                side_enum = Side.BUY if a.side.upper() == "BUY" else Side.SELL
                order_args = OrderArgs(
                    token_id=str(a.token_id),
                    price=float(a.price),
                    size=float(a.size),
                    side=side_enum,
                )
                options = None
                tick = a.tick_size or config.CLOB_DEFAULT_TICK_SIZE
                if tick and PartialCreateOrderOptions is not None:
                    options = PartialCreateOrderOptions(tick_size=tick)
                signed = self.client.create_order(order_args, options)
                ot = _resolve_order_type(a.order_type or config.EXEC_DEFAULT_ORDER_TYPE)
                signed_args.append(PostOrdersV2Args(order=signed, orderType=ot, deferExec=False))
                prepared.append((a, signed))
            except Exception as exc:
                with self._lock:
                    self._stats["errors"] += 1
                errors.append(
                    ActionResult(
                        action=a,
                        status=ActionStatus.ERROR,
                        reason=f"sign:{exc}",
                        latency_ms=(time.time() - t0) * 1000,
                    )
                )

        if not signed_args:
            return errors

        try:
            post_only = all(a.post_only for a in actions) and config.EXEC_POST_ONLY_DEFAULT
            # if any action sets post_only False, honor mixed → false for batch
            if any(not a.post_only for a in actions):
                post_only = False
            resp = self.client.post_orders(signed_args, post_only=post_only)
            latency = (time.time() - t0) * 1000
            out = list(errors)
            # resp is typically a list aligned with orders
            resp_list = resp if isinstance(resp, list) else [resp] * len(prepared)
            for i, (a, _signed) in enumerate(prepared):
                r = resp_list[i] if i < len(resp_list) else resp
                oid = None
                ok = True
                if isinstance(r, dict):
                    oid = r.get("orderID") or r.get("order_id") or r.get("id")
                    ok = bool(r.get("success", True) or oid)
                with self._lock:
                    if ok and oid:
                        self._open[str(oid)] = OpenOrder(
                            order_id=str(oid),
                            token_id=str(a.token_id),
                            side=str(a.side),
                            price=float(a.price or 0),
                            size=float(a.size or 0),
                            market_id=a.market_id,
                            status="open",
                            shadow=False,
                            client_tag=a.client_tag,
                            created_ms=int(time.time() * 1000),
                        )
                    self._stats["places"] += 1
                if self.store is not None:
                    try:
                        self.store.insert_shadow_order(
                            token_id=str(a.token_id),
                            market_id=a.market_id,
                            side=str(a.side),
                            price=a.price,
                            size=a.size,
                            notional_usd=float(a.price or 0) * float(a.size or 0),
                            status="live_open" if ok else "live_rejected",
                            order_type=a.order_type,
                            strategy="execution_gateway_live",
                            order_uid=str(oid) if oid else _uid("live_"),
                            meta={"response": r},
                        )
                    except Exception:
                        pass
                out.append(
                    ActionResult(
                        action=a,
                        status=ActionStatus.OK if ok else ActionStatus.REJECTED,
                        order_id=str(oid) if oid else None,
                        response=r,
                        reason="live_posted" if ok else "live_rejected",
                        latency_ms=latency,
                    )
                )
            return out
        except Exception as exc:
            with self._lock:
                self._stats["errors"] += 1
            logger.exception("live post_orders failed")
            return errors + [
                ActionResult(
                    action=a,
                    status=ActionStatus.ERROR,
                    reason=str(exc),
                    latency_ms=(time.time() - t0) * 1000,
                )
                for a, _ in prepared
            ]
