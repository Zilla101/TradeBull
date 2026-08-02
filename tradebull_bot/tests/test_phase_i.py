import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from canary_runner import LiveCanary  # noqa: E402
from seed_shadow_demo import seed  # noqa: E402
from shadow_gates import evaluate_shadow_gates, format_gate_report  # noqa: E402
from shadow_store import ShadowStore  # noqa: E402


class ShadowGatesTest(unittest.TestCase):
    def test_empty_db_fails(self):
        path = tempfile.mktemp(suffix=".db")
        if os.path.exists(path):
            os.unlink(path)
        report = evaluate_shadow_gates(db_path=path, allow_override=False)
        self.assertFalse(report.passed)

    def test_seeded_db_evaluates(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        try:
            seed(tmp.name, n_cycles=15, reset=True)
            # With loose thresholds should pass
            with patch("shadow_gates.config") as cfg:
                cfg.SHADOW_DB_PATH = tmp.name
                cfg.GATE_MIN_SHADOW_ORDERS = 5
                cfg.GATE_MIN_SHADOW_FILLS = 3
                cfg.GATE_MIN_NET_PNL = -1000.0
                cfg.GATE_MAX_DRAWDOWN = 1000.0  # fraction can be large on noisy seed equity
                cfg.GATE_MIN_FILL_RATE = 0.0
                cfg.GATE_MAX_FILL_RATE = 1.0
                cfg.GATE_MAX_ADVERSE_BPS = 10_000.0
                cfg.GATE_MAX_LATENCY_P99_MS = 1_000_000.0
                cfg.GATE_MIN_WIN_RATE = 0.0
                cfg.GATE_ALLOW_FAIL_OVERRIDE = False
                report = evaluate_shadow_gates(db_path=tmp.name, allow_override=False)
            self.assertTrue(report.passed, format_gate_report(report))
            text = format_gate_report(report)
            self.assertIn("PASS", text)
        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass

    def test_override_forces_pass(self):
        path = tempfile.mktemp(suffix=".db")
        report = evaluate_shadow_gates(db_path=path, allow_override=True)
        self.assertTrue(report.passed)
        self.assertTrue(report.override_used)


class CanaryRunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = ShadowStore(db_path=self.tmp.name)

    def tearDown(self):
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_live_arm_status_structure(self):
        status = LiveCanary.live_arm_status()
        self.assertIn("CANARY_ENABLED", status)
        self.assertIn("CANARY_ARM_ARMED", status)
        self.assertIn("all_env_ok", status)

    def test_dry_run_preflight_and_cycle(self):
        with patch("canary_runner.config") as cfg:
            self._patch_canary_cfg(cfg)
            canary = LiveCanary(
                dry_run=True,
                token_ids=[],
                skip_gate_check=True,
                store=self.store,
            )
            pre = canary.preflight()
            self.assertTrue(pre["ok"], pre)

            out = canary.run_cycle("dry-run-synthetic")
            self.assertIn("event", out)
            self.assertEqual(canary.session.cycles, 1)
            self.assertGreater(canary.session.quotes_posted, 0)
            # All gateway orders shadow
            self.assertTrue(canary.gateway.mode == "shadow")

    def test_live_preflight_blocks_without_arm(self):
        with patch("canary_runner.config") as cfg:
            self._patch_canary_cfg(cfg)
            cfg.CANARY_ENABLED = False
            cfg.CANARY_ARM = ""
            canary = LiveCanary(
                dry_run=False,
                token_ids=["tok123"],
                skip_gate_check=True,
                store=self.store,
                clob_client=MagicMock(),
            )
            pre = canary.preflight()
            self.assertFalse(pre["ok"])
            self.assertIn("not_armed", pre["reason"])

    def test_size_caps(self):
        with patch("canary_runner.config") as cfg:
            self._patch_canary_cfg(cfg)
            cfg.CANARY_MAX_ORDER_NOTIONAL_USD = 2.0
            cfg.CANARY_MAX_QUOTE_SIZE = 100
            cfg.CANARY_MAX_SESSION_NOTIONAL_USD = 10.0
            canary = LiveCanary(dry_run=True, skip_gate_check=True, store=self.store)
            sb, sa = canary._cap_sizes(0.50, 0.50, 50, 50)
            # 2 USD / 0.50 = 4 shares max per side
            self.assertLessEqual(sb, 4.0 + 1e-9)
            self.assertLessEqual(sa, 4.0 + 1e-9)

    def test_session_loss_halt(self):
        with patch("canary_runner.config") as cfg:
            self._patch_canary_cfg(cfg)
            cfg.CANARY_SESSION_LOSS_HALT_USD = 1.0
            canary = LiveCanary(dry_run=True, skip_gate_check=True, store=self.store)
            canary.session.session_pnl = -5.0
            out = canary.run_cycle("x")
            self.assertTrue(out.get("skipped"))
            self.assertTrue(canary.session.halted)

    def test_run_few_cycles_dry(self):
        with patch("canary_runner.config") as cfg:
            self._patch_canary_cfg(cfg)
            cfg.CANARY_CYCLE_SECONDS = 0.01
            canary = LiveCanary(
                dry_run=True,
                token_ids=["syn"],
                skip_gate_check=True,
                store=self.store,
            )
            session = canary.run(cycles=3)
            self.assertEqual(session.cycles, 3)
            self.assertTrue(session.dry_run)

    def _patch_canary_cfg(self, cfg):
        cfg.CANARY_ENABLED = False
        cfg.CANARY_ARM = ""
        cfg.CANARY_REQUIRE_SHADOW_GATES = True
        cfg.CANARY_TOKEN_IDS = []
        cfg.CANARY_MARKET_ID = "canary-test"
        cfg.CANARY_MAX_SESSION_NOTIONAL_USD = 25.0
        cfg.CANARY_MAX_ORDER_NOTIONAL_USD = 5.0
        cfg.CANARY_MAX_QUOTE_SIZE = 10.0
        cfg.CANARY_MAX_OPEN_ORDERS = 4
        cfg.CANARY_MAX_CYCLES = 20
        cfg.CANARY_CYCLE_SECONDS = 0.05
        cfg.CANARY_MAX_SESSION_MINUTES = 30
        cfg.CANARY_SESSION_LOSS_HALT_USD = 5.0
        cfg.CANARY_POST_ONLY = True
        cfg.EXEC_MAX_BATCH_SIZE = 15
        cfg.EXEC_LIVE_ENABLED = True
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
        cfg.DEAD_MAN_ENABLED = True
        cfg.DEAD_MAN_AUTO_CANCEL = True
        cfg.DEAD_MAN_COOLDOWN_S = 0
        cfg.DEAD_MAN_HEARTBEAT_TIMEOUT_S = 15
        cfg.CLOB_DEFAULT_TICK_SIZE = "0.01"
        cfg.BOT_EXECUTION_MODE = "shadow"
        cfg.SHADOW_DB_PATH = self.tmp.name
        cfg.WEB3_PRIVATE_KEY = ""
        cfg.POLYMARKET_API_KEY = ""
        cfg.POLYMARKET_API_SECRET = ""
        cfg.POLYMARKET_API_PASSPHRASE = ""


if __name__ == "__main__":
    unittest.main()
