import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from market_analyzer import MarketAnalyzer  # noqa: E402


class MarketAnalyzerOverfittingGuardsTest(unittest.TestCase):
    def setUp(self):
        self.analyzer = MarketAnalyzer()
        self.analyzer.tz_scanner.score_market = lambda title: 0.0
        self.analyzer.tz_scanner.latest_headlines = lambda limit=3: []

    def test_synthetic_history_is_not_tradable(self):
        decision = self.analyzer.get_ai_decision(
            event_title="Will BTC close above 100k this week?",
            yes_price=0.34,
            no_price=0.66,
            history={
                "history_7d": [{"t": i, "c": 0.30 + (i * 0.01), "v": 0} for i in range(7)],
                "history_points": 7,
                "is_synthetic": True,
                "data_source": "synthetic_fallback",
                "evidence_quality": "synthetic",
                "volume_24h": 10000,
                "open_interest": 25000,
                "trend": "Bullish",
            },
        )

        self.assertEqual(decision["decision"], "HOLD")
        self.assertEqual(decision["confidence"], 0.0)
        self.assertIn("synthetic fallback data", decision["reason"].lower())

    def test_analyze_market_gap_does_not_promote_bullish_fallback_to_trade(self):
        event = {
            "title": "Will ETH finish the month above $4k?",
            "markets": [{"id": "demo-market", "outcomePrices": [0.31, 0.69]}],
        }

        self.analyzer.get_ai_decision = lambda *args, **kwargs: {
            "decision": "HOLD",
            "confidence": 0.0,
            "reason": "OpenClaw unavailable",
        }
        self.analyzer.data_engine.fetch_historical_prices = lambda token_id: {
            "history_7d": [{"t": i, "c": 0.30 + (i * 0.01), "v": 0} for i in range(7)],
            "history_points": 7,
            "is_synthetic": False,
            "data_source": "polymarket_clob",
            "evidence_quality": "live",
            "volume_24h": 10000,
            "open_interest": 25000,
            "trend": "Bullish",
            "current_price": 0.36,
        }

        decision, history = self.analyzer.analyze_market_gap(event)

        self.assertEqual(decision["decision"], "HOLD")
        self.assertEqual(decision["confidence"], 0.0)
        self.assertIn("no trade placed", decision["reason"].lower())
        self.assertEqual(history["evidence_quality"], "live")

    def test_unstable_regime_is_blocked_before_ai_trade(self):
        with patch("market_analyzer.requests.post", side_effect=AssertionError("AI call should be skipped")):
            decision = self.analyzer.get_ai_decision(
                event_title="Will BTC close above 100k this week?",
                yes_price=0.31,
                no_price=0.69,
                history={
                    "history_7d": [
                        {"t": 1, "c": 0.20, "v": 0},
                        {"t": 2, "c": 0.21, "v": 0},
                        {"t": 3, "c": 0.22, "v": 0},
                        {"t": 4, "c": 0.60, "v": 0},
                        {"t": 5, "c": 0.20, "v": 0},
                        {"t": 6, "c": 0.70, "v": 0},
                        {"t": 7, "c": 0.10, "v": 0},
                    ],
                    "history_points": 7,
                    "is_synthetic": False,
                    "data_source": "polymarket_clob",
                    "evidence_quality": "live",
                    "volume_24h": 10000,
                    "open_interest": 25000,
                    "trend": "Sideways",
                    "macro_risk": 0.20,
                    "api_latency_ms": 350,
                },
            )

        self.assertEqual(decision["decision"], "HOLD")
        self.assertEqual(decision["confidence"], 0.0)
        self.assertEqual(decision["market_regime"], "unstable")
        self.assertIn("regime", decision["reason"].lower())

    def test_high_market_latency_is_blocked_before_ai_trade(self):
        with patch("market_analyzer.requests.post", side_effect=AssertionError("AI call should be skipped")):
            decision = self.analyzer.get_ai_decision(
                event_title="Will ETH trade above 5k next week?",
                yes_price=0.33,
                no_price=0.67,
                history={
                    "history_7d": [
                        {"t": 1, "c": 0.24, "v": 0},
                        {"t": 2, "c": 0.26, "v": 0},
                        {"t": 3, "c": 0.28, "v": 0},
                        {"t": 4, "c": 0.31, "v": 0},
                        {"t": 5, "c": 0.34, "v": 0},
                        {"t": 6, "c": 0.36, "v": 0},
                        {"t": 7, "c": 0.38, "v": 0},
                    ],
                    "history_points": 7,
                    "is_synthetic": False,
                    "data_source": "polymarket_clob",
                    "evidence_quality": "live",
                    "volume_24h": 10000,
                    "open_interest": 25000,
                    "trend": "Bullish",
                    "macro_risk": 0.10,
                    "api_latency_ms": 2500,
                },
            )

        self.assertEqual(decision["decision"], "HOLD")
        self.assertEqual(decision["confidence"], 0.0)
        self.assertIn("latency", decision["reason"].lower())


if __name__ == "__main__":
    unittest.main()
