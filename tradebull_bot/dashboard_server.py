from flask import Flask, send_from_directory, request, jsonify
from flask_socketio import SocketIO, emit
import os
import json
import sys

# Local package imports (bot root)
_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

try:
    import ccxt
except Exception:
    ccxt = None

from shadow_api import ShadowDashboardAPI  # noqa: E402
from config import config  # noqa: E402

app = Flask(__name__, static_folder="dashboard")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

DATA_PATH = os.path.join(os.path.dirname(__file__), "dashboard", "data.json")
_shadow_api = ShadowDashboardAPI(db_path=config.SHADOW_DB_PATH)


@app.route("/")
def index():
    return send_from_directory("dashboard", "index.html")


# ── Phase H: Shadow analytics API (before catch-all static route) ───────

@app.route("/api/shadow/health")
def api_shadow_health():
    return jsonify(_shadow_api.health())


@app.route("/api/shadow/summary")
def api_shadow_summary():
    return jsonify(_shadow_api.summary())


@app.route("/api/shadow/pnl")
def api_shadow_pnl():
    limit = int(request.args.get("limit", "500"))
    return jsonify(_shadow_api.pnl_series(limit=limit))


@app.route("/api/shadow/latency")
def api_shadow_latency():
    bins = int(request.args.get("bins", "20"))
    return jsonify(_shadow_api.latency_histogram(bins=bins))


@app.route("/api/shadow/slippage")
def api_shadow_slippage():
    return jsonify(_shadow_api.slippage_distribution())


@app.route("/api/shadow/fill-rate")
def api_shadow_fill_rate():
    return jsonify(_shadow_api.fill_rate_series())


@app.route("/api/shadow/positions")
def api_shadow_positions():
    return jsonify(_shadow_api.positions())


@app.route("/api/shadow/fills")
def api_shadow_fills():
    limit = int(request.args.get("limit", "50"))
    return jsonify(_shadow_api.recent_fills(limit=limit))


@app.route("/api/shadow/orders")
def api_shadow_orders():
    limit = int(request.args.get("limit", "50"))
    return jsonify(_shadow_api.recent_orders(limit=limit))


@app.route("/api/shadow/win-loss")
def api_shadow_win_loss():
    return jsonify(_shadow_api.win_loss())


@app.route("/api/shadow/heatmap")
def api_shadow_heatmap():
    return jsonify(_shadow_api.fill_heatmap())


@app.route("/api/shadow/bundle")
def api_shadow_bundle():
    """One-shot payload for the analytics tab."""
    return jsonify(_shadow_api.bundle())


# Endpoint for the bot to push updates (demo_runner will POST here)
@app.route("/push", methods=["POST"])
def push_update():
    try:
        data = request.get_json(force=True)
        with open(DATA_PATH, "w") as f:
            json.dump(data, f, indent=4)
        socketio.emit("update", data)
        return ("", 204)
    except Exception as e:
        return (str(e), 500)


@app.route("/ohlc", methods=["GET"])
def ohlc():
    """Return OHLCV for an exchange/symbol/timeframe using ccxt."""
    if not ccxt:
        return (json.dumps({"error": "ccxt not installed on server"}), 501)
    exchange = request.args.get("exchange", "binance")
    symbol = request.args.get("symbol", "BTC/USDT")
    timeframe = request.args.get("timeframe", "1m")
    limit = int(request.args.get("limit", "100"))
    try:
        ex_cls = getattr(ccxt, exchange)
        client = ex_cls()
        try:
            client.load_markets()
        except Exception:
            pass
        ohlcv = client.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        series = []
        for row in ohlcv:
            ts, o, h, l, c, v = (
                row[0],
                row[1],
                row[2],
                row[3],
                row[4],
                row[5] if len(row) > 5 else 0,
            )
            series.append(
                {"t": int(ts / 1000), "open": o, "high": h, "low": l, "close": c, "v": v}
            )
        return json.dumps({"series": series})
    except Exception as e:
        return (json.dumps({"error": str(e)}), 500)


@app.route("/orderbook", methods=["GET"])
def orderbook():
    """Return a small public orderbook snapshot using ccxt."""
    if not ccxt:
        return (json.dumps({"error": "ccxt not installed on server"}), 501)
    exchange = request.args.get("exchange", "binance")
    symbol = request.args.get("symbol", "BTC/USDT")
    try:
        ex_cls = getattr(ccxt, exchange)
        client = ex_cls()
        try:
            client.load_markets()
        except Exception:
            pass
        ob = client.fetch_order_book(symbol, limit=10)
        bids = [{"price": b[0], "size": b[1]} for b in ob.get("bids", [])[:10]]
        asks = [{"price": a[0], "size": a[1]} for a in ob.get("asks", [])[:10]]
        return json.dumps({"bids": bids, "asks": asks})
    except Exception as e:
        return (json.dumps({"error": str(e)}), 500)


# Static assets last so /api/* is never swallowed
@app.route("/<path:path>")
def static_proxy(path):
    return send_from_directory("dashboard", path)


if __name__ == "__main__":
    print(f"[dashboard] Shadow DB: {config.SHADOW_DB_PATH}")
    print("[dashboard] Open http://127.0.0.1:8001  →  Shadow MM tab")
    socketio.run(app, host="0.0.0.0", port=8001)
