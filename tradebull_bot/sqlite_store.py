"""
SQLite persistence for signals, trades, fills, and session metrics.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from typing import Any, Dict, List, Optional

from config import config


class SQLiteStore:
    def __init__(self, path: Optional[str] = None):
        base = os.path.dirname(os.path.abspath(__file__))
        self.path = path or os.path.join(
            base, "dashboard", getattr(config, "SQLITE_PATH", "tradebull.db")
        )
        if not os.path.isabs(self.path):
            self.path = os.path.join(base, "dashboard", self.path)
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.path)
        c.row_factory = sqlite3.Row
        return c

    def _init_db(self) -> None:
        with self._conn() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    market_id TEXT,
                    title TEXT,
                    decision TEXT,
                    estimated_p REAL,
                    entry_price REAL,
                    edge REAL,
                    kelly REAL,
                    bucket TEXT,
                    reason TEXT,
                    payload TEXT
                );
                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    market_id TEXT,
                    title TEXT,
                    side TEXT,
                    amount REAL,
                    entry_price REAL,
                    current_price REAL,
                    status TEXT,
                    pnl REAL,
                    kelly REAL,
                    token_id TEXT,
                    reason TEXT,
                    payload TEXT
                );
                CREATE TABLE IF NOT EXISTS fills (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    order_id TEXT,
                    market_id TEXT,
                    side TEXT,
                    price REAL,
                    size REAL,
                    status TEXT,
                    raw TEXT
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    kind TEXT,
                    message TEXT,
                    payload TEXT
                );
                """
            )

    def log_signal(self, analysis: Dict[str, Any], title: str = "") -> None:
        with self._conn() as c:
            c.execute(
                """
                INSERT INTO signals
                (ts, market_id, title, decision, estimated_p, entry_price, edge,
                 kelly, bucket, reason, payload)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    time.strftime("%Y-%m-%dT%H:%M:%S"),
                    str(analysis.get("market_id") or ""),
                    (title or analysis.get("title") or "")[:200],
                    analysis.get("decision"),
                    float(analysis.get("estimated_p") or 0),
                    float(analysis.get("entry_price") or 0),
                    float(analysis.get("edge") or 0),
                    float(analysis.get("kelly_bet_fraction") or 0),
                    analysis.get("accuracy_bucket"),
                    str(analysis.get("reason") or "")[:500],
                    json.dumps(analysis, default=str)[:8000],
                ),
            )

    def log_trade(self, trade: Dict[str, Any]) -> int:
        with self._conn() as c:
            cur = c.execute(
                """
                INSERT INTO trades
                (ts, market_id, title, side, amount, entry_price, current_price,
                 status, pnl, kelly, token_id, reason, payload)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    trade.get("timestamp") or time.strftime("%Y-%m-%dT%H:%M:%S"),
                    str(trade.get("market_id") or ""),
                    str(trade.get("title") or "")[:200],
                    trade.get("side"),
                    float(trade.get("amount") or 0),
                    float(trade.get("entry_price") or 0),
                    float(trade.get("current_price") or 0),
                    trade.get("status"),
                    float(trade.get("pnl") or 0),
                    float(trade.get("kelly_fraction") or trade.get("kelly") or 0),
                    str(
                        trade.get("yes_token_id")
                        or trade.get("no_token_id")
                        or trade.get("token_id")
                        or ""
                    ),
                    str(trade.get("reason") or "")[:500],
                    json.dumps(trade, default=str)[:8000],
                ),
            )
            return int(cur.lastrowid)

    def update_trade_status(
        self, market_id: str, side: str, status: str, pnl: float, reason: str = ""
    ) -> None:
        with self._conn() as c:
            c.execute(
                """
                UPDATE trades SET status=?, pnl=?, reason=?, current_price=current_price
                WHERE id = (
                    SELECT id FROM trades
                    WHERE market_id=? AND side=? AND status='OPEN'
                    ORDER BY id DESC LIMIT 1
                )
                """,
                (status, pnl, reason[:500], str(market_id), side),
            )

    def log_fill(self, fill: Dict[str, Any]) -> None:
        with self._conn() as c:
            c.execute(
                """
                INSERT INTO fills (ts, order_id, market_id, side, price, size, status, raw)
                VALUES (?,?,?,?,?,?,?,?)
                """,
                (
                    time.strftime("%Y-%m-%dT%H:%M:%S"),
                    str(fill.get("order_id") or fill.get("orderID") or ""),
                    str(fill.get("market_id") or ""),
                    fill.get("side"),
                    float(fill.get("price") or 0),
                    float(fill.get("size") or fill.get("amount") or 0),
                    fill.get("status"),
                    json.dumps(fill, default=str)[:4000],
                ),
            )

    def log_event(self, kind: str, message: str, payload: Optional[Dict] = None) -> None:
        with self._conn() as c:
            c.execute(
                """
                INSERT INTO events (ts, kind, message, payload)
                VALUES (?,?,?,?)
                """,
                (
                    time.strftime("%Y-%m-%dT%H:%M:%S"),
                    kind,
                    message[:500],
                    json.dumps(payload or {}, default=str)[:4000],
                ),
            )

    def open_trades(self) -> List[Dict[str, Any]]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM trades WHERE status='OPEN' ORDER BY id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def summary(self) -> Dict[str, Any]:
        with self._conn() as c:
            n_sig = c.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
            n_tr = c.execute("SELECT COUNT(*) FROM trades").fetchone()[0]
            n_open = c.execute(
                "SELECT COUNT(*) FROM trades WHERE status='OPEN'"
            ).fetchone()[0]
            n_fill = c.execute("SELECT COUNT(*) FROM fills").fetchone()[0]
        return {
            "db": self.path,
            "signals": n_sig,
            "trades": n_tr,
            "open": n_open,
            "fills": n_fill,
        }


_store: Optional[SQLiteStore] = None


def get_store() -> SQLiteStore:
    global _store
    if _store is None:
        _store = SQLiteStore()
    return _store
