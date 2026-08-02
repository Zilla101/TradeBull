import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shadow_mm_daemon import ShadowMMDaemon, parse_market_universe  # noqa: E402
from shadow_store import ShadowStore  # noqa: E402


class ParseUniverseTest(unittest.TestCase):
    def test_synthetic_when_empty(self):
        with patch("shadow_mm_daemon.config") as cfg:
            cfg.SHADOW_MM_TOKEN_IDS = []
            cfg.SHADOW_MM_MARKET_IDS = []
            cfg.SHADOW_MM_MAX_MARKETS = 10
            cfg.SHADOW_MM_ALLOW_SYNTHETIC = True
            specs = parse_market_universe()
            self.assertGreaterEqual(len(specs), 1)
            self.assertTrue(specs[0].token_id.startswith("synthetic"))

    def test_cap_markets(self):
        specs = parse_market_universe(
            token_ids=["a", "b", "c", "d"],
            market_ids=["m1", "m2", "m3", "m4"],
            max_markets=2,
        )
        self.assertEqual(len(specs), 2)
        self.assertEqual(specs[0].market_id, "m1")


class ShadowMMDaemonTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.health = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
        self.health.close()
        self.store = ShadowStore(db_path=self.tmp.name)

    def tearDown(self):
        for p in (self.tmp.name, self.health.name):
            try:
                os.unlink(p)
            except OSError:
                pass

    def _patch_cfg(self, cfg):
        cfg.SHADOW_MM_TOKEN_IDS = []
        cfg.SHADOW_MM_MARKET_IDS = []
        cfg.SHADOW_MM_QUOTE_INTERVAL_S = 0.05
        cfg.SHADOW_MM_USE_WS = False
        cfg.SHADOW_MM_REST_FALLBACK = True
        cfg.SHADOW_MM_SIM_FILLS = True
        cfg.SHADOW_MM_MAX_MARKETS = 5
        cfg.SHADOW_MM_MAX_QUOTE_SIZE = 25.0
        cfg.SHADOW_MM_MAX_ORDER_NOTIONAL_USD = 50.0
        cfg.SHADOW_MM_MAX_OPEN_ORDERS_PER_TOKEN = 4
        cfg.SHADOW_MM_ROLLUP_EVERY_N = 2
        cfg.SHADOW_MM_STATUS_EVERY_S = 999
        cfg.SHADOW_MM_STALE_BOOK_MS = 8000
        cfg.SHADOW_MM_HEALTH_PATH = self.health.name
        cfg.SHADOW_MM_MAX_CYCLES = 0
        cfg.SHADOW_MM_ALLOW_SYNTHETIC = True
        cfg.SHADOW_DB_PATH = self.tmp.name
        cfg.ACCOUNT_EQUITY_ESTIMATE_USD = 1000.0
        cfg.AS_QUOTE_SIZE = 25.0
        cfg.AS_MAX_INVENTORY = 200.0
        cfg.AS_HORIZON_HOURS = 6.0
        cfg.AS_GAMMA = 0.1
        cfg.AS_KAPPA = 1.5
        cfg.AS_SIGMA = 0.35
        cfg.AS_MIN_HALF_SPREAD = 0.01
        cfg.AS_MAX_HALF_SPREAD = 0.12
        cfg.AS_TICK_SIZE = 0.01
        cfg.AS_EXTREME_LOW = 0.1
        cfg.AS_EXTREME_HIGH = 0.9
        cfg.AS_EXTREME_WIDEN = 1.75
        cfg.AS_TOXIC_IMBALANCE = 0.45
        cfg.AS_TOXIC_WIDEN = 1.5
        cfg.AS_TTR_FULL_WIDEN_HOURS = 2.0
        cfg.AS_TTR_WIDEN = 1.6
        cfg.AS_INVENTORY_SKEW_STRENGTH = 1.0
        cfg.MAX_TRADE_FRACTION_OF_EQUITY = 0.05
        cfg.INV_MAX_MARKET_FRACTION = 0.05
        cfg.INV_MAX_SHARES_PER_MARKET = 500
        cfg.INV_MAX_NET_SHARES = 300
        cfg.INV_AUTO_MERGE = False
        cfg.INV_MERGE_MIN_SHARES = 1.0
        cfg.INV_BLOCK_OVERNIGHT_UNHEDGED = False
        cfg.EXEC_MAX_BATCH_SIZE = 15
        cfg.EXEC_POST_ONLY_DEFAULT = True
        cfg.CLOB_DEFAULT_TICK_SIZE = "0.01"
        cfg.DEAD_MAN_ENABLED = True
        cfg.DEAD_MAN_AUTO_CANCEL = True
        cfg.DEAD_MAN_COOLDOWN_S = 0
        cfg.DEAD_MAN_HEARTBEAT_TIMEOUT_S = 15
        cfg.BOT_EXECUTION_MODE = "shadow"

    def test_run_two_cycles_synthetic(self):
        with patch("shadow_mm_daemon.config") as cfg:
            self._patch_cfg(cfg)
            markets = parse_market_universe(
                token_ids=["synthetic-yes-a", "synthetic-yes-b"],
                market_ids=["m-a", "m-b"],
            )
            daemon = ShadowMMDaemon(
                markets=markets,
                quote_interval_s=0.05,
                use_ws=False,
                sim_fills=True,
                max_cycles=2,
                store=self.store,
                rest_client=None,
            )
            stats = daemon.run()
            self.assertEqual(stats.cycles, 2)
            self.assertGreaterEqual(stats.quotes, 2)
            self.assertGreaterEqual(self.store.count("shadow_orders"), 2)
            self.assertTrue(os.path.exists(self.health.name))
            with open(self.health.name, "r", encoding="utf-8") as f:
                health = json.load(f)
            self.assertEqual(health["stats"]["mode"], "shadow")
            self.assertIn("disclaimer", health)

    def test_gateway_always_shadow(self):
        with patch("shadow_mm_daemon.config") as cfg:
            self._patch_cfg(cfg)
            daemon = ShadowMMDaemon(
                markets=parse_market_universe(token_ids=["synthetic-x"], market_ids=["mx"]),
                use_ws=False,
                max_cycles=1,
                store=self.store,
            )
            self.assertEqual(daemon.gateway.mode, "shadow")
            daemon.run()
            self.assertEqual(daemon.gateway.mode, "shadow")

    def test_single_cycle_api(self):
        with patch("shadow_mm_daemon.config") as cfg:
            self._patch_cfg(cfg)
            daemon = ShadowMMDaemon(
                markets=parse_market_universe(token_ids=["synthetic-y"], market_ids=["my"]),
                use_ws=False,
                store=self.store,
            )
            results = daemon.run_cycle()
            self.assertEqual(len(results), 1)
            self.assertEqual(daemon.stats.cycles, 1)


if __name__ == "__main__":
    unittest.main()
