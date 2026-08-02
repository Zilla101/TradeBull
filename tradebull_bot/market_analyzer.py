import requests
import json
import time
from config import config
from typing import List, Dict, Any
from data_engine import DataEngine
from bayesian_tracker import BayesianBeliefTracker
from timezone_scanner import TimezoneScanner
from trade_utils import position_summary
import logging

# Setup simple file logger for OpenClaw troubleshooting
logger = logging.getLogger('openclaw')
if not logger.handlers:
    fh = logging.FileHandler('openclaw_debug.log')
    fh.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    logger.addHandler(fh)
    logger.setLevel(logging.INFO)

MIN_HISTORY_POINTS = 5
MIN_UNIQUE_PRICE_POINTS = 4
MIN_OPEN_INTEREST_USD = 250.0
MIN_VOLUME_24H_USD = 100.0
MIN_EDGE_GAP = 0.05
MAX_CONFIDENCE_LIVE = 0.74
MAX_CONFIDENCE_HIGH_QUALITY = 0.82


def kelly_fraction(p: float, b: float = 1.0) -> float:
    """Half-Kelly position sizing: f* = 0.5 * (p*b - (1-p)) / b

    Fee-aware: deducts estimated round-trip exchange fee from the edge
    before computing Kelly fraction.

    Args:
        p: estimated win probability (0.0 – 1.0)
        b: net odds received on the bet (default 1.0 for 1:1 prediction markets)
    Returns:
        Fraction of bankroll to risk (0.0 – 0.5 hard cap)
    """
    if p <= 0 or b <= 0:
        return 0.0
    q = 1.0 - p
    # Deduct fee drag from edge before Kelly sizing
    fee_rate = config.EXCHANGE_FEE_RATE * 2  # round-trip
    raw = (p * b - q) / b - fee_rate
    half_kelly = raw * 0.5          # conservative half-Kelly
    return max(0.0, min(half_kelly, 0.5))  # never risk > 50% on a single trade

class MarketAnalyzer:
    def __init__(self):
        # Polymarket Gamma API for public market data
        self.api_url = "https://gamma-api.polymarket.com/events"

        # Use only the OpenClaw gateway for AI analysis (no OpenAI).
        # Calls will be made via direct HTTP to OPENCLAW_API_BASE.
        self.ai_client = None

        # Sprint 2 modules
        self.data_engine = DataEngine()
        self.belief_tracker = BayesianBeliefTracker()
        self.tz_scanner = TimezoneScanner(cache_minutes=5)

        # OpenClaw availability tracking to avoid tight retry loops
        self.openclaw_available = True
        self._last_openclaw_attempt = 0
        self._openclaw_cooldown_seconds = 30

        # ── Lobstar safeguard: conversational state tracking ─────────────
        # Prevents contradictory decisions on the same market within a session
        self._decision_history = {}  # market_id -> [{decision, confidence, timestamp}]

    @staticmethod
    def _openclaw_headers() -> dict:
        """Build HTTP headers for OpenClaw gateway requests.

        When the gateway auth mode is 'none', skip the Authorization header
        entirely — sending a Bearer token in that mode causes 403.
        """
        headers = {
            "Content-Type": "application/json",
            "x-openclaw-device": "829dde79a47900e1f64510195d069c159ca4601dafcab8c15d5265319492429b",
            "x-openclaw-role": "operator",
        }
        if config.OPENCLAW_AUTH_MODE != "none" and config.OPENCLAW_GATEWAY_TOKEN:
            headers["Authorization"] = f"Bearer {config.OPENCLAW_GATEWAY_TOKEN}"
        return headers

    @staticmethod
    def _normalize_price_series(history: Dict[str, Any]) -> List[float]:
        prices = []
        for point in history.get("history_7d", []) or []:
            if isinstance(point, dict):
                prices.append(float(point.get("c", 0.0) or 0.0))
            else:
                prices.append(float(point or 0.0))
        return [p for p in prices if p > 0]

    @staticmethod
    def _average_abs(values: List[float]) -> float:
        if not values:
            return 0.0
        return sum(abs(v) for v in values) / len(values)

    def _assess_market_regime(self, history: Dict[str, Any]) -> Dict[str, Any]:
        prices = self._normalize_price_series(history or {})
        if len(prices) < MIN_HISTORY_POINTS:
            return {
                "regime": "unknown",
                "regime_shift_score": 1.0,
                "requires_caution": True,
                "reason": "Not enough history to classify market regime.",
            }

        returns = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
        midpoint = max(1, len(returns) // 2)
        baseline = returns[:midpoint] or returns
        recent = returns[midpoint:] or returns[-midpoint:]
        baseline_vol = self._average_abs(baseline)
        recent_vol = self._average_abs(recent)
        trend_strength = abs(prices[-1] - prices[0])
        sign_changes = sum(
            1
            for i in range(1, len(returns))
            if returns[i] != 0 and returns[i - 1] != 0 and returns[i] * returns[i - 1] < 0
        )
        whipsaw_ratio = sign_changes / max(1, len(returns) - 1)
        macro_risk = float(history.get("macro_risk", 0.0) or 0.0)

        if baseline_vol > 0:
            volatility_jump = max(0.0, (recent_vol - baseline_vol) / baseline_vol)
        else:
            volatility_jump = recent_vol * 10.0

        regime_shift_score = min(
            1.0,
            (volatility_jump * 0.45) + (whipsaw_ratio * 0.35) + (macro_risk * 0.20),
        )

        if regime_shift_score >= config.MAX_REGIME_SHIFT_SCORE:
            regime = "unstable"
            reason = (
                f"Regime shift score {regime_shift_score:.2f} exceeds safe limit "
                f"{config.MAX_REGIME_SHIFT_SCORE:.2f}."
            )
        elif trend_strength >= 0.08 and whipsaw_ratio <= 0.40:
            regime = "trending"
            reason = "Directional regime with manageable whipsaw."
        else:
            regime = "ranging"
            reason = "Sideways regime with limited directional edge."

        return {
            "regime": regime,
            "regime_shift_score": round(regime_shift_score, 4),
            "requires_caution": regime == "unstable",
            "reason": reason,
            "whipsaw_ratio": round(whipsaw_ratio, 4),
            "trend_strength": round(trend_strength, 4),
            "volatility_jump": round(volatility_jump, 4),
        }

    def _evaluate_evidence(
        self,
        yes_price: float,
        no_price: float,
        history: Dict[str, Any],
        tz_edge: float,
        regime_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        prices = self._normalize_price_series(history or {})
        history_points = int(history.get("history_points") or len(prices))
        is_synthetic = bool(history.get("is_synthetic"))
        volume_24h = float(history.get("volume_24h", 0.0) or 0.0)
        open_interest = float(history.get("open_interest", 0.0) or 0.0)
        macro_risk = float(history.get("macro_risk", 0.0) or 0.0)
        api_latency_ms = history.get("api_latency_ms")
        unique_prices = len({round(p, 3) for p in prices})

        blockers = []
        if is_synthetic:
            blockers.append("synthetic fallback data")
        if history_points < MIN_HISTORY_POINTS:
            blockers.append(f"only {history_points} history points")
        if unique_prices and unique_prices < MIN_UNIQUE_PRICE_POINTS:
            blockers.append(f"only {unique_prices} unique price points")
        if open_interest < MIN_OPEN_INTEREST_USD:
            blockers.append(f"open interest below ${MIN_OPEN_INTEREST_USD:,.0f}")
        if volume_24h < MIN_VOLUME_24H_USD:
            blockers.append(f"24h volume below ${MIN_VOLUME_24H_USD:,.0f}")
        if macro_risk >= config.MAX_ALLOWED_MACRO_RISK:
            blockers.append(
                f"macro risk {macro_risk:.0%} exceeds safe limit {config.MAX_ALLOWED_MACRO_RISK:.0%}"
            )
        if api_latency_ms and float(api_latency_ms) > config.MAX_MARKET_LATENCY_MS:
            blockers.append(
                f"market data latency {float(api_latency_ms):.0f}ms exceeds cap {config.MAX_MARKET_LATENCY_MS}ms"
            )
        if regime_info.get("requires_caution"):
            blockers.append(regime_info.get("reason", "market regime unstable"))

        if blockers:
            return {
                "tradable": False,
                "reason": "Insufficient live evidence: " + ", ".join(blockers) + ".",
                "max_confidence": 0.0,
                "fair_yes": yes_price,
                "risk_flags": blockers,
            }

        start_price = prices[0] if prices else yes_price
        end_price = prices[-1] if prices else yes_price
        avg_price = sum(prices) / len(prices) if prices else yes_price
        momentum = end_price - start_price
        volume_bonus = min(volume_24h / 5000.0, 1.0) * 0.03
        oi_bonus = min(open_interest / 10000.0, 1.0) * 0.03
        tz_bonus = min(max(tz_edge, 0.0), 1.0) * 0.04
        momentum_adjustment = max(-0.08, min(0.08, momentum * 0.6))
        mean_reversion_adjustment = max(-0.03, min(0.03, (end_price - avg_price) * 0.2))

        fair_yes = yes_price + momentum_adjustment + mean_reversion_adjustment + volume_bonus + oi_bonus + tz_bonus
        fair_yes = max(0.02, min(0.98, fair_yes))
        quality_bonus = min(volume_bonus + oi_bonus + tz_bonus + abs(momentum_adjustment), 0.08)
        regime_penalty = 0.06 if regime_info.get("regime") == "ranging" else 0.02
        macro_penalty = min(macro_risk * 0.08, 0.05)
        max_confidence = min(
            MAX_CONFIDENCE_HIGH_QUALITY,
            max(0.35, MAX_CONFIDENCE_LIVE + quality_bonus - regime_penalty - macro_penalty),
        )

        return {
            "tradable": True,
            "reason": "",
            "max_confidence": max_confidence,
            "fair_yes": fair_yes,
            "risk_flags": [],
        }
    
    def analyze_market_conditions(self, market_data: Dict[str, Any]) -> str:
        """Analyze market data via OpenClaw HTTP gateway and return simple label."""
        try:
            prompt = f"Analyze this Polymarket data and return 'buy', 'sell', or 'neutral': {json.dumps(market_data)}"
            url = f"{config.OPENCLAW_API_BASE}/chat/completions"
            headers = self._openclaw_headers()
            payload = {
                "model": "openclaw:main",
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 50
            }
            # Simple POST with capped retry/backoff
            attempts = 0
            backoff = 1
            while attempts < config.OPENCLAW_MAX_RETRIES:
                try:
                    resp = requests.post(url, headers=headers, json=payload, timeout=15)
                    if resp.status_code == 200:
                        data = resp.json()
                        try:
                            self.openclaw_available = True
                            return data['choices'][0]['message']['content'].strip().lower()
                        except Exception:
                            return "neutral"
                    else:
                        logger.warning(f"analyze_market_conditions: attempt {attempts+1} status={resp.status_code}")
                        attempts += 1
                        time.sleep(min(backoff, config.OPENCLAW_MAX_RETRY_BACKOFF))
                        backoff *= 2
                except Exception as e:
                    logger.warning(f"analyze_market_conditions: attempt {attempts+1} error: {e}")
                    attempts += 1
                    time.sleep(min(backoff, config.OPENCLAW_MAX_RETRY_BACKOFF))
                    backoff *= 2
            # mark unavailable and cooldown
            self.openclaw_available = False
            self._last_openclaw_attempt = time.time()
            return "neutral"
        except Exception as e:
            print(f"Error in OpenClaw analysis: {e}")
            self.openclaw_available = False
            self._last_openclaw_attempt = time.time()
            return "neutral"

    @staticmethod
    def _extract_token_ids(market: Dict[str, Any]) -> Dict[str, Any]:
        yes_token_id = None
        no_token_id = None
        raw_ids = market.get("clobTokenIds") or market.get("tokenIds") or market.get("clob_token_ids")

        if isinstance(raw_ids, str):
            try:
                raw_ids = json.loads(raw_ids)
            except Exception:
                raw_ids = [part.strip() for part in raw_ids.split(",") if part.strip()]

        if isinstance(raw_ids, list):
            if len(raw_ids) > 0:
                yes_token_id = raw_ids[0]
            if len(raw_ids) > 1:
                no_token_id = raw_ids[1]

        tokens = market.get("tokens") or []
        if isinstance(tokens, list) and tokens:
            if not yes_token_id and len(tokens) > 0:
                yes_token_id = tokens[0].get("tokenId") or tokens[0].get("id")
            if not no_token_id and len(tokens) > 1:
                no_token_id = tokens[1].get("tokenId") or tokens[1].get("id")

        return {"yes_token_id": yes_token_id, "no_token_id": no_token_id}

    def get_ai_decision(self, event_title: str, yes_price: float, no_price: float, description: str = "", history: Dict[str, Any] = None) -> Dict[str, Any]:
        """Sends market data to the OpenClaw Engine incorporating strict quantitative and algorithmic guardrails."""
        
        history = history or {}

        # Core Rule: Hard Arbitrage Spreads
        # A crossed YES/NO book is only a true arbitrage if both legs can be captured.
        spread_total = yes_price + no_price
        if spread_total < 0.99:
            return {
                "decision": "HOLD",
                "confidence": 0.0,
                "kelly_bet_fraction": 0.0,
                "reason": f"Crossed YES/NO spread detected (YES+NO = {spread_total:.3f}), but single-leg execution cannot safely capture true arbitrage."
            }
            
        # Core Rule: Hunt below 35c. Quality over Quantity.
        if yes_price > 0.35 and no_price > 0.35:
            return {"decision": "HOLD", "confidence": 0.1,
                    "kelly_bet_fraction": 0.0,
                    "reason": "Wait until an outcome falls below 35¢ limit."}

        # ── Bayesian prior for this market ────────────────────────────────
        market_id   = description or event_title[:40]   # use title as surrogate ID
        bayes_prior = self.belief_tracker.get(market_id)

        # ── Timezone arbitrage edge ───────────────────────────────────────
        tz_edge = self.tz_scanner.score_market(event_title)
        tz_headlines = self.tz_scanner.latest_headlines(3)
        tz_note = f"{tz_edge:.0%} edge" if tz_edge > 0.1 else "No significant TZ edge"

        study_context = "No historical context"
        if history:
            regime_info = self._assess_market_regime(history)
            study_context = (
                f"Trend: {history.get('trend')} | "
                f"Regime: {regime_info.get('regime')} | "
                f"Regime Shift: {regime_info.get('regime_shift_score', 0):.2f} | "
                f"Vol 24h: ${history.get('volume_24h', 0):,.0f} | "
                f"OI: ${history.get('open_interest', 0):,.0f} | "
                f"Macro Risk: {history.get('macro_risk', 0):.0%} | "
                f"API Latency: {history.get('api_latency_ms', 0) or 0:.0f}ms | "
                f"7D Series: {history.get('history_7d', [])}"
            )
        else:
            regime_info = self._assess_market_regime(history)

        evidence = self._evaluate_evidence(yes_price, no_price, history, tz_edge, regime_info)
        if not evidence["tradable"]:
            return {
                "decision": "HOLD",
                "confidence": 0.0,
                "kelly_bet_fraction": 0.0,
                "reason": evidence["reason"],
                "market_regime": regime_info.get("regime"),
                "regime_shift_score": regime_info.get("regime_shift_score"),
                "risk_flags": evidence.get("risk_flags", []),
                "api_latency_ms": history.get("api_latency_ms"),
                "evidence_quality": history.get("evidence_quality", "unknown"),
                "data_source": history.get("data_source", "unknown"),
            }

        prompt = (
            f"Analyze this Polymarket predictive event. You are a high-frequency algorithmic bot.\n"
            f"Title: {event_title}\n"
            f"Bayesian Prior P(YES): {bayes_prior:.3f}\n"
            f"Timezone Arbitrage: {tz_note}\n"
            f"Recent Intl Headlines: {tz_headlines}\n"
            f"Historical Study: {study_context}\n"
            f"Current YES Price: ${yes_price:.3f}\n"
            f"Current NO Price: ${no_price:.3f}\n\n"
            f"**RULES & EDGE MATH**:\n"
            f"1. No FOMO. No emotions. Pure arithmetic differential logic.\n"
            f"2. Exploit timezone arbitrage — overseas events NOT yet priced by US traders.\n"
            f"3. Kelly Criterion: f* = (p*b - q) / b. Half-Kelly for safety.\n"
            f"4. Bayesian update: P(H|E) = P(E|H)·P(H) / P(E). Your prior is {bayes_prior:.3f}.\n"
            f"5. HOLD immediately if regime is unstable, macro risk is elevated, or latency is stale.\n"
            f"6. Never exceed live evidence confidence cap of {evidence['max_confidence']:.2f}.\n\n"
            f"Return JSON only: {{\"decision\": \"BUY_YES\" | \"BUY_NO\" | \"HOLD\", "
            f"\"confidence\": 0.0-1.0, \"reason\": \"Quantitative explanation\"}}"
        )

        # Cooldown if OpenClaw recently failed
        if (
            not self.openclaw_available
            and (time.time() - self._last_openclaw_attempt) < self._openclaw_cooldown_seconds
        ):
            return {
                "decision": "HOLD",
                "confidence": 0.0,
                "kelly_bet_fraction": 0.0,
                "reason": "OpenClaw cooldown active.",
            }

        try:
            url = f"{config.OPENCLAW_API_BASE.rstrip('/')}/chat/completions"
            headers = self._openclaw_headers()
            payload = {
                "model": "openclaw:main",
                "messages": [
                    {"role": "system", "content": "You are TradeBull quant engine. Reply with JSON only."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.1,
            }

            content = None
            attempts = 0
            backoff = 1
            while attempts < config.OPENCLAW_MAX_RETRIES:
                try:
                    resp = requests.post(url, headers=headers, json=payload, timeout=20)
                    if resp.status_code == 200:
                        data = resp.json()
                        content = data["choices"][0]["message"]["content"]
                        self.openclaw_available = True
                        break
                    logger.warning(
                        f"get_ai_decision: attempt {attempts + 1} status={resp.status_code}"
                    )
                except Exception as req_err:
                    logger.warning(f"get_ai_decision: attempt {attempts + 1} error: {req_err}")
                attempts += 1
                time.sleep(min(backoff, config.OPENCLAW_MAX_RETRY_BACKOFF))
                backoff *= 2

            if not content:
                self.openclaw_available = False
                self._last_openclaw_attempt = time.time()
                return {
                    "decision": "HOLD",
                    "confidence": 0.0,
                    "kelly_bet_fraction": 0.0,
                    "reason": "OpenClaw API unavailable or connection issue.",
                }

            try:
                # Strip markdown fences if present
                text = content.strip()
                if text.startswith("```"):
                    text = text.strip("`")
                    if text.lower().startswith("json"):
                        text = text[4:].strip()
                result = json.loads(text)
            except Exception as parse_err:
                logger.warning(f"OpenClaw response parsing failed: {parse_err}")
                print("OpenClaw gateway parsing error or response bad. Using math fallback.")
                return {
                    "decision": "HOLD",
                    "confidence": 0.0,
                    "kelly_bet_fraction": 0.0,
                    "reason": "OpenClaw API unavailable or parsing issue.",
                }

            # ── Mandatory Kelly sizing ──────────────────────────────
            p = max(0.0, min(1.0, float(result.get("confidence", 0.5))))
            decision = str(result.get("decision", "HOLD")).upper()
            fair_yes = evidence["fair_yes"]
            fair_no = 1.0 - fair_yes
            edge_yes = fair_yes - yes_price
            edge_no = fair_no - no_price

            if decision == "BUY_YES" and edge_yes < MIN_EDGE_GAP:
                return {
                    "decision": "HOLD",
                    "confidence": 0.0,
                    "kelly_bet_fraction": 0.0,
                    "reason": (
                        f"Rejected BUY_YES: estimated edge {edge_yes:.3f} "
                        f"is below minimum {MIN_EDGE_GAP:.2f}."
                    ),
                }
            if decision == "BUY_NO" and edge_no < MIN_EDGE_GAP:
                return {
                    "decision": "HOLD",
                    "confidence": 0.0,
                    "kelly_bet_fraction": 0.0,
                    "reason": (
                        f"Rejected BUY_NO: estimated edge {edge_no:.3f} "
                        f"is below minimum {MIN_EDGE_GAP:.2f}."
                    ),
                }

            if decision == "BUY_YES":
                p = min(p, evidence["max_confidence"], fair_yes)
            elif decision == "BUY_NO":
                p = min(p, evidence["max_confidence"], fair_no)
            else:
                p = min(p, evidence["max_confidence"])

            result["decision"] = decision
            result["confidence"] = round(p, 4)
            result["kelly_bet_fraction"] = kelly_fraction(p)
            result["evidence_quality"] = history.get("evidence_quality", "unknown")
            result["data_source"] = history.get("data_source", "unknown")
            result["market_regime"] = regime_info.get("regime")
            result["regime_shift_score"] = regime_info.get("regime_shift_score")
            result["api_latency_ms"] = history.get("api_latency_ms")
            result["risk_flags"] = evidence.get("risk_flags", [])

            market_id2 = description or event_title[:40]
            try:
                instrument = "POLY-YES"
                entry = yes_price
                stop = max(0.0001, entry - 0.04)
                target = min(0.99, entry + 0.12)
                if decision == "BUY_NO":
                    instrument = "POLY-NO"
                    entry = no_price
                    stop = max(0.0001, entry - 0.04)
                    target = min(0.99, entry + 0.12)
                result["position_plan"] = position_summary(
                    market_id=market_id2,
                    instrument=instrument,
                    entry=entry,
                    stop=stop,
                    target=target,
                    account_balance=config.ACCOUNT_EQUITY_ESTIMATE_USD,
                    account_risk_pct=config.MAX_TRADE_FRACTION_OF_EQUITY,
                    win_rate=p,
                    win_loss_ratio=1.5,
                    recent_prices=self._normalize_price_series(history) if history else [],
                )
            except Exception:
                pass

            # ── Lobstar safeguard: conversational state check ──────
            market_key = market_id2
            prev_decisions = self._decision_history.get(market_key, [])
            if prev_decisions:
                last = prev_decisions[-1]
                if (
                    last["decision"] != decision
                    and decision in ("BUY_YES", "BUY_NO")
                    and last["decision"] in ("BUY_YES", "BUY_NO")
                ):
                    logger.warning(
                        f"Conversational state conflict on '{market_key[:30]}': "
                        f"prev={last['decision']} (conf={last['confidence']:.2f}), "
                        f"now={decision} (conf={p:.2f}). Forcing HOLD."
                    )
                    return {
                        "decision": "HOLD",
                        "confidence": 0.0,
                        "kelly_bet_fraction": 0.0,
                        "reason": (
                            f"Contradictory signal detected: was {last['decision']}, "
                            f"now {decision}. Forcing HOLD to avoid Lobstar-class state failure."
                        ),
                        "market_regime": regime_info.get("regime"),
                    }

            if market_key not in self._decision_history:
                self._decision_history[market_key] = []
            self._decision_history[market_key].append(
                {
                    "decision": decision,
                    "confidence": p,
                    "timestamp": time.time(),
                }
            )
            self._decision_history[market_key] = self._decision_history[market_key][-10:]

            self.belief_tracker.update(market_id2, p)
            return result

        except Exception as e:
            print(f"[!] OpenClaw Unreachable: {e}")
            self.openclaw_available = False
            self._last_openclaw_attempt = time.time()
            return {
                "decision": "HOLD",
                "confidence": 0.0,
                "kelly_bet_fraction": 0.0,
                "reason": "Wait for OpenClaw connection locally.",
            }

    def fetch_active_markets(self, limit: int = 15) -> List[Dict[str, Any]]:
        """Fetch active trading events from Polymarket Gamma API with high resilience."""
        try:
            params = {"active": "true", "limit": limit, "closed": "false"}
            # Increased timeout for the 7-day study session stability
            response = requests.get(self.api_url, params=params, timeout=20)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"[DEBUG] Fetch failed: {e}")
            return []

    def analyze_market_gap(self, event: Dict[str, Any]):
        """Integrates the 7-day chart study into the decision process."""
        markets = event.get("markets", [])
        if not markets:
            return {"decision": "AVOID", "reason": "No markets attached to event."}, {}
            
        market = markets[0]
        token_id = market.get("id")
        outcome_prices = market.get("outcomePrices", [])
        
        if len(outcome_prices) < 2:
            return {"decision": "AVOID", "reason": "Missing YES/NO outcome prices."}, {}
            
        try:
            # Step 1: Study the last 7 days of the chart
            print(f"   [*] Studying 7-day chart for '{event.get('title')[:30]}...'")
            history = self.data_engine.fetch_historical_prices(token_id)
            
            # Step 2: Combine study with current live data
            if isinstance(outcome_prices, str):
                import json
                outcome_prices = json.loads(outcome_prices)
                
            yes_price = float(outcome_prices[0])
            no_price = float(outcome_prices[1])
            title = event.get("title", "")
            
            # Step 3: Get the AI's final study-based decision
            analysis = self.get_ai_decision(title, yes_price, no_price, history=history)
            
            # If AI reports quota or errors, FORCE the 7D Study Fallback
            analysis_reason = analysis.get("reason", "").lower()
            if "quota" in analysis_reason or (
                analysis.get("confidence") == 0
                and any(flag in analysis_reason for flag in ["openclaw", "api unavailable", "connection", "cooldown"])
            ):
                raise Exception("AI Offline (Quota)")
                
            analysis["market_id"] = token_id
            analysis["yes_price"] = yes_price
            analysis["no_price"] = no_price
            analysis["entry_price"] = yes_price if analysis.get("decision") == "BUY_YES" else no_price
            analysis.update(self._extract_token_ids(market))
            return analysis, history
        except Exception as e:
            print(f"   [BRAIN ERROR] Analysis crashed for {event.get('title')[:20]}: {e}")
            study = self.data_engine.fetch_historical_prices(token_id)
            return {
                "decision": "HOLD",
                "confidence": 0.0,
                "kelly_bet_fraction": 0.0,
                "reason": "Analysis fallback engaged. No trade placed without verifiable live edge.",
                "evidence_quality": study.get("evidence_quality", "unknown"),
                "data_source": study.get("data_source", "unknown"),
                "api_latency_ms": study.get("api_latency_ms"),
                "market_regime": "unknown",
                "regime_shift_score": 1.0,
                "risk_flags": [study.get("fallback_reason") or "analysis fallback"],
            }, study

    def scan_and_decide(self):
        print("\n=== TRADING BOT: SCANNING MARKETS ===")
        events = self.fetch_active_markets()
        
        if not events:
            print("[WARN] No markets retrieved from API. (Check network or API endpoint)")
            return

        print(f"[INFO] Fetches {len(events)} active events from Polymarket. Analyzing...")
        
        for event in events:
            title = event.get("title", "Unknown Event")
            print(f"[*] Analyzing: {title[:50]}...")
            
            analysis, _history = self.analyze_market_gap(event)
            decision = analysis.get("decision", "AVOID")
            
            if decision in ["BUY_YES", "BUY_NO"]:
                print(f"   -> [SIGNAL: {decision}] Gap detected! Executing...")
            elif decision == "HOLD":
                print(f"   -> [SIGNAL: HOLD] Prices stable. Monitoring.")
            else:
                print(f"   -> [AVOID] Market skipped (No clear gap).")
