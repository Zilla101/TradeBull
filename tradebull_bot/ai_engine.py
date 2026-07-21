"""
Google GenAI (Gemini) engine for TradeBull.

Replaces OpenClaw / OpenAI. Quant path still works if no key is set.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, Optional

from config import config

try:
    from google import genai
    from google.genai import types

    _GENAI_OK = True
except ImportError:
    genai = None  # type: ignore
    types = None  # type: ignore
    _GENAI_OK = False


class AIEngine:
    """Thin Gemini client: JSON decisions + free-text helpers."""

    def __init__(self):
        self.client = None
        self.model = config.GEMINI_MODEL
        self.enabled = False
        # Free tier is tight (~5 RPM on flash) — pace calls in the scan loop
        self._min_interval_s = float(getattr(config, "GEMINI_MIN_INTERVAL_S", 13.0) or 13.0)
        self._last_call_ts = 0.0

        if not _GENAI_OK:
            print("[AI] google-genai not installed — pip install google-genai")
            return

        api_key = config.GEMINI_API_KEY or config.GOOGLE_API_KEY
        if not api_key:
            print("[AI] No GEMINI_API_KEY / GOOGLE_API_KEY — quant-only mode")
            return

        try:
            self.client = genai.Client(api_key=api_key)
            self.enabled = True
            print(
                f"[AI] Google GenAI ready | model={self.model} "
                f"| min_interval={self._min_interval_s:.0f}s"
            )
        except Exception as e:
            print(f"[AI] Client init failed: {e}")
            self.client = None
            self.enabled = False

    def is_ready(self) -> bool:
        return bool(self.enabled and self.client)

    def _pace(self) -> None:
        """Simple client-side rate limit for free-tier RPM."""
        if self._min_interval_s <= 0:
            return
        elapsed = time.time() - self._last_call_ts
        wait = self._min_interval_s - elapsed
        if wait > 0:
            time.sleep(wait)

    def _call_generate(self, *, contents: str, config_obj: Any, retries: int = 2):
        """Call Gemini with pacing + one retry on 429."""
        last_err = None
        for attempt in range(retries + 1):
            self._pace()
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=config_obj,
                )
                self._last_call_ts = time.time()
                return response
            except Exception as e:
                last_err = e
                self._last_call_ts = time.time()
                msg = str(e)
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    # Parse retry delay if present, else wait interval
                    delay = self._min_interval_s + 5
                    m = re.search(r"retry in ([0-9.]+)s", msg, re.I)
                    if m:
                        delay = max(delay, float(m.group(1)) + 1.0)
                    if attempt < retries:
                        print(f"[AI] Rate limited — sleeping {delay:.0f}s…")
                        time.sleep(delay)
                        continue
                raise
        if last_err:
            raise last_err
        return None

    def generate_text(
        self,
        prompt: str,
        *,
        system: Optional[str] = None,
        max_tokens: int = 256,
        temperature: float = 0.0,
        json_mode: bool = False,
    ) -> Optional[str]:
        """Generate text. Returns None on any failure (never raises to callers)."""
        if not self.is_ready():
            return None
        try:
            cfg_kwargs: Dict[str, Any] = {
                "temperature": temperature,
                "max_output_tokens": max_tokens,
            }
            if system:
                cfg_kwargs["system_instruction"] = system
            if json_mode:
                cfg_kwargs["response_mime_type"] = "application/json"

            response = self._call_generate(
                contents=prompt,
                config_obj=types.GenerateContentConfig(**cfg_kwargs),
            )
            text = getattr(response, "text", None)
            if text is None and getattr(response, "candidates", None):
                try:
                    parts = response.candidates[0].content.parts
                    text = "".join(getattr(p, "text", "") or "" for p in parts)
                except Exception:
                    text = None
            if not text:
                return None
            return text.strip()
        except Exception as e:
            print(f"[AI] generate_text failed: {e}")
            return None

    def generate_json(
        self,
        prompt: str,
        *,
        system: Optional[str] = None,
        max_tokens: int = 200,
        temperature: float = 0.0,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Ask for JSON and parse it. Returns None if unusable."""
        if not self.is_ready():
            return None
        try:
            cfg_kwargs: Dict[str, Any] = {
                "temperature": temperature,
                "max_output_tokens": max_tokens,
                "response_mime_type": "application/json",
            }
            if system:
                cfg_kwargs["system_instruction"] = system
            if schema is not None:
                cfg_kwargs["response_json_schema"] = schema

            response = self._call_generate(
                contents=prompt,
                config_obj=types.GenerateContentConfig(**cfg_kwargs),
            )
            text = getattr(response, "text", None)
            if not text and getattr(response, "candidates", None):
                try:
                    parts = response.candidates[0].content.parts
                    text = "".join(getattr(p, "text", "") or "" for p in parts)
                except Exception:
                    text = None
            if text:
                parsed = _parse_json_object(text)
                if parsed is not None:
                    return parsed
        except Exception as e:
            print(f"[AI] generate_json primary failed: {e}")

        # Fallback: json mime without schema (one extra call only)
        text = self.generate_text(
            prompt + "\n\nRespond with a single JSON object only. No nulls. No markdown.",
            system=system,
            max_tokens=max_tokens,
            temperature=temperature,
            json_mode=True,
        )
        if not text:
            return None
        return _parse_json_object(text)

    def market_decision(
        self,
        event_title: str,
        yes_price: float,
        no_price: float,
        history: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Trade decision enrichment for a Polymarket event."""
        history = history or {}
        study = (
            f"Trend={history.get('trend')} Vol24h={history.get('volume_24h', 0)} "
            f"Macro={history.get('macro_risk', 0)} OI={history.get('open_interest', 0)}"
        )
        prompt = (
            f"Polymarket event: {event_title}\n"
            f"YES price: {yes_price:.4f}\n"
            f"NO price: {no_price:.4f}\n"
            f"Quantitative study: {study}\n\n"
            "You are a prediction-market quant. Quality over quantity.\n"
            "Prefer outcomes priced under $0.35 when edge is clear.\n"
            "HOLD if edge is unclear or market looks resolved/dust.\n"
            "Fill every field with real numbers (never null)."
        )
        system = (
            "You are TradeBull's Gemini quant layer. "
            "Never invent prices. Be conservative. "
            "decision must be BUY_YES, BUY_NO, or HOLD. "
            "confidence and estimated_p must be numbers between 0 and 1."
        )
        # Keep schema simple (enums can break some free-tier model responses)
        schema = {
            "type": "object",
            "properties": {
                "decision": {"type": "string"},
                "confidence": {"type": "number"},
                "estimated_p": {"type": "number"},
                "reason": {"type": "string"},
            },
            "required": ["decision", "confidence", "estimated_p", "reason"],
        }
        data = self.generate_json(
            prompt,
            system=system,
            max_tokens=220,
            temperature=0.0,
            schema=schema,
        )
        if not data or "decision" not in data:
            return None
        decision = str(data.get("decision", "HOLD")).upper().strip()
        if decision not in ("BUY_YES", "BUY_NO", "HOLD"):
            if "YES" in decision:
                decision = "BUY_YES"
            elif "NO" in decision:
                decision = "BUY_NO"
            else:
                decision = "HOLD"
        conf = _as_float(data.get("confidence"), 0.5)
        est_p = _as_float(data.get("estimated_p"), conf)
        conf = max(0.0, min(conf, 1.0))
        est_p = max(0.0, min(est_p, 1.0))
        reason = data.get("reason") or "Gemini decision"
        if reason is None:
            reason = "Gemini decision"
        return {
            "decision": decision,
            "confidence": conf,
            "estimated_p": est_p,
            "reason": str(reason)[:300],
            "source": "gemini",
        }

    def sentiment(self, market_data: Dict[str, Any]) -> str:
        """Return buy | sell | neutral."""
        text = self.generate_text(
            "Analyze this Polymarket snapshot and reply with exactly one word: "
            f"buy, sell, or neutral.\n\n{json.dumps(market_data)[:2000]}",
            max_tokens=16,
            temperature=0.0,
        )
        if not text:
            return "neutral"
        low = text.lower()
        if "buy" in low:
            return "buy"
        if "sell" in low:
            return "sell"
        return "neutral"

    def ping(self) -> bool:
        """Health check for verify_bot."""
        text = self.generate_text("Reply with exactly: pong", max_tokens=8, temperature=0.0)
        return bool(text and "pong" in text.lower())


def _as_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _parse_json_object(text: str) -> Optional[Dict[str, Any]]:
    text = text.strip()
    # Strip markdown fences if present
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None


# Shared singleton (lazy via first import use)
_engine: Optional[AIEngine] = None


def get_ai_engine() -> AIEngine:
    global _engine
    if _engine is None:
        _engine = AIEngine()
    return _engine
