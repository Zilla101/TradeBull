"""
TradeBull AI layer — Quant Brain

This is the bot's "AI": it always runs after pure math, reviews the trade,
can veto/downsize, and produces the operator thesis.

No OpenClaw. Optional Gemini is a secondary advisor only (hybrid mode).

AI modes (config.AI_MODE):
  brain   — local Quant Brain only (default, always on)
  hybrid  — brain + Gemini second opinion when key/quota allow
  off     — narrative only, no veto (math alone)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from config import config


def _pct(x: float) -> str:
    return f"{float(x) * 100:.1f}%"


def _f(x: Any, default: float = 0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


class QuantBrain:
    """Decision AI that sits on top of QuantEngine outputs."""

    def __init__(self):
        self.mode = str(getattr(config, "AI_MODE", "brain") or "brain").lower()
        print(f"[Brain] AI layer active | mode={self.mode}")

    # ── public API ───────────────────────────────────────────────────────────

    def review(
        self,
        *,
        title: str,
        yes_price: float,
        no_price: float,
        history: Optional[Dict[str, Any]] = None,
        quant: Optional[Dict[str, Any]] = None,
        book: Optional[Dict[str, Any]] = None,
        external: Optional[Dict[str, Any]] = None,
        gemini_opinion: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Review a quant decision. Returns merged decision dict fields + AI brief.

        May:
          - keep decision
          - veto → HOLD
          - cut kelly (downsize)
          - boost confidence when high-quality
        """
        history = history or {}
        quant = dict(quant or {})
        book = book or {}
        external = external or {}

        decision = str(quant.get("decision") or "HOLD")
        p = _f(quant.get("estimated_p"))
        edge = _f(quant.get("edge"))
        kelly = _f(quant.get("kelly_bet_fraction"))
        conf = _f(quant.get("confidence"), 0.5)
        bucket = str(quant.get("accuracy_bucket") or "")
        vol = _f(history.get("volume_24h"))
        trend = str(history.get("trend") or "—")
        spread_pair = yes_price + no_price

        risks: List[str] = []
        actions: List[str] = []
        veto = False
        kelly_mult = 1.0
        conf_adj = 0.0

        # ── Risk rules (AI risk officer) ─────────────────────────────────────
        if vol > 0 and vol < 8_000 and decision in ("BUY_YES", "BUY_NO", "ARB_BOTH"):
            risks.append("Thin volume")
            kelly_mult *= 0.6
            actions.append("downsize 40% for thin volume")

        if book.get("spread") is not None:
            sp = _f(book.get("spread"))
            if sp > 0.04 and decision != "HOLD":
                risks.append(f"Wide spread {sp:.3f}")
                veto = True
                actions.append("VETO wide book spread")

        if book.get("ask_depth_usd") is not None:
            depth = _f(book.get("ask_depth_usd"))
            if depth > 0 and depth < 25 and decision in ("BUY_YES", "BUY_NO"):
                risks.append(f"Shallow ask depth ${depth:.0f}")
                kelly_mult *= 0.5
                actions.append("halve size for shallow book")

        # Near-resolution dust favorites: bad R:R
        entry = _f(quant.get("entry_price"), max(yes_price, no_price))
        if decision in ("BUY_YES", "BUY_NO") and entry >= 0.96:
            risks.append("Entry ≥0.96 — terrible payoff asymmetry")
            veto = True
            actions.append("VETO near-certain priced entry (bad R:R)")

        if decision in ("BUY_YES", "BUY_NO") and bucket not in (
            "arb",
            "p90",
            "p90_favorite",
            "p85",
        ):
            if getattr(config, "PRECISION_MODE", True):
                risks.append(f"Bucket {bucket} fails precision AI gate")
                veto = True
                actions.append("VETO non-precision bucket")

        # Trend fight: directional against strong series
        if decision == "BUY_YES" and trend == "Bearish" and edge < 0.04:
            risks.append("Fighting bearish trend without fat edge")
            kelly_mult *= 0.7
            actions.append("downsize vs bearish tape")
        if decision == "BUY_NO" and trend == "Bullish" and edge < 0.04:
            # BUY_NO is long NO; bullish YES trend hurts NO
            risks.append("YES trend bullish while buying NO")
            kelly_mult *= 0.75

        # External odds agreement boost / conflict
        if external.get("p_yes_external") is not None:
            ext = _f(external.get("p_yes_external"))
            if decision == "BUY_YES":
                if ext >= yes_price + 0.03:
                    conf_adj += 0.05
                    actions.append("sportsbook agrees with YES long")
                elif ext <= yes_price - 0.05:
                    risks.append("Sportsbooks lean against YES")
                    kelly_mult *= 0.65
            if decision == "BUY_NO":
                # external p_yes low → favors NO
                if ext <= 1.0 - no_price + 0.02:
                    conf_adj += 0.04
                    actions.append("sportsbook supports NO side")

        # Gemini second opinion (optional)
        if gemini_opinion and self.mode in ("hybrid", "gemini"):
            g_dec = str(gemini_opinion.get("decision") or "HOLD")
            g_conf = _f(gemini_opinion.get("confidence"), 0.5)
            g_reason = str(gemini_opinion.get("reason") or "")[:160]
            if decision in ("BUY_YES", "BUY_NO"):
                if g_dec == decision and g_conf >= 0.55:
                    conf_adj += 0.06
                    actions.append(f"Gemini agrees ({g_conf:.0%})")
                elif g_dec == "HOLD" and g_conf >= 0.65:
                    risks.append(f"Gemini cautions: {g_reason}")
                    kelly_mult *= 0.5
                    actions.append("Gemini caution → half size")
                elif g_dec in ("BUY_YES", "BUY_NO") and g_dec != decision:
                    risks.append(f"Gemini disagrees ({g_dec})")
                    # do not auto-flip; veto if precision
                    if getattr(config, "PRECISION_MODE", True):
                        veto = True
                        actions.append("VETO Gemini disagreement under precision")

        # Grade
        grade = self._grade(decision, bucket, edge, risks, veto)

        # Apply AI mutations
        out = dict(quant)
        if self.mode != "off" and veto and decision != "HOLD":
            out["decision"] = "HOLD"
            out["kelly_bet_fraction"] = 0.0
            out["accuracy_bucket"] = "ai_veto"
            out["reason"] = (
                f"AI VETO ({grade}): {'; '.join(actions) or 'risk'}. "
                f"Prior: {quant.get('reason', '')}"
            )
            decision = "HOLD"
            kelly = 0.0
        elif self.mode != "off" and decision in ("BUY_YES", "BUY_NO", "ARB_BOTH"):
            new_kelly = max(0.0, kelly * kelly_mult)
            out["kelly_bet_fraction"] = round(new_kelly, 4)
            out["confidence"] = max(0.0, min(0.99, conf + conf_adj))
            if kelly_mult < 0.99:
                out["reason"] = (
                    f"AI size×{kelly_mult:.2f}: {quant.get('reason', '')}"
                )
            kelly = new_kelly

        thesis = self._thesis(decision, p, edge, yes_price, no_price, spread_pair, out)
        narrative = self._narrative(
            title=title,
            yes_price=yes_price,
            no_price=no_price,
            spread_pair=spread_pair,
            trend=trend,
            vol=vol,
            bucket=bucket,
            p=p,
            edge=edge,
            kelly=kelly,
            grade=grade,
            decision=decision,
            thesis=thesis,
            book=book,
            external=external,
            risks=risks,
            actions=actions,
            reason=str(out.get("reason") or ""),
            gemini=gemini_opinion,
        )

        out["ai"] = {
            "mode": self.mode,
            "source": "quant_brain",
            "action_grade": grade,
            "thesis": thesis,
            "risks": risks,
            "actions": actions,
            "vetoed": veto and self.mode != "off",
            "kelly_mult": round(kelly_mult, 3),
            "narrative": narrative,
            "gemini_used": bool(gemini_opinion),
        }
        out["brain"] = out["ai"]  # back-compat
        out["brain_narrative"] = narrative
        out["action_grade"] = grade
        out["ai_thesis"] = thesis
        return out

    # ── helpers ──────────────────────────────────────────────────────────────

    def _grade(
        self,
        decision: str,
        bucket: str,
        edge: float,
        risks: List[str],
        veto: bool,
    ) -> str:
        if veto:
            return "F"
        if decision == "ARB_BOTH":
            return "A"
        if decision in ("BUY_YES", "BUY_NO"):
            if bucket in ("p90", "p90_favorite") and len(risks) == 0:
                return "A" if edge >= 0.02 or bucket == "p90_favorite" else "B"
            if bucket == "p85":
                return "B" if edge >= 0.03 else "C"
            return "C"
        if decision == "HOLD":
            return "D"
        return "F"

    def _thesis(
        self,
        decision: str,
        p: float,
        edge: float,
        yes_price: float,
        no_price: float,
        spread_pair: float,
        quant: Dict[str, Any],
    ) -> str:
        if decision == "ARB_BOTH":
            return f"Multi-leg lock: YES+NO={spread_pair:.3f} → redeem $1"
        if decision == "BUY_YES":
            return f"Long YES @ {yes_price:.3f} | p={_pct(p)} edge={edge:+.3f}"
        if decision == "BUY_NO":
            return f"Long NO @ {no_price:.3f} | p={_pct(p)} edge={edge:+.3f}"
        if decision == "HOLD":
            return str(quant.get("reason") or "No edge after AI risk review")[:160]
        return str(quant.get("reason") or "n/a")[:160]

    def _narrative(self, **kw) -> str:
        lines = [
            f"AI MODE  {self.mode} · grade {kw['grade']}",
            f"MARKET   {kw['title'][:80]}",
            f"PRICES   YES={kw['yes_price']:.3f}  NO={kw['no_price']:.3f}  sum={kw['spread_pair']:.3f}",
            f"STATE    trend={kw['trend']}  vol24h=${kw['vol']:,.0f}  bucket={kw['bucket']}",
            f"MODEL    p_true={_pct(kw['p'])}  edge={kw['edge']:+.3f}  kelly={_pct(kw['kelly'])}",
            f"ACTION   {kw['decision']}",
            f"THESIS   {kw['thesis']}",
        ]
        book = kw.get("book") or {}
        if book:
            lines.append(
                f"BOOK     spread={book.get('spread', '—')}  "
                f"ask$={_f(book.get('ask_depth_usd')):,.0f}"
            )
        ext = kw.get("external") or {}
        if ext.get("matched") or ext.get("p_yes_external") is not None:
            lines.append(
                f"ODDS     {ext.get('matched', '—')}  "
                f"ext_p_yes={_f(ext.get('p_yes_external')):.3f}"
            )
        if kw.get("gemini"):
            g = kw["gemini"]
            lines.append(
                f"GEMINI   {g.get('decision')} conf={_f(g.get('confidence')):.0%} "
                f"— {str(g.get('reason') or '')[:100]}"
            )
        risks = kw.get("risks") or []
        lines.append("RISKS    " + (" | ".join(risks) if risks else "none"))
        actions = kw.get("actions") or []
        if actions:
            lines.append("AI ACTS  " + " · ".join(actions))
        lines.append(f"REASON   {str(kw.get('reason') or '')[:220]}")
        return "\n".join(lines)


# Module-level singleton
_brain: Optional[QuantBrain] = None


def get_brain() -> QuantBrain:
    global _brain
    if _brain is None:
        _brain = QuantBrain()
    return _brain


def analyze(**kwargs) -> Dict[str, Any]:
    """Back-compat wrapper: returns brief-style dict from review."""
    out = get_brain().review(**kwargs)
    ai = out.get("ai") or {}
    return {
        "narrative": ai.get("narrative") or out.get("brain_narrative"),
        "thesis": ai.get("thesis"),
        "risks": ai.get("risks") or [],
        "action_grade": ai.get("action_grade"),
        "decision": out.get("decision"),
        "source": "quant_brain",
        "full": out,
    }
