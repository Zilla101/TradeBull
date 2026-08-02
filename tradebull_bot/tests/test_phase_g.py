import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inventory_manager import InventoryManager, wire_quote_with_inventory  # noqa: E402
from local_order_book import LocalOrderBook  # noqa: E402
from quote_engine import QuoteEngine  # noqa: E402
from shadow_store import ShadowStore  # noqa: E402


class InventoryFillTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = ShadowStore(db_path=self.tmp.name)
        self.inv = InventoryManager(
            equity_usd=1000.0, shadow_store=self.store, mode="shadow"
        )
        self.inv.ensure_market(
            "m1",
            yes_token_id="yes-t",
            no_token_id="no-t",
            condition_id="0x" + "ab" * 32,
        )
        # Disable auto-merge during basic fill tests
        self._auto = None

    def tearDown(self):
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_buy_yes_and_avg(self):
        with patch("inventory_manager.config") as cfg:
            self._patch_limits(cfg, auto_merge=False)
            self.inv.apply_fill("m1", outcome="YES", side="BUY", qty=10, price=0.40)
            self.inv.apply_fill("m1", outcome="YES", side="BUY", qty=10, price=0.50)
            m = self.inv.get("m1")
            self.assertAlmostEqual(m.yes_qty, 20)
            self.assertAlmostEqual(m.yes_avg, 0.45)

    def test_sell_realizes_pnl(self):
        with patch("inventory_manager.config") as cfg:
            self._patch_limits(cfg, auto_merge=False)
            self.inv.apply_fill("m1", outcome="YES", side="BUY", qty=10, price=0.40)
            self.inv.apply_fill("m1", outcome="YES", side="SELL", qty=10, price=0.50)
            m = self.inv.get("m1")
            self.assertAlmostEqual(m.yes_qty, 0)
            self.assertAlmostEqual(m.realized_pnl, 1.0)  # 10 * 0.10

    def _patch_limits(self, cfg, auto_merge=True):
        cfg.INV_AUTO_MERGE = auto_merge
        cfg.INV_MERGE_MIN_SHARES = 1.0
        cfg.INV_MAX_MARKET_FRACTION = 0.05
        cfg.INV_MAX_SHARES_PER_MARKET = 500
        cfg.INV_MAX_NET_SHARES = 300
        cfg.INV_BLOCK_OVERNIGHT_UNHEDGED = True
        cfg.INV_OVERNIGHT_UTC_HOUR = 22
        cfg.INV_MERGE_GAS_USD_ESTIMATE = 0.05
        cfg.CTF_COLLATERAL_TOKEN = ""
        cfg.CTF_ADDRESS = "0x4D97DCd97eC945f40cF65F87097ACe5EA0476045"
        cfg.CTF_PARENT_COLLECTION_ID = "0x" + "00" * 32
        cfg.ACCOUNT_EQUITY_ESTIMATE_USD = 1000.0


class InventoryLimitsTest(unittest.TestCase):
    def setUp(self):
        self.inv = InventoryManager(equity_usd=1000.0, mode="shadow")
        self.inv.ensure_market("m1")

    def test_market_fraction_cap(self):
        # 5% of 1000 = $50; at 0.50 that's 100 shares max notional
        with patch("inventory_manager.config") as cfg:
            cfg.INV_MAX_MARKET_FRACTION = 0.05
            cfg.INV_MAX_SHARES_PER_MARKET = 10_000
            cfg.INV_MAX_NET_SHARES = 10_000
            cfg.INV_BLOCK_OVERNIGHT_UNHEDGED = False
            cfg.INV_AUTO_MERGE = False
            cfg.INV_MERGE_MIN_SHARES = 1.0
            # First buy 80 shares @ 0.50 = $40 OK
            ok = self.inv.check_order("m1", outcome="YES", side="BUY", qty=80, price=0.50)
            self.assertTrue(ok.allowed)
            self.inv.apply_fill("m1", outcome="YES", side="BUY", qty=80, price=0.50)
            # Next 40 shares @ 0.50 = $20 would make $60 > $50
            bad = self.inv.check_order("m1", outcome="YES", side="BUY", qty=40, price=0.50)
            self.assertFalse(bad.allowed)
            self.assertEqual(bad.reason, "market_fraction_cap")

    def test_max_net_shares(self):
        with patch("inventory_manager.config") as cfg:
            cfg.INV_MAX_MARKET_FRACTION = 1.0
            cfg.INV_MAX_SHARES_PER_MARKET = 10_000
            cfg.INV_MAX_NET_SHARES = 50
            cfg.INV_BLOCK_OVERNIGHT_UNHEDGED = False
            cfg.INV_AUTO_MERGE = False
            cfg.INV_MERGE_MIN_SHARES = 1.0
            self.inv.apply_fill("m1", outcome="YES", side="BUY", qty=50, price=0.4)
            bad = self.inv.check_order("m1", outcome="YES", side="BUY", qty=1, price=0.4)
            self.assertFalse(bad.allowed)
            self.assertEqual(bad.reason, "max_net_shares")

    def test_overnight_blocks_increasing_net(self):
        with patch("inventory_manager.config") as cfg:
            cfg.INV_MAX_MARKET_FRACTION = 1.0
            cfg.INV_MAX_SHARES_PER_MARKET = 10_000
            cfg.INV_MAX_NET_SHARES = 10_000
            cfg.INV_BLOCK_OVERNIGHT_UNHEDGED = True
            cfg.INV_AUTO_MERGE = False
            cfg.INV_MERGE_MIN_SHARES = 1.0
            self.inv.set_overnight_override(True)
            self.inv.apply_fill("m1", outcome="YES", side="BUY", qty=10, price=0.4)
            # Increasing YES net blocked
            bad = self.inv.check_order("m1", outcome="YES", side="BUY", qty=5, price=0.4)
            self.assertFalse(bad.allowed)
            self.assertEqual(bad.reason, "overnight_unhedged_block")
            # Buying NO reduces |net| — allowed
            ok = self.inv.check_order("m1", outcome="NO", side="BUY", qty=5, price=0.4)
            self.assertTrue(ok.allowed)


class InventoryMergeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = ShadowStore(db_path=self.tmp.name)
        self.inv = InventoryManager(
            equity_usd=1000.0, shadow_store=self.store, mode="shadow"
        )
        self.inv.ensure_market("m1", yes_token_id="y", no_token_id="n")

    def tearDown(self):
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_shadow_merge_releases_collateral(self):
        with patch("inventory_manager.config") as cfg:
            cfg.INV_AUTO_MERGE = False
            cfg.INV_MERGE_MIN_SHARES = 1.0
            cfg.INV_MAX_MARKET_FRACTION = 1.0
            cfg.INV_MAX_SHARES_PER_MARKET = 10_000
            cfg.INV_MAX_NET_SHARES = 10_000
            cfg.INV_BLOCK_OVERNIGHT_UNHEDGED = False
            cfg.INV_MERGE_GAS_USD_ESTIMATE = 0.05
            cfg.CTF_COLLATERAL_TOKEN = ""
            self.inv.apply_fill("m1", outcome="YES", side="BUY", qty=10, price=0.40)
            self.inv.apply_fill("m1", outcome="NO", side="BUY", qty=8, price=0.55)
            m = self.inv.get("m1")
            self.assertAlmostEqual(m.complementary, 8)

            result = self.inv.merge_complementary("m1")
            self.assertTrue(result.success)
            self.assertEqual(result.mode, "shadow")
            self.assertAlmostEqual(result.amount, 8)
            self.assertAlmostEqual(result.collateral_released_usd, 8.0)
            # cost pair = 0.40+0.55=0.95 → pnl = 8*(1-0.95)=0.4
            self.assertAlmostEqual(result.realized_pnl_delta, 0.4, places=6)

            m2 = self.inv.get("m1")
            self.assertAlmostEqual(m2.yes_qty, 2)
            self.assertAlmostEqual(m2.no_qty, 0)
            self.assertTrue(m2.is_hedged() is False)
            self.assertAlmostEqual(m2.net_yes, 2)

    def test_auto_merge_on_fill(self):
        with patch("inventory_manager.config") as cfg:
            cfg.INV_AUTO_MERGE = True
            cfg.INV_MERGE_MIN_SHARES = 1.0
            cfg.INV_MAX_MARKET_FRACTION = 1.0
            cfg.INV_MAX_SHARES_PER_MARKET = 10_000
            cfg.INV_MAX_NET_SHARES = 10_000
            cfg.INV_BLOCK_OVERNIGHT_UNHEDGED = False
            cfg.INV_MERGE_GAS_USD_ESTIMATE = 0.05
            cfg.CTF_COLLATERAL_TOKEN = ""
            self.inv.apply_fill("m1", outcome="YES", side="BUY", qty=5, price=0.5)
            self.inv.apply_fill("m1", outcome="NO", side="BUY", qty=5, price=0.5)
            m = self.inv.get("m1")
            self.assertAlmostEqual(m.yes_qty, 0)
            self.assertAlmostEqual(m.no_qty, 0)
            self.assertAlmostEqual(m.merged_shares, 5)


class FlattenAndQuoteWireTest(unittest.TestCase):
    def test_flatten_plan(self):
        inv = InventoryManager(equity_usd=1000.0, mode="shadow")
        with patch("inventory_manager.config") as cfg:
            cfg.INV_AUTO_MERGE = False
            cfg.INV_MERGE_MIN_SHARES = 1.0
            cfg.INV_MAX_MARKET_FRACTION = 1.0
            cfg.INV_MAX_SHARES_PER_MARKET = 10_000
            cfg.INV_MAX_NET_SHARES = 10_000
            cfg.INV_BLOCK_OVERNIGHT_UNHEDGED = False
            inv.apply_fill("m1", outcome="YES", side="BUY", qty=12, price=0.4)
            plans = inv.build_flatten_plans()
            self.assertEqual(len(plans), 1)
            self.assertAlmostEqual(plans[0].sell_yes, 12)
            inv.execute_flatten_shadow(plans[0], yes_price=0.42)
            self.assertTrue(inv.get("m1").is_hedged())
            self.assertAlmostEqual(inv.get("m1").yes_qty, 0)

    def test_wire_quote_clips_inventory(self):
        inv = InventoryManager(equity_usd=100.0, mode="shadow")  # small equity
        book = LocalOrderBook("tok")
        book.apply_snapshot([[0.44, 100]], [[0.46, 100]], sequence=1)
        engine = QuoteEngine(quote_size=1000)  # huge desired size
        with patch("inventory_manager.config") as cfg:
            cfg.INV_AUTO_MERGE = False
            cfg.INV_MERGE_MIN_SHARES = 1.0
            cfg.INV_MAX_MARKET_FRACTION = 0.05  # $5 notional
            cfg.INV_MAX_SHARES_PER_MARKET = 10_000
            cfg.INV_MAX_NET_SHARES = 10_000
            cfg.INV_BLOCK_OVERNIGHT_UNHEDGED = False
            cfg.MAX_TRADE_FRACTION_OF_EQUITY = 0.05
            cfg.AS_TOXIC_IMBALANCE = 0.45
            quote = wire_quote_with_inventory(engine, inv, book, "m1")
            self.assertIsNotNone(quote)
            # Bid size should be clipped by notional room ~ 5/0.43
            self.assertLess(quote.size_bid, 1000)
            self.assertGreaterEqual(quote.size_bid, 0)


if __name__ == "__main__":
    unittest.main()
