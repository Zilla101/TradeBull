"""
timezone_scanner.py
────────────────────────────────────────────────────────────────────────────
TimezoneScanner — Sprint 2 · S3

Monitors international RSS news feeds and scores each active Polymarket
market for "timezone arbitrage" — situations where an event has materially
resolved in another part of the world but the price-in on Polymarket has
not yet caught up because the majority of US traders are offline/asleep.

Usage:
    from timezone_scanner import TimezoneScanner
    scanner = TimezoneScanner()
    score = scanner.score_market("Will Japan raise rates in April?")
    # → float 0.0–1.0   (higher = stronger timezone edge)
"""

import time
from datetime import datetime, timezone
from typing import Dict, List

try:
    import feedparser
    _FEEDPARSER_OK = True
except ImportError:
    _FEEDPARSER_OK = False

# ── Feed catalogue (free, no auth) ──────────────────────────────────────────
FEEDS: List[Dict] = [
    # Region              URL                                          UTC offset
    {"region": "Japan",   "url": "https://www3.nhk.or.jp/rss/news/cat0.xml",          "utc_offset": 9},
    {"region": "GBR",     "url": "https://feeds.bbci.co.uk/news/world/rss.xml",        "utc_offset": 0},
    {"region": "Germany", "url": "https://rss.dw.com/rdf/rss-en-world",               "utc_offset": 1},
    {"region": "ME",      "url": "https://www.aljazeera.com/xml/rss/all.xml",          "utc_offset": 3},
    {"region": "AUS",     "url": "https://www.abc.net.au/news/feed/51120/rss.xml",     "utc_offset": 10},
]

# High-signal keywords that often precede price moves on Polymarket
EDGE_KEYWORDS = [
    # Finance / macro
    "rate", "hike", "cut", "inflation", "gdp", "cpi", "jobs", "treasury",
    "default", "recession", "stimulus", "fed", "ecb", "boj", "boe",
    # Geopolitical
    "ceasefire", "war", "sanction", "election", "president", "vote", "coup",
    "attack", "missile", "nuclear", "treaty", "summit",
    # Crypto
    "bitcoin", "btc", "ethereum", "eth", "sec", "approval", "etf", "crypto",
    "halving", "exchange", "hack",
    # Corporate
    "earnings", "merger", "acquisition", "ipo", "bankruptcy", "layoff",
]

# How many hours behind US Eastern the scanner considers "fresh international news"
US_ASLEEP_UTC_HOURS = range(0, 12)   # midnight–noon UTC = 7pm–7am US Eastern


class TimezoneScanner:
    """Score markets for timezone-arbitrage opportunity from breaking intl news."""

    def __init__(self, cache_minutes: int = 5):
        self._cache_minutes = cache_minutes
        self._last_fetch: float = 0.0
        self._headlines: List[Dict] = []   # [{region, title, utc_offset}]

    # ── Public API ────────────────────────────────────────────────────────────

    def score_market(self, market_title: str) -> float:
        """Return a timezone-edge score 0.0–1.0 for a given market title.

        High score means:
          - International news is actively covering this topic AND
          - US traders are currently likely asleep / not reacting yet.

        Args:
            market_title: The full Polymarket event title string.
        Returns:
            Float 0.0–1.0 (higher = stronger international edge detected).
        """
        self._maybe_refresh()

        if not self._headlines:
            return 0.0

        title_words = set(market_title.lower().split())
        max_score = 0.0

        for item in self._headlines:
            item_words = set(item["title"].lower().split())
            # Keyword overlap between market title and headline
            overlap = title_words & item_words & set(EDGE_KEYWORDS)
            if not overlap:
                # Also do a substring match for multi-word keywords
                combined = item["title"].lower()
                overlap = {kw for kw in EDGE_KEYWORDS if kw in combined and kw in market_title.lower()}

            if not overlap:
                continue

            # Base relevance: proportion of matching keywords
            relevance = min(len(overlap) / 3.0, 1.0)

            # Time-of-day factor: is it US sleeping hours?
            utc_hour = datetime.now(timezone.utc).hour
            asleep_factor = 1.0 if utc_hour in US_ASLEEP_UTC_HOURS else 0.6

            # Region factor: far-east / middle-east news has stronger TZ edge at US night
            region_weight = 1.0 if item["utc_offset"] >= 3 else 0.8

            score = relevance * asleep_factor * region_weight
            if score > max_score:
                max_score = score

        return round(max_score, 4)

    def latest_headlines(self, limit: int = 10) -> List[str]:
        """Return the most recently fetched headlines (for prompt injection)."""
        self._maybe_refresh()
        return [f"[{h['region']}] {h['title']}" for h in self._headlines[:limit]]

    # ── Private helpers ───────────────────────────────────────────────────────

    def _maybe_refresh(self) -> None:
        now = time.time()
        if now - self._last_fetch < self._cache_minutes * 60:
            return
        if not _FEEDPARSER_OK:
            print("[TimezoneScanner] feedparser not installed — run: pip install feedparser")
            return
        headlines = []
        for feed_cfg in FEEDS:
            try:
                feed = feedparser.parse(feed_cfg["url"])
                for entry in feed.entries[:8]:
                    title = entry.get("title", "").strip()
                    if title:
                        headlines.append({
                            "region":     feed_cfg["region"],
                            "title":      title,
                            "utc_offset": feed_cfg["utc_offset"],
                        })
            except Exception as e:
                print(f"[TimezoneScanner] Feed error ({feed_cfg['region']}): {e}")

        if headlines:
            self._headlines = headlines
            self._last_fetch = now
            print(f"[TimezoneScanner] Refreshed — {len(headlines)} headlines cached.")


# ── Standalone test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    scanner = TimezoneScanner(cache_minutes=0)  # force refresh

    test_markets = [
        "Will the Bank of Japan raise rates before May 2026?",
        "Will BTC reach $100k in Q2 2026?",
        "Will there be a ceasefire in the Gaza conflict by June 2026?",
        "Will the US add more than 200k jobs in March 2026?",
        "Will Elon Musk remain CEO of Tesla through 2026?",
    ]

    print("\n═══ TimezoneScanner Edge Scores ═══")
    for title in test_markets:
        score = scanner.score_market(title)
        bar = "█" * int(score * 20)
        print(f"  {score:.2f} {bar:<20}  {title[:55]}")

    print("\n═══ Latest Headlines Cached ═══")
    for h in scanner.latest_headlines(8):
        print(f"  {h}")
