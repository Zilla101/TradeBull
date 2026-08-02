"""trade_utils.py
────────────────────────────────────────────────────────────────────────────
Common trading formulas: position sizing, risk/reward, Kelly, SMA, RSI,
pivot points, Black-Scholes, expected value, and a small position summary
helper used by other modules in the bot.

This module avoids heavy external deps so it can run in minimal venvs.
"""
from typing import List, Dict, Optional
from math import log, sqrt, exp, erf


def norm_cdf(x: float) -> float:
    """Approximate standard normal CDF using error function."""
    return 0.5 * (1.0 + erf(x / sqrt(2.0)))


def position_units(account_risk_amount: float, entry_price: float, stop_loss_price: float) -> float:
    """Compute units to buy based on dollar risk per trade.

    Units = (Account Risk Amount) / (Entry Price - Stop Loss Price)
    """
    denom = max(1e-8, abs(entry_price - stop_loss_price))
    return account_risk_amount / denom


def risk_reward_ratio(entry_price: float, target_price: float, stop_loss_price: float) -> float:
    """R/R = (Target - Entry) / (Entry - Stop)"""
    denom = max(1e-8, abs(entry_price - stop_loss_price))
    return (target_price - entry_price) / denom


def kelly_fraction(win_rate: float, win_loss_ratio: float) -> float:
    """Kelly % = W - ((1 - W) / R)

    Returns a fraction between 0 and 1 (clipped). If R <= 0 returns 0.
    """
    w = max(0.0, min(1.0, win_rate))
    r = win_loss_ratio
    if r <= 0:
        return 0.0
    k = w - ((1.0 - w) / r)
    return max(0.0, min(1.0, k))


def sma(prices: List[float], n: int) -> Optional[float]:
    if not prices or n <= 0 or len(prices) < n:
        return None
    window = prices[-n:]
    return sum(window) / len(window)


def rsi(prices: List[float], n: int = 14) -> Optional[float]:
    """Compute RSI using simple average gains/losses over period n.

    Returns RSI in [0,100] or None if insufficient data.
    """
    if len(prices) < n + 1:
        return None
    gains = 0.0
    losses = 0.0
    for i in range(-n, 0):
        delta = prices[i] - prices[i - 1]
        if delta > 0:
            gains += delta
        else:
            losses += abs(delta)
    avg_gain = gains / n
    avg_loss = losses / n
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def pivot_point(high: float, low: float, close: float) -> float:
    """Basic pivot point: P = (High + Low + Close) / 3"""
    return (high + low + close) / 3.0


def black_scholes_price(S: float, K: float, T: float, r: float, sigma: float, option_type: str = "call") -> float:
    """Compute Black-Scholes price for European options.

    Args:
        S: Spot price
        K: Strike price
        T: Time to maturity in years
        r: Annual risk-free rate (decimal)
        sigma: Volatility (annual stddev)
        option_type: 'call' or 'put'
    """
    if T <= 0 or sigma <= 0:
        # Option is at maturity or zero vol; payoff only
        if option_type == "call":
            return max(0.0, S - K)
        return max(0.0, K - S)

    d1 = (log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * sqrt(T))
    d2 = d1 - sigma * sqrt(T)
    nd1 = norm_cdf(d1)
    nd2 = norm_cdf(d2)
    if option_type == "call":
        return S * nd1 - K * exp(-r * T) * nd2
    # put
    return K * exp(-r * T) * (1 - nd2) - S * (1 - nd1)


def expected_value(win_probability: float, average_win: float, average_loss: float) -> float:
    """EV = (Win Prob * Avg Win) - (Loss Prob * Avg Loss)"""
    p = max(0.0, min(1.0, win_probability))
    return p * average_win - (1.0 - p) * average_loss


def cap_profit(pnl: float, initial_capital: float, cap_ratio: float = 0.8) -> float:
    """Ensure PnL does not exceed cap_ratio * initial_capital (optional guard).

    Returns possibly adjusted pnl. If initial_capital==0 returns pnl unchanged.
    """
    if initial_capital <= 0:
        return pnl
    cap = cap_ratio * initial_capital
    if pnl > cap:
        return cap
    return pnl


def position_summary(market_id: str, instrument: str, entry: float, stop: float, target: float,
                     account_balance: float, account_risk_pct: float, win_rate: float,
                     win_loss_ratio: float, recent_prices: List[float]) -> Dict:
    """Return a small dict describing the planned position and computed metrics."""
    account_risk_amount = account_balance * max(0.0, min(1.0, account_risk_pct))
    units = position_units(account_risk_amount, entry, stop)
    rr = risk_reward_ratio(entry, target, stop)
    kelly = kelly_fraction(win_rate, win_loss_ratio)
    sma_7 = sma(recent_prices, 7)
    rsi_14 = rsi(recent_prices, 14)
    ev = expected_value(win_rate, rr * account_risk_amount, (1.0 / rr) * account_risk_amount if rr != 0 else account_risk_amount)
    return {
        "market_id": market_id,
        "instrument": instrument,
        "units": units,
        "entry": entry,
        "stop": stop,
        "target": target,
        "risk_amount": account_risk_amount,
        "risk_reward": rr,
        "kelly": kelly,
        "sma_7": sma_7,
        "rsi_14": rsi_14,
        "expected_value": ev,
    }
