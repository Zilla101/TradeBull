import json
import random
from datetime import datetime, timezone
from typing import List, Dict, Any

import requests

# Optional feedparser for macro RSS
try:
    import feedparser

    _FEEDPARSER_AVAILABLE = True
except ImportError:
    _FEEDPARSER_AVAILABLE = False

MACRO_RSS_FEEDS = [
    "https://feeds.bbci.co.uk/news/world/rss.xml",
    "https://www3.nhk.or.jp/rss/news/cat0.xml",
    "https://rss.dw.com/rdf/rss-en-world",
]

MACRO_KEYWORDS = [
    "fed", "rate", "inflation", "gdp", "cpi", "jobs", "bank", "ecb",
    "treasury", "debt", "recession", "election", "war", "ceasefire",
    "trade", "tariff", "sanction", "oil", "crypto", "sec", "regulation",
]


class MacroFeed:
    """Lightweight RSS scanner that tags markets with a macro-risk flag."""

    def __init__(self):
        self._headlines: List[str] = []
        self._last_fetch: datetime = datetime.min.replace(tzinfo=timezone.utc)

    def refresh(self, max_age_minutes: int = 10) -> None:
        now = datetime.now(timezone.utc)
        if (now - self._last_fetch).total_seconds() < max_age_minutes * 60:
            return
        if not _FEEDPARSER_AVAILABLE:
            return
        headlines = []
        for url in MACRO_RSS_FEEDS:
            try:
                feed = feedparser.parse(url)
                for entry in feed.entries[:10]:
                    headlines.append(entry.get("title", "").lower())
            except Exception:
                continue
        self._headlines = headlines
        self._last_fetch = now

    def score_market(self, market_title: str) -> float:
        if not self._headlines:
            return 0.0
        title_words = set((market_title or "").lower().split())
        matches = sum(
            1
            for kw in MACRO_KEYWORDS
            if kw in title_words or any(kw in h for h in self._headlines)
        )
        return min(matches / max(len(MACRO_KEYWORDS), 1), 1.0)


class DataEngine:
    """Historical data — real CLOB prices-history; synthetic only on failure."""

    GAMMA_API = "https://gamma-api.polymarket.com"
    CLOB_API = "https://clob.polymarket.com"

    def __init__(self):
        self.macro_feed = MacroFeed()

    def fetch_historical_prices(self, token_id: str, days: int = 7) -> Dict[str, Any]:
        """Fetch price history + optional Gamma metadata for a CLOB token id."""
        try:
            meta = self._fetch_token_meta(token_id)
            history_7d = self._fetch_clob_history(token_id, days)

            self.macro_feed.refresh()
            macro_risk = self.macro_feed.score_market(meta.get("asset", ""))

            current_price = meta.get("current_price")
            if current_price is None and history_7d:
                current_price = history_7d[-1]["c"]
            if current_price is None:
                current_price = 0.5

            return {
                "asset": meta.get("asset", "Unknown"),
                "current_price": float(current_price),
                "history_7d": history_7d,
                "volatility": self._compute_volatility(history_7d),
                "trend": self._compute_trend(history_7d, float(current_price)),
                "volume_24h": float(meta.get("volume_24h", 0) or 0),
                "open_interest": float(meta.get("open_interest", 0) or 0),
                "macro_risk": macro_risk,
            }
        except (requests.ConnectionError, requests.Timeout) as e:
            print(f"   [DataEngine] Network error — synthetic fallback: {e}")
            return self._synthetic_study(token_id)
        except Exception as e:
            print(f"   [DataEngine] Fallback ({e})")
            # Prefer partial real history if we have it mid-flight
            try:
                history_7d = self._fetch_clob_history(token_id, days)
                price = history_7d[-1]["c"] if history_7d else 0.5
                return {
                    "asset": f"token:{str(token_id)[:12]}",
                    "current_price": price,
                    "history_7d": history_7d,
                    "volatility": self._compute_volatility(history_7d),
                    "trend": self._compute_trend(history_7d, price),
                    "volume_24h": 0,
                    "open_interest": 0,
                    "macro_risk": 0.0,
                }
            except Exception:
                return self._synthetic_study(token_id)

    def get_market_sentiment(self, data: Dict[str, Any]) -> str:
        history = data.get("history_7d", [])
        asset_name = (data.get("asset") or "").lower()
        volume = data.get("volume_24h", 0)
        oi = data.get("open_interest", 0)
        macro_risk = data.get("macro_risk", 0.0)

        if not history:
            return "Stable (Neutral)"

        prices = [pt["c"] if isinstance(pt, dict) else pt for pt in history]
        if not prices or prices[0] == 0:
            return "Stable (Neutral)"

        start, end = prices[0], prices[-1]
        change = ((end - start) / start) * 100 if start else 0

        niche_context = ""
        if any(k in asset_name for k in ("btc", "eth", "crypto")):
            niche_context = "[CRYPTO] "
        elif any(k in asset_name for k in ("spy", "nasdaq", "s&p")):
            niche_context = "[EQUITY] "
        elif any(k in asset_name for k in ("gold", "xau", "oil")):
            niche_context = "[COMMODITY] "

        vol_note = f" Vol: ${volume:,.0f}  OI: ${oi:,.0f}." if volume else ""
        macro_note = f" Macro-Risk: {macro_risk:.0%}" if macro_risk > 0.4 else ""

        if change > 5:
            return f"{niche_context}High Momentum (UP){vol_note}{macro_note}"
        if change < -5:
            return f"{niche_context}High Momentum (DOWN){vol_note}{macro_note}"
        return f"Consolidating{vol_note}{macro_note}"

    def _fetch_token_meta(self, token_id: str) -> Dict[str, Any]:
        """Best-effort metadata. CLOB token ids are not always Gamma market ids."""
        # Try CLOB midpoint
        current_price = None
        try:
            resp = requests.get(
                f"{self.CLOB_API}/midpoint",
                params={"token_id": token_id},
                timeout=8,
            )
            if resp.ok:
                data = resp.json()
                mid = data.get("mid") or data.get("midpoint")
                if mid is not None:
                    current_price = float(mid)
        except Exception:
            pass

        # Gamma market by id (works when token_id is actually a market id)
        asset = f"token:{str(token_id)[:16]}"
        volume_24h = 0.0
        open_interest = 0.0
        try:
            resp = requests.get(f"{self.GAMMA_API}/markets/{token_id}", timeout=8)
            if resp.ok:
                data = resp.json()
                asset = data.get("question") or data.get("title") or asset
                outcome_prices = data.get("outcomePrices", [])
                if isinstance(outcome_prices, str):
                    outcome_prices = json.loads(outcome_prices)
                if outcome_prices and current_price is None:
                    current_price = float(outcome_prices[0])
                volume_24h = float(data.get("volume24hr", data.get("volume", 0)) or 0)
                open_interest = float(data.get("liquidity", 0) or 0)
        except Exception:
            pass

        return {
            "asset": asset,
            "current_price": current_price if current_price is not None else 0.5,
            "volume_24h": volume_24h,
            "open_interest": open_interest,
        }

    def _fetch_clob_history(self, token_id: str, days: int) -> List[Dict[str, Any]]:
        """Real price history from CLOB. token_id must be a clobTokenId."""
        # interval: max | 1w | 1d | 6h | 1h — 1w works well for multi-day
        intervals = ["1w", "1d", "max"]
        last_err = None
        for interval in intervals:
            try:
                params = {
                    "market": token_id,
                    "interval": interval,
                    "fidelity": 60 if interval != "max" else 1440,
                }
                resp = requests.get(
                    f"{self.CLOB_API}/prices-history", params=params, timeout=12
                )
                resp.raise_for_status()
                raw = resp.json()
                history_raw = raw.get("history") or []
                if not history_raw:
                    last_err = ValueError(f"Empty history for interval={interval}")
                    continue
                # Normalize {t, c, v}
                points = [
                    {
                        "t": int(pt.get("t", 0)),
                        "c": float(pt.get("p", pt.get("c", 0.5))),
                        "v": float(pt.get("v", 0) or 0),
                    }
                    for pt in history_raw
                ]
                # Keep last ~days worth if timestamps available
                if days and len(points) > days * 24:
                    points = points[-(days * 24) :]
                return points
            except Exception as e:
                last_err = e
                continue
        raise ValueError(f"CLOB history unavailable: {last_err}")

    @staticmethod
    def _compute_trend(history: List[Dict], current_price: float) -> str:
        if not history:
            return "Bullish" if current_price > 0.5 else "Bearish"
        prices = [pt["c"] for pt in history]
        start = prices[0]
        if start == 0:
            return "Sideways"
        change = ((prices[-1] - start) / start) * 100
        if change > 3:
            return "Bullish"
        if change < -3:
            return "Bearish"
        return "Sideways"

    @staticmethod
    def _compute_volatility(history: List[Dict]) -> str:
        if len(history) < 2:
            return "Moderate"
        prices = [pt["c"] for pt in history]
        diffs = [abs(prices[i] - prices[i - 1]) for i in range(1, len(prices))]
        avg_move = sum(diffs) / len(diffs)
        if avg_move > 0.05:
            return "High"
        if avg_move < 0.01:
            return "Low"
        return "Moderate"

    def _synthetic_study(self, token_id: str) -> Dict[str, Any]:
        current_price = random.uniform(0.15, 0.40)
        trend_val = random.choice([-0.04, 0.00, 0.06])
        now_ts = int(datetime.now(timezone.utc).timestamp())
        history_7d = [
            {
                "t": now_ts - (7 - i) * 86400,
                "c": round(max(0.01, min(0.99, current_price * (1 + (i - 3) * trend_val))), 4),
                "v": 0,
            }
            for i in range(7)
        ]
        return {
            "asset": "SIMULATED | Network Fallback",
            "current_price": current_price,
            "history_7d": history_7d,
            "volatility": "High (SIM)",
            "trend": "Bullish" if trend_val > 0 else "Bearish" if trend_val < 0 else "Sideways",
            "volume_24h": 0,
            "open_interest": 0,
            "macro_risk": 0.0,
        }


if __name__ == "__main__":
    print("DataEngine standalone test...")
    engine = DataEngine()
    result = engine.fetch_historical_prices("test-token-id")
    print(json.dumps(result, indent=2)[:500])
    h = result["history_7d"]
    assert isinstance(h, list)
    assert all({"t", "c", "v"} <= set(pt.keys()) for pt in h)
    print("Structure assertion passed.")
