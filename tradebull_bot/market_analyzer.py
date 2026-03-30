import requests
import json
from openai import OpenAI
from config import config
from typing import List, Dict, Any

class MarketAnalyzer:
    def __init__(self):
        # Polymarket Gamma API for public market data
        self.api_url = "https://gamma-api.polymarket.com/events"
        self.ai_client = OpenAI(api_key=config.OPENAI_API_KEY) if config.OPENAI_API_KEY else None
    
    def fetch_active_markets(self, limit: int = 15) -> List[Dict[str, Any]]:
        """Fetch active trading events from Polymarket."""
        try:
            params = {
                "active": "true",
                "closed": "false",
                "limit": limit
            }
            response = requests.get(self.api_url, params=params, timeout=10)
            response.raise_for_status()
            
            # The gamma API returns a list of events
            return response.json()
        except Exception as e:
            print(f"[ERROR] Failed to fetch markets: {e}")
            return []

    def get_ai_decision(self, event_title: str, yes_price: float, no_price: float, description: str = "") -> Dict[str, Any]:
        """Sends market data to GPT-4o to make a trading decision with reasoning."""
        if not self.ai_client:
            # Fallback heuristic
            total = yes_price + no_price
            gap = 1.0 - total
            if gap > 0.02: 
                return {"decision": "BUY_YES" if yes_price > no_price else "BUY_NO", "confidence": 0.6, "reason": "Arbitrage gap detected (no AI available)"}
            return {"decision": "HOLD", "confidence": 1.0, "reason": "Prices stable"}

        try:
            prompt = (
                f"Analyze this Polymarket predictive event:\n"
                f"Title: {event_title}\n"
                f"Description: {description[:200]}\n"
                f"YES Price: ${yes_price:.3f}\n"
                f"NO Price: ${no_price:.3f}\n\n"
                f"TASK: Decide if there is a significant mispricing or arbitrage opportunity.\n"
                f"Return JSON: {{\"decision\": \"BUY_YES\" | \"BUY_NO\" | \"HOLD\" | \"AVOID\", \"confidence\": 0.0-1.0, \"reason\": \"string\"}}"
            )
            
            response = self.ai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are a quant trading bot specializing in predictive markets. Focus on arbitrage (YES+NO != 1) and sentiment gaps."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                max_tokens=150,
                temperature=0.1
            )
            data = json.loads(response.choices[0].message.content)
            return {
                "decision": data.get("decision", "HOLD").upper(),
                "confidence": float(data.get("confidence", 0)),
                "reason": data.get("reason", "N/A")
            }
        except Exception as e:
            print(f"[ERROR] AI Analysis failed: {e}")
            return {"decision": "AVOID", "confidence": 0, "reason": str(e)}

    def analyze_market_gap(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Prepares orderbook data and routes it to the AI."""
        markets = event.get("markets", [])
        if not markets:
            return {"decision": "AVOID"}
            
        market = markets[0]
        outcome_prices = market.get("outcomePrices")
        clob_token_ids = market.get("clobTokenIds") # Usually [YES_ID, NO_ID]
        
        if not outcome_prices or len(outcome_prices) < 2 or not clob_token_ids:
            return {"decision": "AVOID"}
            
        try:
            yes_price = float(outcome_prices[0])
            no_price = float(outcome_prices[1])
            title = event.get("title", "")
            description = event.get("description", "")
            
            analysis = self.get_ai_decision(title, yes_price, no_price, description)
            
            # Attach token metadata for the executor
            analysis["yes_token_id"] = clob_token_ids[0]
            analysis["no_token_id"] = clob_token_ids[1]
            analysis["market_id"] = market.get("id")
            
            return analysis
            
        except (ValueError, TypeError, IndexError):
            return {"decision": "AVOID"}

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
