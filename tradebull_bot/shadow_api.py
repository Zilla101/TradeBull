"""
Read-only aggregations over the shadow SQLite DB for dashboard charts (Phase H).

All metrics are simulated-execution unless the bot later writes live labels.
"""

from __future__ import annotations

import math
import os
import sqlite3
from typing import Any, Dict, List, Optional, Sequence

from config import config
from metrics import max_drawdown, percentile


def _connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).fetchone()
    return row is not None


class ShadowDashboardAPI:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or config.SHADOW_DB_PATH

    def health(self) -> Dict[str, Any]:
        exists = os.path.exists(self.db_path)
        size = os.path.getsize(self.db_path) if exists else 0
        return {
            "ok": True,
            "db_path": self.db_path,
            "db_exists": exists,
            "db_size_bytes": size,
            "label": "simulated_execution",
            "disclaimer": (
                "Shadow metrics approximate live performance. Queue priority, "
                "hidden toxic flow, and regime shifts are not fully modeled."
            ),
        }

    def summary(self) -> Dict[str, Any]:
        if not os.path.exists(self.db_path):
            return {"empty": True, **self.health(), "metrics": {}}

        from shadow_store import ShadowStore

        store = ShadowStore(db_path=self.db_path)
        metrics = store.summarize_session()
        with _connect(self.db_path) as conn:
            open_orders = 0
            if _table_exists(conn, "shadow_orders"):
                open_orders = conn.execute(
                    """
                    SELECT COUNT(*) AS c FROM shadow_orders
                    WHERE status LIKE '%open%' OR status LIKE '%pending%'
                       OR status = 'shadow_open' OR status = 'live_open'
                    """
                ).fetchone()["c"]
            positions_n = 0
            if _table_exists(conn, "positions"):
                positions_n = conn.execute(
                    "SELECT COUNT(*) AS c FROM positions WHERE ABS(qty) > 1e-12"
                ).fetchone()["c"]

        return {
            "empty": False,
            **self.health(),
            "metrics": metrics,
            "open_orders": open_orders,
            "active_positions": positions_n,
        }

    def pnl_series(self, limit: int = 500) -> Dict[str, Any]:
        if not os.path.exists(self.db_path):
            return {"points": [], "equity_curve": [], "drawdown_curve": []}

        with _connect(self.db_path) as conn:
            if not _table_exists(conn, "pnl"):
                return {"points": [], "equity_curve": [], "drawdown_curve": []}
            rows = conn.execute(
                """
                SELECT ts_ms, theoretical_pnl, realized_pnl, unrealized_pnl,
                       fees_usd, rebates_usd, slippage_cost_usd, net_pnl, equity, note
                FROM pnl ORDER BY id ASC LIMIT ?
                """,
                (int(limit),),
            ).fetchall()

        points = []
        equity = []
        running = 0.0
        peak = 0.0
        drawdown = []
        for r in rows:
            net = float(r["net_pnl"] or 0)
            running += net
            if running > peak:
                peak = running
            dd = ((peak - running) / abs(peak)) if peak else 0.0
            pt = {
                "ts_ms": int(r["ts_ms"] or 0),
                "theoretical_pnl": float(r["theoretical_pnl"] or 0),
                "realized_pnl": float(r["realized_pnl"] or 0),
                "unrealized_pnl": float(r["unrealized_pnl"] or 0),
                "fees_usd": float(r["fees_usd"] or 0),
                "rebates_usd": float(r["rebates_usd"] or 0),
                "slippage_cost_usd": float(r["slippage_cost_usd"] or 0),
                "net_pnl": net,
                "cumulative_net": running,
                "equity": float(r["equity"]) if r["equity"] is not None else running,
                "note": r["note"],
            }
            points.append(pt)
            equity.append(running)
            drawdown.append(dd)

        return {
            "points": points,
            "equity_curve": equity,
            "drawdown_curve": drawdown,
            "max_drawdown": max_drawdown(equity) if equity else None,
            "label": "simulated_execution",
        }

    def latency_histogram(self, bins: int = 20, limit: int = 5000) -> Dict[str, Any]:
        if not os.path.exists(self.db_path):
            return {"bins": [], "counts": [], "stats": {}}

        with _connect(self.db_path) as conn:
            if not _table_exists(conn, "latency_events"):
                return {"bins": [], "counts": [], "stats": {}}
            rows = conn.execute(
                """
                SELECT total_ms FROM latency_events
                WHERE total_ms IS NOT NULL
                ORDER BY id DESC LIMIT ?
                """,
                (int(limit),),
            ).fetchall()

        vals = [float(r["total_ms"]) for r in rows if r["total_ms"] is not None]
        if not vals:
            return {"bins": [], "counts": [], "stats": {}}

        lo, hi = min(vals), max(vals)
        if hi <= lo:
            hi = lo + 1.0
        n_bins = max(1, int(bins))
        width = (hi - lo) / n_bins
        counts = [0] * n_bins
        edges = [lo + i * width for i in range(n_bins + 1)]
        for v in vals:
            idx = int((v - lo) / width)
            if idx >= n_bins:
                idx = n_bins - 1
            if idx < 0:
                idx = 0
            counts[idx] += 1
        centers = [(edges[i] + edges[i + 1]) / 2 for i in range(n_bins)]

        return {
            "bins": centers,
            "edges": edges,
            "counts": counts,
            "stats": {
                "n": len(vals),
                "mean": sum(vals) / len(vals),
                "p50": percentile(vals, 50),
                "p95": percentile(vals, 95),
                "p99": percentile(vals, 99),
                "min": lo,
                "max": hi,
            },
            "label": "simulated_execution",
        }

    def slippage_distribution(self, bins: int = 15, limit: int = 5000) -> Dict[str, Any]:
        if not os.path.exists(self.db_path):
            return {"bins": [], "counts": [], "stats": {}}

        with _connect(self.db_path) as conn:
            if not _table_exists(conn, "shadow_fills"):
                return {"bins": [], "counts": [], "stats": {}}
            rows = conn.execute(
                """
                SELECT slip_bps FROM shadow_fills
                WHERE slip_bps IS NOT NULL
                ORDER BY id DESC LIMIT ?
                """,
                (int(limit),),
            ).fetchall()

        vals = [float(r["slip_bps"]) for r in rows]
        if not vals:
            return {"bins": [], "counts": [], "stats": {}}

        lo, hi = min(vals), max(vals)
        if hi <= lo:
            hi = lo + 1.0
        n_bins = max(1, int(bins))
        width = (hi - lo) / n_bins
        counts = [0] * n_bins
        for v in vals:
            idx = min(n_bins - 1, max(0, int((v - lo) / width)))
            counts[idx] += 1
        centers = [lo + (i + 0.5) * width for i in range(n_bins)]
        return {
            "bins": centers,
            "counts": counts,
            "stats": {
                "n": len(vals),
                "mean": sum(vals) / len(vals),
                "p50": percentile(vals, 50),
                "p95": percentile(vals, 95),
            },
            "label": "simulated_execution",
        }

    def fill_rate_series(self, limit: int = 200) -> Dict[str, Any]:
        """Rolling fill rate over order chronology."""
        if not os.path.exists(self.db_path):
            return {"points": []}

        with _connect(self.db_path) as conn:
            if not _table_exists(conn, "shadow_orders"):
                return {"points": []}
            rows = conn.execute(
                """
                SELECT ts_ms, status FROM shadow_orders
                ORDER BY id ASC LIMIT ?
                """,
                (int(limit),),
            ).fetchall()

        points = []
        filled = 0
        total = 0
        for r in rows:
            total += 1
            st = (r["status"] or "").lower()
            if "fill" in st or st in ("filled", "partial", "shadow_filled", "shadow_partial"):
                filled += 1
            points.append(
                {
                    "ts_ms": int(r["ts_ms"] or 0),
                    "fill_rate": filled / total,
                    "n": total,
                    "filled": filled,
                }
            )
        return {"points": points, "label": "simulated_execution"}

    def positions(self) -> Dict[str, Any]:
        if not os.path.exists(self.db_path):
            return {"rows": [], "exposure_by_market": []}

        with _connect(self.db_path) as conn:
            if not _table_exists(conn, "positions"):
                return {"rows": [], "exposure_by_market": []}
            rows = conn.execute(
                """
                SELECT ts_ms, market_id, token_id, side, qty, avg_price,
                       unrealized_pnl, realized_pnl, notional_usd, mark_price
                FROM positions
                WHERE ABS(qty) > 1e-12
                ORDER BY ABS(notional_usd) DESC
                """
            ).fetchall()

        out = [dict(r) for r in rows]
        by_mkt: Dict[str, float] = {}
        for r in out:
            mid = r.get("market_id") or "unknown"
            by_mkt[mid] = by_mkt.get(mid, 0.0) + abs(float(r.get("notional_usd") or 0))

        exposure = [
            {"market_id": k, "notional_usd": v}
            for k, v in sorted(by_mkt.items(), key=lambda x: -x[1])
        ]
        return {
            "rows": out,
            "exposure_by_market": exposure,
            "label": "simulated_execution",
        }

    def recent_fills(self, limit: int = 50) -> Dict[str, Any]:
        if not os.path.exists(self.db_path):
            return {"rows": []}

        with _connect(self.db_path) as conn:
            if not _table_exists(conn, "shadow_fills"):
                return {"rows": []}
            rows = conn.execute(
                """
                SELECT fill_uid, order_uid, ts_ms, market_id, token_id, side,
                       fill_price, fill_size, notional_usd, slip_bps, is_partial,
                       fill_time_ms, adverse_bps, fee_usd, rebate_usd, liquidity
                FROM shadow_fills ORDER BY id DESC LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
        return {"rows": [dict(r) for r in rows], "label": "simulated_execution"}

    def recent_orders(self, limit: int = 50) -> Dict[str, Any]:
        if not os.path.exists(self.db_path):
            return {"rows": []}

        with _connect(self.db_path) as conn:
            if not _table_exists(conn, "shadow_orders"):
                return {"rows": []}
            rows = conn.execute(
                """
                SELECT order_uid, ts_ms, market_id, token_id, side, order_type,
                       price, size, notional_usd, status, strategy, reason
                FROM shadow_orders ORDER BY id DESC LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
        return {"rows": [dict(r) for r in rows], "label": "simulated_execution"}

    def win_loss(self) -> Dict[str, Any]:
        if not os.path.exists(self.db_path):
            return {"wins": 0, "losses": 0, "win_rate": None, "pnls": []}

        with _connect(self.db_path) as conn:
            if not _table_exists(conn, "pnl"):
                return {"wins": 0, "losses": 0, "win_rate": None, "pnls": []}
            rows = conn.execute(
                "SELECT net_pnl FROM pnl WHERE net_pnl IS NOT NULL"
            ).fetchall()

        pnls = [float(r["net_pnl"]) for r in rows if float(r["net_pnl"] or 0) != 0]
        wins = sum(1 for p in pnls if p > 0)
        losses = sum(1 for p in pnls if p < 0)
        wr = (wins / len(pnls)) if pnls else None
        return {
            "wins": wins,
            "losses": losses,
            "win_rate": wr,
            "pnls": pnls[-100:],
            "label": "simulated_execution",
        }

    def fill_heatmap(self) -> Dict[str, Any]:
        """
        Coarse fill probability heatmap: distance-from-mid buckets × liquidity.
        Uses market_snapshots mid + shadow_orders price when available.
        """
        if not os.path.exists(self.db_path):
            return {"matrix": [], "x_labels": [], "y_labels": []}

        # Simplified: use static prior bins from fill_simulator helper + empirical if possible
        from fill_simulator import fill_probability_heatmap_bin

        x_labels = ["0 tick", "1 tick", "2 tick", "3+ tick"]
        y_labels = ["thin", "medium", "thick"]
        matrix = []
        for depth in y_labels:
            row = []
            for i, _ in enumerate(x_labels):
                row.append(fill_probability_heatmap_bin(distance_ticks=i, depth_bucket=depth))
            matrix.append(row)

        # Overlay empirical fill rates by |price-mid| if we have snapshots+orders
        # (best-effort; falls back to prior matrix)
        return {
            "matrix": matrix,
            "x_labels": x_labels,
            "y_labels": y_labels,
            "unit": "fill_probability",
            "label": "simulated_execution",
            "note": "Prior heatmap; refine with live shadow ticks over time",
        }

    def bundle(self) -> Dict[str, Any]:
        """Single payload for the analytics dashboard refresh."""
        return {
            "summary": self.summary(),
            "pnl": self.pnl_series(),
            "latency": self.latency_histogram(),
            "slippage": self.slippage_distribution(),
            "fill_rate": self.fill_rate_series(),
            "positions": self.positions(),
            "fills": self.recent_fills(30),
            "orders": self.recent_orders(30),
            "win_loss": self.win_loss(),
            "heatmap": self.fill_heatmap(),
        }
