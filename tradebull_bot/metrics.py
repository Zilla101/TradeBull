"""
Execution / risk / market metrics for shadow evaluation.

These are pure helpers — no I/O. Used by ShadowStore.summarize_session and tests.
"""

from __future__ import annotations

from typing import Iterable, List, Optional, Sequence


def percentile(values: Sequence[float], pct: float) -> Optional[float]:
    if not values:
        return None
    if pct <= 0:
        return float(min(values))
    if pct >= 100:
        return float(max(values))
    ordered = sorted(float(v) for v in values)
    k = (len(ordered) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(ordered) - 1)
    if f == c:
        return ordered[f]
    d0 = ordered[f] * (c - k)
    d1 = ordered[c] * (k - f)
    return d0 + d1


def win_rate(pnls: Sequence[float]) -> Optional[float]:
    trades = [p for p in pnls if p != 0]
    if not trades:
        return None
    wins = sum(1 for p in trades if p > 0)
    return wins / len(trades)


def profit_factor(pnls: Sequence[float]) -> Optional[float]:
    gains = sum(p for p in pnls if p > 0)
    losses = -sum(p for p in pnls if p < 0)
    if losses == 0:
        return None if gains == 0 else float("inf")
    return gains / losses


def max_drawdown(equity_curve: Sequence[float]) -> Optional[float]:
    """Max peak-to-trough drawdown as a positive fraction of peak (0..1+)."""
    if not equity_curve:
        return None
    peak = equity_curve[0]
    max_dd = 0.0
    for x in equity_curve:
        if x > peak:
            peak = x
        if peak == 0:
            continue
        dd = (peak - x) / abs(peak) if peak != 0 else 0.0
        if dd > max_dd:
            max_dd = dd
    return max_dd


def sharpe_ratio(
    returns: Sequence[float],
    *,
    risk_free: float = 0.0,
    periods_per_year: float = 365.0,
) -> Optional[float]:
    """Simple Sharpe on per-trade/per-obs returns. Not annualized for MM ticks unless scaled."""
    vals = list(returns)
    n = len(vals)
    if n < 2:
        return None
    mean = sum(vals) / n
    var = sum((x - mean) ** 2 for x in vals) / (n - 1)
    if var <= 0:
        return None
    std = var ** 0.5
    # Un-annualized by default for shadow trade series; caller can scale.
    return (mean - risk_free) / std


def slip_bps(expected_price: float, fill_price: float, side: str) -> Optional[float]:
    """
    Slippage in basis points relative to expected/mid.
    BUY: positive slip if fill > expected. SELL: positive if fill < expected.
    """
    if expected_price is None or expected_price <= 0 or fill_price is None:
        return None
    side_u = side.upper()
    if side_u == "BUY":
        raw = (fill_price - expected_price) / expected_price
    else:
        raw = (expected_price - fill_price) / expected_price
    return raw * 10_000.0


def adverse_selection_bps(
    side: str,
    fill_price: float,
    mid_later: float,
) -> Optional[float]:
    """
    Price move against the fill shortly after execution (e.g. +1s mid).
    Positive = toxic (adverse).
    """
    if fill_price is None or mid_later is None or fill_price <= 0:
        return None
    side_u = side.upper()
    if side_u == "BUY":
        # Bought, then mid drops → adverse
        return ((fill_price - mid_later) / fill_price) * 10_000.0
    # Sold, then mid rises → adverse
    return ((mid_later - fill_price) / fill_price) * 10_000.0


def book_imbalance(bid_depth: float, ask_depth: float) -> float:
    denom = bid_depth + ask_depth
    if denom <= 0:
        return 0.0
    return (bid_depth - ask_depth) / denom


def theoretical_vs_realized(
    theoretical: float,
    realized: float,
    *,
    fees: float = 0.0,
    rebates: float = 0.0,
    slippage_cost: float = 0.0,
    missed_fills: float = 0.0,
    inventory_cost: float = 0.0,
) -> dict:
    execution_aware = realized + rebates - fees - slippage_cost - missed_fills - inventory_cost
    return {
        "theoretical_pnl": theoretical,
        "realized_raw": realized,
        "execution_aware_pnl": execution_aware,
        "gap": theoretical - execution_aware,
        "fees": fees,
        "rebates": rebates,
        "slippage_cost": slippage_cost,
        "missed_fills": missed_fills,
        "inventory_cost": inventory_cost,
    }
