import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from aegis import Call, Gateway
from aegis.server import create_app, keys

CALL = Call(task="Send a shipping update", tool="mail.send", text="Parcel no. 47",
            context="The order is ready.", to="team@example.test")


class History(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "history.sqlite"

    def start(self, **kwargs):
        gateway = Gateway(audit_db=self.path, **kwargs)
        self.addCleanup(gateway.close)
        return gateway

    def test_restart_keeps_decisions_without_payloads(self):
        g = self.start()
        for answer in [True, False]:
            item = g.submit("support", CALL, source="agent", idempotency_key=f"key-{answer}")
            g.resolve(item["id"], answer)
        g.close()
        restored = self.start()
        state = restored.snapshot()
        self.assertEqual(state["history"], "sqlite")
        self.assertEqual([e["status"] for e in state["events"]],
                         ["rejected", "pending", "approved", "pending"])
        self.assertFalse(state["outbox"])
        self.assertEqual(state["pending"], [])
        with self.assertRaises(KeyError):
            restored.agent_receipt("support", item["id"])
        restored.close()
        data = self.path.read_bytes()
        for raw in [CALL.text, CALL.task, CALL.context, CALL.to, "key-True", "key-False"]:
            self.assertNotIn(raw.encode(), data)

    def test_interruption_survives_rotation_and_is_recorded_once(self):
        g = self.start()
        key = g.submit("support", CALL)["id"]
        for _ in range(502):
            g.submit("reader", CALL)
        g.close()
        for _ in range(2):
            after = self.start()
            events = after.snapshot()["events"]
            self.assertEqual(len(events), 500)
            self.assertEqual([(e["id"], e["status"]) for e in events if e["id"] == key],
                             [(key, "interrupted")])
            with self.assertRaises(KeyError):
                after.resolve(key, True)
            after.close()

    def test_failed_writes_leave_nothing_delivered_or_stranded(self):
        g, tokens = self.start(), keys()
        client = TestClient(create_app(g, tokens), base_url="http://localhost")
        agent = {"Authorization": "Bearer " + tokens["support"], "Idempotency-Key": "delivery"}
        operator = {"Authorization": "Bearer " + tokens["operator"]}
        g._audit.db.execute("PRAGMA query_only = ON")
        self.assertEqual(client.post("/v1/calls", headers=agent, json=CALL.model_dump()).status_code, 503)
        self.assertFalse(g.snapshot()["pending"])
        g._audit.db.execute("PRAGMA query_only = OFF")
        item = client.post("/v1/calls", headers=agent, json=CALL.model_dump()).json()
        g._audit.db.execute("PRAGMA query_only = ON")
        url = "/v1/reviews/" + item["id"]
        self.assertEqual(client.post(url, headers=operator, json={"approve": True}).status_code, 503)
        self.assertEqual(g.snapshot()["outbox"], 0)
        self.assertEqual(len(g.snapshot()["pending"]), 1)
        g._audit.db.execute("PRAGMA query_only = OFF")
        self.assertEqual(client.post(url, headers=operator, json={"approve": True}).status_code, 200)
        self.assertEqual(g.snapshot()["outbox"], 1)

    def test_concurrent_approval_and_exclusive_ownership(self):
        g = self.start()
        key = g.submit("support", CALL)["id"]
        with self.assertRaises(sqlite3.OperationalError):
            self.start()

        def attempt(_):
            try:
                return g.resolve(key, True)["status"]
            except KeyError:
                return "closed"

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(attempt, range(8))).count("approved"), 1)
        g.close()
        events = self.start().snapshot()["events"]
        self.assertEqual([e["status"] for e in events], ["approved", "pending"])

    def test_expiry_is_final(self):
        now = [0]
        g = self.start(clock=lambda: now[0])
        g.submit("support", CALL)
        now[0] = 301
        self.assertEqual(g.snapshot()["events"][0]["status"], "expired")
        g.close()
        self.assertEqual(self.start().snapshot()["events"][0]["status"], "expired")
