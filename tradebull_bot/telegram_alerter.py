import requests
from config import config

class TelegramAlerter:
    def __init__(self):
        self.token = config.TELEGRAM_BOT_TOKEN
        self.chat_id = config.TELEGRAM_CHAT_ID
        self.api_url = f"https://api.telegram.org/bot{self.token}/sendMessage"

    def send_alert(self, message: str):
        if not self.token or not self.chat_id:
            # Silently skip if Telegram not configured
            return
            
        payload = {
            "chat_id": self.chat_id,
            "text": message,
            "parse_mode": "Markdown"
        }
        try:
            requests.post(self.api_url, json=payload, timeout=5)
        except Exception as e:
            print(f"[WARN] Failed to send Telegram alert: {e}")
