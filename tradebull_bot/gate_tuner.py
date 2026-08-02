"""
Phase K — Suggest gate thresholds from paper/shadow history.

Produces conservative gates (with buffers) so canary arming tracks observed
performance instead of arbitrary defaults. Never auto-arms live.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from config import config
from fill_calibration import calibrate_from_db
from metrics import percentile
from shadow_api import ShadowDashboardAPI
from shadow_store import ShadowStore


@dataclass
class GateTuning:
    version: int = 1
    created_ts: float = field(default_factory=time.time)
    source_db: str = ""
    n_orders: int = 0
    n_fills: int = 0
    metrics_snapshot: Dict[str, Any] = field(default_factory=dict)
    suggested: Dict[str, Any] = field(default_factory=dict)
    current: Dict[str, Any] = field(default_factory=dict)
    env_snippet: str = ""
    notes: List[str] = field(default_factory=list)
    ready: bool = False

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def save(self, path: Optional[str] = None) -> str:
        path = path or config.GATE_TUNING_PATH
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.as_dict(), f, indent=2)
        return path

    @classmethod
    def load(cls, path: Optional[str] = None) -> Optional["GateTuning"]:
        path = path or config.GATE_TUNING_PATH
        if not path or not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


def _current_gates() -> Dict[str, Any]:
    return {
        "GATE_MIN_SHADOW_ORDERS": config.GATE_MIN_SHADOW_ORDERS,
        "GATE_MIN_SHADOW_FILLS": config.GATE_MIN_SHADOW_FILLS,
        "GATE_MIN_NET_PNL": config.GATE_MIN_NET_PNL,
        "GATE_MAX_DRAWDOWN": config.GATE_MAX_DRAWDOWN,
        "GATE_MIN_FILL_RATE": config.GATE_MIN_FILL_RATE,
        "GATE_MAX_FILL_RATE": config.GATE_MAX_FILL_RATE,
        "GATE_MAX_ADVERSE_BPS": config.GATE_MAX_ADVERSE_BPS,
        "GATE_MAX_LATENCY_P99_MS": config.GATE_MAX_LATENCY_P99_MS,
        "GATE_MIN_WIN_RATE": config.GATE_MIN_WIN_RATE,
    }


def tune_gates_from_db(db_path: Optional[str] = None) -> GateTuning:
    """
    Suggest gate thresholds from shadow DB metrics + calibration diagnostics.
    Conservative: buffers on DD / latency / adverse; fill band around empirical.
    """
    path = db_path or config.SHADOW_DB_PATH
    tuning = GateTuning(source_db=path, current=_current_gates())
    api = ShadowDashboardAPI(db_path=path)
    summary = api.summary()
    metrics = dict(summary.get("metrics") or {})
    tuning.metrics_snapshot = metrics

    try:
        store = ShadowStore(db_path=path)
        n_orders = store.count("shadow_orders")
        n_fills = store.count("shadow_fills")
    except Exception as exc:
        tuning.notes.append(f"db_error:{exc}")
        tuning.ready = False
        return tuning

    tuning.n_orders = n_orders
    tuning.n_fills = n_fills
    cal = calibrate_from_db(path)

    min_samples = config.GATE_TUNE_MIN_SAMPLES
    if n_orders < min_samples:
        tuning.notes.append(
            f"insufficient_samples orders={n_orders} < {min_samples}; suggestions provisional"
        )

    # Min counts: require at least what we've seen * 0.5, floor at configured mins
    min_orders = max(10, int(n_orders * 0.5)) if n_orders else config.GATE_MIN_SHADOW_ORDERS
    min_fills = max(5, int(n_fills * 0.5)) if n_fills else config.GATE_MIN_SHADOW_FILLS

    net = metrics.get("net_pnl")
    # Require non-negative by default; if paper is profitable, set floor slightly below net*0.25
    if net is not None and float(net) > 0:
        min_net = min(0.0, float(net) * 0.1)  # still >= 0 if net>0 → use 0
        min_net = 0.0
    else:
        min_net = 0.0
        tuning.notes.append("net_pnl_not_positive_gate_stays_0")

    dd = metrics.get("max_drawdown")
    if dd is not None:
        max_dd = min(0.50, max(0.05, float(dd) * config.GATE_TUNE_DD_BUFFER))
    else:
        max_dd = config.GATE_MAX_DRAWDOWN
        tuning.notes.append("no_drawdown_kept_default")

    fr = metrics.get("fill_rate")
    if fr is None and cal.empirical_fill_rate is not None:
        fr = cal.empirical_fill_rate
    if fr is not None:
        band = config.GATE_TUNE_FILL_BAND
        min_fr = max(0.01, float(fr) - band)
        max_fr = min(0.99, float(fr) + band)
        # Never require fill_rate == 1.0 exclusivity
        if max_fr >= 0.99:
            max_fr = 0.98
    else:
        min_fr = config.GATE_MIN_FILL_RATE
        max_fr = config.GATE_MAX_FILL_RATE
        tuning.notes.append("no_fill_rate_kept_default")

    adv = metrics.get("adverse_selection")
    if adv is None and cal.empirical_adverse_bps_p90 is not None:
        adv = abs(cal.empirical_adverse_bps_p90)
    elif adv is not None:
        adv = abs(float(adv))
    if adv is not None:
        max_adv = max(5.0, float(adv) * config.GATE_TUNE_ADVERSE_BUFFER)
    else:
        max_adv = config.GATE_MAX_ADVERSE_BPS

    p99 = metrics.get("latency_p99_ms") or cal.latency_p99_ms
    if p99 is not None:
        max_lat = max(100.0, float(p99) * config.GATE_TUNE_LAT_BUFFER)
    else:
        max_lat = config.GATE_MAX_LATENCY_P99_MS

    wr = metrics.get("win_rate")
    if wr is not None:
        min_wr = max(0.35, min(0.55, float(wr) - 0.05))
    else:
        min_wr = config.GATE_MIN_WIN_RATE
        tuning.notes.append("no_win_rate_kept_default")

    suggested = {
        "GATE_MIN_SHADOW_ORDERS": min_orders,
        "GATE_MIN_SHADOW_FILLS": min_fills,
        "GATE_MIN_NET_PNL": round(min_net, 4),
        "GATE_MAX_DRAWDOWN": round(max_dd, 4),
        "GATE_MIN_FILL_RATE": round(min_fr, 4),
        "GATE_MAX_FILL_RATE": round(max_fr, 4),
        "GATE_MAX_ADVERSE_BPS": round(max_adv, 2),
        "GATE_MAX_LATENCY_P99_MS": round(max_lat, 1),
        "GATE_MIN_WIN_RATE": round(min_wr, 4),
    }
    tuning.suggested = suggested

    # Env snippet (PowerShell-friendly comments)
    lines = [
        "# Suggested gate env (Phase K tuner) — review before applying",
        f"# source_db={path}",
        f"# n_orders={n_orders} n_fills={n_fills}",
    ]
    for k, v in suggested.items():
        lines.append(f"{k}={v}")
    tuning.env_snippet = "\n".join(lines) + "\n"

    tuning.ready = n_orders >= min_samples and n_fills >= max(5, min_samples // 3)
    if tuning.ready:
        tuning.notes.append("ready_for_operator_review")
    else:
        tuning.notes.append("not_ready_accumulate_more_shadow_data")

    # Profitability honesty
    if net is not None and float(net) <= 0:
        tuning.notes.append(
            "WARNING: paper net_pnl <= 0 — do not arm live even if other gates pass"
        )

    return tuning


def apply_tuning_to_env_file(
    tuning: GateTuning,
    env_path: str,
    *,
    dry_run: bool = True,
) -> str:
    """
    Optionally merge suggested keys into a .env file.
    Default dry_run=True returns the would-be content without writing.
    """
    block = "\n# --- Phase K gate tuning ---\n" + tuning.env_snippet
    if dry_run:
        return block
    existing = ""
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            existing = f.read()
    # Strip previous K block if present
    marker = "# --- Phase K gate tuning ---"
    if marker in existing:
        existing = existing.split(marker)[0].rstrip() + "\n"
    new_content = existing + block
    with open(env_path, "w", encoding="utf-8") as f:
        f.write(new_content)
    return new_content
