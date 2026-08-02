"""
Seed synthetic shadow-trading data so Phase H charts are visible immediately.

Usage:
  python seed_shadow_demo.py
  python seed_shadow_demo.py --db path/to.db --reset
"""

from __future__ import annotations

import argparse
import math
import os
import random
import sys
import time

# ensure local imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import config
from fill_simulator import FillSimulator, LatencyModel
from inventory_manager import InventoryManager
from local_order_book import LocalOrderBook
from metrics import adverse_selection_bps
from quote_engine import QuoteEngine, post_quotes_to_shadow
from shadow_store import LatencySample, ShadowStore, get_shadow_store


def seed(db_path: str, n_cycles: int = 40, reset: bool = False) -> str:
    if reset and os.path.exists(db_path):
        os.remove(db_path)

    store = ShadowStore(db_path=db_path)
    inv = InventoryManager(equity_usd=1000.0, shadow_store=store, mode="shadow")
    inv.ensure_market("demo-btc", yes_token_id="yes-demo", no_token_id="no-demo")
    engine = QuoteEngine()
    sim = FillSimulator(seed=7, latency=LatencyModel(mean_ms=40, std_ms=15, max_ms=120, rng=random.Random(7)))
    rng = random.Random(7)

    mid = 0.48
    for i in range(n_cycles):
        mid = min(0.85, max(0.15, mid + rng.uniform(-0.02, 0.02)))
        spread = 0.02 + rng.random() * 0.02
        bid = round(mid - spread / 2, 2)
        ask = round(mid + spread / 2, 2)
        book = LocalOrderBook("yes-demo", market_id="demo-btc")
        book.apply_snapshot(
            [[bid, 80 + rng.randint(0, 40)], [bid - 0.01, 50]],
            [[ask, 70 + rng.randint(0, 40)], [ask + 0.01, 40]],
            sequence=i + 1,
            last_trade_px=mid,
        )
        store.insert_market_snapshot(
            token_id="yes-demo",
            market_id="demo-btc",
            best_bid=bid,
            best_ask=ask,
            mid=mid,
            spread=spread,
            bid_depth=120,
            ask_depth=110,
            source="seed",
            sequence=i + 1,
        )

        quote = engine.compute_from_book(
            book,
            inventory=inv.inventory_for_quote("demo-btc"),
            time_to_resolution_hours=12,
            equity_usd=1000.0,
        )
        if quote is None:
            continue

        flow = 40 + rng.random() * 80
        post_quotes_to_shadow(
            store,
            quote,
            token_id="yes-demo",
            market_id="demo-btc",
            book=book,
            fill_sim=sim,
            try_fills=True,
            force_aggressor_size=flow,
        )

        # Sometimes apply inventory fills for YES/NO merge demo
        if i % 5 == 0:
            inv.apply_fill("demo-btc", outcome="YES", side="BUY", qty=5, price=bid)
            inv.apply_fill("demo-btc", outcome="NO", side="BUY", qty=4, price=1 - bid)
            inv.set_marks("demo-btc", mark_yes=mid, mark_no=1 - mid)

        # Extra latency samples
        store.insert_latency_event(
            stage="seed_cycle",
            market_id="demo-btc",
            token_id="yes-demo",
            sample=LatencySample(
                t_md_rx_ms=0,
                t_process_ms=rng.uniform(2, 20),
                t_decision_ms=rng.uniform(10, 40),
                t_submit_ms=rng.uniform(20, 80),
            ),
        )

        # Theoretical vs realized noise
        theo = rng.uniform(-0.5, 1.2)
        realized = theo - abs(rng.gauss(0, 0.15))
        store.insert_pnl(
            market_id="demo-btc",
            theoretical_pnl=theo,
            realized_pnl=realized,
            fees_usd=abs(rng.gauss(0.02, 0.01)),
            rebates_usd=abs(rng.gauss(0.01, 0.005)),
            slippage_cost_usd=abs(rng.gauss(0.03, 0.02)),
            equity=1000 + i * 0.5 + realized,
            note=f"seed cycle {i}",
        )

    summary = store.rollup_daily()
    print(f"[seed] wrote shadow DB → {db_path}")
    print(f"[seed] orders={store.count('shadow_orders')} fills={store.count('shadow_fills')} "
          f"pnl={store.count('pnl')} snapshots={store.count('market_snapshots')}")
    print(f"[seed] daily rollup keys: {list(summary.keys())}")
    return db_path


def main():
    p = argparse.ArgumentParser(description="Seed TradeBull shadow SQLite demo data")
    p.add_argument("--db", default=config.SHADOW_DB_PATH)
    p.add_argument("--cycles", type=int, default=40)
    p.add_argument("--reset", action="store_true")
    args = p.parse_args()
    seed(args.db, n_cycles=args.cycles, reset=args.reset)


if __name__ == "__main__":
    main()
