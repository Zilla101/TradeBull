import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import config  # noqa: E402
from trade_executor import TradeExecutor  # noqa: E402


class TradeExecutorGuardsTest(unittest.TestCase):
    def setUp(self):
        self.executor = TradeExecutor()
        self.executor.mode = "auto"
        self.executor.client = None

    def test_execution_is_blocked_for_unstable_regime(self):
        result = self.executor.execute_trade(
            {
                "decision": "BUY_YES",
                "confidence": 0.79,
                "kelly_bet_fraction": 0.15,
                "evidence_quality": "live",
                "market_regime": "unstable",
                "regime_shift_score": config.MAX_REGIME_SHIFT_SCORE + 0.10,
                "api_latency_ms": 200,
                "position_plan": {"risk_amount": 25.0},
                "yes_token_id": "yes-1",
            },
            "Will BTC close green today?",
        )

        self.assertEqual(result["status"], "skipped")
        self.assertIn("unstable market regime", result["reason"].lower())

    def test_execution_amount_is_capped_by_equity_limits(self):
        result = self.executor.execute_trade(
            {
                "decision": "BUY_YES",
                "confidence": 0.79,
                "kelly_bet_fraction": 0.40,
                "evidence_quality": "live",
                "market_regime": "trending",
                "regime_shift_score": 0.10,
                "api_latency_ms": 200,
                "position_plan": {"risk_amount": 25.0},
                "yes_token_id": "yes-2",
            },
            "Will ETH rally this week?",
        )

        # Default BOT_EXECUTION_MODE is shadow (no live post).
        self.assertIn(result["status"], ("shadow", "simulation"))
        self.assertEqual(result["amount"], 50.0)


if __name__ == "__main__":
    unittest.main()
