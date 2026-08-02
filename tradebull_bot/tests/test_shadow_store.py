import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from metrics import (  # noqa: E402
    adverse_selection_bps,
    max_drawdown,
    percentile,
    slip_bps,
    theoretical_vs_realized,
    win_rate,
)
from shadow_store import LatencySample, ShadowStore  # noqa: E402


class MetricsTest(unittest.TestCase):
    def test_percentile_and_win_rate(self):
        self.assertEqual(percentile([1, 2, 3, 4], 50), 2.5)
        self.assertAlmostEqual(win_rate([1, -1, 2, 0]), 2 / 3)

    def test_max_drawdown(self):
        self.assertAlmostEqual(max_drawdown([100, 120, 90, 95]), (120 - 90) / 120)

    def test_slip_and_adverse(self):
        self.assertAlmostEqual(slip_bps(0.50, 0.51, "BUY"), 200.0)
        self.assertGreater(adverse_selection_bps("BUY", 0.50, 0.49), 0)

    def test_theoretical_vs_realized(self):
        gap = theoretical_vs_realized(10, 8, fees=0.5, rebates=0.2, slippage_cost=0.3)
        self.assertAlmostEqual(gap["execution_aware_pnl"], 8 + 0.2 - 0.5 - 0.3)


class ShadowStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = ShadowStore(db_path=self.tmp.name)

    def tearDown(self):
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_schema_and_roundtrip(self):
        self.store.insert_market_snapshot(
            token_id="tok-yes",
            market_id="m1",
            best_bid=0.44,
            best_ask=0.46,
            bid_depth=100,
            ask_depth=80,
            source="test",
        )
        order_uid = self.store.insert_shadow_order(
            token_id="tok-yes",
            side="BUY",
            price=0.45,
            size=10,
            notional_usd=4.5,
            status="shadow_pending",
            strategy="as_quote",
        )
        self.store.insert_shadow_fill(
            order_uid=order_uid,
            token_id="tok-yes",
            side="BUY",
            fill_price=0.45,
            fill_size=10,
            slip_bps=0.0,
            fill_time_ms=120,
            mid_at_fill=0.45,
            mid_1s_later=0.44,
            adverse_bps=adverse_selection_bps("BUY", 0.45, 0.44),
            liquidity="maker",
        )
        self.store.insert_latency_event(
            stage="quote_cycle",
            token_id="tok-yes",
            sample=LatencySample(
                t_md_rx_ms=0,
                t_process_ms=5,
                t_decision_ms=12,
                t_submit_ms=18,
            ),
        )
        self.store.upsert_position(
            market_id="m1",
            token_id="tok-yes",
            qty=10,
            side="BUY",
            avg_price=0.45,
        )
        self.store.insert_pnl(
            theoretical_pnl=1.0,
            realized_pnl=0.7,
            fees_usd=0.05,
            rebates_usd=0.1,
            slippage_cost_usd=0.05,
            equity=1000.0,
        )
        summary = self.store.rollup_daily()

        self.assertEqual(self.store.count("market_snapshots"), 1)
        self.assertEqual(self.store.count("shadow_orders"), 1)
        self.assertEqual(self.store.count("shadow_fills"), 1)
        self.assertEqual(self.store.count("latency_events"), 1)
        self.assertEqual(self.store.count("positions"), 1)
        self.assertEqual(self.store.count("pnl"), 1)
        self.assertEqual(self.store.count("daily_statistics"), 1)
        self.assertEqual(summary["fills"], 1)
        self.assertIsNotNone(summary["latency_p50_ms"])


if __name__ == "__main__":
    unittest.main()
