"""
Universe scanner — paginate Polymarket Gamma markets, rank, pick candidates.

Flow:
  1) Page through active/open markets (up to SCAN_UNIVERSE_CAP)
  2) Fast structural filter (tradeable prices, tokens, min volume)
  3) Cheap score (arb gap, favorite band, volume, liquidity, mid-price opportunity)
  4) Return top SCAN_DEEP_LIMIT events for full quant + book analysis

This lets the bot "see" the whole board without deep-analyzing thousands of books.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

import requests

from config import config


def _parse_json_field(value: Any) -> Any:
    if isinstance(value, str):
        try:
            import json

            return json.loads(value)
        except Exception:
            return value
    return value


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class MarketScanner:
    GAMMA_MARKETS = "https://gamma-api.polymarket.com/markets"
    PAGE_SIZE = 100

    def __init__(self):
        self.universe_cap = int(getattr(config, "SCAN_UNIVERSE_CAP", 2000) or 2000)
        self.deep_limit = int(getattr(config, "SCAN_DEEP_LIMIT", 40) or 40)
        self.min_volume = float(
            getattr(config, "SCAN_MIN_VOLUME", getattr(config, "MIN_VOLUME_24H", 1000))
            or 1000
        )
        self.page_delay = float(getattr(config, "SCAN_PAGE_DELAY_S", 0.05) or 0.05)
        self._cache: List[Dict[str, Any]] = []
        self._cache_ts = 0.0
        self._cache_ttl = float(getattr(config, "SCAN_CACHE_SECONDS", 45) or 45)
        self.last_stats: Dict[str, Any] = {}

    def scan(
        self,
        deep_limit: Optional[int] = None,
        force_refresh: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Returns event-shaped dicts ready for MarketAnalyzer.analyze_market_gap:
          {title, description, markets: [raw_market], endDate, _score, _score_why}
        """
        deep_limit = int(deep_limit or self.deep_limit)
        raw = self._fetch_universe(force_refresh=force_refresh)
        candidates: List[Tuple[float, Dict[str, Any], str]] = []

        scanned = 0
        tradeable = 0
        for market in raw:
            scanned += 1
            event = self._normalize(market)
            if event is None:
                continue
            tradeable += 1
            score, why = self._score(market, event)
            if score <= 0:
                continue
            event["_score"] = score
            event["_score_why"] = why
            candidates.append((score, event, why))

        candidates.sort(key=lambda x: x[0], reverse=True)
        picked = [e for _, e, _ in candidates[:deep_limit]]

        self.last_stats = {
            "universe_fetched": len(raw),
            "scanned": scanned,
            "tradeable": tradeable,
            "scored_positive": len(candidates),
            "deep_picked": len(picked),
            "top_scores": [
                {"title": e.get("title", "")[:50], "score": round(e.get("_score", 0), 2), "why": e.get("_score_why")}
                for e in picked[:8]
            ],
        }
        print(
            f"[Scanner] universe={len(raw)} tradeable={tradeable} "
            f"ranked={len(candidates)} deep={len(picked)}"
        )
        if picked:
            print(
                f"[Scanner] top: {picked[0].get('title','')[:48]} "
                f"score={picked[0].get('_score'):.1f} ({picked[0].get('_score_why')})"
            )
        return picked

    def _fetch_universe(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        now = time.time()
        if (
            not force_refresh
            and self._cache
            and (now - self._cache_ts) < self._cache_ttl
        ):
            return self._cache

        all_markets: List[Dict[str, Any]] = []
        offset = 0
        while offset < self.universe_cap:
            batch = self._page(offset, min(self.PAGE_SIZE, self.universe_cap - offset))
            if not batch:
                break
            all_markets.extend(batch)
            if len(batch) < self.PAGE_SIZE:
                break
            offset += self.PAGE_SIZE
            if self.page_delay > 0:
                time.sleep(self.page_delay)

        # de-dupe by conditionId / id
        seen = set()
        unique = []
        for m in all_markets:
            mid = str(m.get("conditionId") or m.get("id") or "")
            if not mid or mid in seen:
                continue
            seen.add(mid)
            unique.append(m)

        self._cache = unique
        self._cache_ts = now
        print(f"[Scanner] fetched {len(unique)} unique markets (cap={self.universe_cap})")
        return unique

    def _page(self, offset: int, limit: int) -> List[Dict[str, Any]]:
        try:
            r = requests.get(
                self.GAMMA_MARKETS,
                params={
                    "active": "true",
                    "closed": "false",
                    "limit": limit,
                    "offset": offset,
                    "order": "volume24hr",
                    "ascending": "false",
                },
                timeout=25,
            )
            r.raise_for_status()
            data = r.json()
            return data if isinstance(data, list) else []
        except Exception as e:
            print(f"[Scanner] page offset={offset} failed: {e}")
            return []

    def _normalize(
        self, market: Dict[str, Any], title_override: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        if not market or market.get("closed") is True:
            return None
        if market.get("active") is False:
            return None

        prices = _parse_json_field(market.get("outcomePrices", []))
        tokens = _parse_json_field(market.get("clobTokenIds", []))
        if not isinstance(prices, list) or len(prices) < 2:
            return None
        if not isinstance(tokens, list) or len(tokens) < 2:
            return None

        yes_p = _f(prices[0], -1)
        no_p = _f(prices[1], -1)
        if yes_p <= 0.001 or no_p <= 0.001 or yes_p >= 0.999 or no_p >= 0.999:
            return None

        vol = _f(
            market.get("volume24hr")
            or market.get("volume24hrClob")
            or market.get("volume")
        )
        if vol < self.min_volume:
            return None

        title = (
            title_override
            or market.get("question")
            or market.get("title")
            or "Unknown"
        )
        return {
            "title": title,
            "description": market.get("description", ""),
            "markets": [market],
            "endDate": market.get("endDate") or market.get("endDateIso"),
            "_volume24h": vol,
            "_yes": yes_p,
            "_no": no_p,
            "_liquidity": _f(market.get("liquidity") or market.get("liquidityNum")),
        }

    def _score(
        self, market: Dict[str, Any], event: Dict[str, Any]
    ) -> Tuple[float, str]:
        """
        Cheap pre-score so we deep-analyze the best opportunities first.
        Higher = more interesting for trading.
        """
        yes_p = event.get("_yes", 0.5)
        no_p = event.get("_no", 0.5)
        vol = event.get("_volume24h", 0.0)
        liq = event.get("_liquidity", 0.0)
        score = 0.0
        tags: List[str] = []

        # 1) Multi-leg arb potential (YES+NO < 0.99)
        pair = yes_p + no_p
        fee_buf = float(getattr(config, "FEE_BUFFER", 0.01) or 0.01)
        if pair < 1.0 - fee_buf:
            gap = (1.0 - fee_buf) - pair
            score += 1000 + gap * 5000  # always top priority
            tags.append(f"arb_gap={gap:.3f}")

        # 2) Favorite ride band (precision path)
        fav_min = float(getattr(config, "TARGET_ACCURACY", 0.90) or 0.90)
        fav_max = float(getattr(config, "FAVORITE_MAX_PRICE", 0.97) or 0.97)
        for side, px in (("YES", yes_p), ("NO", no_p)):
            if fav_min <= px <= fav_max:
                # closer to mid of band + volume
                score += 200 + (px - fav_min) * 50
                tags.append(f"fav_{side}={px:.2f}")

        # 3) Hunt band (value longshots) — lower priority under precision
        hmin = float(getattr(config, "HUNT_PRICE_MIN", 0.05) or 0.05)
        hmax = float(getattr(config, "HUNT_PRICE_MAX", 0.35) or 0.35)
        for side, px in (("YES", yes_p), ("NO", no_p)):
            if hmin <= px <= hmax:
                score += 40 + (hmax - px) * 20
                tags.append(f"hunt_{side}={px:.2f}")

        # 4) Liquidity / volume (log-ish)
        import math

        if vol > 0:
            score += min(80.0, math.log10(vol + 1) * 15)
        if liq > 0:
            score += min(40.0, math.log10(liq + 1) * 8)

        # 5) Accepting orders boost
        if market.get("acceptingOrders") is True:
            score += 10
            tags.append("open_book")

        # 6) Penalize ambiguous resolution markets (exact score, etc.)
        title_l = str(event.get("title") or "").lower()
        if any(
            k in title_l
            for k in (
                "exact score",
                "exact-score",
                "photo finish",
                "by how many",
                "margin of",
            )
        ):
            score *= 0.35
            tags.append("ambiguous_resolution")

        # 6) Prefer markets with end dates not already past (if present)
        end = market.get("endDate") or market.get("endDateIso")
        if end:
            try:
                from datetime import datetime, timezone

                s = str(end).replace("Z", "+00:00")
                if "T" not in s and len(s) >= 10:
                    s = s[:10] + "T23:59:59+00:00"
                end_dt = datetime.fromisoformat(s)
                if end_dt.tzinfo is None:
                    end_dt = end_dt.replace(tzinfo=timezone.utc)
                hours = (end_dt - datetime.now(timezone.utc)).total_seconds() / 3600
                min_h = float(getattr(config, "MIN_HOURS_TO_RESOLVE", 2) or 2)
                if hours < min_h:
                    score *= 0.15
                    tags.append("near_expiry")
                elif hours < 24:
                    score += 15
                    tags.append("expires_24h")
            except Exception:
                pass

        why = ",".join(tags) if tags else "volume"
        return score, why


_scanner: Optional[MarketScanner] = None


def get_scanner() -> MarketScanner:
    global _scanner
    if _scanner is None:
        _scanner = MarketScanner()
    return _scanner
