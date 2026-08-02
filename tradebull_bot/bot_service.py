import os
import time
import json
import threading
from typing import Optional, Dict, Any

try:
    import ccxt
except Exception:
    ccxt = None

try:
    from apscheduler.schedulers.background import BackgroundScheduler
except Exception:
    BackgroundScheduler = None

try:
    import firebase_admin
    from firebase_admin import credentials, firestore
except Exception:
    firebase_admin = None

import requests
from demo_runner import DemoRunner
from config import config


class BotService:
    """Lightweight orchestration layer for the bot.

    Features:
    - Runs DemoRunner study sessions on an APScheduler interval
    - Optional CCXT connector (if library available)
    - Optional Firebase persistence (if credentials configured)
    - Claude quality filter via HTTP (if CLAUDE_API_KEY set)
    - Telegram alerts helper (if TELEGRAM_BOT_TOKEN configured)
    """

    def __init__(self, interval_seconds: int = 300):
        self.demo = DemoRunner(initial_balance=1000.0)
        self.scheduler = BackgroundScheduler() if BackgroundScheduler else None
        self.interval = interval_seconds
        self._running = False
        # By default operate in dry-run mode unless ENABLE_LIVE_TRADING=1
        self.dry_run = os.getenv('ENABLE_LIVE_TRADING', '0') != '1'

        # Firebase init (optional)
        self._firebase_client = None
        if firebase_admin and os.getenv('FIREBASE_CREDENTIALS_JSON'):
            try:
                cred_path = os.getenv('FIREBASE_CREDENTIALS_JSON')
                cred = credentials.Certificate(cred_path)
                firebase_admin.initialize_app(cred)
                self._firebase_client = firestore.client()
            except Exception as e:
                print(f"[BotService] Firebase init failed: {e}")

        # CCXT stub
        self.exchanges = {}
        if ccxt:
            # populate common exchanges from env if provided
            for ex in ['binance', 'ftx', 'kraken']:
                try:
                    cls = getattr(ccxt, ex)
                    self.exchanges[ex] = cls()
                except Exception:
                    pass

    # ── CCXT helpers (safe) ──────────────────────────────────────────────
    def create_exchange_client(self, ex_name: str):
        """Return a CCXT exchange instance configured from environment variables.

        Looks for env vars like BINANCE_API_KEY, BINANCE_SECRET. Returns None if
        CCXT not installed or keys missing. This method never places orders unless
        ENABLE_LIVE_TRADING=1 and credentials are present.
        """
        if not ccxt:
            print('[BotService] ccxt not installed')
            return None
        ex_name = ex_name.lower()
        try:
            ex_cls = getattr(ccxt, ex_name)
        except AttributeError:
            print(f'[BotService] Exchange {ex_name} not supported by ccxt')
            return None
        api_key = os.getenv(f'{ex_name.upper()}_API_KEY')
        secret = os.getenv(f'{ex_name.upper()}_API_SECRET')
        opts = {}
        if api_key and secret:
            opts = {'apiKey': api_key, 'secret': secret}
            # if user set sandbox mode
            if os.getenv(f'{ex_name.upper()}_TESTNET') == '1':
                opts['enableRateLimit'] = True
        client = ex_cls(opts)
        return client

    def execute_order(self, exchange_name: str, symbol: str, side: str, order_type: str, amount: float, price: float = None) -> dict:
        """Execute or simulate an order. Returns an order-like dict.

        If dry-run (default), returns a simulated filled order. If live trading
        is enabled and credentials exist, attempts to place a CCXT order.
        """
        meta = {'exchange': exchange_name, 'symbol': symbol, 'side': side, 'type': order_type, 'amount': amount, 'price': price}
        if self.dry_run:
            print(f"[BotService] DRY-RUN order: {meta}")
            # simulate immediate fill at price (or market price = 1.0)
            fill_price = price or 1.0
            return {'id': f'dry-{int(time.time())}', 'status': 'closed', 'filled': amount, 'price': fill_price, 'meta': meta}

        client = self.create_exchange_client(exchange_name)
        if not client:
            print('[BotService] No exchange client; falling back to dry-run')
            return {'id': f'dry-{int(time.time())}', 'status': 'closed', 'filled': amount, 'price': price or 1.0, 'meta': meta}

        try:
            # place order via ccxt
            if order_type == 'market':
                order = client.create_market_order(symbol, side.lower(), amount)
            else:
                order = client.create_limit_order(symbol, side.lower(), amount, price)
            return order
        except Exception as e:
            print(f'[BotService] CCXT order error: {e} — falling back to dry-run')
            return {'id': f'dry-{int(time.time())}', 'status': 'failed', 'error': str(e), 'meta': meta}

    def _job(self):
        try:
            print('[BotService] Running scheduled study session...')
            self.demo.run_market_study_session()
            data = None
            try:
                with open(self.demo.demo_log, 'r') as f:
                    data = json.load(f)
            except Exception:
                pass

            # Optional: Save to Firebase
            if self._firebase_client and data:
                try:
                    doc_ref = self._firebase_client.collection('tradebull_runs').document()
                    doc_ref.set({'timestamp': int(time.time()), 'data': data})
                except Exception as e:
                    print(f"[BotService] Firebase save failed: {e}")

        except Exception as e:
            print(f"[BotService] Scheduled job error: {e}")

    def start(self):
        if not self.scheduler:
            print('[BotService] APScheduler not installed. Cannot start scheduled jobs.')
            return
        if self._running:
            return
        self.scheduler.add_job(self._job, 'interval', seconds=self.interval, next_run_time=None)
        self.scheduler.start()
        self._running = True
        print(f'[BotService] Scheduler started, interval={self.interval}s')

    def stop(self):
        if self.scheduler and self._running:
            self.scheduler.shutdown(wait=False)
            self._running = False
            print('[BotService] Scheduler stopped')

    def send_telegram_alert(self, text: str):
        token = os.getenv('TELEGRAM_BOT_TOKEN') or config.TELEGRAM_BOT_TOKEN
        chat_id = os.getenv('TELEGRAM_CHAT_ID') or config.TELEGRAM_CHAT_ID
        if not token or not chat_id:
            print('[BotService] Telegram not configured')
            return
        try:
            url = f'https://api.telegram.org/bot{token}/sendMessage'
            requests.post(url, json={'chat_id': chat_id, 'text': text}, timeout=5)
        except Exception as e:
            print(f'[BotService] Telegram send failed: {e}')

    def claude_quality_filter(self, prompt: str) -> Optional[Dict[str, Any]]:
        # Simple HTTP-based call to Claude gateway if configured
        claude_base = os.getenv('CLAUDE_API_BASE')
        claude_key = os.getenv('CLAUDE_API_KEY')
        if not claude_base or not claude_key:
            return None
        try:
            url = f"{claude_base}/v1/analyze"
            headers = {'Authorization': f'Bearer {claude_key}', 'Content-Type': 'application/json'}
            resp = requests.post(url, headers=headers, json={'prompt': prompt}, timeout=10)
            if resp.status_code == 200:
                return resp.json()
        except Exception as e:
            print(f"[BotService] Claude filter error: {e}")
        return None


if __name__ == '__main__':
    svc = BotService(interval_seconds=int(os.getenv('BOT_INTERVAL', '300')))
    svc.start()
    try:
        # run forever
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        svc.stop()
