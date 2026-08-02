"""
bayesian_tracker.py
────────────────────────────────────────────────────────────────────────────
BayesianBeliefTracker — Sprint 2 · S2

Maintains a per-market belief state P(H) that is updated every time the bot
observes new evidence (a new AI confidence score).  This ensures the bot
accumulates conviction over multiple scan cycles instead of treating every
cycle as independent.

Usage:
    from bayesian_tracker import BayesianBeliefTracker
    tracker = BayesianBeliefTracker()
    posterior = tracker.update("market-id-123", likelihood_yes=0.78)
"""

from typing import Dict
from trade_utils import position_summary


class BayesianBeliefTracker:
    """Iterative Bayesian belief state per Polymarket market ID.

    P(H|E) = P(E|H) · P(H) / P(E)

    Where:
        H  = "YES outcome wins"
        E  = observed AI confidence score this cycle
        Default prior P(H) = 0.5  (50/50 at start)
    """

    def __init__(self, default_prior: float = 0.50):
        self.beliefs: Dict[str, float] = {}
        self.default_prior = default_prior

    # ── Core update ──────────────────────────────────────────────────────────
    def update(self, market_id: str, likelihood_yes: float) -> float:
        """Apply one Bayesian update step and persist the new belief.

        Args:
            market_id:      Unique identifier for the Polymarket market.
            likelihood_yes: P(E|H) — how likely we'd observe this evidence
                            if YES is the correct outcome.  Typically the
                            AI confidence score (0.0 – 1.0).

        Returns:
            posterior: Updated P(H|E) stored for the next cycle.
        """
        likelihood_yes = max(1e-4, min(likelihood_yes, 1 - 1e-4))  # clip
        prior = self.beliefs.get(market_id, self.default_prior)
        likelihood_no = 1.0 - likelihood_yes

        # Full form: P(E) = P(E|H)·P(H) + P(E|¬H)·P(¬H)
        p_e = likelihood_yes * prior + likelihood_no * (1.0 - prior)
        posterior = (likelihood_yes * prior) / p_e if p_e > 0 else prior

        self.beliefs[market_id] = round(posterior, 6)
        return posterior

    def get(self, market_id: str) -> float:
        """Return current belief for a market (defaults to prior if unknown)."""
        return self.beliefs.get(market_id, self.default_prior)

    def reset(self, market_id: str) -> None:
        """Reset belief for a market to the default prior (e.g. after market closes)."""
        self.beliefs.pop(market_id, None)

    def summary(self) -> Dict[str, float]:
        """Return all current beliefs sorted by conviction (highest first)."""
        return dict(sorted(self.beliefs.items(), key=lambda x: x[1], reverse=True))


# ── Standalone test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    tracker = BayesianBeliefTracker()

    mid = "btc-price-above-70k-by-april"
    print(f"Prior:             {tracker.get(mid):.4f}")

    # Simulate 4 scan cycles with varying AI confidence
    for cycle, conf in enumerate([0.72, 0.68, 0.81, 0.75], start=1):
        post = tracker.update(mid, conf)
        print(f"After cycle {cycle} (conf={conf:.0%}):  belief = {post:.4f}")

    print(f"\nFinal beliefs: {tracker.summary()}")

    # Demonstrate trading formulas for the top market
    top = tracker.summary()
    if top:
        top_mid, top_belief = next(iter(top.items()))
        print(f"\nTop market: {top_mid} belief={top_belief:.4f}")
        demo_prices = [0.23, 0.245, 0.26, 0.28, 0.295, 0.31, 0.33, 0.35, 0.37]
        ps = position_summary(
            market_id=top_mid,
            instrument="POLYMARKET-YES",
            entry=0.34,
            stop=0.30,
            target=0.46,
            account_balance=1000.0,
            account_risk_pct=0.10,
            win_rate=top_belief,
            win_loss_ratio=1.5,
            recent_prices=demo_prices,
        )
        print("\nPosition recommendation:")
        for k, v in ps.items():
            print(f"  {k}: {v}")
