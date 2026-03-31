import requests
import json
from openai import OpenAI
from config import config
from typing import List, Dict, Any
from data_engine import DataEngine
from bayesian_tracker import BayesianBeliefTracker
from timezone_scanner import TimezoneScanner


def kelly_fraction(p: float, b: float = 1.0) -> float:
    """Half-Kelly position sizing: f* = 0.5 * (p*b - (1-p)) / b

    Args:
        p: estimated win probability (0.0 – 1.0)
        b: net odds received on the bet (default 1.0 for 1:1 prediction markets)
    Returns:
        Fraction of bankroll to risk (0.0 – 0.5 hard cap)
    """
    if p <= 0 or b <= 0:
        return 0.0
    q = 1.0 - p
    raw = (p * b - q) / b
    half_kelly = raw * 0.5          # conservative half-Kelly
    return max(0.0, min(half_kelly, 0.5))  # never risk > 50% on a single trade

class MarketAnalyzer:
    def __init__(self):
        # Polymarket Gamma API for public market data
        self.api_url = "https://gamma-api.polymarket.com/events"
        # Study Preference: Use Cloud AI directly to ensure 100% session stability
        self.ai_client = OpenAI(
            api_key=config.OPENAI_API_KEY if config.OPENAI_API_KEY else "local-token",
            base_url=None, # Direct cloud connection for the market study
            default_headers={
                "x-openclaw-device": "829dde79a47900e1f64510195d069c159ca4601dafcab8c15d5265319492429b",
                "x-openclaw-role": "operator"
            }
        ) if config.OPENAI_API_KEY else None
        
        # Sprint 2 modules
        self.data_engine   = DataEngine()
        self.belief_tracker = BayesianBeliefTracker()
        self.tz_scanner     = TimezoneScanner(cache_minutes=5)
    
    def analyze_market_conditions(self, market_data: Dict[str, Any]) -> str:
        """Analyze market data using the AI engine (OpenAI or OpenClaw)"""
        if not self.ai_client:
            return "neutral"
            
        prompt = f"Analyze this Polymarket data and return 'buy', 'sell', or 'neutral': {json.dumps(market_data)}"
        model_name = "openclaw:main" if config.OPENCLAW_API_BASE else "gpt-4o-mini"
        
        try:
            response = self.ai_client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=50
            )
            return response.choices[0].message.content.strip().lower()
        except Exception as e:
            if "forbidden" in str(e).lower() or "scope" in str(e).lower():
                # Fallback to direct bridge
                import requests
                url = f"{config.OPENCLAW_API_BASE}/chat/completions" if config.OPENCLAW_API_BASE else "https://api.openai.com/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {config.OPENCLAW_GATEWAY_TOKEN}",
                    "Content-Type": "application/json",
                    "x-openclaw-device": "829dde79a47900e1f64510195d069c159ca4601dafcab8c15d5265319492429b",
                    "x-openclaw-role": "operator"
                }
                payload = {
                    "model": model_name,
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 50
                }
                try:
                    resp = requests.post(url, headers=headers, json=payload, timeout=15)
                    if resp.status_code == 200:
                        data = resp.json()
                        return data['choices'][0]['message']['content'].strip().lower()
                except:
                    pass
            print(f"Error in AI analysis: {e}")
            return "neutral"

    def get_ai_decision(self, event_title: str, yes_price: float, no_price: float, description: str = "", history: Dict[str, Any] = None) -> Dict[str, Any]:
        """Sends market data to the OpenClaw Engine incorporating strict quantitative and algorithmic guardrails."""
        
        # Core Rule: Hard Arbitrage Spreads
        # Wait until YES + NO falls below $0.99 for a flash entry spread
        spread_total = yes_price + no_price
        if spread_total < 0.99:
            kelly = kelly_fraction(0.99)
            return {
                "decision": "BUY_YES",
                "confidence": 0.99,
                "kelly_bet_fraction": kelly,
                "reason": f"ARBITRAGE: Spread GAP (YES+NO = {spread_total:.3f}). Kelly={kelly:.2%}. Flash entry."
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
            study_context = (
                f"Trend: {history.get('trend')} | "
                f"Vol 24h: ${history.get('volume_24h', 0):,.0f} | "
                f"OI: ${history.get('open_interest', 0):,.0f} | "
                f"Macro Risk: {history.get('macro_risk', 0):.0%} | "
                f"7D Series: {history.get('history_7d', [])}"
            )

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
            f"5. Target ≥85%% confidence. HOLD if edge is unclear.\n\n"
            f"Return JSON only: {{\"decision\": \"BUY_YES\" | \"BUY_NO\" | \"HOLD\", "
            f"\"confidence\": 0.0-1.0, \"reason\": \"Quantitative explanation\"}}"
        )
        
        try:
            import requests # ensure available
            url = f"{config.OPENCLAW_API_BASE}/chat/completions"
            headers = {
                "Authorization": f"Bearer {config.OPENCLAW_GATEWAY_TOKEN}",
                "Content-Type": "application/json",
                "x-openclaw-device": "829dde79a47900e1f64510195d069c159ca4601dafcab8c15d5265319492429b",
                "x-openclaw-role": "operator"
            }
            payload = {
                "model": "openclaw:main",
                "messages": [
                    {"role": "system", "content": "You are a quant trader that never panics. You calculate pure differential logic and identify false breakouts to open opposite positions."},
                    {"role": "user", "content": prompt}
                ],
                "response_format": {"type": "json_object"},
                "max_tokens": 150,
                "temperature": 0.0
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=20)
            if resp.status_code == 200:
                data = resp.json()
                result_str = data['choices'][0]['message']['content'].strip()
                import json
                
                # Try parsing the JSON
                try:
                    result = json.loads(result_str)
                    # ── Mandatory Kelly sizing ──────────────────────────────
                    p = float(result.get("confidence", 0.5))
                    result["kelly_bet_fraction"] = kelly_fraction(p)
                    # ── Bayesian update ────────────────────────────────────
                    market_id2 = description or event_title[:40]
                    self.belief_tracker.update(market_id2, p)
                    return result
                except:
                    pass
            
            # Fallback for connection issues or parsing issues while testing
            print(f"OpenClaw gateway parsing error or response bad. Using math fallback.")
            return {"decision": "HOLD", "confidence": 0.0, "reason": "OpenClaw API unavailable or parsing issue."}

        except Exception as e:
            # Revert to math strict fallback so the bot doesn't crash if OpenClaw isn't running
            print(f"[!] OpenClaw Unreachable: {e}")
            return {"decision": "HOLD", "confidence": 0.0, "reason": "Wait for OpenClaw connection locally."}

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

    def analyze_market_gap(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Integrates the 7-day chart study into the decision process."""
        markets = event.get("markets", [])
        if not markets: return {"decision": "AVOID"}
            
        market = markets[0]
        token_id = market.get("id")
        outcome_prices = market.get("outcomePrices", [])
        
        if len(outcome_prices) < 2: return {"decision": "AVOID"}
            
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
            if analysis.get("confidence") == 0 or "quota" in analysis.get("reason", "").lower():
                raise Exception("AI Offline (Quota)")
                
            analysis["market_id"] = token_id
            return analysis, history
        except Exception as e:
            print(f"   [BRAIN ERROR] Analysis crashed for {event.get('title')[:20]}: {e}")
            # Final Fallback: Study-based Momentum Trade
            study = self.data_engine.fetch_historical_prices(token_id)
            if study.get("trend") == "Bullish":
                kf = kelly_fraction(0.88)
                return {"decision": "BUY_YES", "confidence": 0.88,
                        "kelly_bet_fraction": kf,
                        "reason": f"FALLBACK: Bullish 7D Trend. Kelly={kf:.2%}."}, study
            return {"decision": "AVOID", "kelly_bet_fraction": 0.0}, {}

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
            
            decision = self.analyze_market_gap(event)
            
            if decision in ["BUY_YES", "BUY_NO"]:
                print(f"   -> [SIGNAL: {decision}] Gap detected! Executing...")
            elif decision == "HOLD":
                print(f"   -> [SIGNAL: HOLD] Prices stable. Monitoring.")
            else:
                print(f"   -> [AVOID] Market skipped (No clear gap).")
