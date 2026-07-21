import json
from typing import List, Dict, Any, Optional, Tuple

import requests

from config import config
from data_engine import DataEngine
from bayesian_tracker import BayesianBeliefTracker
from timezone_scanner import TimezoneScanner
from ai_engine import get_ai_engine
from quant_engine import QuantEngine, binary_kelly, net_odds
from odds_bridge import get_odds_bridge
from resolution_feed import get_resolution_feed
from orderbook import get_orderbook
from sqlite_store import get_store
from quant_brain import get_brain
from market_scanner import get_scanner


def kelly_fraction(p: float, b: float = 1.0) -> float:
    """Kelly via net odds b=(1-m)/m, or half-Kelly if b given directly.

    Prefer binary_kelly(p, m) from quant_engine for contracts priced at m.
    """
    if p <= 0 or b <= 0:
        return 0.0
    q = 1.0 - p
    raw = (p * b - q) / b
    frac = float(getattr(config, "KELLY_FRACTION", 0.25) or 0.25)
    return max(0.0, min(raw * frac, 0.5))


def _parse_json_field(value: Any) -> Any:
    """Gamma often returns JSON arrays as strings — normalize them."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    return value


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class MarketAnalyzer:
    def __init__(self):
        self.events_url = "https://gamma-api.polymarket.com/events"
        self.markets_url = "https://gamma-api.polymarket.com/markets"
        self.ai = get_ai_engine()  # optional Gemini
        self.brain = get_brain()  # always-on AI layer (replaces OpenClaw)
        self.quant = QuantEngine()
        self.odds = get_odds_bridge()
        self.resolution = get_resolution_feed()
        self.orderbook = get_orderbook()
        self.store = get_store()
        self.scanner = get_scanner()

        self.data_engine = DataEngine()
        self.belief_tracker = BayesianBeliefTracker()
        self.tz_scanner = TimezoneScanner(cache_minutes=5)

    # ─── Market fetch ────────────────────────────────────────────────────────

    def fetch_active_markets(self, limit: int = None) -> List[Dict[str, Any]]:
        """Scan Polymarket universe, rank, return top candidates for deep analysis.

        Paginates Gamma markets (up to SCAN_UNIVERSE_CAP), filters tradeable,
        scores opportunities (arb / favorites / hunt / volume), returns top
        `limit` (default SCAN_DEEP_LIMIT) for full quant + book + AI review.
        """
        deep = int(limit or getattr(config, "SCAN_DEEP_LIMIT", 40) or 40)
        try:
            picked = self.scanner.scan(deep_limit=deep)
            if picked:
                stats = self.scanner.last_stats
                print(
                    f"[INFO] Universe scan: {stats.get('universe_fetched', 0)} fetched → "
                    f"{stats.get('tradeable', 0)} tradeable → "
                    f"{stats.get('deep_picked', 0)} selected for deep analysis"
                )
                return picked
            print("[WARN] Scanner returned empty — fallback page")
            return self._fetch_events_fallback(deep)
        except Exception as e:
            print(f"[DEBUG] Universe scan failed: {e}")
            return self._fetch_events_fallback(deep)

    def _fetch_events_fallback(self, limit: int) -> List[Dict[str, Any]]:
        try:
            params = {"active": "true", "limit": limit, "closed": "false"}
            response = requests.get(self.events_url, params=params, timeout=20)
            response.raise_for_status()
            events = response.json()
            out = []
            for event in events if isinstance(events, list) else []:
                markets = event.get("markets") or []
                if not markets:
                    continue
                # Prefer first tradeable nested market
                for m in markets:
                    norm = self._normalize_market(m, title_override=event.get("title"))
                    if norm:
                        out.append(norm)
                        break
                if len(out) >= limit:
                    break
            return out
        except Exception as e:
            print(f"[DEBUG] Events fallback failed: {e}")
            return []

    def _normalize_market(
        self, market: Dict[str, Any], title_override: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Return event-shaped dict if market is tradeable; else None."""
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

        yes_p = _safe_float(prices[0], -1)
        no_p = _safe_float(prices[1], -1)
        # Skip resolved / one-sided books (0/1 or near-resolved dust)
        if yes_p <= 0.001 or no_p <= 0.001 or yes_p >= 0.999 or no_p >= 0.999:
            return None
        if yes_p + no_p <= 0:
            return None

        title = title_override or market.get("question") or market.get("title") or "Unknown"
        return {
            "title": title,
            "description": market.get("description", ""),
            "markets": [market],
        }

    # ─── Decision engine ─────────────────────────────────────────────────────

    def analyze_market_conditions(self, market_data: Dict[str, Any]) -> str:
        """Lightweight sentiment helper (optional Gemini)."""
        if not self.ai.is_ready():
            return "neutral"
        try:
            return self.ai.sentiment(market_data)
        except Exception as e:
            print(f"Error in AI analysis: {e}")
            return "neutral"

    def get_ai_decision(
        self,
        event_title: str,
        yes_price: float,
        no_price: float,
        description: str = "",
        history: Optional[Dict[str, Any]] = None,
        market_id: str = "",
    ) -> Dict[str, Any]:
        """Math (QuantEngine) → AI review (Quant Brain) → optional Gemini."""
        history = history or {}
        mid = market_id or description or event_title[:40]

        bayes_prior = self.belief_tracker.get(mid)
        tz_edge = self.tz_scanner.score_market(event_title)
        resolution_risk = self.check_resolution_discrepancy_risk(event_title)

        # External sportsbook consensus (optional key)
        external_p_yes = None
        external_meta: Dict[str, Any] = {}
        try:
            consensus = self.odds.consensus_for_title(event_title)
            if consensus and consensus.get("match_score", 0) >= 0.45:
                external_p_yes = float(consensus["p_yes_external"])
                external_meta = consensus
                print(
                    f"   [Odds] {consensus.get('matched')} books={consensus.get('books')} "
                    f"p_ext={external_p_yes:.3f} match={consensus.get('match_score'):.2f}"
                )
        except Exception as e:
            print(f"   [Odds] skip: {e}")

        # Already resolved? don't trade
        try:
            res = self.resolution.lookup(mid)
            if res:
                return {
                    "decision": "HOLD",
                    "confidence": 0.0,
                    "kelly_bet_fraction": 0.0,
                    "entry_price": min(yes_price, no_price),
                    "estimated_p": float(res.get("outcome_yes", 0)),
                    "accuracy_bucket": "resolved",
                    "reason": f"Already resolved on Gamma (outcome_yes={res.get('outcome_yes')})",
                    "yes_price": yes_price,
                    "no_price": no_price,
                    "resolution_risk": 1.0,
                    "ai_thesis": "Market already resolved",
                }
        except Exception:
            pass

        # ── 1) Pure math ────────────────────────────────────────────────────
        signal = self.quant.evaluate(
            title=event_title,
            yes_price=yes_price,
            no_price=no_price,
            history=history,
            bayes_prior=bayes_prior,
            tz_edge=tz_edge,
            resolution_risk=resolution_risk,
            market_id=mid,
            external_p_yes=external_p_yes,
            external_meta=external_meta,
        )
        quant = signal.as_decision_dict()
        quant["yes_price"] = yes_price
        quant["no_price"] = no_price
        quant["resolution_risk"] = resolution_risk
        if external_p_yes is not None:
            quant["external_p_yes"] = external_p_yes
            quant["external_match"] = external_meta.get("matched")

        # ── 2) Optional Gemini second opinion (hybrid only) ────────────────
        gemini_opinion = None
        if config.AI_MODE in ("hybrid", "gemini") and self.ai.is_ready():
            # Only call Gemini on candidate trades to save free-tier quota
            if quant.get("decision") in ("BUY_YES", "BUY_NO", "ARB_BOTH"):
                gemini_opinion = self._try_ai_decision(
                    event_title, yes_price, no_price, history
                )

        # ── 3) Quant Brain AI review (always — this is the AI job) ──────────
        quant = self.brain.review(
            title=event_title,
            yes_price=yes_price,
            no_price=no_price,
            history=history,
            quant=quant,
            book={},  # filled after book filter in analyze_market_gap
            external=external_meta,
            gemini_opinion=gemini_opinion,
        )

        # Mild Bayesian update from market
        soft = 0.5 + (yes_price - 0.5) * 0.2
        self.belief_tracker.update(mid, max(0.35, min(soft, 0.65)))
        return quant

    def _apply_book_filter(
        self,
        quant: Dict[str, Any],
        yes_token: Optional[str],
        no_token: Optional[str],
    ) -> Dict[str, Any]:
        """Reject trades on hollow books / wide spreads."""
        if not config.REQUIRE_BOOK_FILTER:
            return quant
        decision = quant.get("decision")
        if decision not in ("BUY_YES", "BUY_NO", "ARB_BOTH"):
            return quant

        notional = float(config.MAX_TRADE_AMOUNT_USD)
        if decision == "ARB_BOTH":
            if not yes_token or not no_token:
                quant["decision"] = "HOLD"
                quant["kelly_bet_fraction"] = 0.0
                quant["reason"] = "BOOK FILTER: missing tokens for multi-leg arb"
                quant["accuracy_bucket"] = "skip_book"
                return quant
            ok, yb, nb = self.orderbook.filter_pair_for_arb(
                yes_token, no_token, notional
            )
            quant["book_yes"] = yb.as_dict()
            quant["book_no"] = nb.as_dict()
            if not ok:
                quant["decision"] = "HOLD"
                quant["kelly_bet_fraction"] = 0.0
                quant["reason"] = (
                    f"BOOK FILTER arb: YES[{yb.reason}] NO[{nb.reason}]"
                )
                quant["accuracy_bucket"] = "skip_book"
                print(f"   [Book] block ARB: {quant['reason'][:100]}")
            else:
                print(
                    f"   [Book] ARB ok spread Y={yb.spread:.3f}/N={nb.spread:.3f} "
                    f"ask$ Y={yb.ask_depth_usd:.0f}/N={nb.ask_depth_usd:.0f}"
                )
            return quant

        token = yes_token if decision == "BUY_YES" else no_token
        if not token:
            quant["decision"] = "HOLD"
            quant["kelly_bet_fraction"] = 0.0
            quant["reason"] = "BOOK FILTER: missing token_id"
            quant["accuracy_bucket"] = "skip_book"
            return quant
        ok, snap = self.orderbook.filter_for_buy(token, notional)
        quant["book"] = snap.as_dict()
        # Prefer book mid/ask as execution reference
        if snap.best_ask > 0:
            quant["book_ask"] = snap.best_ask
            quant["book_bid"] = snap.best_bid
            quant["book_spread"] = snap.spread
        if not ok:
            quant["decision"] = "HOLD"
            quant["kelly_bet_fraction"] = 0.0
            quant["reason"] = f"BOOK FILTER: {snap.reason}"
            quant["accuracy_bucket"] = "skip_book"
            print(f"   [Book] block {decision}: {snap.reason}")
        else:
            print(
                f"   [Book] ok spread={snap.spread:.3f} "
                f"ask_depth=${snap.ask_depth_usd:.0f}"
            )
        return quant

    def _odds_from_price(self, entry: float) -> float:
        return net_odds(float(entry or 0.5))

    def _in_hunt_band(self, price: float) -> bool:
        return config.HUNT_PRICE_MIN <= price <= config.HUNT_PRICE_MAX

    def _try_ai_decision(
        self,
        event_title: str,
        yes_price: float,
        no_price: float,
        history: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        if not self.ai.is_ready():
            return None
        try:
            return self.ai.market_decision(
                event_title, yes_price, no_price, history=history
            )
        except Exception as e:
            print(f"[AI] Optional Gemini skip: {e}")
            return None

    def analyze_market_gap(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Full pipeline: parse market → history → decision → attach tokens/prices."""
        markets = event.get("markets") or []
        if not markets:
            return {"decision": "AVOID", "confidence": 0.0, "kelly_bet_fraction": 0.0}

        market = markets[0]
        prices = _parse_json_field(market.get("outcomePrices", []))
        tokens = _parse_json_field(market.get("clobTokenIds", []))
        if not isinstance(prices, list) or len(prices) < 2:
            return {"decision": "AVOID", "confidence": 0.0, "kelly_bet_fraction": 0.0}

        yes_price = _safe_float(prices[0], 0.5)
        no_price = _safe_float(prices[1], 0.5)
        yes_token = str(tokens[0]) if isinstance(tokens, list) and len(tokens) > 0 else None
        no_token = str(tokens[1]) if isinstance(tokens, list) and len(tokens) > 1 else None
        market_id = str(market.get("conditionId") or market.get("id") or "")
        title = event.get("title") or market.get("question") or "Unknown"
        end_date = (
            market.get("endDate")
            or market.get("end_date_iso")
            or market.get("endDateIso")
            or event.get("endDate")
        )

        # Volume/liquidity from Gamma market object (not CLOB token meta)
        gamma_volume = _safe_float(
            market.get("volume24hr") or market.get("volume24hrClob") or market.get("volume"),
            0.0,
        )
        gamma_liquidity = _safe_float(
            market.get("liquidity") or market.get("liquidityNum") or market.get("liquidityClob"),
            0.0,
        )

        # Prefer CLOB token for history (real OHLCV); fall back to gamma id
        history_token = yes_token or str(market.get("id", ""))
        print(f"   [*] Studying chart for '{title[:40]}...'")
        try:
            history = self.data_engine.fetch_historical_prices(history_token)
        except Exception as e:
            print(f"   [DataEngine] history failed: {e}")
            history = {
                "current_price": yes_price,
                "history_7d": [],
                "trend": "Sideways",
                "volume_24h": 0,
                "open_interest": 0,
                "macro_risk": 0.0,
            }

        # Prefer live outcome price over stale history mid
        if history.get("current_price") in (None, 0):
            history["current_price"] = yes_price
        # Inject Gamma volume if CLOB meta had none
        if not history.get("volume_24h"):
            history["volume_24h"] = gamma_volume
        if not history.get("open_interest"):
            history["open_interest"] = gamma_liquidity

        try:
            analysis = self.get_ai_decision(
                title,
                yes_price,
                no_price,
                description=event.get("description", ""),
                history=history,
                market_id=market_id,
            )
        except Exception as e:
            print(f"   [BRAIN ERROR] {e}")
            analysis = {
                "decision": "HOLD",
                "confidence": 0.0,
                "kelly_bet_fraction": 0.0,
                "entry_price": min(yes_price, no_price),
                "reason": f"analyzer error: {e}",
            }

        # Attach execution fields
        analysis["market_id"] = market_id
        analysis["yes_token_id"] = yes_token
        analysis["no_token_id"] = no_token
        analysis["yes_price"] = yes_price
        analysis["no_price"] = no_price
        analysis["current_price"] = yes_price
        analysis["title"] = title
        analysis["end_date"] = end_date
        if analysis.get("decision") == "BUY_YES":
            analysis["entry_price"] = yes_price
        elif analysis.get("decision") == "BUY_NO":
            analysis["entry_price"] = no_price
        elif analysis.get("decision") == "ARB_BOTH":
            analysis.setdefault("entry_price", yes_price + no_price)
        else:
            analysis.setdefault("entry_price", min(yes_price, no_price))

        # Microstructure gate
        analysis = self._apply_book_filter(analysis, yes_token, no_token)

        # Time-to-resolve soft note (hard block in PositionManager)
        if end_date and analysis.get("decision") in ("BUY_YES", "BUY_NO"):
            if not self.orderbook.hours_left_ok(
                str(end_date), float(config.MIN_HOURS_TO_RESOLVE)
            ):
                analysis["decision"] = "HOLD"
                analysis["kelly_bet_fraction"] = 0.0
                analysis["accuracy_bucket"] = "skip_expiry"
                analysis["reason"] = (
                    f"TIME FILTER: <{config.MIN_HOURS_TO_RESOLVE}h to resolve "
                    f"({end_date})"
                )
                print(f"   [Time] block entry — resolving soon ({end_date})")

        analysis["history"] = history.get("history_7d", []) if isinstance(history, dict) else []
        analysis["study"] = {
            "current_price": history.get("current_price", yes_price),
            "trend": history.get("trend"),
            "volume_24h": history.get("volume_24h", 0),
            "open_interest": history.get("open_interest", 0),
            "macro_risk": history.get("macro_risk", 0),
            "history_7d": analysis["history"],
        }
        analysis["volatility_spike"] = False
        analysis["phantom_filtered"] = False
        analysis.setdefault(
            "resolution_risk",
            analysis.get("resolution_risk")
            or self.check_resolution_discrepancy_risk(title),
        )

        # Re-run AI review with final book snapshot (veto wide spreads etc.)
        try:
            analysis = self.brain.review(
                title=title,
                yes_price=yes_price,
                no_price=no_price,
                history=history if isinstance(history, dict) else {},
                quant=analysis,
                book=(analysis.get("book") or {}),
                external={
                    "p_yes_external": analysis.get("external_p_yes"),
                    "matched": analysis.get("external_match"),
                    "books": (analysis.get("quant_factors") or {}).get("ext_books"),
                },
            )
            grade = analysis.get("action_grade") or (analysis.get("ai") or {}).get(
                "action_grade"
            )
            if analysis.get("decision") in ("BUY_YES", "BUY_NO", "ARB_BOTH") and grade:
                if not str(analysis.get("reason", "")).startswith("[Grade"):
                    analysis["reason"] = f"[Grade {grade}] {analysis.get('reason', '')}"
            narr = analysis.get("brain_narrative") or (analysis.get("ai") or {}).get(
                "narrative", ""
            )
            if narr:
                print("   [AI Brain]\n" + "\n".join(
                    "      " + ln for ln in str(narr).splitlines()[:10]
                ))
        except Exception as e:
            print(f"   [AI Brain] skip: {e}")

        # Persist signal for calibration / debugging
        try:
            self.store.log_signal(analysis, title)
        except Exception:
            pass
        return analysis

    def check_resolution_discrepancy_risk(self, market_title: str) -> float:
        """Keyword-based dispute risk (fast, no network)."""
        dispute_keywords = [
            "dispute",
            "controversy",
            "recount",
            "appeal",
            "ambiguous",
            "close call",
            "photo finish",
            "exact score",
        ]
        title_lower = (market_title or "").lower()
        if any(kw in title_lower for kw in dispute_keywords):
            return 0.8
        return 0.15

    def suggest_cross_hedge(self, poly_position: float, market: str) -> dict:
        """Cross-platform hedge suggestion (stub — not executed)."""
        if abs(poly_position) < 50:
            return {"action": "none", "reason": "Position size below hedge threshold"}
        return {
            "action": "HEDGE",
            "size": round(-poly_position * 0.5, 2),
            "suggested_platform": "Hyperliquid",
            "reason": f"Neutralize {market} exposure of ${poly_position}",
        }

    def scan_and_decide(self):
        print("\n=== TRADING BOT: SCANNING MARKETS ===")
        events = self.fetch_active_markets()
        if not events:
            print("[WARN] No markets retrieved from API.")
            return

        print(f"[INFO] Analyzing {len(events)} markets...")
        for event in events:
            title = event.get("title", "Unknown Event")
            print(f"[*] Analyzing: {title[:50]}...")
            analysis = self.analyze_market_gap(event)
            decision = analysis.get("decision", "AVOID")
            conf = float(analysis.get("confidence", 0) or 0)
            if decision in ("BUY_YES", "BUY_NO"):
                print(f"   -> [SIGNAL: {decision}] conf={conf:.0%} | {analysis.get('reason', '')[:80]}")
            elif decision == "HOLD":
                print(f"   -> [HOLD] {analysis.get('reason', '')[:80]}")
            else:
                print("   -> [AVOID]")
