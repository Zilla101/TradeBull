"""
Shadow evaluation gates for Phase I live canary.

Reads SQLite shadow metrics and compares against config thresholds.
Passing gates is necessary but not sufficient for live capital —
operator must still ARM the canary explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from config import config
from shadow_api import ShadowDashboardAPI
from shadow_store import ShadowStore


@dataclass
class GateResult:
    name: str
    passed: bool
    actual: Any
    threshold: str
    detail: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "passed": self.passed,
            "actual": self.actual,
            "threshold": self.threshold,
            "detail": self.detail,
        }


@dataclass
class GateReport:
    passed: bool
    results: List[GateResult] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    reason: str = ""
    override_used: bool = False

    def as_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "reason": self.reason,
            "override_used": self.override_used,
            "metrics": self.metrics,
            "results": [r.as_dict() for r in self.results],
            "failed": [r.name for r in self.results if not r.passed],
        }


def evaluate_shadow_gates(
    *,
    db_path: Optional[str] = None,
    allow_override: Optional[bool] = None,
) -> GateReport:
    """
    Evaluate all configured shadow gates.
    If allow_override (or GATE_ALLOW_FAIL_OVERRIDE) is True and gates fail,
    report.passed can still be True with override_used=True (ops/testing only).
    """
    path = db_path or config.SHADOW_DB_PATH
    api = ShadowDashboardAPI(db_path=path)
    summary = api.summary()
    metrics = dict(summary.get("metrics") or {})
    override = (
        config.GATE_ALLOW_FAIL_OVERRIDE if allow_override is None else bool(allow_override)
    )

    results: List[GateResult] = []

    def _fail_or_override(reason: str, results_list: List[GateResult], metrics_dict: dict) -> GateReport:
        if override:
            return GateReport(
                passed=True,
                results=results_list,
                metrics=metrics_dict,
                reason=f"override_GATE_ALLOW_FAIL_OVERRIDE:{reason}",
                override_used=True,
            )
        return GateReport(
            passed=False,
            results=results_list,
            metrics=metrics_dict,
            reason=reason,
        )

    # Counts from store (more reliable than rollup alone)
    try:
        store = ShadowStore(db_path=path)
        n_orders = store.count("shadow_orders")
        n_fills = store.count("shadow_fills")
        n_pnl = store.count("pnl")
    except Exception as exc:
        return _fail_or_override(
            f"shadow_db_unreadable:{exc}",
            [
                GateResult(
                    "db_readable",
                    False,
                    str(exc),
                    "readable",
                    "Shadow DB missing or unreadable",
                )
            ],
            metrics,
        )

    metrics["n_orders"] = n_orders
    metrics["n_fills"] = n_fills
    metrics["n_pnl"] = n_pnl

    if summary.get("empty") or not summary.get("db_exists"):
        return _fail_or_override(
            "empty_or_missing_shadow_db",
            [
                GateResult(
                    "db_exists",
                    False,
                    summary.get("db_exists"),
                    "true",
                    "Run seed_shadow_demo.py or accumulate shadow session first",
                )
            ],
            metrics,
        )

    def add(name: str, passed: bool, actual: Any, threshold: str, detail: str = ""):
        results.append(GateResult(name, passed, actual, threshold, detail))

    add(
        "min_shadow_orders",
        n_orders >= config.GATE_MIN_SHADOW_ORDERS,
        n_orders,
        f">= {config.GATE_MIN_SHADOW_ORDERS}",
    )
    add(
        "min_shadow_fills",
        n_fills >= config.GATE_MIN_SHADOW_FILLS,
        n_fills,
        f">= {config.GATE_MIN_SHADOW_FILLS}",
    )

    net = metrics.get("net_pnl")
    add(
        "min_net_pnl",
        net is not None and float(net) >= config.GATE_MIN_NET_PNL,
        net,
        f">= {config.GATE_MIN_NET_PNL}",
    )

    dd = metrics.get("max_drawdown")
    add(
        "max_drawdown",
        dd is None or float(dd) <= config.GATE_MAX_DRAWDOWN,
        dd,
        f"<= {config.GATE_MAX_DRAWDOWN}",
        "None treated as pass if no equity curve yet",
    )

    fr = metrics.get("fill_rate")
    fr_ok = (
        fr is not None
        and config.GATE_MIN_FILL_RATE <= float(fr) <= config.GATE_MAX_FILL_RATE
    )
    add(
        "fill_rate_band",
        fr_ok if fr is not None else False,
        fr,
        f"in [{config.GATE_MIN_FILL_RATE}, {config.GATE_MAX_FILL_RATE}]",
    )

    adv = metrics.get("adverse_selection")
    add(
        "max_adverse_bps",
        adv is None or float(adv) <= config.GATE_MAX_ADVERSE_BPS,
        adv,
        f"<= {config.GATE_MAX_ADVERSE_BPS}",
    )

    p99 = metrics.get("latency_p99_ms")
    add(
        "max_latency_p99_ms",
        p99 is None or float(p99) <= config.GATE_MAX_LATENCY_P99_MS,
        p99,
        f"<= {config.GATE_MAX_LATENCY_P99_MS}",
    )

    wr = metrics.get("win_rate")
    # Win rate optional if too few signed pnl rows
    if wr is None and n_pnl < 5:
        add("min_win_rate", True, wr, f">= {config.GATE_MIN_WIN_RATE}", "skipped_sparse_pnl")
    else:
        add(
            "min_win_rate",
            wr is not None and float(wr) >= config.GATE_MIN_WIN_RATE,
            wr,
            f">= {config.GATE_MIN_WIN_RATE}",
        )

    all_pass = all(r.passed for r in results)

    if all_pass:
        return GateReport(
            passed=True,
            results=results,
            metrics=metrics,
            reason="all_gates_passed",
        )

    failed = [r.name for r in results if not r.passed]
    return _fail_or_override("gates_failed:" + ",".join(failed), results, metrics)


def format_gate_report(report: GateReport) -> str:
    lines = [
        f"Shadow gates: {'PASS' if report.passed else 'FAIL'} ({report.reason})",
    ]
    if report.override_used:
        lines.append("  ⚠ override active — do not treat as real validation")
    for r in report.results:
        mark = "✓" if r.passed else "✗"
        lines.append(f"  {mark} {r.name}: actual={r.actual} threshold={r.threshold}")
        if r.detail:
            lines.append(f"      {r.detail}")
    return "\n".join(lines)
