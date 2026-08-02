"""
Log-odds Avellaneda–Stoikov quote engine for binary Polymarket markets.

Pipeline:
  1. Map mid price p ∈ (0,1) → x = logit(p)
  2. Reservation price in log-odds space with inventory q
  3. Optimal half-spread from AS; widen for extremes / toxic flow / short TTR
  4. Inventory skew shifts quotes to unload risk
  5. Map back via sigmoid; round to tick; optional join-or-improve vs book

References: Avellaneda & Stoikov (2008); research notes in MM_SHADOW_STRATEGY.md
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

from config import config
from local_order_book import LocalOrderBook


# ── transforms ───────────────────────────────────────────────────────────

_EPS = 1e-6


def clamp_prob(p: float) -> float:
    return max(_EPS, min(1.0 - _EPS, float(p)))


def logit(p: float) -> float:
    p = clamp_prob(p)
    return math.log(p / (1.0 - p))


def sigmoid(x: float) -> float:
    # numerically stable
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def round_to_tick(price: float, tick: float, *, side: Optional[str] = None) -> float:
    if tick <= 0:
        return clamp_prob(price)
    p = float(price)
    n = p / tick
    if side and side.upper() == "BUY":
        # bid: round down (more passive / never above computed)
        rounded = math.floor(n + 1e-12) * tick
    elif side and side.upper() == "SELL":
        rounded = math.ceil(n - 1e-12) * tick
    else:
        rounded = round(n) * tick
    # binary market ticks usually 0.01
    decimals = max(0, int(round(-math.log10(tick))) if tick < 1 else 0)
    return round(clamp_prob(rounded), decimals + 2)


# ── data classes ─────────────────────────────────────────────────────────

@dataclass
class QuoteInputs:
    mid: float
    inventory: float = 0.0          # + long YES shares, − short / long NO net
    sigma: Optional[float] = None   # log-odds volatility
    tau_hours: Optional[float] = None  # remaining horizon hours
    time_to_resolution_hours: Optional[float] = None
    imbalance: float = 0.0          # bid_depth - ask_depth over total ∈ [-1,1]
    toxic_score: float = 0.0        # 0..1 microstructure toxicity
    tick: Optional[float] = None
    size: Optional[float] = None
    equity_usd: Optional[float] = None
    market_id: Optional[str] = None
    token_id: Optional[str] = None


@dataclass
class QuoteResult:
    bid: float
    ask: float
    mid: float
    reservation_price: float
    reservation_logit: float
    half_spread: float
    size_bid: float
    size_ask: float
    inventory: float
    inventory_skew: float
    widen_mult: float
    reason: str = "as_quote"
    meta: Dict[str, Any] = field(default_factory=dict)

    @property
    def spread(self) -> float:
        return self.ask - self.bid

    def as_dict(self) -> Dict[str, Any]:
        return {
            "bid": self.bid,
            "ask": self.ask,
            "mid": self.mid,
            "reservation_price": self.reservation_price,
            "half_spread": self.half_spread,
            "size_bid": self.size_bid,
            "size_ask": self.size_ask,
            "inventory": self.inventory,
            "inventory_skew": self.inventory_skew,
            "widen_mult": self.widen_mult,
            "spread": self.spread,
            "reason": self.reason,
            "meta": self.meta,
        }


class QuoteEngine:
    """
    Avellaneda–Stoikov in log-odds space with inventory skew and risk wideners.

    Classic continuous-time AS (simplified terminal horizon τ):
      r = s − q γ σ² τ − (1/γ) ln(1 + γ/k)
      δ = γ σ² τ + (2/γ) ln(1 + γ/k)     # optimal full spread
      bid = r − δ/2,  ask = r + δ/2
    Here s, r, δ live in logit space; quotes mapped back to [0,1].
    """

    def __init__(
        self,
        *,
        gamma: Optional[float] = None,
        kappa: Optional[float] = None,
        sigma: Optional[float] = None,
        horizon_hours: Optional[float] = None,
        quote_size: Optional[float] = None,
        max_inventory: Optional[float] = None,
        min_half_spread: Optional[float] = None,
        max_half_spread: Optional[float] = None,
        tick: Optional[float] = None,
        inventory_skew_strength: Optional[float] = None,
    ):
        self.gamma = config.AS_GAMMA if gamma is None else gamma
        self.kappa = config.AS_KAPPA if kappa is None else kappa
        self.sigma = config.AS_SIGMA if sigma is None else sigma
        self.horizon_hours = config.AS_HORIZON_HOURS if horizon_hours is None else horizon_hours
        self.quote_size = config.AS_QUOTE_SIZE if quote_size is None else quote_size
        self.max_inventory = config.AS_MAX_INVENTORY if max_inventory is None else max_inventory
        self.min_half_spread = (
            config.AS_MIN_HALF_SPREAD if min_half_spread is None else min_half_spread
        )
        self.max_half_spread = (
            config.AS_MAX_HALF_SPREAD if max_half_spread is None else max_half_spread
        )
        self.tick = config.AS_TICK_SIZE if tick is None else tick
        self.inventory_skew_strength = (
            config.AS_INVENTORY_SKEW_STRENGTH
            if inventory_skew_strength is None
            else inventory_skew_strength
        )

    def compute(self, inputs: QuoteInputs) -> QuoteResult:
        mid = clamp_prob(inputs.mid)
        tick = inputs.tick if inputs.tick is not None else self.tick
        sigma = inputs.sigma if inputs.sigma is not None else self.sigma
        # τ in horizon units (normalize hours → fraction of configured horizon)
        horizon = max(1e-6, self.horizon_hours)
        if inputs.tau_hours is not None:
            tau = max(1e-6, min(1.0, float(inputs.tau_hours) / horizon))
        elif inputs.time_to_resolution_hours is not None:
            tau = max(1e-6, min(1.0, float(inputs.time_to_resolution_hours) / horizon))
        else:
            tau = 1.0

        q = float(inputs.inventory)
        # Normalize inventory by max for stability
        q_norm = q / max(1e-6, self.max_inventory)
        q_norm = max(-2.0, min(2.0, q_norm))

        gamma = max(1e-9, self.gamma)
        kappa = max(1e-9, self.kappa)
        sigma = max(1e-9, float(sigma))

        s = logit(mid)
        # AS reservation in logit space
        # r = s - q*γ*σ²*τ - (1/γ)*ln(1+γ/k)
        inv_term = q_norm * gamma * (sigma ** 2) * tau * self.inventory_skew_strength
        reservation_offset = (1.0 / gamma) * math.log(1.0 + gamma / kappa)
        r = s - inv_term - reservation_offset

        # Optimal full spread in logit space, convert half later via price mapping
        delta_logit = gamma * (sigma ** 2) * tau + (2.0 / gamma) * math.log(
            1.0 + gamma / kappa
        )
        half_logit = 0.5 * delta_logit

        # Map reservation ± half to price space for spread measurement
        bid_raw = sigmoid(r - half_logit)
        ask_raw = sigmoid(r + half_logit)
        res_px = sigmoid(r)

        half_spread = max(res_px - bid_raw, ask_raw - res_px)

        widen = self._widen_multiplier(
            mid=mid,
            imbalance=inputs.imbalance,
            toxic_score=inputs.toxic_score,
            ttr_hours=inputs.time_to_resolution_hours,
        )
        half_spread *= widen
        half_spread = max(self.min_half_spread, min(self.max_half_spread, half_spread))

        # Extra inventory skew in *price* space: long → lower quotes (sell easier)
        # positive q → skew down
        skew = q_norm * half_spread * 0.5 * self.inventory_skew_strength
        center = res_px - skew

        bid = center - half_spread
        ask = center + half_spread

        # Never cross the market mid too aggressively without bound
        bid = min(bid, mid - tick * 0.5)
        ask = max(ask, mid + tick * 0.5)
        if bid >= ask:
            bid = mid - half_spread
            ask = mid + half_spread

        bid = round_to_tick(bid, tick, side="BUY")
        ask = round_to_tick(ask, tick, side="SELL")
        if bid >= ask:
            ask = round_to_tick(bid + tick, tick, side="SELL")

        size = inputs.size if inputs.size is not None else self.quote_size
        size_bid, size_ask = self._size_sides(size, q)

        # Optional equity / fraction cap on notional
        if inputs.equity_usd is not None and inputs.equity_usd > 0:
            max_notional = inputs.equity_usd * config.MAX_TRADE_FRACTION_OF_EQUITY
            if bid > 0:
                size_bid = min(size_bid, max_notional / bid)
            if ask > 0:
                size_ask = min(size_ask, max_notional / ask)

        return QuoteResult(
            bid=bid,
            ask=ask,
            mid=mid,
            reservation_price=round(res_px, 6),
            reservation_logit=r,
            half_spread=round(half_spread, 6),
            size_bid=round(size_bid, 4),
            size_ask=round(size_ask, 4),
            inventory=q,
            inventory_skew=round(skew, 6),
            widen_mult=round(widen, 4),
            reason="as_logodds",
            meta={
                "tau": tau,
                "sigma": sigma,
                "gamma": gamma,
                "kappa": kappa,
                "q_norm": q_norm,
                "logit_mid": s,
                "half_logit": half_logit,
                "imbalance": inputs.imbalance,
                "toxic_score": inputs.toxic_score,
                "ttr_hours": inputs.time_to_resolution_hours,
                "tick": tick,
                "market_id": inputs.market_id,
                "token_id": inputs.token_id,
            },
        )

    def compute_from_book(
        self,
        book: LocalOrderBook,
        *,
        inventory: float = 0.0,
        time_to_resolution_hours: Optional[float] = None,
        toxic_score: float = 0.0,
        sigma: Optional[float] = None,
        size: Optional[float] = None,
        equity_usd: Optional[float] = None,
    ) -> Optional[QuoteResult]:
        top = book.top(5)
        if top.mid is None:
            return None
        # Derive toxic from imbalance if not provided
        tox = toxic_score
        if tox <= 0 and abs(top.imbalance) >= config.AS_TOXIC_IMBALANCE:
            tox = min(1.0, abs(top.imbalance))
        return self.compute(
            QuoteInputs(
                mid=top.mid,
                inventory=inventory,
                sigma=sigma,
                time_to_resolution_hours=time_to_resolution_hours,
                imbalance=top.imbalance,
                toxic_score=tox,
                size=size,
                equity_usd=equity_usd,
                market_id=book.market_id,
                token_id=book.token_id,
            )
        )

    def _widen_multiplier(
        self,
        *,
        mid: float,
        imbalance: float,
        toxic_score: float,
        ttr_hours: Optional[float],
    ) -> float:
        mult = 1.0
        # Extremes: avoid tight symmetric quotes near 0.10 / 0.90
        if mid <= config.AS_EXTREME_LOW or mid >= config.AS_EXTREME_HIGH:
            mult *= config.AS_EXTREME_WIDEN

        # Toxic flow / book pressure
        if toxic_score >= config.AS_TOXIC_IMBALANCE or abs(imbalance) >= config.AS_TOXIC_IMBALANCE:
            mult *= config.AS_TOXIC_WIDEN

        # Short time to resolution → widen
        if ttr_hours is not None and ttr_hours >= 0:
            if ttr_hours <= config.AS_TTR_FULL_WIDEN_HOURS:
                # linear ramp: at 0 hours full widen, at threshold → 1.0 extra
                frac = 1.0 - (ttr_hours / max(1e-6, config.AS_TTR_FULL_WIDEN_HOURS))
                mult *= 1.0 + frac * (config.AS_TTR_WIDEN - 1.0)

        return mult

    def _size_sides(self, base: float, inventory: float) -> Tuple[float, float]:
        """Shrink the side that increases risk; enlarge the unloading side."""
        base = max(0.0, float(base))
        if self.max_inventory <= 0:
            return base, base
        q_frac = max(-1.0, min(1.0, inventory / self.max_inventory))
        # Long inventory → smaller bid, larger ask
        size_bid = base * max(0.15, 1.0 - max(0.0, q_frac))
        size_ask = base * max(0.15, 1.0 - max(0.0, -q_frac))
        # Hard stop quoting the loading side near max inventory
        if inventory >= self.max_inventory:
            size_bid = 0.0
        if inventory <= -self.max_inventory:
            size_ask = 0.0
        return size_bid, size_ask


def post_quotes_to_shadow(
    store: Any,
    quote: QuoteResult,
    *,
    token_id: str,
    market_id: Optional[str] = None,
    book: Optional[LocalOrderBook] = None,
    fill_sim: Any = None,
    try_fills: bool = True,
    force_aggressor_size: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Persist bid/ask as shadow orders; optionally run FillSimulator for each side.
    Returns order uids and any fills.
    """
    from fill_simulator import FillSimulator
    from shadow_store import LatencySample

    sim = fill_sim or FillSimulator()
    out: Dict[str, Any] = {"orders": {}, "fills": {}}

    t0 = time.time() * 1000
    for side, price, size in (
        ("BUY", quote.bid, quote.size_bid),
        ("SELL", quote.ask, quote.size_ask),
    ):
        if size <= 0:
            continue
        uid = store.insert_shadow_order(
            token_id=token_id,
            market_id=market_id,
            side=side,
            price=price,
            size=size,
            notional_usd=price * size,
            status="shadow_pending",
            order_type="LIMIT",
            strategy="as_logodds",
            reason=quote.reason,
            tick_size=quote.meta.get("tick"),
            post_only=True,
            meta=quote.as_dict(),
        )
        out["orders"][side] = uid

        if try_fills and book is not None:
            fill = sim.simulate_maker_order(
                book,
                side=side,
                price=price,
                size=size,
                force_aggressor_size=force_aggressor_size,
            )
            fill_uid = sim.persist_fill(
                store,
                order_uid=uid,
                token_id=token_id,
                market_id=market_id,
                fill=fill,
            )
            out["fills"][side] = {
                "fill_uid": fill_uid,
                "filled": fill.filled,
                "fill_size": fill.fill_size,
                "fill_price": fill.fill_price,
                "reason": fill.reason,
                "liquidity": fill.liquidity,
                "adverse_bps": fill.adverse_bps,
                "rebate_usd": fill.rebate_usd,
                "fee_usd": fill.fee_usd,
            }
            if fill.filled:
                # Rough inventory mark for positions table
                signed = fill.fill_size if side == "BUY" else -fill.fill_size
                store.upsert_position(
                    market_id=market_id or token_id,
                    token_id=token_id,
                    qty=signed,  # note: full position manager should accumulate
                    side=side,
                    avg_price=fill.fill_price,
                    notional_usd=fill.notional_usd,
                    mark_price=quote.mid,
                )
                store.insert_pnl(
                    market_id=market_id,
                    theoretical_pnl=0.0,
                    realized_pnl=0.0,
                    fees_usd=fill.fee_usd,
                    rebates_usd=fill.rebate_usd,
                    slippage_cost_usd=(
                        abs(fill.slip_bps or 0) / 10_000.0 * fill.notional_usd
                        if fill.slip_bps
                        else 0.0
                    ),
                    note=f"shadow {side} {fill.reason}",
                )

    t1 = time.time() * 1000
    store.insert_latency_event(
        stage="quote_cycle",
        market_id=market_id,
        token_id=token_id,
        sample=LatencySample(
            t_md_rx_ms=0.0,
            t_process_ms=1.0,
            t_decision_ms=max(1.0, t1 - t0),
            t_submit_ms=max(1.0, t1 - t0),
        ),
        meta={"spread": quote.spread, "widen": quote.widen_mult},
    )
    return out
