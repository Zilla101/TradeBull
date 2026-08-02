"""
In-memory local order book for Polymarket CLOB market streams.

Maintains bids/asks, sequence tracking, and helpers for mid/spread/imbalance.
Designed for WS deltas + REST snapshot resync.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple


@dataclass
class BookLevel:
    price: float
    size: float


@dataclass
class BookTop:
    best_bid: Optional[float]
    best_ask: Optional[float]
    mid: Optional[float]
    spread: Optional[float]
    bid_depth: float
    ask_depth: float
    imbalance: float


class LocalOrderBook:
    """Thread-safe L2 book for a single token_id."""

    def __init__(self, token_id: str, market_id: Optional[str] = None, depth: int = 50):
        self.token_id = str(token_id)
        self.market_id = market_id
        self.depth = depth
        self._lock = threading.RLock()
        self._bids: Dict[float, float] = {}  # price -> size
        self._asks: Dict[float, float] = {}
        self.sequence: Optional[int] = None
        self.last_update_ms: int = 0
        self.last_trade_px: Optional[float] = None
        self.stale: bool = True
        self.resync_count: int = 0

    def clear(self) -> None:
        with self._lock:
            self._bids.clear()
            self._asks.clear()
            self.sequence = None
            self.stale = True

    def apply_snapshot(
        self,
        bids: Iterable[Any],
        asks: Iterable[Any],
        *,
        sequence: Optional[int] = None,
        last_trade_px: Optional[float] = None,
    ) -> None:
        """Replace book from REST / full snapshot."""
        with self._lock:
            self._bids = {}
            self._asks = {}
            for price, size in self._iter_levels(bids):
                if size > 0:
                    self._bids[price] = size
            for price, size in self._iter_levels(asks):
                if size > 0:
                    self._asks[price] = size
            if sequence is not None:
                self.sequence = int(sequence)
            if last_trade_px is not None:
                self.last_trade_px = float(last_trade_px)
            self.last_update_ms = int(time.time() * 1000)
            self.stale = False
            self.resync_count += 1

    def apply_delta(
        self,
        *,
        side: str,
        price: float,
        size: float,
        sequence: Optional[int] = None,
    ) -> bool:
        """
        Apply a single level update. size==0 removes the level.
        Returns False if sequence looks out of order (caller should resync).
        """
        with self._lock:
            if sequence is not None and self.sequence is not None:
                if int(sequence) < self.sequence:
                    return False
                if int(sequence) > self.sequence + 1:
                    # Gap — mark stale; caller should REST resync.
                    self.stale = True
                    return False
                self.sequence = int(sequence)
            elif sequence is not None:
                self.sequence = int(sequence)

            book = self._bids if side.upper() in ("BUY", "BID") else self._asks
            px = float(price)
            sz = float(size)
            if sz <= 0:
                book.pop(px, None)
            else:
                book[px] = sz
            self.last_update_ms = int(time.time() * 1000)
            self.stale = False
            return True

    def apply_trade(self, price: float, size: float = 0.0) -> None:
        with self._lock:
            self.last_trade_px = float(price)
            self.last_update_ms = int(time.time() * 1000)

    def top(self, levels: int = 1) -> BookTop:
        with self._lock:
            bids = self.bid_levels(levels)
            asks = self.ask_levels(levels)
            best_bid = bids[0].price if bids else None
            best_ask = asks[0].price if asks else None
            mid = None
            spread = None
            if best_bid is not None and best_ask is not None:
                mid = (best_bid + best_ask) / 2.0
                spread = best_ask - best_bid
            bid_depth = sum(l.size for l in bids)
            ask_depth = sum(l.size for l in asks)
            denom = bid_depth + ask_depth
            imbalance = ((bid_depth - ask_depth) / denom) if denom > 0 else 0.0
            return BookTop(
                best_bid=best_bid,
                best_ask=best_ask,
                mid=mid,
                spread=spread,
                bid_depth=bid_depth,
                ask_depth=ask_depth,
                imbalance=imbalance,
            )

    def bid_levels(self, n: Optional[int] = None) -> List[BookLevel]:
        with self._lock:
            items = sorted(self._bids.items(), key=lambda x: x[0], reverse=True)
            limit = n if n is not None else self.depth
            return [BookLevel(p, s) for p, s in items[:limit]]

    def ask_levels(self, n: Optional[int] = None) -> List[BookLevel]:
        with self._lock:
            items = sorted(self._asks.items(), key=lambda x: x[0])
            limit = n if n is not None else self.depth
            return [BookLevel(p, s) for p, s in items[:limit]]

    def age_ms(self) -> int:
        if not self.last_update_ms:
            return 10**9
        return int(time.time() * 1000) - self.last_update_ms

    def is_fresh(self, max_age_ms: int = 5000) -> bool:
        return (not self.stale) and self.age_ms() <= max_age_ms

    def to_snapshot_dict(self, levels: int = 10) -> Dict[str, Any]:
        top = self.top(levels)
        return {
            "token_id": self.token_id,
            "market_id": self.market_id,
            "sequence": self.sequence,
            "stale": self.stale,
            "last_update_ms": self.last_update_ms,
            "last_trade_px": self.last_trade_px,
            "best_bid": top.best_bid,
            "best_ask": top.best_ask,
            "mid": top.mid,
            "spread": top.spread,
            "bid_depth": top.bid_depth,
            "ask_depth": top.ask_depth,
            "imbalance": top.imbalance,
            "bids": [{"price": l.price, "size": l.size} for l in self.bid_levels(levels)],
            "asks": [{"price": l.price, "size": l.size} for l in self.ask_levels(levels)],
        }

    @staticmethod
    def from_clob_summary(token_id: str, summary: Any, market_id: Optional[str] = None) -> "LocalOrderBook":
        """Build book from py-clob-client-v2 get_order_book response or dict."""
        book = LocalOrderBook(token_id=token_id, market_id=market_id)
        bids, asks, seq, last_px = LocalOrderBook._parse_summary(summary)
        book.apply_snapshot(bids, asks, sequence=seq, last_trade_px=last_px)
        return book

    def load_clob_summary(self, summary: Any) -> None:
        bids, asks, seq, last_px = self._parse_summary(summary)
        self.apply_snapshot(bids, asks, sequence=seq, last_trade_px=last_px)

    @staticmethod
    def _parse_summary(summary: Any) -> Tuple[List[Tuple[float, float]], List[Tuple[float, float]], Optional[int], Optional[float]]:
        if summary is None:
            return [], [], None, None
        if hasattr(summary, "__dict__") and not isinstance(summary, dict):
            data = {
                "bids": getattr(summary, "bids", None) or getattr(summary, "buys", []),
                "asks": getattr(summary, "asks", None) or getattr(summary, "sells", []),
                "hash": getattr(summary, "hash", None),
                "timestamp": getattr(summary, "timestamp", None),
                "last_trade_price": getattr(summary, "last_trade_price", None),
            }
        else:
            data = dict(summary)

        bids_raw = data.get("bids") or data.get("buys") or []
        asks_raw = data.get("asks") or data.get("sells") or []
        seq = data.get("sequence") or data.get("hash")
        try:
            seq_i = int(seq) if seq is not None and str(seq).isdigit() else None
        except Exception:
            seq_i = None
        last_px = data.get("last_trade_price") or data.get("last_trade_px")
        try:
            last_px_f = float(last_px) if last_px is not None else None
        except Exception:
            last_px_f = None

        def parse_side(levels):
            out = []
            for lv in levels:
                if isinstance(lv, dict):
                    p = lv.get("price") or lv.get("p")
                    s = lv.get("size") or lv.get("s") or lv.get("quantity")
                elif isinstance(lv, (list, tuple)) and len(lv) >= 2:
                    p, s = lv[0], lv[1]
                else:
                    p = getattr(lv, "price", None)
                    s = getattr(lv, "size", None)
                try:
                    out.append((float(p), float(s)))
                except Exception:
                    continue
            return out

        return parse_side(bids_raw), parse_side(asks_raw), seq_i, last_px_f

    @staticmethod
    def _iter_levels(levels: Iterable[Any]) -> Iterable[Tuple[float, float]]:
        for lv in levels:
            if isinstance(lv, BookLevel):
                yield lv.price, lv.size
            elif isinstance(lv, dict):
                yield float(lv.get("price") or lv.get("p")), float(
                    lv.get("size") or lv.get("s") or 0
                )
            elif isinstance(lv, (list, tuple)) and len(lv) >= 2:
                yield float(lv[0]), float(lv[1])
            else:
                continue


class OrderBookRegistry:
    """Multi-token book registry used by the market WS client."""

    def __init__(self):
        self._books: Dict[str, LocalOrderBook] = {}
        self._lock = threading.RLock()

    def get_or_create(self, token_id: str, market_id: Optional[str] = None) -> LocalOrderBook:
        tid = str(token_id)
        with self._lock:
            if tid not in self._books:
                self._books[tid] = LocalOrderBook(token_id=tid, market_id=market_id)
            elif market_id and not self._books[tid].market_id:
                self._books[tid].market_id = market_id
            return self._books[tid]

    def get(self, token_id: str) -> Optional[LocalOrderBook]:
        with self._lock:
            return self._books.get(str(token_id))

    def all_books(self) -> List[LocalOrderBook]:
        with self._lock:
            return list(self._books.values())
