"""
Resolution feed + outcome backfill for accuracy scoring.

1) Polls Gamma for recently closed/resolved markets
2) Matches open paper trades + quant_log.jsonl by conditionId / market_id
3) Writes outcome 0|1 and computes hit-rate / Brier
"""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, List, Optional, Tuple

import requests

from quant_engine import brier


GAMMA = "https://gamma-api.polymarket.com"


class ResolutionFeed:
    def __init__(self):
        self.bot_dir = os.path.dirname(os.path.abspath(__file__))
        self.log_path = os.path.join(self.bot_dir, "dashboard", "quant_log.jsonl")
        self.resolved_cache_path = os.path.join(
            self.bot_dir, "dashboard", "resolved_cache.json"
        )
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._load_cache()

    def _load_cache(self) -> None:
        if os.path.exists(self.resolved_cache_path):
            try:
                with open(self.resolved_cache_path, "r", encoding="utf-8") as f:
                    self._cache = json.load(f)
            except Exception:
                self._cache = {}

    def _save_cache(self) -> None:
        try:
            os.makedirs(os.path.dirname(self.resolved_cache_path), exist_ok=True)
            with open(self.resolved_cache_path, "w", encoding="utf-8") as f:
                json.dump(self._cache, f, indent=2)
        except Exception:
            pass

    def fetch_recent_resolved(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Pull closed markets; extract binary outcome when available."""
        out: List[Dict[str, Any]] = []
        try:
            r = requests.get(
                f"{GAMMA}/markets",
                params={
                    "closed": "true",
                    "limit": limit,
                    "order": "updatedAt",
                    "ascending": "false",
                },
                timeout=20,
            )
            r.raise_for_status()
            markets = r.json()
            if not isinstance(markets, list):
                return out
            for m in markets:
                parsed = self._parse_market_outcome(m)
                if parsed:
                    mid = parsed["market_id"]
                    self._cache[mid] = parsed
                    out.append(parsed)
            self._save_cache()
        except Exception as e:
            print(f"[Resolution] fetch failed: {e}")
        return out

    def _parse_market_outcome(self, m: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not m.get("closed") and not m.get("resolved"):
            # still allow uma resolved flags
            pass
        prices = m.get("outcomePrices")
        if isinstance(prices, str):
            try:
                prices = json.loads(prices)
            except json.JSONDecodeError:
                prices = None
        if not isinstance(prices, list) or len(prices) < 2:
            return None
        try:
            y, n = float(prices[0]), float(prices[1])
        except (TypeError, ValueError):
            return None
        # Resolved books collapse to ~0/1
        if y >= 0.95 and n <= 0.05:
            outcome_yes = 1
        elif n >= 0.95 and y <= 0.05:
            outcome_yes = 0
        else:
            return None

        mid = str(m.get("conditionId") or m.get("id") or "")
        if not mid:
            return None
        return {
            "market_id": mid,
            "title": m.get("question") or m.get("title") or "",
            "outcome_yes": outcome_yes,
            "yes_price": y,
            "no_price": n,
            "resolved_at": m.get("closedTime") or m.get("updatedAt") or "",
        }

    def lookup(self, market_id: str) -> Optional[Dict[str, Any]]:
        if not market_id:
            return None
        if market_id in self._cache:
            return self._cache[market_id]
        # try gamma by id
        try:
            r = requests.get(f"{GAMMA}/markets/{market_id}", timeout=10)
            if r.ok:
                parsed = self._parse_market_outcome(r.json())
                if parsed:
                    self._cache[market_id] = parsed
                    self._save_cache()
                    return parsed
        except Exception:
            pass
        return self._cache.get(market_id)

    def backfill_quant_log(self) -> Dict[str, Any]:
        """Attach outcome to quant_log rows missing it; rewrite file."""
        if not os.path.exists(self.log_path):
            return {"updated": 0, "msg": "no log"}
        self.fetch_recent_resolved(80)
        rows: List[Dict[str, Any]] = []
        with open(self.log_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

        updated = 0
        for row in rows:
            if row.get("outcome") in (0, 1):
                continue
            if row.get("decision") not in (
                "BUY_YES",
                "BUY_NO",
                "ARB_BOTH",
            ):
                continue
            mid = str(row.get("market_id") or "")
            res = self.lookup(mid) if mid else None
            if not res:
                # fuzzy title match in cache
                res = self._match_title(row.get("title") or "")
            if not res:
                continue
            outcome_yes = int(res["outcome_yes"])
            if row.get("decision") == "BUY_YES":
                row["outcome"] = outcome_yes
            elif row.get("decision") == "BUY_NO":
                row["outcome"] = 1 - outcome_yes
            elif row.get("decision") == "ARB_BOTH":
                row["outcome"] = 1  # package always "wins" economically; track fill separately
            row["resolved_title"] = res.get("title")
            row["resolved_at"] = res.get("resolved_at")
            updated += 1

        if updated:
            with open(self.log_path, "w", encoding="utf-8") as f:
                for row in rows:
                    f.write(json.dumps(row) + "\n")
        return {"updated": updated, "n_rows": len(rows)}

    def _match_title(self, title: str) -> Optional[Dict[str, Any]]:
        t = (title or "").lower()[:40]
        if not t:
            return None
        for v in self._cache.values():
            if t and t in (v.get("title") or "").lower():
                return v
        return None

    def score_log(self) -> Dict[str, Any]:
        """Compute hit-rate + Brier on scored directional trades."""
        if not os.path.exists(self.log_path):
            return {"n": 0}
        rows = []
        with open(self.log_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        scored = [
            r
            for r in rows
            if r.get("outcome") in (0, 1)
            and r.get("decision") in ("BUY_YES", "BUY_NO")
            and r.get("p_true") is not None
        ]
        if not scored:
            return {
                "n_logged": len(rows),
                "n_scored": 0,
                "msg": "No resolved directional trades yet",
            }
        wins = sum(1 for r in scored if int(r["outcome"]) == 1)
        briers = [brier(float(r["p_true"]), int(r["outcome"])) for r in scored]
        by_bucket: Dict[str, List[int]] = {}
        for r in scored:
            b = r.get("bucket") or "unk"
            by_bucket.setdefault(b, []).append(int(r["outcome"]))
        bucket_stats = {
            k: {"n": len(v), "hit_rate": sum(v) / len(v)} for k, v in by_bucket.items()
        }
        return {
            "n_logged": len(rows),
            "n_scored": len(scored),
            "hit_rate": wins / len(scored),
            "brier_mean": sum(briers) / len(briers),
            "by_bucket": bucket_stats,
            "target": 0.90,
            "pass_90": (wins / len(scored)) >= 0.90,
        }

    def settle_paper_trades(self, trades: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Close OPEN paper trades that have resolved on Gamma.
        Returns list of settlement events.
        """
        self.fetch_recent_resolved(60)
        events = []
        for t in trades:
            if t.get("status") != "OPEN":
                continue
            mid = str(t.get("market_id") or "")
            res = self.lookup(mid) if mid else None
            if not res:
                continue
            outcome_yes = int(res["outcome_yes"])
            side = t.get("side")
            if side == "ARB_BOTH":
                # Locked $1 per share pair; mark as full win on cost basis
                # PnL% ≈ (1 / entry_cost_sum - 1) * 100 stored at entry
                lock = float(t.get("arb_lock_profit_pct") or 0)
                t["current_price"] = 1.0
                t["pnl"] = lock if lock else float(t.get("pnl") or 0)
                t["status"] = "CLOSED"
                t["reason"] = f"RESOLVED ARB_BOTH — locked edge realized ({t['pnl']:.2f}%)"
                events.append(t)
                continue
            won = (side == "BUY_YES" and outcome_yes == 1) or (
                side == "BUY_NO" and outcome_yes == 0
            )
            entry = float(t.get("entry_price") or 0.5)
            # Binary settle: winner → price 1, loser → 0
            final = 1.0 if won else 0.0
            t["current_price"] = final
            safe_entry = entry if entry > 0 else 0.0001
            t["pnl"] = round(((final - safe_entry) / safe_entry) * 100, 4)
            t["status"] = "CLOSED"
            t["reason"] = (
                f"RESOLVED: {'WIN' if won else 'LOSS'} outcome_yes={outcome_yes} "
                f"pnl={t['pnl']:.2f}%"
            )
            events.append(t)
        return events


_feed: Optional[ResolutionFeed] = None


def get_resolution_feed() -> ResolutionFeed:
    global _feed
    if _feed is None:
        _feed = ResolutionFeed()
    return _feed


if __name__ == "__main__":
    feed = ResolutionFeed()
    print("Resolved sample:", len(feed.fetch_recent_resolved(20)))
    print("Backfill:", feed.backfill_quant_log())
    print("Score:", feed.score_log())
