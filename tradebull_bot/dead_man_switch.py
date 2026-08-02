"""
Dead-man's switch for TradeBull quoting (Phase F).

Trips on:
  - market WS heartbeat / connection loss
  - stale books (optional external)
  - explicit operator trip
  - failed live heartbeat post (optional)

On trip (if DEAD_MAN_AUTO_CANCEL):
  - halt new placements via ExecutionGateway
  - cancel_all open orders (shadow + live)
  - invoke optional callbacks (Telegram, logs)

Reset requires explicit reset() or cooldown expiry when DEAD_MAN_COOLDOWN_S > 0.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, List, Optional

from config import config

logger = logging.getLogger("tradebull.dead_man")

TripCallback = Callable[[str, "DeadManState"], None]


@dataclass
class DeadManState:
    tripped: bool = False
    reason: str = ""
    tripped_at: float = 0.0
    trip_count: int = 0
    last_reset_at: float = 0.0
    last_heartbeat_at: float = 0.0
    history: List[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "tripped": self.tripped,
            "reason": self.reason,
            "tripped_at": self.tripped_at,
            "trip_count": self.trip_count,
            "last_reset_at": self.last_reset_at,
            "last_heartbeat_at": self.last_heartbeat_at,
            "history_tail": self.history[-10:],
        }


class DeadManSwitch:
    def __init__(
        self,
        gateway: Any = None,
        *,
        enabled: Optional[bool] = None,
        auto_cancel: Optional[bool] = None,
        cooldown_s: Optional[float] = None,
        on_trip: Optional[TripCallback] = None,
        on_reset: Optional[TripCallback] = None,
    ):
        self.gateway = gateway
        self.enabled = config.DEAD_MAN_ENABLED if enabled is None else enabled
        self.auto_cancel = config.DEAD_MAN_AUTO_CANCEL if auto_cancel is None else auto_cancel
        self.cooldown_s = (
            config.DEAD_MAN_COOLDOWN_S if cooldown_s is None else float(cooldown_s)
        )
        self.on_trip = on_trip
        self.on_reset = on_reset
        self._lock = threading.RLock()
        self.state = DeadManState(last_heartbeat_at=time.time())
        self._last_cancel_result: Any = None

        if self.gateway is not None:
            # Gateway consults this for placement blocks
            self.gateway._is_halted = self.is_tripped

    def bind_gateway(self, gateway: Any) -> None:
        self.gateway = gateway
        gateway._is_halted = self.is_tripped

    def is_tripped(self) -> bool:
        with self._lock:
            if not self.state.tripped:
                return False
            # Auto-clear after cooldown if configured
            if self.cooldown_s > 0 and self.state.tripped_at > 0:
                if time.time() - self.state.tripped_at >= self.cooldown_s:
                    # Soft auto-reset: clear trip but do not auto-resume without log
                    self._clear_trip(reason="cooldown_elapsed", notify=True)
                    return False
            return True

    def touch_heartbeat(self) -> None:
        with self._lock:
            self.state.last_heartbeat_at = time.time()

    def heartbeat_age_s(self) -> float:
        with self._lock:
            return time.time() - (self.state.last_heartbeat_at or 0.0)

    def check_heartbeat(
        self,
        timeout_s: Optional[float] = None,
        *,
        source: str = "heartbeat",
    ) -> bool:
        """Return True if healthy; trip if timed out. Call from WS watchdog."""
        if not self.enabled:
            return True
        timeout = (
            config.DEAD_MAN_HEARTBEAT_TIMEOUT_S if timeout_s is None else float(timeout_s)
        )
        age = self.heartbeat_age_s()
        if age > timeout:
            self.trip(f"{source}_timeout:{age:.1f}s")
            return False
        return True

    def trip(self, reason: str) -> bool:
        """
        Trip the switch. Idempotent while already tripped (records reason if first).
        Returns True if this call newly tripped.
        """
        if not self.enabled:
            logger.warning("Dead-man disabled; ignore trip: %s", reason)
            return False

        newly = False
        with self._lock:
            if not self.state.tripped:
                newly = True
                self.state.tripped = True
                self.state.reason = str(reason)
                self.state.tripped_at = time.time()
                self.state.trip_count += 1
                self.state.history.append(
                    {
                        "event": "trip",
                        "reason": str(reason),
                        "ts": self.state.tripped_at,
                    }
                )
            else:
                self.state.history.append(
                    {
                        "event": "trip_repeat",
                        "reason": str(reason),
                        "ts": time.time(),
                    }
                )

        if newly:
            logger.error("DEAD MAN TRIPPED: %s", reason)
            if self.gateway is not None:
                try:
                    self.gateway.set_quoting_halted(True, reason=str(reason))
                except Exception as exc:
                    logger.warning("gateway halt failed: %s", exc)
            if self.auto_cancel and self.gateway is not None:
                try:
                    self._last_cancel_result = self.gateway.cancel_all(
                        reason=f"dead_man:{reason}"
                    )
                    logger.error(
                        "Dead-man cancel_all done: %s",
                        getattr(self._last_cancel_result, "as_dict", lambda: self._last_cancel_result)(),
                    )
                except Exception as exc:
                    logger.exception("Dead-man cancel_all failed: %s", exc)
            if self.on_trip:
                try:
                    self.on_trip(str(reason), self.state)
                except Exception as exc:
                    logger.warning("on_trip callback error: %s", exc)
        return newly

    def reset(self, reason: str = "manual_reset") -> None:
        with self._lock:
            self._clear_trip(reason=reason, notify=False)
            self.state.last_reset_at = time.time()
            self.state.last_heartbeat_at = time.time()
            self.state.history.append(
                {"event": "reset", "reason": reason, "ts": self.state.last_reset_at}
            )
        if self.gateway is not None:
            try:
                self.gateway.set_quoting_halted(False, reason=reason)
            except Exception as exc:
                logger.warning("gateway resume failed: %s", exc)
        logger.info("Dead-man RESET: %s", reason)
        if self.on_reset:
            try:
                self.on_reset(reason, self.state)
            except Exception as exc:
                logger.warning("on_reset callback error: %s", exc)

    def _clear_trip(self, reason: str, notify: bool) -> None:
        self.state.tripped = False
        self.state.reason = ""
        self.state.tripped_at = 0.0
        if notify and self.gateway is not None:
            try:
                self.gateway.set_quoting_halted(False, reason=reason)
            except Exception:
                pass
            logger.info("Dead-man auto-cleared: %s", reason)

    def last_cancel_result(self) -> Any:
        return self._last_cancel_result

    # ── wiring helpers ───────────────────────────────────────────────────

    def as_ws_callback(self) -> Callable[[str], None]:
        """Pass to MarketWSClient(on_dead_man=...)."""

        def _cb(reason: str) -> None:
            self.trip(reason)

        return _cb

    def wire_market_ws(self, ws_client: Any) -> None:
        """Attach trip callback and heartbeat touch on book updates."""
        prev = getattr(ws_client, "on_dead_man", None)

        def _on_dead(reason: str) -> None:
            if prev:
                try:
                    prev(reason)
                except Exception:
                    pass
            self.trip(reason)

        ws_client.on_dead_man = _on_dead

        prev_book = getattr(ws_client, "on_book_update", None)

        def _on_book(book: Any) -> None:
            self.touch_heartbeat()
            if prev_book:
                prev_book(book)

        ws_client.on_book_update = _on_book

    def post_live_heartbeat(self, client: Any, heartbeat_id: str = "") -> bool:
        """Optional CLOB V2 trading heartbeat; trip on failure."""
        if client is None:
            return False
        try:
            client.post_heartbeat(heartbeat_id or "")
            self.touch_heartbeat()
            return True
        except Exception as exc:
            self.trip(f"live_heartbeat_failed:{exc}")
            return False
