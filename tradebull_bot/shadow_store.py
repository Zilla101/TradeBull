"""
SQLite shadow-trading store for TradeBull.

Tables (research strategy):
  market_snapshots, shadow_orders, shadow_fills, latency_events,
  positions, pnl, daily_statistics

Default mode is shadow — logs simulated execution for later evaluation.
Shadow results approximate live performance; they are not a guarantee.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from config import config

SCHEMA_VERSION = 1

_SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS market_snapshots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_ms           INTEGER NOT NULL,
    market_id       TEXT,
    token_id        TEXT NOT NULL,
    best_bid        REAL,
    best_ask        REAL,
    mid             REAL,
    spread          REAL,
    bid_depth       REAL,
    ask_depth       REAL,
    imbalance       REAL,
    last_trade_px   REAL,
    volume          REAL,
    volatility      REAL,
    sequence        INTEGER,
    book_json       TEXT,
    source          TEXT DEFAULT 'rest'
);

CREATE TABLE IF NOT EXISTS shadow_orders (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    order_uid       TEXT NOT NULL UNIQUE,
    ts_ms           INTEGER NOT NULL,
    market_id       TEXT,
    token_id        TEXT NOT NULL,
    side            TEXT NOT NULL,
    order_type      TEXT,
    price           REAL,
    size            REAL,
    notional_usd    REAL,
    status          TEXT NOT NULL,
    strategy        TEXT,
    reason          TEXT,
    tick_size       REAL,
    post_only       INTEGER DEFAULT 0,
    queue_est       REAL,
    cancel_reason   TEXT,
    meta_json       TEXT
);

CREATE TABLE IF NOT EXISTS shadow_fills (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    fill_uid        TEXT NOT NULL UNIQUE,
    order_uid       TEXT NOT NULL,
    ts_ms           INTEGER NOT NULL,
    market_id       TEXT,
    token_id        TEXT NOT NULL,
    side            TEXT NOT NULL,
    fill_price      REAL NOT NULL,
    fill_size       REAL NOT NULL,
    notional_usd    REAL,
    slip_bps        REAL,
    is_partial      INTEGER DEFAULT 0,
    fill_time_ms    REAL,
    mid_at_fill     REAL,
    mid_1s_later    REAL,
    adverse_bps     REAL,
    fee_usd         REAL DEFAULT 0,
    rebate_usd      REAL DEFAULT 0,
    liquidity       TEXT,
    meta_json       TEXT,
    FOREIGN KEY(order_uid) REFERENCES shadow_orders(order_uid)
);

CREATE TABLE IF NOT EXISTS latency_events (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    event_uid       TEXT NOT NULL UNIQUE,
    ts_ms           INTEGER NOT NULL,
    market_id       TEXT,
    token_id        TEXT,
    stage           TEXT NOT NULL,
    t_md_rx_ms      REAL,
    t_process_ms    REAL,
    t_decision_ms   REAL,
    t_submit_ms     REAL,
    total_ms        REAL,
    meta_json       TEXT
);

CREATE TABLE IF NOT EXISTS positions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_ms           INTEGER NOT NULL,
    market_id       TEXT NOT NULL,
    token_id        TEXT,
    side            TEXT,
    qty             REAL NOT NULL,
    avg_price       REAL,
    unrealized_pnl  REAL DEFAULT 0,
    realized_pnl    REAL DEFAULT 0,
    notional_usd    REAL,
    mark_price      REAL,
    UNIQUE(market_id, token_id)
);

CREATE TABLE IF NOT EXISTS pnl (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_ms               INTEGER NOT NULL,
    market_id           TEXT,
    theoretical_pnl     REAL DEFAULT 0,
    realized_pnl        REAL DEFAULT 0,
    unrealized_pnl      REAL DEFAULT 0,
    fees_usd            REAL DEFAULT 0,
    rebates_usd         REAL DEFAULT 0,
    slippage_cost_usd   REAL DEFAULT 0,
    missed_fill_cost    REAL DEFAULT 0,
    inventory_cost_usd  REAL DEFAULT 0,
    net_pnl             REAL DEFAULT 0,
    equity              REAL,
    note                TEXT
);

CREATE TABLE IF NOT EXISTS daily_statistics (
    day                 TEXT PRIMARY KEY,
    ts_ms               INTEGER NOT NULL,
    trades              INTEGER DEFAULT 0,
    fills               INTEGER DEFAULT 0,
    fill_rate           REAL,
    avg_fill_time_ms    REAL,
    avg_slip_bps        REAL,
    win_rate            REAL,
    profit_factor       REAL,
    max_drawdown        REAL,
    volatility          REAL,
    sharpe              REAL,
    theoretical_pnl     REAL,
    realized_pnl        REAL,
    net_pnl             REAL,
    avg_spread_captured REAL,
    cancel_rate         REAL,
    adverse_selection   REAL,
    latency_p50_ms      REAL,
    latency_p95_ms      REAL,
    latency_p99_ms      REAL,
    meta_json           TEXT
);

CREATE INDEX IF NOT EXISTS idx_snapshots_token_ts ON market_snapshots(token_id, ts_ms);
CREATE INDEX IF NOT EXISTS idx_orders_token_ts ON shadow_orders(token_id, ts_ms);
CREATE INDEX IF NOT EXISTS idx_fills_order ON shadow_fills(order_uid);
CREATE INDEX IF NOT EXISTS idx_latency_stage_ts ON latency_events(stage, ts_ms);
CREATE INDEX IF NOT EXISTS idx_pnl_ts ON pnl(ts_ms);
"""


def _now_ms() -> int:
    return int(time.time() * 1000)


def _uid(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:16]}"


def _json_dumps(obj: Any) -> Optional[str]:
    if obj is None:
        return None
    return json.dumps(obj, default=str)


@dataclass
class LatencySample:
    t_md_rx_ms: Optional[float] = None
    t_process_ms: Optional[float] = None
    t_decision_ms: Optional[float] = None
    t_submit_ms: Optional[float] = None

    def total_ms(self) -> Optional[float]:
        times = [
            t
            for t in (
                self.t_md_rx_ms,
                self.t_process_ms,
                self.t_decision_ms,
                self.t_submit_ms,
            )
            if t is not None
        ]
        if len(times) < 2:
            return None
        return max(times) - min(times)


class ShadowStore:
    """Thread-safe SQLite writer/reader for shadow evaluation logs."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or config.SHADOW_DB_PATH
        self._lock = threading.RLock()
        parent = os.path.dirname(os.path.abspath(self.db_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path, timeout=30, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._lock, self._conn() as conn:
            conn.executescript(_SCHEMA_SQL)
            conn.execute(
                "INSERT OR REPLACE INTO schema_meta(key, value) VALUES (?, ?)",
                ("version", str(SCHEMA_VERSION)),
            )

    # ── writers ──────────────────────────────────────────────────────────

    def insert_market_snapshot(
        self,
        *,
        token_id: str,
        market_id: Optional[str] = None,
        best_bid: Optional[float] = None,
        best_ask: Optional[float] = None,
        mid: Optional[float] = None,
        spread: Optional[float] = None,
        bid_depth: Optional[float] = None,
        ask_depth: Optional[float] = None,
        imbalance: Optional[float] = None,
        last_trade_px: Optional[float] = None,
        volume: Optional[float] = None,
        volatility: Optional[float] = None,
        sequence: Optional[int] = None,
        book: Optional[Any] = None,
        source: str = "rest",
        ts_ms: Optional[int] = None,
    ) -> int:
        if mid is None and best_bid is not None and best_ask is not None:
            mid = (best_bid + best_ask) / 2.0
        if spread is None and best_bid is not None and best_ask is not None:
            spread = best_ask - best_bid
        if imbalance is None and bid_depth is not None and ask_depth is not None:
            denom = bid_depth + ask_depth
            imbalance = ((bid_depth - ask_depth) / denom) if denom > 0 else 0.0

        with self._lock, self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO market_snapshots(
                    ts_ms, market_id, token_id, best_bid, best_ask, mid, spread,
                    bid_depth, ask_depth, imbalance, last_trade_px, volume,
                    volatility, sequence, book_json, source
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    ts_ms or _now_ms(),
                    market_id,
                    token_id,
                    best_bid,
                    best_ask,
                    mid,
                    spread,
                    bid_depth,
                    ask_depth,
                    imbalance,
                    last_trade_px,
                    volume,
                    volatility,
                    sequence,
                    _json_dumps(book),
                    source,
                ),
            )
            return int(cur.lastrowid)

    def insert_shadow_order(
        self,
        *,
        token_id: str,
        side: str,
        price: Optional[float] = None,
        size: Optional[float] = None,
        notional_usd: Optional[float] = None,
        status: str = "shadow_pending",
        market_id: Optional[str] = None,
        order_type: str = "LIMIT",
        strategy: Optional[str] = None,
        reason: Optional[str] = None,
        tick_size: Optional[float] = None,
        post_only: bool = False,
        queue_est: Optional[float] = None,
        meta: Optional[dict] = None,
        order_uid: Optional[str] = None,
        ts_ms: Optional[int] = None,
    ) -> str:
        uid = order_uid or _uid("ord_")
        with self._lock, self._conn() as conn:
            conn.execute(
                """
                INSERT INTO shadow_orders(
                    order_uid, ts_ms, market_id, token_id, side, order_type,
                    price, size, notional_usd, status, strategy, reason,
                    tick_size, post_only, queue_est, meta_json
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    uid,
                    ts_ms or _now_ms(),
                    market_id,
                    token_id,
                    side.upper(),
                    order_type,
                    price,
                    size,
                    notional_usd,
                    status,
                    strategy,
                    reason,
                    tick_size,
                    1 if post_only else 0,
                    queue_est,
                    _json_dumps(meta),
                ),
            )
        return uid

    def update_order_status(
        self,
        order_uid: str,
        status: str,
        *,
        cancel_reason: Optional[str] = None,
    ) -> None:
        with self._lock, self._conn() as conn:
            conn.execute(
                """
                UPDATE shadow_orders
                SET status = ?, cancel_reason = COALESCE(?, cancel_reason)
                WHERE order_uid = ?
                """,
                (status, cancel_reason, order_uid),
            )

    def insert_shadow_fill(
        self,
        *,
        order_uid: str,
        token_id: str,
        side: str,
        fill_price: float,
        fill_size: float,
        market_id: Optional[str] = None,
        notional_usd: Optional[float] = None,
        slip_bps: Optional[float] = None,
        is_partial: bool = False,
        fill_time_ms: Optional[float] = None,
        mid_at_fill: Optional[float] = None,
        mid_1s_later: Optional[float] = None,
        adverse_bps: Optional[float] = None,
        fee_usd: float = 0.0,
        rebate_usd: float = 0.0,
        liquidity: str = "maker",
        meta: Optional[dict] = None,
        fill_uid: Optional[str] = None,
        ts_ms: Optional[int] = None,
    ) -> str:
        uid = fill_uid or _uid("fill_")
        if notional_usd is None:
            notional_usd = float(fill_price) * float(fill_size)
        with self._lock, self._conn() as conn:
            conn.execute(
                """
                INSERT INTO shadow_fills(
                    fill_uid, order_uid, ts_ms, market_id, token_id, side,
                    fill_price, fill_size, notional_usd, slip_bps, is_partial,
                    fill_time_ms, mid_at_fill, mid_1s_later, adverse_bps,
                    fee_usd, rebate_usd, liquidity, meta_json
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    uid,
                    order_uid,
                    ts_ms or _now_ms(),
                    market_id,
                    token_id,
                    side.upper(),
                    fill_price,
                    fill_size,
                    notional_usd,
                    slip_bps,
                    1 if is_partial else 0,
                    fill_time_ms,
                    mid_at_fill,
                    mid_1s_later,
                    adverse_bps,
                    fee_usd,
                    rebate_usd,
                    liquidity,
                    _json_dumps(meta),
                ),
            )
            conn.execute(
                "UPDATE shadow_orders SET status = ? WHERE order_uid = ?",
                ("shadow_filled" if not is_partial else "shadow_partial", order_uid),
            )
        return uid

    def insert_latency_event(
        self,
        *,
        stage: str,
        market_id: Optional[str] = None,
        token_id: Optional[str] = None,
        sample: Optional[LatencySample] = None,
        meta: Optional[dict] = None,
        event_uid: Optional[str] = None,
        ts_ms: Optional[int] = None,
    ) -> str:
        uid = event_uid or _uid("lat_")
        sample = sample or LatencySample()
        with self._lock, self._conn() as conn:
            conn.execute(
                """
                INSERT INTO latency_events(
                    event_uid, ts_ms, market_id, token_id, stage,
                    t_md_rx_ms, t_process_ms, t_decision_ms, t_submit_ms,
                    total_ms, meta_json
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    uid,
                    ts_ms or _now_ms(),
                    market_id,
                    token_id,
                    stage,
                    sample.t_md_rx_ms,
                    sample.t_process_ms,
                    sample.t_decision_ms,
                    sample.t_submit_ms,
                    sample.total_ms(),
                    _json_dumps(meta),
                ),
            )
        return uid

    def upsert_position(
        self,
        *,
        market_id: str,
        token_id: Optional[str],
        qty: float,
        side: Optional[str] = None,
        avg_price: Optional[float] = None,
        unrealized_pnl: float = 0.0,
        realized_pnl: float = 0.0,
        notional_usd: Optional[float] = None,
        mark_price: Optional[float] = None,
        ts_ms: Optional[int] = None,
    ) -> None:
        with self._lock, self._conn() as conn:
            conn.execute(
                """
                INSERT INTO positions(
                    ts_ms, market_id, token_id, side, qty, avg_price,
                    unrealized_pnl, realized_pnl, notional_usd, mark_price
                ) VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(market_id, token_id) DO UPDATE SET
                    ts_ms=excluded.ts_ms,
                    side=excluded.side,
                    qty=excluded.qty,
                    avg_price=excluded.avg_price,
                    unrealized_pnl=excluded.unrealized_pnl,
                    realized_pnl=excluded.realized_pnl,
                    notional_usd=excluded.notional_usd,
                    mark_price=excluded.mark_price
                """,
                (
                    ts_ms or _now_ms(),
                    market_id,
                    token_id,
                    side,
                    qty,
                    avg_price,
                    unrealized_pnl,
                    realized_pnl,
                    notional_usd,
                    mark_price,
                ),
            )

    def insert_pnl(
        self,
        *,
        theoretical_pnl: float = 0.0,
        realized_pnl: float = 0.0,
        unrealized_pnl: float = 0.0,
        fees_usd: float = 0.0,
        rebates_usd: float = 0.0,
        slippage_cost_usd: float = 0.0,
        missed_fill_cost: float = 0.0,
        inventory_cost_usd: float = 0.0,
        equity: Optional[float] = None,
        market_id: Optional[str] = None,
        note: Optional[str] = None,
        ts_ms: Optional[int] = None,
    ) -> int:
        net = (
            realized_pnl
            + unrealized_pnl
            + rebates_usd
            - fees_usd
            - slippage_cost_usd
            - missed_fill_cost
            - inventory_cost_usd
        )
        with self._lock, self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO pnl(
                    ts_ms, market_id, theoretical_pnl, realized_pnl, unrealized_pnl,
                    fees_usd, rebates_usd, slippage_cost_usd, missed_fill_cost,
                    inventory_cost_usd, net_pnl, equity, note
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    ts_ms or _now_ms(),
                    market_id,
                    theoretical_pnl,
                    realized_pnl,
                    unrealized_pnl,
                    fees_usd,
                    rebates_usd,
                    slippage_cost_usd,
                    missed_fill_cost,
                    inventory_cost_usd,
                    net,
                    equity,
                    note,
                ),
            )
            return int(cur.lastrowid)

    def upsert_daily_statistics(self, day: Optional[str] = None, **metrics: Any) -> str:
        day_key = day or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        meta = metrics.pop("meta", None)
        cols = {
            "trades",
            "fills",
            "fill_rate",
            "avg_fill_time_ms",
            "avg_slip_bps",
            "win_rate",
            "profit_factor",
            "max_drawdown",
            "volatility",
            "sharpe",
            "theoretical_pnl",
            "realized_pnl",
            "net_pnl",
            "avg_spread_captured",
            "cancel_rate",
            "adverse_selection",
            "latency_p50_ms",
            "latency_p95_ms",
            "latency_p99_ms",
        }
        clean = {k: v for k, v in metrics.items() if k in cols}
        with self._lock, self._conn() as conn:
            existing = conn.execute(
                "SELECT day FROM daily_statistics WHERE day = ?", (day_key,)
            ).fetchone()
            if existing:
                assignments = ", ".join(f"{k}=?" for k in clean.keys())
                if assignments:
                    assignments = assignments + ", "
                sql = f"""
                    UPDATE daily_statistics
                    SET {assignments}ts_ms=?, meta_json=COALESCE(?, meta_json)
                    WHERE day=?
                """
                params = list(clean.values()) + [_now_ms(), _json_dumps(meta), day_key]
                conn.execute(sql, params)
            else:
                keys = ["day", "ts_ms"] + list(clean.keys()) + ["meta_json"]
                placeholders = ",".join("?" * len(keys))
                values = [day_key, _now_ms()] + list(clean.values()) + [_json_dumps(meta)]
                conn.execute(
                    f"INSERT INTO daily_statistics({','.join(keys)}) VALUES ({placeholders})",
                    values,
                )
        return day_key

    # ── readers / metrics helpers ────────────────────────────────────────

    def count(self, table: str) -> int:
        allowed = {
            "market_snapshots",
            "shadow_orders",
            "shadow_fills",
            "latency_events",
            "positions",
            "pnl",
            "daily_statistics",
        }
        if table not in allowed:
            raise ValueError(f"Unknown table: {table}")
        with self._lock, self._conn() as conn:
            row = conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()
            return int(row["c"])

    def fetch_latency_totals(self, limit: int = 10_000) -> List[float]:
        with self._lock, self._conn() as conn:
            rows = conn.execute(
                """
                SELECT total_ms FROM latency_events
                WHERE total_ms IS NOT NULL
                ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [float(r["total_ms"]) for r in rows]

    def fill_rate(self) -> Optional[float]:
        with self._lock, self._conn() as conn:
            orders = conn.execute("SELECT COUNT(*) AS c FROM shadow_orders").fetchone()["c"]
            if not orders:
                return None
            filled = conn.execute(
                """
                SELECT COUNT(*) AS c FROM shadow_orders
                WHERE status IN ('shadow_filled', 'shadow_partial', 'filled', 'partial')
                """
            ).fetchone()["c"]
            return float(filled) / float(orders)

    def summarize_session(self) -> Dict[str, Any]:
        """Quick rollup used by dashboard / daily_statistics."""
        from metrics import (
            max_drawdown,
            percentile,
            profit_factor,
            sharpe_ratio,
            win_rate,
        )

        with self._lock, self._conn() as conn:
            order_n = conn.execute("SELECT COUNT(*) AS c FROM shadow_orders").fetchone()["c"]
            fill_n = conn.execute("SELECT COUNT(*) AS c FROM shadow_fills").fetchone()["c"]
            cancels = conn.execute(
                """
                SELECT COUNT(*) AS c FROM shadow_orders
                WHERE status LIKE '%cancel%'
                """
            ).fetchone()["c"]
            slips = [
                float(r["slip_bps"])
                for r in conn.execute(
                    "SELECT slip_bps FROM shadow_fills WHERE slip_bps IS NOT NULL"
                ).fetchall()
            ]
            fill_times = [
                float(r["fill_time_ms"])
                for r in conn.execute(
                    "SELECT fill_time_ms FROM shadow_fills WHERE fill_time_ms IS NOT NULL"
                ).fetchall()
            ]
            adverse = [
                float(r["adverse_bps"])
                for r in conn.execute(
                    "SELECT adverse_bps FROM shadow_fills WHERE adverse_bps IS NOT NULL"
                ).fetchall()
            ]
            pnl_rows = conn.execute(
                "SELECT net_pnl, realized_pnl, theoretical_pnl FROM pnl ORDER BY id"
            ).fetchall()
            nets = [float(r["net_pnl"] or 0) for r in pnl_rows]
            realized = [float(r["realized_pnl"] or 0) for r in pnl_rows]
            theoretical = [float(r["theoretical_pnl"] or 0) for r in pnl_rows]
            latencies = [
                float(r["total_ms"])
                for r in conn.execute(
                    "SELECT total_ms FROM latency_events WHERE total_ms IS NOT NULL"
                ).fetchall()
            ]

        equity_curve = []
        running = 0.0
        for n in nets:
            running += n
            equity_curve.append(running)

        summary = {
            "trades": int(order_n),
            "fills": int(fill_n),
            "fill_rate": (float(fill_n) / float(order_n)) if order_n else None,
            "avg_fill_time_ms": (sum(fill_times) / len(fill_times)) if fill_times else None,
            "avg_slip_bps": (sum(slips) / len(slips)) if slips else None,
            "win_rate": win_rate(realized),
            "profit_factor": profit_factor(realized),
            "max_drawdown": max_drawdown(equity_curve) if equity_curve else None,
            "volatility": None,
            "sharpe": sharpe_ratio(nets) if nets else None,
            "theoretical_pnl": sum(theoretical) if theoretical else 0.0,
            "realized_pnl": sum(realized) if realized else 0.0,
            "net_pnl": sum(nets) if nets else 0.0,
            "cancel_rate": (float(cancels) / float(order_n)) if order_n else None,
            "adverse_selection": (sum(adverse) / len(adverse)) if adverse else None,
            "latency_p50_ms": percentile(latencies, 50) if latencies else None,
            "latency_p95_ms": percentile(latencies, 95) if latencies else None,
            "latency_p99_ms": percentile(latencies, 99) if latencies else None,
        }
        if nets and len(nets) > 1:
            mean = sum(nets) / len(nets)
            var = sum((x - mean) ** 2 for x in nets) / (len(nets) - 1)
            summary["volatility"] = var ** 0.5
        return summary

    def rollup_daily(self, day: Optional[str] = None) -> Dict[str, Any]:
        summary = self.summarize_session()
        self.upsert_daily_statistics(day=day, **{k: v for k, v in summary.items() if v is not None})
        return summary


# Module-level singleton for convenience
_default_store: Optional[ShadowStore] = None
_default_lock = threading.Lock()


def get_shadow_store(db_path: Optional[str] = None) -> ShadowStore:
    global _default_store
    with _default_lock:
        if _default_store is None or (db_path and db_path != _default_store.db_path):
            _default_store = ShadowStore(db_path=db_path)
        return _default_store
