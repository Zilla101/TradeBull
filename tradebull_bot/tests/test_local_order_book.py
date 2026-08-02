import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from local_order_book import LocalOrderBook, OrderBookRegistry  # noqa: E402


class LocalOrderBookTest(unittest.TestCase):
    def test_snapshot_and_top(self):
        book = LocalOrderBook("tok1")
        book.apply_snapshot(
            bids=[[0.44, 100], [0.43, 50]],
            asks=[[0.46, 80], [0.47, 40]],
            sequence=1,
        )
        top = book.top(2)
        self.assertEqual(top.best_bid, 0.44)
        self.assertEqual(top.best_ask, 0.46)
        self.assertAlmostEqual(top.mid, 0.45)
        self.assertAlmostEqual(top.spread, 0.02)
        self.assertFalse(book.stale)

    def test_delta_and_sequence_gap(self):
        book = LocalOrderBook("tok1")
        book.apply_snapshot(bids=[[0.5, 10]], asks=[[0.55, 10]], sequence=10)
        ok = book.apply_delta(side="BUY", price=0.51, size=5, sequence=11)
        self.assertTrue(ok)
        self.assertEqual(book.top().best_bid, 0.51)

        # Gap -> stale
        ok2 = book.apply_delta(side="BUY", price=0.52, size=5, sequence=20)
        self.assertFalse(ok2)
        self.assertTrue(book.stale)

    def test_from_clob_dict(self):
        summary = {
            "bids": [{"price": "0.40", "size": "12"}, {"price": "0.39", "size": "3"}],
            "asks": [{"price": "0.42", "size": "8"}],
            "last_trade_price": "0.41",
        }
        book = LocalOrderBook.from_clob_summary("tok2", summary)
        self.assertEqual(book.top().best_bid, 0.40)
        self.assertEqual(book.top().best_ask, 0.42)
        self.assertEqual(book.last_trade_px, 0.41)

    def test_registry(self):
        reg = OrderBookRegistry()
        a = reg.get_or_create("t1", market_id="m1")
        b = reg.get_or_create("t1")
        self.assertIs(a, b)
        self.assertEqual(a.market_id, "m1")


if __name__ == "__main__":
    unittest.main()
