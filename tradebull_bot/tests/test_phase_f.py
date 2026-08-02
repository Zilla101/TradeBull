import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dead_man_switch import DeadManSwitch  # noqa: E402
from execution_gateway import (  # noqa: E402
    ActionStatus,
    ActionType,
    ExecutionGateway,
    OrderAction,
)
from shadow_store import ShadowStore  # noqa: E402


class ExecutionGatewayShadowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = ShadowStore(db_path=self.tmp.name)
        self.gw = ExecutionGateway(mode="shadow", shadow_store=self.store, max_batch=15)

    def tearDown(self):
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_place_and_track(self):
        res = self.gw.place_limit("tok", "BUY", 0.44, 10, market_id="m1")
        self.assertEqual(len(res.results), 1)
        self.assertEqual(res.results[0].status, ActionStatus.SHADOW)
        self.assertIsNotNone(res.results[0].order_id)
        self.assertEqual(len(self.gw.open_orders()), 1)
        self.assertEqual(self.store.count("shadow_orders"), 1)

    def test_batch_capped_at_15(self):
        actions = [
            OrderAction.place_limit("tok", "BUY", 0.40 + i * 0.001, 1, client_tag=str(i))
            for i in range(20)
        ]
        # prices might clamp; use fixed price
        actions = [
            OrderAction.place_limit("tok", "BUY", 0.40, 1.0, client_tag=str(i))
            for i in range(20)
        ]
        res = self.gw.submit(actions)
        self.assertEqual(res.batches_sent, 2)  # 15 + 5
        self.assertEqual(len(res.results), 20)
        self.assertEqual(len(self.gw.open_order_ids()), 20)
        self.assertEqual(self.gw.stats()["batches"], 2)

    def test_cancel_all_shadow(self):
        for i in range(3):
            self.gw.place_limit("tok", "BUY", 0.4, 1)
        self.assertEqual(len(self.gw.open_orders()), 3)
        res = self.gw.cancel_all(reason="test")
        self.assertTrue(res.ok)
        self.assertEqual(len(self.gw.open_orders()), 0)

    def test_replace_two_sided(self):
        self.gw.place_limit("tok", "BUY", 0.4, 5)
        res = self.gw.replace_two_sided(
            token_id="tok",
            bid=0.43,
            ask=0.47,
            size_bid=10,
            size_ask=10,
            market_id="m1",
        )
        # 1 cancel + 2 places
        self.assertEqual(len(res.results), 3)
        open_sides = {o.side for o in self.gw.open_orders()}
        self.assertEqual(open_sides, {"BUY", "SELL"})

    def test_halt_blocks_place_allows_cancel(self):
        r1 = self.gw.place_limit("tok", "BUY", 0.4, 5)
        oid = r1.results[0].order_id
        self.gw.set_quoting_halted(True, reason="test")
        blocked = self.gw.place_limit("tok", "BUY", 0.41, 5)
        self.assertTrue(blocked.blocked)
        self.assertEqual(blocked.results[0].status, ActionStatus.BLOCKED)
        cancelled = self.gw.cancel_order(oid)
        self.assertEqual(cancelled.results[0].status, ActionStatus.SHADOW)
        self.assertEqual(len(self.gw.open_orders()), 0)

    def test_manual_mode(self):
        gw = ExecutionGateway(mode="manual", shadow_store=self.store)
        res = gw.place_limit("tok", "BUY", 0.4, 1)
        self.assertEqual(res.results[0].status, ActionStatus.MANUAL)
        self.assertEqual(len(gw.open_orders()), 0)


class ExecutionGatewayLiveMockTest(unittest.TestCase):
    def test_live_batch_posts(self):
        client = MagicMock()
        client.create_order.side_effect = lambda *a, **k: {"signed": True, "i": a}
        client.post_orders.return_value = [
            {"success": True, "orderID": "L1"},
            {"success": True, "orderID": "L2"},
        ]
        gw = ExecutionGateway(mode="live", client=client, max_batch=15)
        actions = [
            OrderAction.place_limit("tok", "BUY", 0.44, 5),
            OrderAction.place_limit("tok", "SELL", 0.46, 5),
        ]
        res = gw.submit(actions)
        self.assertEqual(res.mode, "live")
        client.post_orders.assert_called_once()
        args, kwargs = client.post_orders.call_args
        self.assertEqual(len(args[0]), 2)
        self.assertEqual(len(gw.open_orders()), 2)

    def test_live_cancel_all(self):
        client = MagicMock()
        client.cancel_all.return_value = {"ok": True}
        gw = ExecutionGateway(mode="live", client=client)
        with gw._lock:
            from execution_gateway import OpenOrder
            import time

            gw._open["x"] = OpenOrder(
                order_id="x",
                token_id="t",
                side="BUY",
                price=0.4,
                size=1,
                created_ms=int(time.time() * 1000),
                shadow=False,
            )
        res = gw.cancel_all()
        client.cancel_all.assert_called_once()
        self.assertEqual(len(gw.open_orders()), 0)
        self.assertEqual(res.results[0].status, ActionStatus.OK)


class DeadManSwitchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = ShadowStore(db_path=self.tmp.name)
        self.gw = ExecutionGateway(mode="shadow", shadow_store=self.store)
        self.trips = []
        self.dms = DeadManSwitch(
            self.gw,
            enabled=True,
            auto_cancel=True,
            cooldown_s=0,  # manual reset only
            on_trip=lambda r, s: self.trips.append(r),
        )

    def tearDown(self):
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_trip_cancels_and_blocks(self):
        self.gw.place_limit("tok", "BUY", 0.4, 10)
        self.gw.place_limit("tok", "SELL", 0.5, 10)
        self.assertEqual(len(self.gw.open_orders()), 2)

        newly = self.dms.trip("ws_timeout")
        self.assertTrue(newly)
        self.assertTrue(self.dms.is_tripped())
        self.assertEqual(len(self.gw.open_orders()), 0)
        self.assertTrue(self.gw.is_quoting_halted())
        self.assertEqual(self.trips, ["ws_timeout"])

        # Second trip is not "new"
        self.assertFalse(self.dms.trip("again"))

        blocked = self.gw.place_limit("tok", "BUY", 0.41, 1)
        self.assertTrue(blocked.blocked)

        self.dms.reset("ok")
        self.assertFalse(self.dms.is_tripped())
        ok = self.gw.place_limit("tok", "BUY", 0.41, 1)
        self.assertFalse(ok.blocked)
        self.assertEqual(ok.results[0].status, ActionStatus.SHADOW)

    def test_ws_callback(self):
        cb = self.dms.as_ws_callback()
        cb("heartbeat_timeout:20s")
        self.assertTrue(self.dms.is_tripped())
        self.assertIn("heartbeat", self.dms.state.reason)

    def test_wire_market_ws(self):
        class FakeWS:
            def __init__(self):
                self.on_dead_man = None
                self.on_book_update = None

        ws = FakeWS()
        self.dms.wire_market_ws(ws)
        self.assertIsNotNone(ws.on_dead_man)
        ws.on_dead_man("session_error:boom")
        self.assertTrue(self.dms.is_tripped())

    def test_disabled_ignores_trip(self):
        dms = DeadManSwitch(self.gw, enabled=False, auto_cancel=True)
        self.assertFalse(dms.trip("x"))
        self.assertFalse(dms.is_tripped())


if __name__ == "__main__":
    unittest.main()
