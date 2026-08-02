#!/usr/bin/env python3
"""
Phase J CLI — Production shadow market-making daemon.

Always shadow. Never posts live CLOB orders.

Examples:
  python run_shadow_mm.py --max-cycles 5 --no-ws
  python run_shadow_mm.py --token <yes_token_id> --interval 10
  python run_shadow_mm.py --status
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys

# Ensure bot root on path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import config  # noqa: E402
from shadow_mm_daemon import ShadowMMDaemon, parse_market_universe  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [shadow_mm] %(levelname)s %(message)s",
)
logger = logging.getLogger("tradebull.shadow_mm.cli")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        description="TradeBull Phase J shadow MM daemon (simulated execution only)"
    )
    p.add_argument(
        "--token",
        action="append",
        dest="tokens",
        help="YES token id (repeatable). Overrides SHADOW_MM_TOKEN_IDS",
    )
    p.add_argument(
        "--market-id",
        action="append",
        dest="market_ids",
        help="Market id aligned with --token order",
    )
    p.add_argument(
        "--interval",
        type=float,
        default=None,
        help=f"Quote interval seconds (default {config.SHADOW_MM_QUOTE_INTERVAL_S})",
    )
    p.add_argument("--no-ws", action="store_true", help="Disable WebSocket; REST/synthetic only")
    p.add_argument("--no-fills", action="store_true", help="Disable fill simulation")
    p.add_argument(
        "--max-cycles",
        type=int,
        default=None,
        help="Stop after N cycles (0/default from env = forever)",
    )
    p.add_argument(
        "--once",
        action="store_true",
        help="Run a single cycle and exit (alias for --max-cycles 1 --no-ws if no tokens)",
    )
    p.add_argument(
        "--status",
        action="store_true",
        help="Print health JSON if present and exit",
    )
    p.add_argument(
        "--list-markets",
        action="store_true",
        help="Show resolved market universe and exit",
    )
    args = p.parse_args(argv)

    if args.status:
        path = config.SHADOW_MM_HEALTH_PATH
        if not os.path.exists(path):
            print(json.dumps({"ok": False, "reason": "no_health_file", "path": path}))
            return 1
        with open(path, "r", encoding="utf-8") as f:
            print(f.read())
        return 0

    markets = parse_market_universe(
        token_ids=args.tokens,
        market_ids=args.market_ids,
    )
    if args.list_markets:
        print(json.dumps([m.as_dict() for m in markets], indent=2))
        return 0

    max_cycles = args.max_cycles
    if args.once:
        max_cycles = 1

    print("=" * 56)
    print("  TradeBull Shadow MM Daemon  |  SIMULATED ONLY")
    print("=" * 56)
    print(f"  markets:   {len(markets)}")
    for m in markets:
        print(f"    - {m.market_id}: {m.token_id[:24]}...")
    print(f"  interval:  {args.interval or config.SHADOW_MM_QUOTE_INTERVAL_S}s")
    print(f"  ws:        {not args.no_ws and config.SHADOW_MM_USE_WS}")
    print(f"  sim fills: {not args.no_fills and config.SHADOW_MM_SIM_FILLS}")
    print(f"  max cycles:{max_cycles if max_cycles is not None else config.SHADOW_MM_MAX_CYCLES or '∞'}")
    print(f"  shadow db: {config.SHADOW_DB_PATH}")
    print(f"  health:    {config.SHADOW_MM_HEALTH_PATH}")
    print("=" * 56)
    print("  No live orders will be posted.")
    print("=" * 56)

    daemon = ShadowMMDaemon(
        markets=markets,
        quote_interval_s=args.interval,
        use_ws=False if args.no_ws else None,
        sim_fills=False if args.no_fills else None,
        max_cycles=max_cycles,
    )
    stats = daemon.run()
    print(json.dumps(stats.as_dict(), indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
