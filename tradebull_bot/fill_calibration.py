"""
Phase K — Calibrate fill-simulator parameters from shadow / paper logs.

Fits a CalibrationProfile from SQLite:
  - latency mean/std from latency_events
  - adverse bps, slip bps from shadow_fills
  - empirical fill rate → maker_flow_frac / queue_ahead_frac
  - fee/rebate averages when present

Does not claim perfect live prediction; reduces naive defaults toward observed paper behavior.
"""

from __future__ import annotations

import json
import math
import os
import sqlite3
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from config import config
from metrics import percentile


def _connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return bool(row)


def _mean(xs: Sequence[float]) -> Optional[float]:
    return (sum(xs) / len(xs)) if xs else None


def _std(xs: Sequence[float]) -> Optional[float]:
    if len(xs) < 2:
        return None
    m = sum(xs) / len(xs)
    var = sum((x - m) ** 2 for x in xs) / (len(xs) - 1)
    return math.sqrt(var)


@dataclass
class CalibrationProfile:
    """Parameters consumed by FillSimulator / LatencyModel."""

    version: int = 1
    created_ts: float = field(default_factory=time.time)
    source_db: str = ""
    n_orders: int = 0
    n_fills: int = 0
    n_latency: int = 0

    # Latency
    latency_mean_ms: float = 45.0
    latency_std_ms: float = 25.0
    latency_max_ms: float = 250.0
    latency_p50_ms: Optional[float] = None
    latency_p95_ms: Optional[float] = None
    latency_p99_ms: Optional[float] = None

    # Maker model
    queue_ahead_frac: float = 0.5
    maker_flow_frac: float = 0.15
    default_adverse_bps: float = 8.0
    maker_rebate_bps: float = 2.0
    taker_fee_bps: float = 20.0

    # Empirical diagnostics
    empirical_fill_rate: Optional[float] = None
    empirical_partial_rate: Optional[float] = None
    empirical_slip_bps_mean: Optional[float] = None
    empirical_adverse_bps_mean: Optional[float] = None
    empirical_adverse_bps_p90: Optional[float] = None
    notes: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "CalibrationProfile":
        known = {f.name for f in cls.__dataclass_fields__.values()}  # type: ignore
        clean = {k: v for k, v in d.items() if k in known}
        return cls(**clean)

    def save(self, path: Optional[str] = None) -> str:
        path = path or config.FILL_CALIBRATION_PATH
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.as_dict(), f, indent=2)
        return path

    @classmethod
    def load(cls, path: Optional[str] = None) -> Optional["CalibrationProfile"]:
        path = path or config.FILL_CALIBRATION_PATH
        if not path or not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as f:
            return cls.from_dict(json.load(f))


def calibrate_from_db(
    db_path: Optional[str] = None,
    *,
    min_samples: Optional[int] = None,
) -> CalibrationProfile:
    """
    Fit CalibrationProfile from shadow SQLite paper trail.
    Falls back toward config defaults when samples are sparse.
    """
    path = db_path or config.SHADOW_DB_PATH
    min_n = int(min_samples if min_samples is not None else config.GATE_TUNE_MIN_SAMPLES)

    profile = CalibrationProfile(
        source_db=path,
        latency_mean_ms=config.FILL_LATENCY_MS_MEAN,
        latency_std_ms=config.FILL_LATENCY_MS_STD,
        latency_max_ms=config.FILL_LATENCY_MS_MAX,
        queue_ahead_frac=config.FILL_QUEUE_AHEAD_FRAC,
        maker_flow_frac=config.FILL_MAKER_FLOW_FRAC,
        default_adverse_bps=config.FILL_DEFAULT_ADVERSE_BPS,
        maker_rebate_bps=config.FILL_MAKER_REBATE_BPS,
        taker_fee_bps=config.FILL_TAKER_FEE_BPS,
    )

    if not os.path.exists(path):
        profile.notes.append("db_missing_using_defaults")
        return profile

    with _connect(path) as conn:
        # Orders / fills
        n_orders = 0
        n_fills = 0
        if _table_exists(conn, "shadow_orders"):
            n_orders = int(conn.execute("SELECT COUNT(*) AS c FROM shadow_orders").fetchone()["c"])
        if _table_exists(conn, "shadow_fills"):
            n_fills = int(conn.execute("SELECT COUNT(*) AS c FROM shadow_fills").fetchone()["c"])
        profile.n_orders = n_orders
        profile.n_fills = n_fills

        if n_orders > 0:
            profile.empirical_fill_rate = n_fills / n_orders

        # Latency
        lat_vals: List[float] = []
        if _table_exists(conn, "latency_events"):
            rows = conn.execute(
                "SELECT total_ms FROM latency_events WHERE total_ms IS NOT NULL"
            ).fetchall()
            lat_vals = [float(r["total_ms"]) for r in rows if r["total_ms"] is not None]
        profile.n_latency = len(lat_vals)
        if lat_vals:
            m = _mean(lat_vals) or profile.latency_mean_ms
            s = _std(lat_vals) or profile.latency_std_ms
            profile.latency_mean_ms = max(1.0, m)
            profile.latency_std_ms = max(0.5, s)
            profile.latency_p50_ms = percentile(lat_vals, 50)
            profile.latency_p95_ms = percentile(lat_vals, 95)
            profile.latency_p99_ms = percentile(lat_vals, 99)
            # cap at ~p99 * 1.5 or existing max
            p99 = profile.latency_p99_ms or m
            profile.latency_max_ms = max(profile.latency_max_ms, float(p99) * 1.5)

        # Fills detail
        slip_vals: List[float] = []
        adv_vals: List[float] = []
        fill_times: List[float] = []
        partials = 0
        rebates: List[float] = []
        fees: List[float] = []
        flows: List[float] = []
        queues: List[float] = []
        sizes_at: List[float] = []

        if _table_exists(conn, "shadow_fills") and n_fills > 0:
            rows = conn.execute(
                """
                SELECT slip_bps, adverse_bps, fill_time_ms, is_partial,
                       fee_usd, rebate_usd, notional_usd, fill_size, meta_json
                FROM shadow_fills
                """
            ).fetchall()
            for r in rows:
                if r["slip_bps"] is not None:
                    slip_vals.append(float(r["slip_bps"]))
                if r["adverse_bps"] is not None:
                    adv_vals.append(float(r["adverse_bps"]))
                if r["fill_time_ms"] is not None:
                    fill_times.append(float(r["fill_time_ms"]))
                if r["is_partial"]:
                    partials += 1
                if r["rebate_usd"] is not None and float(r["notional_usd"] or 0) > 0:
                    # reverse bps ≈ rebate / notional * 1e4
                    rebates.append(float(r["rebate_usd"]) / float(r["notional_usd"]) * 10_000)
                if r["fee_usd"] is not None and float(r["notional_usd"] or 0) > 0:
                    fees.append(float(r["fee_usd"]) / float(r["notional_usd"]) * 10_000)
                meta = {}
                if r["meta_json"]:
                    try:
                        meta = json.loads(r["meta_json"])
                    except Exception:
                        meta = {}
                if "flow" in meta and meta["flow"] is not None:
                    flows.append(float(meta["flow"]))
                if "queue_ahead" in meta or "queue_ahead" in (meta or {}):
                    pass
                # queue_ahead is column on fills via insert meta; also top-level in SimulatedFill meta
                if meta.get("size_at_px") is not None:
                    sizes_at.append(float(meta["size_at_px"]))

            profile.empirical_partial_rate = partials / n_fills if n_fills else None
            profile.empirical_slip_bps_mean = _mean(slip_vals)
            profile.empirical_adverse_bps_mean = _mean(adv_vals)
            if adv_vals:
                profile.empirical_adverse_bps_p90 = percentile(adv_vals, 90)
                # Magnitude only; clamp — synthetic/pathological mids can explode bps
                abs_adv = [abs(a) for a in adv_vals if abs(a) < 5_000]
                if not abs_adv:
                    abs_adv = [min(500.0, abs(a)) for a in adv_vals]
                mag = _mean(abs_adv) or profile.default_adverse_bps
                p90m = percentile(abs_adv, 90) or mag
                # Prefer robust mid-range; never exceed 250 bps in the sim impact model
                profile.default_adverse_bps = float(max(1.0, min(250.0, p90m)))
            if rebates:
                profile.maker_rebate_bps = max(0.0, _mean(rebates) or profile.maker_rebate_bps)
            if fees:
                profile.taker_fee_bps = max(0.0, _mean(fees) or profile.taker_fee_bps)
            # Prefer fill_time for latency if denser than events
            if fill_times and len(fill_times) >= len(lat_vals):
                profile.latency_mean_ms = max(1.0, _mean(fill_times) or profile.latency_mean_ms)
                st = _std(fill_times)
                if st is not None:
                    profile.latency_std_ms = max(0.5, st)

        # Fit maker_flow_frac / queue from empirical fill rate
        # Heuristic: fill_rate ≈ clamp(flow_frac * k - queue_frac * c, 0, 1)
        # With default queue 0.5, solve flow_frac so expected fill ~ empirical.
        fr = profile.empirical_fill_rate
        if fr is not None and n_orders >= max(5, min_n // 2):
            # Invert simplified model: available ≈ opposite * flow - size_at * queue
            # Without depth, set flow_frac proportional to fill rate.
            # Map fill_rate 0→0.02, 0.5→0.15, 1.0→0.45 (clamped)
            # Also nudge queue: high partial rate → more mid-queue
            base_flow = 0.05 + 0.40 * max(0.0, min(1.0, fr))
            profile.maker_flow_frac = max(0.02, min(0.60, base_flow))
            if profile.empirical_partial_rate is not None:
                # more partials → deeper in queue
                pr = profile.empirical_partial_rate
                profile.queue_ahead_frac = max(0.15, min(0.85, 0.35 + 0.40 * pr))
            else:
                profile.queue_ahead_frac = max(0.15, min(0.85, 0.55 - 0.25 * fr))
            profile.notes.append(
                f"flow_frac={profile.maker_flow_frac:.3f} queue_frac={profile.queue_ahead_frac:.3f} "
                f"from fill_rate={fr:.3f}"
            )
        else:
            profile.notes.append("sparse_fills_kept_default_flow_queue")

        if n_orders < min_n:
            profile.notes.append(f"below_min_samples orders={n_orders} min={min_n}")

    return profile


def build_fill_simulator(profile: Optional[CalibrationProfile] = None, *, seed: Optional[int] = None):
    """Construct FillSimulator from profile or auto-load calibration file."""
    from fill_simulator import FillSimulator, LatencyModel

    if profile is None and config.FILL_USE_CALIBRATION:
        profile = CalibrationProfile.load()

    if profile is None:
        sim = FillSimulator(seed=seed, calibration_source="defaults")
        return sim

    latency = LatencyModel(
        mean_ms=profile.latency_mean_ms,
        std_ms=profile.latency_std_ms,
        max_ms=profile.latency_max_ms,
        rng=__import__("random").Random(seed),
    )
    return FillSimulator(
        latency=latency,
        queue_ahead_frac=profile.queue_ahead_frac,
        maker_flow_frac=profile.maker_flow_frac,
        default_adverse_bps=profile.default_adverse_bps,
        maker_rebate_bps=profile.maker_rebate_bps,
        taker_fee_bps=profile.taker_fee_bps,
        seed=seed,
        calibration_source=f"profile:{profile.source_db or 'json'}",
    )


def score_calibration(
    profile: CalibrationProfile,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Lightweight score: how well profile latency/adverse match empirical stats.
    Lower error is better (not a full backtest).
    """
    path = db_path or profile.source_db or config.SHADOW_DB_PATH
    emp = calibrate_from_db(path)  # re-read empirical
    lat_err = abs(profile.latency_mean_ms - (emp.latency_mean_ms or profile.latency_mean_ms))
    adv_err = abs(
        profile.default_adverse_bps
        - (emp.empirical_adverse_bps_mean and abs(emp.empirical_adverse_bps_mean) or profile.default_adverse_bps)
    )
    fr_err = 0.0
    if profile.empirical_fill_rate is not None and emp.empirical_fill_rate is not None:
        fr_err = abs(profile.empirical_fill_rate - emp.empirical_fill_rate)
    return {
        "latency_mean_abs_err_ms": lat_err,
        "adverse_abs_err_bps": adv_err,
        "fill_rate_abs_err": fr_err,
        "composite": lat_err / 100.0 + adv_err / 50.0 + fr_err,
        "n_orders": emp.n_orders,
        "n_fills": emp.n_fills,
    }
