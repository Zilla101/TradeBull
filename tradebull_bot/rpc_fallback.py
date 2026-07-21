"""
Multi-Node Fallback Routing for TradeBull Bot.

Implements high-availability routing across multiple RPC/API endpoints (Alchemy, QuickNode, local, public fallbacks).
Dynamically selects the lowest latency endpoint in real-time for hot-path calls.

Sourced from Google Keep notes: "Multi-Node Fallback Routing" section.
"""

import time
import requests
from typing import List, Dict, Optional, Callable
from config import config
import random

class Endpoint:
    def __init__(self, url: str, name: str = ""):
        self.url = url
        self.name = name or url
        self.latency_ms: float = float('inf')
        self.last_checked: float = 0
        self.failures: int = 0

    def __repr__(self):
        return f"Endpoint({self.name}, latency={self.latency_ms:.1f}ms)"

class MultiNodeFallback:
    """
    Manages multiple endpoints with latency-based routing and fallback.
    Use for Web3 RPC and also adaptable for CLOB/Gamma API calls.
    """

    def __init__(self, endpoints: Optional[List[str]] = None, check_interval: int = 30):
        if endpoints is None:
            endpoints = config.RPC_ENDPOINTS or ["https://polygon-rpc.com"]
        
        self.endpoints: List[Endpoint] = [Endpoint(url) for url in endpoints]
        self.check_interval = check_interval
        self.current_index = 0
        self._last_global_check = 0

    def _measure_latency(self, endpoint: Endpoint, test_func: Optional[Callable] = None) -> float:
        """Measure latency by pinging or custom test."""
        start = time.time()
        try:
            if test_func:
                test_func(endpoint.url)
            else:
                # Default: simple HEAD or GET for API health
                requests.get(endpoint.url.rstrip('/') + '/health' if 'rpc' not in endpoint.url.lower() else endpoint.url, timeout=2)
            latency = (time.time() - start) * 1000
            endpoint.latency_ms = latency
            endpoint.failures = 0
            return latency
        except Exception as e:
            endpoint.failures += 1
            endpoint.latency_ms = float('inf')
            print(f"[RPC] Endpoint {endpoint.name} failed: {e}")
            return float('inf')

    def refresh_latencies(self):
        """Refresh all endpoints. Call periodically."""
        now = time.time()
        if now - self._last_global_check < self.check_interval:
            return

        print("[RPC] Refreshing endpoint latencies...")
        for ep in self.endpoints:
            self._measure_latency(ep)
        self._last_global_check = now

        # Sort by latency
        self.endpoints.sort(key=lambda e: e.latency_ms)

    def get_best_endpoint(self, force_refresh: bool = False) -> Endpoint:
        """Get the current best (lowest latency) endpoint."""
        if force_refresh or time.time() - self._last_global_check > self.check_interval:
            self.refresh_latencies()

        # Filter healthy ones
        healthy = [e for e in self.endpoints if e.failures < 3 and e.latency_ms < float('inf')]
        if not healthy:
            # Fallback to first even if bad
            return self.endpoints[0] if self.endpoints else Endpoint("https://polygon-rpc.com")

        return healthy[0]  # Already sorted

    def get_provider_url(self) -> str:
        """Convenience for Web3 or requests."""
        return self.get_best_endpoint().url

    def execute_with_fallback(self, func: Callable, *args, max_retries: int = 2, **kwargs):
        """
        Execute a function (e.g. web3 call or request) with automatic fallback to next best endpoint.
        """
        last_error = None
        for attempt in range(max_retries + 1):
            endpoint = self.get_best_endpoint(force_refresh=(attempt > 0))
            try:
                # Pass endpoint if the func supports it, else use global
                result = func(endpoint.url, *args, **kwargs)
                return result
            except Exception as e:
                print(f"[RPC] Attempt {attempt+1} failed on {endpoint.name}: {e}")
                endpoint.failures += 1
                last_error = e
                # Force reselect
                self.refresh_latencies()

        raise Exception(f"All RPC endpoints failed. Last error: {last_error}")

# Global instance — lazy: no network on import (avoids slow bot startup)
class _LazyRPC:
    def __init__(self):
        self._inner = None

    def _ensure(self):
        if self._inner is None:
            self._inner = MultiNodeFallback()
        return self._inner

    def get_provider_url(self) -> str:
        return self._ensure().get_provider_url()

    def get_best_endpoint(self, force_refresh: bool = False):
        return self._ensure().get_best_endpoint(force_refresh=force_refresh)

    def execute_with_fallback(self, func, *args, **kwargs):
        return self._ensure().execute_with_fallback(func, *args, **kwargs)

    def refresh_latencies(self):
        return self._ensure().refresh_latencies()


rpc_manager = _LazyRPC()

# Example usage for Web3:
# from web3 import Web3
# w3 = Web3(Web3.HTTPProvider(rpc_manager.get_provider_url()))

# For custom calls with fallback:
# def my_call(url, ...):
#     return requests.get(f"{url}/custom", ...)
# result = rpc_manager.execute_with_fallback(my_call, param1=...)