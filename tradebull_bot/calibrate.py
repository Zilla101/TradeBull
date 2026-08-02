#!/usr/bin/env python3
"""
Phase K CLI — Calibrate fill model + tune gates from shadow paper DB.

  python calibrate.py                 # fit + save both
  python calibrate.py --fills-only
  python calibrate.py --gates-only
  python calibrate.py --show
  python calibrate.py --score
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import config  # noqa: E402
from fill_calibration import (  # noqa: E402
    CalibrationProfile,
    build_fill_simulator,
    calibrate_from_db,
    score_calibration,
)
from gate_tuner import apply_tuning_to_env_file, tune_gates_from_db  # noqa: E402
from shadow_gates import evaluate_shadow_gates, format_gate_report  # noqa: E402


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="TradeBull Phase K calibration + gate tuning")
    p.add_argument("--db", default=config.SHADOW_DB_PATH, help="Shadow SQLite path")
    p.add_argument("--fills-only", action="store_true")
    p.add_argument("--gates-only", action="store_true")
    p.add_argument("--show", action="store_true", help="Print saved calibration/tuning")
    p.add_argument("--score", action="store_true", help="Score current calibration vs DB")
    p.add_argument("--check-gates", action="store_true", help="Evaluate gates after tuning suggestions")
    p.add_argument(
        "--write-env",
        metavar="PATH",
        help="Write suggested gates into .env (use with care)",
    )
    p.add_argument(
        "--dry-run-env",
        action="store_true",
        help="With --write-env, only print env block",
    )
    args = p.parse_args(argv)

    if args.show:
        cal = CalibrationProfile.load()
        print("=== fill_calibration.json ===")
        print(json.dumps(cal.as_dict() if cal else None, indent=2))
        from gate_tuner import GateTuning

        gt = GateTuning.load()
        print("=== gate_tuning.json ===")
        print(json.dumps(gt.as_dict() if gt else None, indent=2))
        return 0

    if args.score:
        cal = CalibrationProfile.load() or calibrate_from_db(args.db)
        print(json.dumps(score_calibration(cal, args.db), indent=2))
        return 0

    do_fills = not args.gates_only
    do_gates = not args.fills_only

    if do_fills:
        profile = calibrate_from_db(args.db)
        path = profile.save()
        print(f"[fills] saved {path}")
        print(json.dumps(profile.as_dict(), indent=2))
        # smoke construct simulator
        sim = build_fill_simulator(profile)
        print(
            f"[fills] simulator queue={sim.queue_ahead_frac:.3f} "
            f"flow={sim.maker_flow_frac:.3f} adverse={sim.default_adverse_bps:.2f} "
            f"lat_mean={sim.latency.mean_ms:.1f}ms"
        )

    if do_gates:
        tuning = tune_gates_from_db(args.db)
        path = tuning.save()
        print(f"[gates] saved {path}")
        print(json.dumps(tuning.as_dict(), indent=2))
        print("\n--- suggested .env ---")
        print(tuning.env_snippet)
        if args.write_env:
            block = apply_tuning_to_env_file(
                tuning, args.write_env, dry_run=args.dry_run_env or False
            )
            if args.dry_run_env:
                print("[gates] dry-run env block:")
                print(block)
            else:
                print(f"[gates] wrote suggestions into {args.write_env}")

    if args.check_gates:
        print("\n=== current gate evaluation (config, not yet reloaded) ===")
        report = evaluate_shadow_gates(db_path=args.db, allow_override=False)
        print(format_gate_report(report))

    print(
        "\nNote: calibration reduces sim bias vs paper logs; "
        "it does not guarantee live edge. Review gates before CANARY_ARM=ARMED."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
