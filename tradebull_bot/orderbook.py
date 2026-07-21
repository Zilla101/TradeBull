"""
REST order-book snapshot + liquidity / spread filters for TradeBull.

Uses CLOB: GET https://clob.polymarket.com/book?token_id=...
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Tuple

import requests

from config import config

CLOB = "https://clob.polymarket.com"


@dataclass
class BookSnapshot:
    token_id: str
    best_bid: float
    best_ask: float
    mid: float
    spread: float
    bid_depth: float  # size near best bid
    ask_depth: float  # size near best ask
    bid_depth_usd: float
    ask_depth_usd: float
    tick_size: float
    min_order_size: float
    ok: bool
    reason: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


class OrderBookClient:
    def __init__(self):
        self.max_spread = float(getattr(config, "MAX_BOOK_SPREAD", 0.04) or 0.04)
        self.min_depth_usd = float(getattr(config, "MIN_BOOK_DEPTH_USD", 50.0) or 50.0)
        self.depth_band = float(getattr(config, "BOOK_DEPTH_BAND", 0.02) or 0.02)
        self.timeout = 10

    def fetch(self, token_id: str) -> BookSnapshot:
        token_id = str(token_id or "")
        empty = BookSnapshot(
            token_id=token_id,
            best_bid=0.0,
            best_ask=1.0,
            mid=0.5,
            spread=1.0,
            bid_depth=0.0,
            ask_depth=0.0,
            bid_depth_usd=0.0,
            ask_depth_usd=0.0,
            tick_size=0.01,
            min_order_size=0.0,
            ok=False,
            reason="empty token",
        )
        if not token_id:
            return empty
        try:
            r = requests.get(
                f"{CLOB}/book",
                params={"token_id": token_id},
                timeout=self.timeout,
            )
            if not r.ok:
                empty.reason = f"book HTTP {r.status_code}"
                return empty
            data = r.json()
            return self._parse(token_id, data)
        except Exception as e:
            empty.reason = f"book error: {e}"
            return empty

    def _parse(self, token_id: str, data: Dict[str, Any]) -> BookSnapshot:
        bids = [
            (float(x["price"]), float(x["size"]))
            for x in (data.get("bids") or [])
            if x.get("price") is not None
        ]
        asks = [
            (float(x["price"]), float(x["size"]))
            for x in (data.get("asks") or [])
            if x.get("price") is not None
        ]
        if not bids or not asks:
            return BookSnapshot(
                token_id=token_id,
                best_bid=0.0,
                best_ask=1.0,
                mid=0.5,
                spread=1.0,
                bid_depth=0.0,
                ask_depth=0.0,
                bid_depth_usd=0.0,
                ask_depth_usd=0.0,
                tick_size=float(data.get("tick_size") or 0.01),
                min_order_size=float(data.get("min_order_size") or 0),
                ok=False,
                reason="one-sided or empty book",
            )

        best_bid_p, _ = max(bids, key=lambda x: x[0])
        best_ask_p, _ = min(asks, key=lambda x: x[0])
        if best_ask_p < best_bid_p:
            # crossed book — still tradeable but flag wide logic carefully
            spread = 0.0
        else:
            spread = best_ask_p - best_bid_p
        mid = (best_bid_p + best_ask_p) / 2.0

        bid_depth = sum(s for p, s in bids if p >= best_bid_p - self.depth_band)
        ask_depth = sum(s for p, s in asks if p <= best_ask_p + self.depth_band)
        bid_usd = bid_depth * best_bid_p
        ask_usd = ask_depth * best_ask_p

        ok = True
        reasons = []
        if spread > self.max_spread:
            ok = False
            reasons.append(f"spread {spread:.3f}>{self.max_spread}")
        # For buys we care about ask depth; for sells bid depth — require either side decent
        if max(bid_usd, ask_usd) < self.min_depth_usd:
            ok = False
            reasons.append(f"depth ${max(bid_usd, ask_usd):.0f}<{self.min_depth_usd}")

        return BookSnapshot(
            token_id=token_id,
            best_bid=best_bid_p,
            best_ask=best_ask_p,
            mid=mid,
            spread=spread,
            bid_depth=bid_depth,
            ask_depth=ask_depth,
            bid_depth_usd=bid_usd,
            ask_depth_usd=ask_usd,
            tick_size=float(data.get("tick_size") or 0.01),
            min_order_size=float(data.get("min_order_size") or 0),
            ok=ok,
            reason="; ".join(reasons) if reasons else "ok",
        )

    def filter_for_buy(
        self, token_id: str, notional_usd: float = 0.0, soft: bool = True
    ) -> Tuple[bool, BookSnapshot]:
        """True if we can reasonably BUY this token (ask side deep enough).

        soft=True: allow high-volume markets even if CLOB book is one-sided
        (common on Polymarket midpoints) — still require some structure when present.
        """
        snap = self.fetch(token_id)
        if snap.ok:
            need = max(notional_usd, self.min_depth_usd * 0.5)
            if snap.ask_depth_usd < need * 0.5:
                snap.ok = False
                snap.reason = f"ask depth ${snap.ask_depth_usd:.0f} thin for ${need:.0f}"
                return False, snap
            return True, snap

        # Soft pass: empty/one-sided book is common; don't block all entries
        if soft and (
            "one-sided" in (snap.reason or "")
            or "empty" in (snap.reason or "")
            or "book HTTP" in (snap.reason or "")
        ):
            snap.ok = True
            snap.reason = f"soft-pass ({snap.reason})"
            return True, snap
        return False, snap

    def filter_pair_for_arb(
        self, yes_token: str, no_token: str, notional_usd: float = 0.0
    ) -> Tuple[bool, BookSnapshot, BookSnapshot]:
        y_ok, y = self.filter_for_buy(yes_token, notional_usd / 2)
        n_ok, n = self.filter_for_buy(no_token, notional_usd / 2)
        return (y_ok and n_ok), y, n

    def hours_left_ok(self, end_date_iso: Optional[str], min_hours: float) -> bool:
        """Return True if market has enough time left (or unknown)."""
        if not end_date_iso or min_hours <= 0:
            return True
        try:
            from datetime import datetime, timezone

            # Gamma often: 2026-07-09T00:00:00Z or date only
            s = end_date_iso.replace("Z", "+00:00")
            if "T" not in s and len(s) >= 10:
                s = s[:10] + "T23:59:59+00:00"
            end = datetime.fromisoformat(s)
            if end.tzinfo is None:
                end = end.replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            hours = (end - now).total_seconds() / 3600.0
            return hours >= min_hours
        except Exception:
            return True


_ob: Optional[OrderBookClient] = None


def get_orderbook() -> OrderBookClient:
    global _ob
    if _ob is None:
        _ob = OrderBookClient()
    return _ob
