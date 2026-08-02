import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from clob_v2_client import (  # noqa: E402
    CLOB_V2_AVAILABLE,
    build_api_creds,
    client_status,
    create_clob_client,
    place_market_buy,
)


class ClobV2ClientTest(unittest.TestCase):
    def test_sdk_is_installed(self):
        self.assertTrue(CLOB_V2_AVAILABLE, "py-clob-client-v2 must be installed for V2 migration")

    def test_client_status_reports_sdk(self):
        status = client_status()
        self.assertTrue(status.available)
        self.assertEqual(status.sdk, "py-clob-client-v2")
        self.assertIn("polymarket.com", status.host)

    def test_build_api_creds_requires_all_fields(self):
        self.assertIsNone(build_api_creds(api_key="", api_secret="s", api_passphrase="p"))
        creds = build_api_creds(api_key="k", api_secret="s", api_passphrase="p")
        self.assertIsNotNone(creds)
        self.assertEqual(creds.api_key, "k")

    def test_create_clob_client_requires_auth_when_asked(self):
        with patch("clob_v2_client.config") as mock_cfg:
            mock_cfg.CLOB_HOST = "https://clob.polymarket.com"
            mock_cfg.CLOB_CHAIN_ID = 137
            mock_cfg.WEB3_PRIVATE_KEY = ""
            mock_cfg.POLYMARKET_API_KEY = ""
            mock_cfg.POLYMARKET_API_SECRET = ""
            mock_cfg.POLYMARKET_API_PASSPHRASE = ""
            mock_cfg.CLOB_SIGNATURE_TYPE = None
            mock_cfg.CLOB_FUNDER_ADDRESS = ""
            mock_cfg.CLOB_BUILDER_CODE = ""
            mock_cfg.CLOB_USE_SERVER_TIME = False
            mock_cfg.CLOB_RETRY_ON_ERROR = False
            mock_cfg.CLOB_FEE_SLIPPAGE = 0.0
            client = create_clob_client(require_auth=True)
            self.assertIsNone(client)

    def test_place_market_buy_uses_v2_helper(self):
        mock_client = MagicMock()
        mock_client.create_and_post_market_order.return_value = {
            "success": True,
            "orderID": "abc",
        }
        resp = place_market_buy(mock_client, token_id="tok-1", amount_usd=10.0)
        self.assertTrue(resp["success"])
        mock_client.create_and_post_market_order.assert_called_once()


if __name__ == "__main__":
    unittest.main()
