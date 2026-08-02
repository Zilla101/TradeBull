import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fill_simulator import FillSimulator, LatencyModel, walk_book  # noqa: E402
from local_order_book import BookLevel, LocalOrderBook  # noqa: E402
from quote_engine import (  # noqa: E402
    QuoteEngine,
    QuoteInputs,
    logit,
    post_quotes_to_shadow,
    round_to_tick,
    sigmoid,
)
from shadow_store import ShadowStore  # noqa: E402


def _book() -> LocalOrderBook:
    b = LocalOrderBook("tok-yes", market_id="m1")
    b.apply_snapshot(
        bids=[[0.44, 100], [0.43, 80], [0.42, 50]],
        asks=[[0.46, 90], [0.47, 70], [0.48, 40]],
        sequence=1,
        last_trade_px=0.45,
    )
    return b


class TransformTest(unittest.TestCase):
    def test_logit_sigmoid_roundtrip(self):
        for p in (0.1, 0.25, 0.5, 0.75, 0.9):
            self.assertAlmostEqual(sigmoid(logit(p)), p, places=6)

    def test_round_to_tick(self):
        self.assertAlmostEqual(round_to_tick(0.453, 0.01, side="BUY"), 0.45)
        self.assertAlmostEqual(round_to_tick(0.453, 0.01, side="SELL"), 0.46)


class WalkBookTest(unittest.TestCase):
    def test_walk_partial(self):
        levels = [BookLevel(0.46, 10), BookLevel(0.47, 10)]
        # Request more than visible depth → partial
        vwap, filled, n, partial = walk_book(levels, 25, side="BUY")
        self.assertTrue(partial)
        self.assertEqual(filled, 20)
        self.assertAlmostEqual(vwap, (10 * 0.46 + 10 * 0.47) / 20)
        self.assertEqual(n, 2)
        # Fully fillable size is not partial
        _, filled2, _, partial2 = walk_book(levels, 15, side="BUY")
        self.assertFalse(partial2)
        self.assertEqual(filled2, 15)


class FillSimulatorTest(unittest.TestCase):
    def setUp(self):
        self.book = _book()
        self.sim = FillSimulator(seed=42, latency=LatencyModel(mean_ms=10, std_ms=0, max_ms=10))

    def test_market_buy_walks_asks(self):
        fill = self.sim.simulate_market_order(self.book, side="BUY", size=50)
        self.assertTrue(fill.filled)
        self.assertEqual(fill.liquidity, "taker")
        self.assertGreater(fill.fill_price, 0.45)
        self.assertIsNotNone(fill.slip_bps)
        self.assertFalse(fill.is_partial)  # 50 < 90 at first level? 50 < 90 first level only
        self.assertEqual(fill.fill_size, 50)

    def test_market_fok_fails_when_too_large(self):
        fill = self.sim.simulate_market_order(
            self.book, side="BUY", size=10_000, fok=True
        )
        self.assertFalse(fill.filled)
        self.assertEqual(fill.reason, "fok_unfilled")

    def test_maker_no_flow(self):
        sim = FillSimulator(
            seed=1,
            maker_flow_frac=0.0,
            latency=LatencyModel(mean_ms=5, std_ms=0, max_ms=5),
        )
        fill = sim.simulate_maker_order(
            self.book, side="BUY", price=0.44, size=10, force_aggressor_size=0
        )
        self.assertFalse(fill.filled)
        self.assertEqual(fill.reason, "no_flow_or_queue")

    def test_maker_with_flow_partial(self):
        fill = self.sim.simulate_maker_order(
            self.book, side="BUY", price=0.44, size=20, force_aggressor_size=60
        )
        # queue ahead = 100 * 0.5 = 50; flow 60 → 10 available
        self.assertTrue(fill.filled)
        self.assertAlmostEqual(fill.fill_size, 10)
        self.assertTrue(fill.is_partial)
        self.assertEqual(fill.liquidity, "maker")
        self.assertGreater(fill.rebate_usd, 0)

    def test_marketable_limit_buy(self):
        fill = self.sim.simulate_maker_order(
            self.book, side="BUY", price=0.50, size=10
        )
        self.assertTrue(fill.filled)
        self.assertIn(fill.reason, ("marketable_limit", "market_walk"))


class QuoteEngineTest(unittest.TestCase):
    def setUp(self):
        self.engine = QuoteEngine(tick=0.01, min_half_spread=0.01, max_half_spread=0.15)

    def test_basic_two_sided_quote(self):
        q = self.engine.compute(QuoteInputs(mid=0.50, inventory=0.0))
        self.assertLess(q.bid, q.mid)
        self.assertGreater(q.ask, q.mid)
        self.assertLess(q.bid, q.ask)
        self.assertGreater(q.size_bid, 0)
        self.assertGreater(q.size_ask, 0)

    def test_inventory_skew_long_lowers_center(self):
        flat = self.engine.compute(QuoteInputs(mid=0.50, inventory=0.0))
        long = self.engine.compute(QuoteInputs(mid=0.50, inventory=150.0))
        # Long → want to sell → lower reservation / bid-ask center
        self.assertLess(long.reservation_price, flat.reservation_price + 1e-9)
        self.assertLessEqual(long.bid, flat.bid + 1e-9)
        self.assertLess(long.size_bid, long.size_ask)

    def test_extreme_widens(self):
        mid = self.engine.compute(QuoteInputs(mid=0.50, inventory=0.0))
        extreme = self.engine.compute(QuoteInputs(mid=0.08, inventory=0.0))
        self.assertGreater(extreme.widen_mult, mid.widen_mult)
        # Price-space half-spread can compress near boundaries via sigmoid;
        # the widen multiplier is the structural extreme guard.
        self.assertGreaterEqual(extreme.widen_mult, 1.5)
        self.assertLess(extreme.bid, extreme.ask)
        self.assertLess(extreme.ask, 0.5)

    def test_toxic_and_ttr_widen(self):
        calm = self.engine.compute(QuoteInputs(mid=0.50, toxic_score=0.0))
        toxic = self.engine.compute(
            QuoteInputs(mid=0.50, toxic_score=0.9, imbalance=0.8)
        )
        short_ttr = self.engine.compute(
            QuoteInputs(mid=0.50, time_to_resolution_hours=0.5)
        )
        self.assertGreater(toxic.widen_mult, calm.widen_mult)
        self.assertGreater(short_ttr.widen_mult, calm.widen_mult)

    def test_max_inventory_stops_bid(self):
        eng = QuoteEngine(max_inventory=100, quote_size=25)
        q = eng.compute(QuoteInputs(mid=0.5, inventory=100))
        self.assertEqual(q.size_bid, 0.0)
        self.assertGreater(q.size_ask, 0)

    def test_from_book(self):
        q = self.engine.compute_from_book(_book(), inventory=0)
        self.assertIsNotNone(q)
        self.assertAlmostEqual(q.mid, 0.45, places=4)


class ShadowIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = ShadowStore(db_path=self.tmp.name)
        self.book = _book()
        self.engine = QuoteEngine()

    def tearDown(self):
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_post_quotes_and_fills(self):
        quote = self.engine.compute_from_book(self.book, inventory=0)
        assert quote is not None
        result = post_quotes_to_shadow(
            self.store,
            quote,
            token_id="tok-yes",
            market_id="m1",
            book=self.book,
            try_fills=True,
            force_aggressor_size=80,
        )
        self.assertIn("BUY", result["orders"])
        self.assertIn("SELL", result["orders"])
        self.assertGreaterEqual(self.store.count("shadow_orders"), 2)
        # At least one side may fill with forced aggressor flow
        self.assertGreaterEqual(self.store.count("latency_events"), 1)
        summary = self.store.rollup_daily()
        self.assertIn("trades", summary)


if __name__ == "__main__":
    unittest.main()
