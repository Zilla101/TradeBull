"""
Depth-aware shadow fill simulator for TradeBull.

Models (approximate — not live queue priority):
  - Market / FOK-style: walk the book for VWAP, slip, partials
  - Maker resting: marketable cross → taker walk; else queue + flow proxy
  - Latency: order activates after sampled delay; mid may move
  - Adverse selection: mid after fill (book mark or default bps)
  - Fees / rebate estimates for execution-aware PnL

Does NOT claim perfect live prediction — queue priority and hidden flow differ.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from config import config
from local_order_book import BookLevel, LocalOrderBook
from metrics import adverse_selection_bps, slip_bps


@dataclass
class SimulatedFill:
    side: str
    fill_price: float
    fill_size: float
    notional_usd: float
    is_partial: bool
    filled: bool
    slip_bps: Optional[float]
    fill_time_ms: float
    mid_at_fill: Optional[float]
    mid_1s_later: Optional[float]
    adverse_bps: Optional[float]
    fee_usd: float
    rebate_usd: float
    liquidity: str  # maker | taker
    levels_consumed: int = 0
    queue_ahead: float = 0.0
    reason: str = ""
    vwap: Optional[float] = None
    meta: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LatencyModel:
    mean_ms: float = None  # type: ignore
    std_ms: float = None  # type: ignore
    max_ms: float = None  # type: ignore
    rng: random.Random = field(default_factory=random.Random)

    def __post_init__(self):
        if self.mean_ms is None:
            self.mean_ms = config.FILL_LATENCY_MS_MEAN
        if self.std_ms is None:
            self.std_ms = config.FILL_LATENCY_MS_STD
        if self.max_ms is None:
            self.max_ms = config.FILL_LATENCY_MS_MAX

    def sample(self) -> float:
        # Half-normal-ish positive latency
        x = abs(self.rng.gauss(self.mean_ms, self.std_ms))
        return float(min(self.max_ms, max(0.0, x)))


def _clamp_price(p: float) -> float:
    return max(0.001, min(0.999, float(p)))


def walk_book(
    levels: Sequence[BookLevel],
    size: float,
    *,
    side: str,
) -> Tuple[float, float, int, bool]:
    """
    Consume `size` shares from levels (asks for BUY, bids for SELL).
    Returns (vwap, filled_size, levels_consumed, is_partial).
    """
    if size <= 0 or not levels:
        return 0.0, 0.0, 0, True

    remaining = float(size)
    notional = 0.0
    filled = 0.0
    consumed = 0

    for lvl in levels:
        if remaining <= 1e-12:
            break
        take = min(remaining, float(lvl.size))
        if take <= 0:
            continue
        notional += take * float(lvl.price)
        filled += take
        remaining -= take
        consumed += 1

    if filled <= 0:
        return 0.0, 0.0, 0, True

    vwap = notional / filled
    is_partial = remaining > 1e-9
    return vwap, filled, consumed, is_partial


class FillSimulator:
    """Simulate taker and maker fills against a LocalOrderBook snapshot."""

    def __init__(
        self,
        *,
        latency: Optional[LatencyModel] = None,
        queue_ahead_frac: Optional[float] = None,
        maker_flow_frac: Optional[float] = None,
        default_adverse_bps: Optional[float] = None,
        maker_rebate_bps: Optional[float] = None,
        taker_fee_bps: Optional[float] = None,
        seed: Optional[int] = None,
        calibration_source: str = "defaults",
    ):
        self.latency = latency or LatencyModel(rng=random.Random(seed))
        self.queue_ahead_frac = (
            config.FILL_QUEUE_AHEAD_FRAC if queue_ahead_frac is None else queue_ahead_frac
        )
        self.maker_flow_frac = (
            config.FILL_MAKER_FLOW_FRAC if maker_flow_frac is None else maker_flow_frac
        )
        self.default_adverse_bps = (
            config.FILL_DEFAULT_ADVERSE_BPS
            if default_adverse_bps is None
            else default_adverse_bps
        )
        self.maker_rebate_bps = (
            config.FILL_MAKER_REBATE_BPS if maker_rebate_bps is None else maker_rebate_bps
        )
        self.taker_fee_bps = (
            config.FILL_TAKER_FEE_BPS if taker_fee_bps is None else taker_fee_bps
        )
        self.calibration_source = calibration_source

    @classmethod
    def from_calibration(cls, profile: Any = None, *, seed: Optional[int] = None) -> "FillSimulator":
        """Build from Phase K CalibrationProfile or auto-load JSON."""
        from fill_calibration import build_fill_simulator

        return build_fill_simulator(profile, seed=seed)

    # ── market / taker ───────────────────────────────────────────────────

    def simulate_market_order(
        self,
        book: LocalOrderBook,
        *,
        side: str,
        size: float,
        expected_price: Optional[float] = None,
        fok: bool = False,
    ) -> SimulatedFill:
        """Walk the book; FOK leaves unfilled if not full size available."""
        side_u = side.upper()
        fill_time = self.latency.sample()
        top = book.top(1)
        mid = top.mid

        if side_u == "BUY":
            levels = book.ask_levels(None)
            ref = expected_price if expected_price is not None else top.best_ask
        else:
            levels = book.bid_levels(None)
            ref = expected_price if expected_price is not None else top.best_bid

        if not levels or size <= 0:
            return SimulatedFill(
                side=side_u,
                fill_price=0.0,
                fill_size=0.0,
                notional_usd=0.0,
                is_partial=True,
                filled=False,
                slip_bps=None,
                fill_time_ms=fill_time,
                mid_at_fill=mid,
                mid_1s_later=None,
                adverse_bps=None,
                fee_usd=0.0,
                rebate_usd=0.0,
                liquidity="taker",
                reason="empty_book_or_zero_size",
            )

        vwap, filled, consumed, partial = walk_book(levels, size, side=side_u)

        if fok and partial:
            return SimulatedFill(
                side=side_u,
                fill_price=0.0,
                fill_size=0.0,
                notional_usd=0.0,
                is_partial=True,
                filled=False,
                slip_bps=None,
                fill_time_ms=fill_time,
                mid_at_fill=mid,
                mid_1s_later=None,
                adverse_bps=None,
                fee_usd=0.0,
                rebate_usd=0.0,
                liquidity="taker",
                levels_consumed=0,
                reason="fok_unfilled",
                meta={"available": filled},
            )

        if filled <= 0:
            return SimulatedFill(
                side=side_u,
                fill_price=0.0,
                fill_size=0.0,
                notional_usd=0.0,
                is_partial=True,
                filled=False,
                slip_bps=None,
                fill_time_ms=fill_time,
                mid_at_fill=mid,
                mid_1s_later=None,
                adverse_bps=None,
                fee_usd=0.0,
                rebate_usd=0.0,
                liquidity="taker",
                reason="no_liquidity",
            )

        mid_later = self._estimate_mid_after(side_u, vwap, mid, book, maker=False)
        notional = vwap * filled
        fee = notional * (self.taker_fee_bps / 10_000.0)
        slip = slip_bps(float(ref), vwap, side_u) if ref else None
        adv = adverse_selection_bps(side_u, vwap, mid_later) if mid_later else None

        return SimulatedFill(
            side=side_u,
            fill_price=vwap,
            fill_size=filled,
            notional_usd=notional,
            is_partial=partial,
            filled=True,
            slip_bps=slip,
            fill_time_ms=fill_time,
            mid_at_fill=mid,
            mid_1s_later=mid_later,
            adverse_bps=adv,
            fee_usd=fee,
            rebate_usd=0.0,
            liquidity="taker",
            levels_consumed=consumed,
            reason="market_walk",
            vwap=vwap,
            meta={"requested_size": size},
        )

    def simulate_market_notional(
        self,
        book: LocalOrderBook,
        *,
        side: str,
        notional_usd: float,
        expected_price: Optional[float] = None,
        fok: bool = False,
    ) -> SimulatedFill:
        """Convert USD notional to approximate share size via top-of-book, then walk."""
        top = book.top(1)
        side_u = side.upper()
        px = expected_price
        if px is None:
            px = top.best_ask if side_u == "BUY" else top.best_bid
        if not px or px <= 0:
            return SimulatedFill(
                side=side_u,
                fill_price=0.0,
                fill_size=0.0,
                notional_usd=0.0,
                is_partial=True,
                filled=False,
                slip_bps=None,
                fill_time_ms=self.latency.sample(),
                mid_at_fill=top.mid,
                mid_1s_later=None,
                adverse_bps=None,
                fee_usd=0.0,
                rebate_usd=0.0,
                liquidity="taker",
                reason="no_ref_price",
            )
        size = float(notional_usd) / float(px)
        return self.simulate_market_order(
            book, side=side_u, size=size, expected_price=px, fok=fok
        )

    # ── maker / resting ──────────────────────────────────────────────────

    def simulate_maker_order(
        self,
        book: LocalOrderBook,
        *,
        side: str,
        price: float,
        size: float,
        force_aggressor_size: Optional[float] = None,
    ) -> SimulatedFill:
        """
        Resting limit shadow fill.

        - If marketable (crosses spread): treat as taker walk at limit price cap.
        - Else: estimate queue ahead at price; fill min(size, flow - queue) when flow
          proxy from opposite depth * FILL_MAKER_FLOW_FRAC (or force_aggressor_size).
        """
        side_u = side.upper()
        fill_time = self.latency.sample()
        top = book.top(10)
        mid = top.mid
        price = _clamp_price(price)

        # Marketable limit → taker-style against opposite book, cap not worse than limit
        if side_u == "BUY" and top.best_ask is not None and price + 1e-12 >= top.best_ask:
            fill = self.simulate_market_order(
                book, side="BUY", size=size, expected_price=price, fok=False
            )
            # Cap: never pay more than limit
            if fill.filled and fill.fill_price > price + 1e-12:
                fill.filled = False
                fill.fill_size = 0.0
                fill.reason = "limit_cap_rejected"
                return fill
            fill.reason = "marketable_limit"
            # Reclassify: crossed, paid taker fee already
            return fill

        if side_u == "SELL" and top.best_bid is not None and price - 1e-12 <= top.best_bid:
            fill = self.simulate_market_order(
                book, side="SELL", size=size, expected_price=price, fok=False
            )
            if fill.filled and fill.fill_price < price - 1e-12:
                fill.filled = False
                fill.fill_size = 0.0
                fill.reason = "limit_cap_rejected"
                return fill
            fill.reason = "marketable_limit"
            return fill

        # Resting: size at our price on same side = queue competition
        if side_u == "BUY":
            same_side = book.bid_levels(None)
            opposite_depth = top.ask_depth
        else:
            same_side = book.ask_levels(None)
            opposite_depth = top.bid_depth

        size_at_px = 0.0
        for lvl in same_side:
            if abs(lvl.price - price) < 1e-9:
                size_at_px = lvl.size
                break
            # BUY: prices above our bid are ahead in price-time priority for hits?
            # For bid queue at our price only.
        queue_ahead = size_at_px * max(0.0, min(1.0, self.queue_ahead_frac))

        if force_aggressor_size is not None:
            flow = float(force_aggressor_size)
        else:
            # Proxy: a fraction of opposite visible depth "hits" our side this check
            flow = max(0.0, float(opposite_depth) * self.maker_flow_frac)

        available_for_us = max(0.0, flow - queue_ahead)
        filled = min(float(size), available_for_us)

        if filled <= 1e-12:
            return SimulatedFill(
                side=side_u,
                fill_price=price,
                fill_size=0.0,
                notional_usd=0.0,
                is_partial=True,
                filled=False,
                slip_bps=0.0,
                fill_time_ms=fill_time,
                mid_at_fill=mid,
                mid_1s_later=mid,
                adverse_bps=None,
                fee_usd=0.0,
                rebate_usd=0.0,
                liquidity="maker",
                queue_ahead=queue_ahead,
                reason="no_flow_or_queue",
                meta={"flow": flow, "size_at_px": size_at_px},
            )

        partial = filled + 1e-12 < float(size)
        notional = price * filled
        rebate = notional * (self.maker_rebate_bps / 10_000.0)
        mid_later = self._estimate_mid_after(side_u, price, mid, book, maker=True)
        adv = adverse_selection_bps(side_u, price, mid_later) if mid_later else None
        # Maker: expected vs fill is limit price (0 slip if rested); vs mid optional
        slip = slip_bps(mid, price, side_u) if mid else 0.0

        return SimulatedFill(
            side=side_u,
            fill_price=price,
            fill_size=filled,
            notional_usd=notional,
            is_partial=partial,
            filled=True,
            slip_bps=slip,
            fill_time_ms=fill_time,
            mid_at_fill=mid,
            mid_1s_later=mid_later,
            adverse_bps=adv,
            fee_usd=0.0,
            rebate_usd=rebate,
            liquidity="maker",
            queue_ahead=queue_ahead,
            reason="maker_queue_flow",
            vwap=price,
            meta={"flow": flow, "size_at_px": size_at_px},
        )

    def _estimate_mid_after(
        self,
        side: str,
        fill_price: float,
        mid: Optional[float],
        book: LocalOrderBook,
        *,
        maker: bool,
    ) -> Optional[float]:
        """
        Approximate post-fill mid. Prefer book mid after implicit impact;
        else default adverse bps against the fill.
        """
        top = book.top(1)
        base = top.mid if top.mid is not None else mid
        if base is None:
            return None

        # Simple permanent impact: shift mid by fraction of default adverse
        bps = self.default_adverse_bps * (0.6 if maker else 1.0)
        move = base * (bps / 10_000.0)
        if side.upper() == "BUY":
            # Buys push mid up then we mark adverse if mid falls — model: slight up then
            # residual adverse as fill above new fair: use fill-driven mark down from fill
            return _clamp_price(base - move * 0.5)
        return _clamp_price(base + move * 0.5)

    # ── shadow_store helper ──────────────────────────────────────────────

    def persist_fill(
        self,
        store: Any,
        *,
        order_uid: str,
        token_id: str,
        market_id: Optional[str],
        fill: SimulatedFill,
    ) -> Optional[str]:
        """Write a SimulatedFill into shadow_fills if filled (or zero-size miss optional)."""
        if not fill.filled:
            store.update_order_status(order_uid, "shadow_miss", cancel_reason=fill.reason)
            return None
        return store.insert_shadow_fill(
            order_uid=order_uid,
            token_id=token_id,
            market_id=market_id,
            side=fill.side,
            fill_price=fill.fill_price,
            fill_size=fill.fill_size,
            notional_usd=fill.notional_usd,
            slip_bps=fill.slip_bps,
            is_partial=fill.is_partial,
            fill_time_ms=fill.fill_time_ms,
            mid_at_fill=fill.mid_at_fill,
            mid_1s_later=fill.mid_1s_later,
            adverse_bps=fill.adverse_bps,
            fee_usd=fill.fee_usd,
            rebate_usd=fill.rebate_usd,
            liquidity=fill.liquidity,
            meta={
                "reason": fill.reason,
                "levels_consumed": fill.levels_consumed,
                "queue_ahead": fill.queue_ahead,
                **(fill.meta or {}),
            },
        )


def fill_probability_heatmap_bin(
    *,
    distance_ticks: int,
    depth_bucket: str,
) -> float:
    """
    Crude static prior for dashboard heatmaps (not calibrated).
    distance_ticks: |our_price - mid| / tick
    depth_bucket: thin | medium | thick
    """
    base = {0: 0.55, 1: 0.35, 2: 0.20, 3: 0.12}.get(min(distance_ticks, 3), 0.05)
    mult = {"thin": 1.25, "medium": 1.0, "thick": 0.7}.get(depth_bucket, 1.0)
    return max(0.0, min(1.0, base * mult))
