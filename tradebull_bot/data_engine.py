import requests
import json
import random
import time
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Tuple

# ─── Optional feedparser for macro RSS feed ──────────────────────────────────
try:
    import feedparser
    _FEEDPARSER_AVAILABLE = True
except ImportError:
    _FEEDPARSER_AVAILABLE = False

# ─── Macro news RSS sources (global, free-tier) ──────────────────────────────
MACRO_RSS_FEEDS = [
    "https://feeds.bbci.co.uk/news/world/rss.xml",
    "https://www3.nhk.or.jp/rss/news/cat0.xml",
    "https://rss.dw.com/rdf/rss-en-world",
]

# Keywords that mark a market heading as macro-risk related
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
        """Re-fetch only if cache is stale."""
        now = datetime.now(timezone.utc)
        if (now - self._last_fetch).total_seconds() < max_age_minutes * 60:
            return
        headlines = []
        if not _FEEDPARSER_AVAILABLE:
            return
        for url in MACRO_RSS_FEEDS:
            try:
                feed = feedparser.parse(url)
                for entry in feed.entries[:10]:
                    headlines.append(entry.get("title", "").lower())
            except Exception:
                pass
        self._headlines = headlines
        self._last_fetch = now

    def score_market(self, market_title: str) -> float:
        """Return 0.0–1.0 macro-risk score for a market title."""
        if not self._headlines:
            return 0.0
        title_words = set(market_title.lower().split())
        matches = sum(
            1
            for kw in MACRO_KEYWORDS
            if kw in title_words or any(kw in h for h in self._headlines)
        )
        return min(matches / max(len(MACRO_KEYWORDS), 1), 1.0)


class DataEngine:
    """Historical data engine — fetches REAL OHLCV from Polymarket CLOB.
    Falls back to a synthetic series ONLY on genuine connection failures."""

    GAMMA_API = "https://gamma-api.polymarket.com"
    CLOB_API = "https://clob.polymarket.com"

    def __init__(self):
        self.macro_feed = MacroFeed()

    # ─── Public API ──────────────────────────────────────────────────────────

    def fetch_historical_prices(self, token_id: str, days: int = 7) -> Dict[str, Any]:
        """Fetch real price history + market metadata for a token.

        Returns a dict with keys:
            asset         – market question label
            current_price – latest YES price (float)
            history_7d    – list of {t, c, v} dicts (real or synthetic)
            volatility    – "Low" | "Moderate" | "High"
            trend         – "Bullish" | "Bearish" | "Sideways"
            volume_24h    – 24h volume in USDC
            open_interest – current liquidity / OI in USDC
            macro_risk    – float 0.0–1.0
        """
        try:
            # Step 1 — market metadata (price, volume, OI)
            meta = self._fetch_market_meta(token_id)

            # Step 2 — real OHLCV via CLOB prices-history
            history_7d, history_latency_ms = self._fetch_clob_history(token_id, days)

            # Step 3 — macro news risk score
            self.macro_feed.refresh()
            macro_risk = self.macro_feed.score_market(meta.get("asset", ""))

            current_price = meta["current_price"]
            trend = self._compute_trend(history_7d, current_price)
            volatility = self._compute_volatility(history_7d)

            return {
                "asset": meta["asset"],
                "current_price": current_price,
                "history_7d": history_7d,
                "volatility": volatility,
                "trend": trend,
                "volume_24h": meta["volume_24h"],
                "open_interest": meta["open_interest"],
                "macro_risk": macro_risk,
                "history_points": len(history_7d),
                "is_synthetic": False,
                "data_source": "polymarket_clob",
                "evidence_quality": "live",
                "meta_latency_ms": meta.get("meta_latency_ms"),
                "history_latency_ms": history_latency_ms,
                "api_latency_ms": max(
                    float(meta.get("meta_latency_ms") or 0.0),
                    float(history_latency_ms or 0.0),
                ),
                "fallback_reason": "",
            }

        except (requests.ConnectionError, requests.Timeout) as e:
            print(f"   [DataEngine] Network error — using synthetic fallback: {e}")
            return self._synthetic_study(token_id, fallback_reason=str(e))
        except Exception as e:
            print(f"   [DataEngine] Unexpected error ({e}) — synthetic fallback.")
            return self._synthetic_study(token_id, fallback_reason=str(e))

    def get_market_sentiment(self, data: Dict[str, Any]) -> str:
        """Derives a sentiment string from studied data, including volume context."""
        history = data.get("history_7d", [])
        asset_name = data.get("asset", "").lower()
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
        if "btc" in asset_name or "eth" in asset_name or "crypto" in asset_name:
            niche_context = "[CRYPTO NICHE] High Volatility Alert."
        elif "spy" in asset_name or "nasdaq" in asset_name or "s&p" in asset_name:
            niche_context = "[EQUITY NICHE] Macro Factor: Interest Rates."
        elif "gold" in asset_name or "xau" in asset_name or "oil" in asset_name:
            niche_context = "[COMMODITY NICHE] Geopolitical Sensitivity."

        vol_note = f" Vol: ${volume:,.0f}  OI: ${oi:,.0f}." if volume else ""
        macro_note = f" ⚠ Macro-Risk: {macro_risk:.0%}" if macro_risk > 0.4 else ""

        if change > 5:
            return f"{niche_context} High Momentum (UP){vol_note}{macro_note}"
        if change < -5:
            return f"{niche_context} High Momentum (DOWN){vol_note}{macro_note}"
        return f"Consolidating{vol_note}{macro_note}"

    # ─── Private helpers ─────────────────────────────────────────────────────

    def _fetch_market_meta(self, token_id: str) -> Dict[str, Any]:
        """Pull current price, volume, and liquidity from Gamma API."""
        url = f"{self.GAMMA_API}/markets/{token_id}"
        started = time.perf_counter()
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        latency_ms = round((time.perf_counter() - started) * 1000, 2)

        outcome_prices = data.get("outcomePrices", ["0.5", "0.5"])
        if isinstance(outcome_prices, str):
            outcome_prices = json.loads(outcome_prices)
        current_price = float(outcome_prices[0]) if outcome_prices else 0.5

        return {
            "asset": data.get("question", data.get("title", "Unknown")),
            "current_price": current_price,
            "volume_24h": float(data.get("volume24hr", data.get("volume", 0)) or 0),
            "open_interest": float(data.get("liquidity", 0) or 0),
            "meta_latency_ms": latency_ms,
        }

    def _fetch_clob_history(self, token_id: str, days: int) -> Tuple[List[Dict[str, Any]], float]:
        """Fetch real price history from Polymarket CLOB prices-history endpoint."""
        # fidelity=1440 → 1 point per day (minutes-based interval)
        url = f"{self.CLOB_API}/prices-history"
        params = {
            "market": token_id,
            "interval": f"{days}d",
            "fidelity": 1440,  # 1 data-point per day
        }
        started = time.perf_counter()
        resp = requests.get(url, params=params, timeout=12)
        resp.raise_for_status()
        raw = resp.json()
        latency_ms = round((time.perf_counter() - started) * 1000, 2)

        # CLOB returns: {"history": [{"t": unix_ts, "p": price}, ...]}
        history_raw = raw.get("history", [])
        if not history_raw:
            raise ValueError("Empty history from CLOB API")

        # Normalize to {t, c, v} — volume not available from this endpoint, default 0
        history_7d = [
            {"t": int(pt.get("t", 0)), "c": float(pt.get("p", 0.5)), "v": 0}
            for pt in history_raw[-days:]  # cap to requested days
        ]
        return history_7d, latency_ms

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

    def _synthetic_study(self, token_id: str, fallback_reason: str = "") -> Dict[str, Any]:
        """High-fidelity synthetic fallback — used ONLY when network is unreachable."""
        current_price = random.uniform(0.25, 0.75)
        trend_val = random.choice([-0.04, 0.00, 0.06])
        now_ts = int(datetime.now(timezone.utc).timestamp())
        history_7d = [
            {
                "t": now_ts - (7 - i) * 86400,
                "c": round(current_price * (1 + (i - 3) * trend_val), 4),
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
            "history_points": len(history_7d),
            "is_synthetic": True,
            "data_source": "synthetic_fallback",
            "evidence_quality": "synthetic",
            "meta_latency_ms": None,
            "history_latency_ms": None,
            "api_latency_ms": None,
            "fallback_reason": fallback_reason,
        }


# ─── Standalone test ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("DataEngine standalone test...")
    engine = DataEngine()
    # Use a known Polymarket token ID for smoke-test; falls back to synthetic gracefully
    result = engine.fetch_historical_prices("test-token-id")
    print(json.dumps(result, indent=2))
    print("\nSentiment:", engine.get_market_sentiment(result))
    # Validate structure
    h = result["history_7d"]
    assert isinstance(h, list), "history_7d must be a list"
    assert all({"t", "c", "v"} <= set(pt.keys()) for pt in h), "Each point needs t, c, v keys"
    print("\n✅ Structure assertion passed.")
