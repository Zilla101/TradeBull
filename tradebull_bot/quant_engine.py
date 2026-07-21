"""
TradeBull Pure Quant Engine
===========================
No AI. No vibes. Probability math only.

Goal: high *conditional* accuracy (only fire when model p is high and
edge is real). You cannot win 90% of random Polymarket bets — the market
is already well-calibrated. You *can* aim for ~90% hit-rate on the
*subset* of trades you take by:

  1) Structural arb (YES+NO < 1 − fees)  → near-certain when fillable
  2) High-probability value (p_true ≥ TARGET, price < p_true − MIN_EDGE)
  3) Strict liquidity / resolution / dust filters
  4) Proper binary Kelly + EV, not hand-tuned confidences

Core math
---------
Buy binary contract at market price m ∈ (0,1), true win prob p:

  EV per $1 face     = p − m
  Net odds b         = (1 − m) / m
  Full Kelly f*      = (p − m) / (1 − m)     [equiv. (p*b − q)/b]
  Half-Kelly         = 0.5 * f*
  Edge (absolute)    = p − m
  Edge (relative)    = (p − m) / m

p_true estimation (multi-factor, conservative):
  Start from market mid m as the efficient prior (markets are strong).
  Adjust only with *measurable* signals, then shrink hard toward m
  (James–Stein style) so we never invent huge edges from noise.

  Factors:
    - Log-odds momentum on CLOB history (short-horizon drift)
    - Favorite–longshot bias: longshots slightly overpriced (empirical)
    - Volume / liquidity reliability
    - Macro / timezone soft scores (capped)
    - Bayesian prior (damped)
    - Resolution-dispute risk → downscale p extremity

Accuracy tracking:
  Every decision logs {p, m, side, ts} for online Brier / calibration.
"""

from __future__ import annotations

import json
import math
import os
import time
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Tuple

from config import config


# ─── Pure math helpers ───────────────────────────────────────────────────────

def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def logit(p: float) -> float:
    p = clamp(p, 1e-6, 1 - 1e-6)
    return math.log(p / (1.0 - p))


def sigmoid(x: float) -> float:
    # numerically stable
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def binary_ev(p: float, m: float) -> float:
    """Expected value of buying $1 face at price m with true p."""
    return p - m


def binary_kelly(p: float, m: float, fraction: float = 0.5) -> float:
    """
    Kelly fraction of bankroll for buying a binary at price m.
    f* = (p − m) / (1 − m); scaled by `fraction` (0.5 = half-Kelly).
    """
    if m <= 0 or m >= 1 or p <= 0 or p >= 1:
        return 0.0
    edge = p - m
    if edge <= 0:
        return 0.0
    full = edge / (1.0 - m)
    return clamp(full * fraction, 0.0, 0.5)


def net_odds(m: float) -> float:
    """b = (1−m)/m  — net payout per $1 risked at price m."""
    m = clamp(m, 1e-6, 1 - 1e-6)
    return (1.0 - m) / m


def brier(p: float, outcome: int) -> float:
    """Single-forecast Brier score (lower is better)."""
    return (p - outcome) ** 2


# ─── Probability model ───────────────────────────────────────────────────────

@dataclass
class QuantSignal:
    decision: str  # BUY_YES | BUY_NO | ARB_BOTH | HOLD | AVOID
    side_price: float
    market_p: float  # market-implied for chosen side
    p_true: float
    edge: float
    ev: float
    kelly: float
    confidence: float  # model confidence in the estimate (not win rate)
    accuracy_bucket: str  # e.g. "arb", "p90", "p80", "skip"
    reason: str
    factors: Dict[str, float]
    # Multi-leg arb package (equal shares of YES + NO)
    legs: Optional[List[Dict[str, Any]]] = None
    yes_price: Optional[float] = None
    no_price: Optional[float] = None
    arb_lock_profit_pct: Optional[float] = None

    def as_decision_dict(self) -> Dict[str, Any]:
        d = {
            "decision": self.decision,
            "entry_price": round(self.side_price, 4),
            "estimated_p": round(self.p_true, 4),
            "edge": round(self.edge, 4),
            "ev": round(self.ev, 4),
            "kelly_bet_fraction": round(self.kelly, 4),
            "confidence": round(self.confidence, 4),
            "accuracy_bucket": self.accuracy_bucket,
            "reason": self.reason,
            "quant_factors": {k: round(v, 4) for k, v in self.factors.items()},
            "source": "pure_quant",
        }
        if self.legs:
            d["legs"] = self.legs
        if self.yes_price is not None:
            d["yes_price"] = self.yes_price
        if self.no_price is not None:
            d["no_price"] = self.no_price
        if self.arb_lock_profit_pct is not None:
            d["arb_lock_profit_pct"] = round(self.arb_lock_profit_pct, 4)
        return d


class QuantEngine:
    """
    High-precision quant gate.

    PRECISION_MODE (default True for 90% target):
      Only emit BUY when:
        A) structural arb, OR
        B) p_true >= TARGET_ACCURACY and edge >= MIN_EDGE and EV > 0
      Everything else → HOLD.

    This does NOT make random markets 90% accurate. It refuses to trade
    unless the model believes win probability ≥ target (default 0.90).
    """

    def __init__(self):
        self.target_accuracy = float(
            getattr(config, "TARGET_ACCURACY", 0.90) or 0.90
        )
        self.min_edge = float(getattr(config, "MIN_EDGE", 0.03) or 0.03)
        self.min_ev = float(getattr(config, "MIN_EV", 0.02) or 0.02)
        self.precision_mode = str(
            getattr(config, "PRECISION_MODE", "true")
        ).lower() in ("1", "true", "yes", "on")
        self.kelly_fraction = float(
            getattr(config, "KELLY_FRACTION", 0.25) or 0.25
        )  # quarter-Kelly default under model uncertainty
        self.shrinkage = float(
            getattr(config, "PROB_SHRINKAGE", 0.65) or 0.65
        )  # pull p_true toward market
        self.min_volume = float(
            getattr(config, "MIN_VOLUME_24H", 5_000) or 5_000
        )
        self.fee_buffer = float(
            getattr(config, "FEE_BUFFER", 0.01) or 0.01
        )  # arb needs YES+NO < 1 - fee_buffer
        self.log_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "dashboard",
            "quant_log.jsonl",
        )

    # ── public API ───────────────────────────────────────────────────────────

    def evaluate(
        self,
        *,
        title: str,
        yes_price: float,
        no_price: float,
        history: Optional[Dict[str, Any]] = None,
        bayes_prior: float = 0.5,
        tz_edge: float = 0.0,
        resolution_risk: float = 0.15,
        market_id: str = "",
        external_p_yes: Optional[float] = None,
        external_meta: Optional[Dict[str, Any]] = None,
    ) -> QuantSignal:
        history = history or {}
        external_meta = external_meta or {}
        yes_price = clamp(float(yes_price), 0.0, 1.0)
        no_price = clamp(float(no_price), 0.0, 1.0)
        volume = float(history.get("volume_24h", 0) or 0)
        macro = float(history.get("macro_risk", 0) or 0)
        series = history.get("history_7d") or []

        # ── 0) Hard structural filters ──────────────────────────────────────
        if yes_price <= 0.01 or no_price <= 0.01 or yes_price >= 0.99 or no_price >= 0.99:
            return self._hold(
                min(yes_price, no_price),
                "Resolved/dust book — skip",
                {"yes": yes_price, "no": no_price},
                bucket="skip",
            )

        # ── 1) MULTI-LEG structural arbitrage (buy YES + NO together) ───────
        # Cost per pair = yes+no; redeem = $1 always → lock profit (1 - sum).
        spread = yes_price + no_price
        arb_ceiling = 1.0 - self.fee_buffer
        if (
            getattr(config, "MULTI_LEG_ARB", True)
            and spread < arb_ceiling
            and yes_price >= 0.02
            and no_price >= 0.02
        ):
            lock = 1.0 - spread  # guaranteed $ per $1 face pair
            lock_pct = (lock / spread) * 100.0  # return on capital deployed
            # Size on locked edge; treat as near-certain (p≈0.99 fill risk only)
            p_true = 0.99
            # Kelly on locked arb: edge/cost ≈ lock/spread
            kelly = clamp(lock * self.kelly_fraction * 4.0, 0.02, 0.35)
            # entry_price for reporting = cost of pair
            sig = QuantSignal(
                decision="ARB_BOTH",
                side_price=spread,
                market_p=spread,
                p_true=p_true,
                edge=lock,
                ev=lock,
                kelly=kelly,
                confidence=0.97,
                accuracy_bucket="arb",
                reason=(
                    f"MULTI-LEG ARB: buy YES@{yes_price:.3f}+NO@{no_price:.3f} "
                    f"cost={spread:.4f} < {arb_ceiling:.3f} | lock={lock:.4f} "
                    f"({lock_pct:.2f}% ROC) Kelly={kelly:.2%}"
                ),
                factors={
                    "spread": spread,
                    "lock": lock,
                    "lock_pct": lock_pct,
                    "fee_buffer": self.fee_buffer,
                    "volume": volume,
                },
                legs=[
                    {"side": "BUY_YES", "price": yes_price, "weight": 0.5},
                    {"side": "BUY_NO", "price": no_price, "weight": 0.5},
                ],
                yes_price=yes_price,
                no_price=no_price,
                arb_lock_profit_pct=lock_pct,
            )
            self._log(sig, market_id, title)
            return sig

        # ── 2) Estimate p_true for YES, then NO = 1 − p_yes (coherent) ──────
        p_yes_raw = self._estimate_p_yes(
            yes_price=yes_price,
            series=series,
            bayes_prior=bayes_prior,
            tz_edge=tz_edge,
            volume=volume,
            macro=macro,
            title=title,
            external_p_yes=external_p_yes,
        )
        # Shrinkage toward market (prevents overconfident fake edges)
        # External odds: less shrink when books agree strongly
        shrink_boost = 0.0
        if external_p_yes is not None and external_meta.get("books", 0) >= 3:
            shrink_boost = -0.15  # trust model more vs market
        p_yes = self._shrink(
            p_yes_raw, yes_price, volume, resolution_risk, shrink_delta=shrink_boost
        )
        p_no = 1.0 - p_yes
        if external_p_yes is not None:
            # Keep audit trail on external consensus edge
            ext_edge = float(external_p_yes) - yes_price
        else:
            ext_edge = 0.0

        # ── 3) High-probability favorite path (the real ~90% hit-rate lane)
        # Markets priced ≥ target already imply ~90% win rate if calibrated.
        # We only ride them when: liquid, low dispute, momentum not against,
        # and model p_true still ≥ market (no negative edge).
        fav = self._favorite_precision_signal(
            yes_price=yes_price,
            no_price=no_price,
            p_yes=p_yes,
            volume=volume,
            series=series,
            resolution_risk=resolution_risk,
            title=title,
        )
        if fav is not None:
            self._log(fav, market_id, title)
            return fav

        # ── 4) Score both sides for *value* (edge) trades ────────────────────
        candidates: List[Tuple[str, float, float]] = [
            ("BUY_YES", yes_price, p_yes),
            ("BUY_NO", no_price, p_no),
        ]

        best: Optional[QuantSignal] = None
        for side, m, p in candidates:
            edge = p - m
            ev = binary_ev(p, m)
            # High-p regime: allow slightly thinner edge (still must be +EV)
            need_edge = self.min_edge
            need_ev = self.min_ev
            if p >= self.target_accuracy:
                need_edge = min(need_edge, 0.015)
                need_ev = min(need_ev, 0.01)
            if edge < need_edge or ev < need_ev:
                continue
            if volume < self.min_volume:
                continue
            kelly = binary_kelly(p, m, self.kelly_fraction)
            if kelly < float(getattr(config, "MIN_KELLY_FRACTION", 0.01) or 0.01):
                continue

            conf = self._model_confidence(p, m, volume, series, resolution_risk)
            bucket = self._bucket(p, edge)
            sig = QuantSignal(
                decision=side,
                side_price=m,
                market_p=m,
                p_true=p,
                edge=edge,
                ev=ev,
                kelly=kelly,
                confidence=conf,
                accuracy_bucket=bucket,
                reason=(
                    f"QUANT {side} @ {m:.3f} | p_true={p:.3f} edge={edge:.3f} "
                    f"EV={ev:.3f} Kelly={kelly:.2%} bucket={bucket} "
                    f"vol=${volume:,.0f}"
                ),
                factors={
                    "p_raw": p_yes_raw if side == "BUY_YES" else 1 - p_yes_raw,
                    "p_shrunk": p,
                    "market": m,
                    "volume": volume,
                    "tz_edge": tz_edge,
                    "macro": macro,
                    "bayes": bayes_prior,
                    "resolution_risk": resolution_risk,
                    "momentum": self._momentum_logit_delta(series),
                    "ext_edge": ext_edge,
                    "ext_p": float(external_p_yes) if external_p_yes is not None else -1.0,
                    "ext_books": float(external_meta.get("books") or 0),
                },
            )
            if best is None or sig.ev > best.ev:
                best = sig

        if best is None:
            return self._hold(
                min(yes_price, no_price),
                (
                    f"No +EV after shrink. p_yes={p_yes:.3f} m_yes={yes_price:.3f} "
                    f"edge_yes={p_yes-yes_price:.3f} | min_edge={self.min_edge}"
                ),
                {
                    "p_yes": p_yes,
                    "p_no": p_no,
                    "yes": yes_price,
                    "no": no_price,
                    "volume": volume,
                },
                bucket="skip",
            )

        # ── 5) Precision gate (the 90% bridge) ───────────────────────────────
        if self.precision_mode:
            allowed = ("arb", "p90", "p90_favorite", "p85")
            if best.accuracy_bucket not in allowed:
                hold = self._hold(
                    best.side_price,
                    (
                        f"PRECISION GATE: bucket={best.accuracy_bucket} "
                        f"p_true={best.p_true:.3f} < target {self.target_accuracy:.0%}. "
                        f"Refusing low-accuracy hunt. Would-be: {best.reason}"
                    ),
                    best.factors,
                    bucket="skip_precision",
                )
                self._log(hold, market_id, title, ghost=best)
                return hold
            if (
                best.accuracy_bucket == "p85"
                and not (
                    best.edge >= self.min_edge * 1.5 and best.confidence >= 0.75
                )
            ):
                hold = self._hold(
                    best.side_price,
                    f"PRECISION GATE: p85 needs fat edge; got edge={best.edge:.3f}",
                    best.factors,
                    bucket="skip_precision",
                )
                self._log(hold, market_id, title, ghost=best)
                return hold

        self._log(best, market_id, title)
        return best

    # ── p_true construction ──────────────────────────────────────────────────

    def _estimate_p_yes(
        self,
        *,
        yes_price: float,
        series: List[Any],
        bayes_prior: float,
        tz_edge: float,
        volume: float,
        macro: float,
        title: str,
        external_p_yes: Optional[float] = None,
    ) -> float:
        """
        Build a raw p_yes in logit space, then sigmoid.
        Market price is the dominant prior — we only nudge.
        External sportsbook consensus is the strongest non-market signal.
        """
        # Base: market mid in logit space
        z = logit(yes_price)

        # 0) External odds consensus (strong, capped)
        if external_p_yes is not None:
            z_ext = logit(clamp(float(external_p_yes)))
            # Blend: 55% external direction in logit space
            z = 0.45 * z + 0.55 * z_ext

        # 1) Momentum: recent log-odds drift
        mom = self._momentum_logit_delta(series)
        z += clamp(mom, -0.35, 0.35) * 0.45

        # 2) Favorite–longshot bias
        flb = self._favorite_longshot_adjust(yes_price)
        z += flb

        # 3) Bayesian prior (damped)
        z += 0.15 * (logit(clamp(bayes_prior)) - z)

        # 4) Timezone / macro — tiny, capped
        z += clamp(tz_edge, 0.0, 1.0) * 0.08
        z -= clamp(macro, 0.0, 1.0) * 0.10

        # 5) Title heuristics
        z += self._title_certainty_boost(title, yes_price)

        return sigmoid(z)

    def _shrink(
        self,
        p_raw: float,
        market: float,
        volume: float,
        resolution_risk: float,
        shrink_delta: float = 0.0,
    ) -> float:
        """
        James–Stein-style shrink of p_raw toward market mid.
        Low volume / high dispute → stronger shrink (less edge claimed).
        """
        w_mkt = self.shrinkage + shrink_delta
        w_mkt = clamp(w_mkt, 0.25, 0.95)
        if volume < self.min_volume:
            w_mkt = min(0.92, w_mkt + 0.20)
        elif volume > 100_000:
            w_mkt = max(0.35, w_mkt - 0.10)

        if resolution_risk > 0.5:
            w_mkt = min(0.95, w_mkt + 0.15)

        p = w_mkt * market + (1.0 - w_mkt) * p_raw
        max_dev = float(getattr(config, "MAX_P_DEVIATION", 0.12) or 0.12)
        # External-informed estimates may deviate a bit more
        if shrink_delta < 0:
            max_dev = min(0.20, max_dev + 0.05)
        p = clamp(p, market - max_dev, market + max_dev)
        return clamp(p, 0.02, 0.98)

    def _momentum_logit_delta(self, series: List[Any]) -> float:
        """Δ logit between recent window and older window."""
        prices: List[float] = []
        for pt in series:
            if isinstance(pt, dict):
                prices.append(float(pt.get("c", pt.get("p", 0.5))))
            else:
                try:
                    prices.append(float(pt))
                except (TypeError, ValueError):
                    continue
        if len(prices) < 4:
            return 0.0
        # use last 25% vs previous 25%
        n = len(prices)
        k = max(2, n // 4)
        old = sum(prices[-(2 * k) : -k]) / k
        new = sum(prices[-k:]) / k
        return logit(new) - logit(old)

    def _favorite_longshot_adjust(self, m: float) -> float:
        """
        Logit adjust: favorites (m>0.7) slightly underpriced → +z;
        longshots (m<0.3) slightly overpriced → −z.
        Magnitude small — literature bias is real but modest in liquid markets.
        """
        if m >= 0.70:
            return 0.08 * ((m - 0.70) / 0.30)  # up to +0.08
        if m <= 0.30:
            return -0.10 * ((0.30 - m) / 0.30)  # up to -0.10
        return 0.0

    def _title_certainty_boost(self, title: str, yes_price: float) -> float:
        """Very small keyword prior; does not dominate."""
        t = (title or "").lower()
        z = 0.0
        # Near-certain language + high price → slight +
        if any(k in t for k in ("official", "confirmed", "certified", "final score")):
            if yes_price > 0.8:
                z += 0.05
            if yes_price < 0.2:
                z -= 0.05
        # Dispute language → compress toward 0.5 later via resolution_risk
        if any(k in t for k in ("exact score", "photo finish", "recount")):
            z *= 0.5
        return z

    def _model_confidence(
        self,
        p: float,
        m: float,
        volume: float,
        series: List[Any],
        resolution_risk: float,
    ) -> float:
        """
        Confidence in the *estimate*, not win probability.
        High when: liquid, stable series, p far from 0.5 consistently with market.
        """
        conf = 0.55
        # Agreement with market after shrink → more trust
        conf += 0.15 * (1.0 - abs(p - m) / 0.12)
        if volume >= 100_000:
            conf += 0.12
        elif volume >= 20_000:
            conf += 0.06
        if len(series) >= 10:
            conf += 0.05
        conf -= resolution_risk * 0.25
        # Extreme p claims need more evidence
        if abs(p - 0.5) > 0.35:
            conf -= 0.05
        return clamp(conf, 0.05, 0.98)

    def _favorite_precision_signal(
        self,
        *,
        yes_price: float,
        no_price: float,
        p_yes: float,
        volume: float,
        series: List[Any],
        resolution_risk: float,
        title: str,
    ) -> Optional[QuantSignal]:
        """
        Ride liquid favorites already priced ≥ TARGET_ACCURACY.

        Why this exists:
          Polymarket prices are well-calibrated. A contract at $0.92 wins
          about 92% of the time historically. That is the only *honest*
          path to ~90% hit-rate without external alpha.

          Profit is thin (EV ≈ 0 before fees). We only take it when:
            - volume is strong
            - resolution risk is low
            - short-horizon momentum is not fighting the favorite
            - model p_true ≥ market − tiny tolerance (no clear overpay)
          Position size is tiny (half of configured Kelly fraction).
        """
        if volume < self.min_volume:
            return None
        if resolution_risk > 0.45:
            return None
        # Avoid nearly-resolved favorites: terrible R:R (pay 98¢ to win 2¢)
        fav_max = float(getattr(config, "FAVORITE_MAX_PRICE", 0.97) or 0.97)
        if max(yes_price, no_price) > fav_max:
            return None

        mom = self._momentum_logit_delta(series)
        # Evaluate both sides as potential favorites
        options = [
            ("BUY_YES", yes_price, p_yes, mom),
            ("BUY_NO", no_price, 1.0 - p_yes, -mom),  # NO momentum opposite of YES series
        ]
        best: Optional[QuantSignal] = None
        for side, m, p_model, side_mom in options:
            if m < self.target_accuracy or m > fav_max:
                continue
            # Don't buy a favorite that is dumping hard
            if side_mom < -0.25:
                continue
            # Model must not say we're overpaying badly
            if p_model < m - 0.02:
                continue
            # Use max(market, model) capped — accuracy from market calibration
            p_true = clamp(max(m, p_model), self.target_accuracy, 0.98)
            edge = p_true - m
            # Allow near-zero edge for calibrated favorites (accuracy path)
            if edge < -0.005:
                continue
            ev = binary_ev(p_true, m)
            # size small: half of normal Kelly fraction, but never below paper-usable floor
            kelly = binary_kelly(max(p_true, m + 0.01), m, self.kelly_fraction * 0.5)
            min_k = float(getattr(config, "MIN_KELLY_FRACTION", 0.01) or 0.01)
            # Favorites have thin EV → force a usable stake so paper/live can actually trade
            if m >= self.target_accuracy:
                kelly = max(kelly, max(min_k, 0.02))  # at least 2% bankroll on favorites
            conf = self._model_confidence(p_true, m, volume, series, resolution_risk)
            conf = max(conf, 0.80)
            sig = QuantSignal(
                decision=side,
                side_price=m,
                market_p=m,
                p_true=p_true,
                edge=max(edge, 0.0),
                ev=max(ev, 0.0),
                kelly=kelly,
                confidence=conf,
                accuracy_bucket="p90_favorite",
                reason=(
                    f"FAVORITE RIDE {side} @ {m:.3f} | market-calibrated p≥"
                    f"{self.target_accuracy:.0%} | model_p={p_model:.3f} "
                    f"mom={side_mom:.2f} vol=${volume:,.0f} | "
                    f"thin EV — accuracy path, small size"
                ),
                factors={
                    "market": m,
                    "p_model": p_model,
                    "volume": volume,
                    "momentum": side_mom,
                    "resolution_risk": resolution_risk,
                    "path": 1.0,  # favorite
                },
            )
            if best is None or sig.side_price > best.side_price:
                best = sig
        return best

    def _bucket(self, p: float, edge: float) -> str:
        if p >= 0.90:
            return "p90"
        if p >= 0.85:
            return "p85"
        if p >= 0.80:
            return "p80"
        if p >= 0.70:
            return "p70"
        return "low_p"

    def _hold(
        self,
        price: float,
        reason: str,
        factors: Dict[str, float],
        bucket: str = "skip",
    ) -> QuantSignal:
        return QuantSignal(
            decision="HOLD",
            side_price=price,
            market_p=price,
            p_true=price,
            edge=0.0,
            ev=0.0,
            kelly=0.0,
            confidence=0.1,
            accuracy_bucket=bucket,
            reason=reason,
            factors=factors,
        )

    def _log(
        self,
        sig: QuantSignal,
        market_id: str,
        title: str,
        ghost: Optional[QuantSignal] = None,
    ) -> None:
        """Append JSONL for later Brier / calibration analysis."""
        try:
            os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
            row = {
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "market_id": market_id,
                "title": (title or "")[:120],
                "decision": sig.decision,
                "p_true": sig.p_true,
                "market_p": sig.market_p,
                "edge": sig.edge,
                "ev": sig.ev,
                "bucket": sig.accuracy_bucket,
                "confidence": sig.confidence,
            }
            if ghost:
                row["ghost_decision"] = ghost.decision
                row["ghost_p"] = ghost.p_true
                row["ghost_edge"] = ghost.edge
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
        except Exception:
            pass


def summarize_accuracy_log(path: Optional[str] = None) -> Dict[str, Any]:
    """
    Offline helper: once outcomes are known, score Brier.
    (Outcomes must be backfilled into log as outcome: 0|1.)
    """
    path = path or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "dashboard", "quant_log.jsonl"
    )
    if not os.path.exists(path):
        return {"n": 0, "msg": "no log"}
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    scored = [r for r in rows if r.get("outcome") in (0, 1) and r.get("decision") in ("BUY_YES", "BUY_NO")]
    if not scored:
        return {
            "n_logged": len(rows),
            "n_scored": 0,
            "msg": "No resolved outcomes yet — backfill outcome=0|1 to score.",
        }
    briers = [brier(float(r["p_true"]), int(r["outcome"])) for r in scored]
    wins = sum(1 for r in scored if int(r["outcome"]) == 1)
    return {
        "n_scored": len(scored),
        "hit_rate": wins / len(scored),
        "brier_mean": sum(briers) / len(briers),
        "target_note": "Aim hit_rate ≥ 0.90 on precision-gated trades; Brier < 0.10 excellent.",
    }
