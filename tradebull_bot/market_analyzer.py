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

    def get_ai_decision(self, event_title: str, yes_price: float, no_price: float) -> str:
        """Sends market data to GPT-4o to make a trading decision."""
        if not self.ai_client:
            # Fallback heuristic if no API key is provided
            total = yes_price + no_price
            if total < 0.95: return "BUY_YES" if yes_price > no_price else "BUY_NO"
            return "HOLD"

        try:
            prompt = f"Analyze Polymarket betting event: '{event_title}'. Current prices: YES({yes_price}), NO({no_price}). Decide the best action out of [BUY_YES, BUY_NO, HOLD, AVOID]. Return ONLY the action word."
            response = self.ai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are a quantitative crypto trading bot designed to find arbitrage and sentiment gaps in predictive markets."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=10,
                temperature=0.2
            )
            decision = response.choices[0].message.content.strip().upper()
            if decision in ["BUY_YES", "BUY_NO", "HOLD", "AVOID"]:
                return decision
            return "HOLD"
        except Exception as e:
            # Fallback
            return "AVOID"

    def analyze_market_gap(self, event: Dict[str, Any]) -> str:
        """Prepares orderbook data and routes it to the AI."""
        markets = event.get("markets", [])
        if not markets:
            return "AVOID"
            
        market = markets[0]
        outcome_prices = market.get("outcomePrices")
        if not outcome_prices or len(outcome_prices) < 2:
            return "AVOID"
            
        try:
            yes_price = float(outcome_prices[0])
            no_price = float(outcome_prices[1])
            title = event.get("title", "")
            
            return self.get_ai_decision(title, yes_price, no_price)
            
        except (ValueError, TypeError):
            return "AVOID"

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
