import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fill_calibration import (  # noqa: E402
    CalibrationProfile,
    build_fill_simulator,
    calibrate_from_db,
    score_calibration,
)
from fill_simulator import FillSimulator  # noqa: E402
from gate_tuner import tune_gates_from_db  # noqa: E402
from seed_shadow_demo import seed  # noqa: E402


class FillCalibrationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        seed(self.tmp.name, n_cycles=18, reset=True)

    def tearDown(self):
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_calibrate_produces_profile(self):
        profile = calibrate_from_db(self.tmp.name, min_samples=5)
        self.assertGreater(profile.n_orders, 0)
        self.assertGreater(profile.n_fills, 0)
        self.assertIsNotNone(profile.empirical_fill_rate)
        self.assertGreater(profile.maker_flow_frac, 0)
        self.assertGreaterEqual(profile.queue_ahead_frac, 0.15)
        self.assertLessEqual(profile.queue_ahead_frac, 0.85)

    def test_save_load_roundtrip(self):
        profile = calibrate_from_db(self.tmp.name, min_samples=5)
        path = tempfile.mktemp(suffix=".json")
        try:
            profile.save(path)
            loaded = CalibrationProfile.load(path)
            self.assertIsNotNone(loaded)
            self.assertAlmostEqual(loaded.maker_flow_frac, profile.maker_flow_frac)
            self.assertEqual(loaded.n_orders, profile.n_orders)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass

    def test_build_simulator_from_profile(self):
        profile = calibrate_from_db(self.tmp.name, min_samples=5)
        sim = build_fill_simulator(profile, seed=1)
        self.assertIsInstance(sim, FillSimulator)
        self.assertAlmostEqual(sim.maker_flow_frac, profile.maker_flow_frac)
        self.assertIn("profile", sim.calibration_source)

    def test_from_calibration_classmethod(self):
        profile = calibrate_from_db(self.tmp.name, min_samples=5)
        sim = FillSimulator.from_calibration(profile, seed=2)
        self.assertAlmostEqual(sim.queue_ahead_frac, profile.queue_ahead_frac)

    def test_score(self):
        profile = calibrate_from_db(self.tmp.name, min_samples=5)
        sc = score_calibration(profile, self.tmp.name)
        self.assertIn("composite", sc)
        self.assertGreaterEqual(sc["n_fills"], 1)


class GateTunerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        seed(self.tmp.name, n_cycles=20, reset=True)

    def tearDown(self):
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_tune_gates(self):
        tuning = tune_gates_from_db(self.tmp.name)
        self.assertIn("GATE_MIN_SHADOW_ORDERS", tuning.suggested)
        self.assertIn("GATE_MAX_DRAWDOWN", tuning.suggested)
        self.assertIn("GATE_MIN_FILL_RATE", tuning.suggested)
        self.assertLess(
            tuning.suggested["GATE_MIN_FILL_RATE"],
            tuning.suggested["GATE_MAX_FILL_RATE"],
        )
        self.assertTrue(tuning.env_snippet.startswith("#") or "GATE_" in tuning.env_snippet)
        path = tempfile.mktemp(suffix=".json")
        try:
            tuning.save(path)
            self.assertTrue(os.path.exists(path))
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.assertIn("suggested", data)
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass

    def test_missing_db(self):
        tuning = tune_gates_from_db(self.tmp.name + ".missing")
        # may fail counts or empty — should not crash
        self.assertIsInstance(tuning.suggested, dict)


if __name__ == "__main__":
    unittest.main()
