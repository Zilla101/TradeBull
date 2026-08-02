import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from seed_shadow_demo import seed  # noqa: E402
from shadow_api import ShadowDashboardAPI  # noqa: E402


class ShadowApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        seed(self.tmp.name, n_cycles=12, reset=True)
        self.api = ShadowDashboardAPI(db_path=self.tmp.name)

    def tearDown(self):
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_health_and_summary(self):
        h = self.api.health()
        self.assertTrue(h["db_exists"])
        self.assertEqual(h["label"], "simulated_execution")
        s = self.api.summary()
        self.assertFalse(s.get("empty"))
        self.assertIn("metrics", s)
        self.assertIn("net_pnl", s["metrics"])

    def test_pnl_and_drawdown(self):
        pnl = self.api.pnl_series()
        self.assertGreater(len(pnl["points"]), 0)
        self.assertEqual(len(pnl["equity_curve"]), len(pnl["points"]))
        self.assertEqual(len(pnl["drawdown_curve"]), len(pnl["points"]))

    def test_latency_histogram(self):
        lat = self.api.latency_histogram()
        self.assertTrue(lat["bins"])
        self.assertEqual(len(lat["bins"]), len(lat["counts"]))
        self.assertIn("p95", lat["stats"])

    def test_fill_rate_and_bundle(self):
        fr = self.api.fill_rate_series()
        self.assertTrue(fr["points"])
        bundle = self.api.bundle()
        for key in (
            "summary",
            "pnl",
            "latency",
            "slippage",
            "fill_rate",
            "positions",
            "fills",
            "orders",
            "win_loss",
            "heatmap",
        ):
            self.assertIn(key, bundle)

    def test_empty_db(self):
        missing = self.tmp.name + ".nope"
        api = ShadowDashboardAPI(db_path=missing)
        self.assertTrue(api.summary().get("empty") or not api.health()["db_exists"])
        self.assertEqual(api.pnl_series()["points"], [])


if __name__ == "__main__":
    unittest.main()
