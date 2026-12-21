import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import dashboard as d


class DashboardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for name, value in [
            ("db_path", str(root / "journal.sqlite")),
            ("kill", root / "STOP"),
        ]:
            self.enterContext(patch.object(d, name, value))
        self.client = self.enterContext(TestClient(d.app))
        self.headers = {"X-Hera": "paper"}

    def test_missing_header(self):
        self.assertEqual(self.client.post("/api/stop?enabled=true").status_code, 403)
        self.assertFalse(d.kill.exists())

    def test_halt_blocks_runs(self):
        def toggle(value):
            return self.client.post("/api/stop?enabled=" + value, headers=self.headers)

        self.assertTrue(toggle("true").json()["killed"])
        self.assertEqual(
            self.client.post("/api/run", headers=self.headers, json={}).status_code, 409
        )
        with d.lock:
            self.assertEqual(toggle("false").status_code, 409)
        self.assertFalse(toggle("false").json()["killed"])

    def test_invalid_file(self):
        payload = {
            "format": "csv",
            "symbol": "NQ",
            "strategy": "FVG",
            "mode": "paper",
            "rules": {},
            "text": "",
        }
        self.assertEqual(
            self.client.post(
                "/api/run", json=payload, headers=self.headers
            ).status_code,
            422,
        )
        self.assertFalse(d.lock.locked())
        self.assertEqual(self.client.get("/api/info").json()["history"], [])

    def test_history(self):
        with d.connect() as db:
            db.execute(
                "INSERT INTO snapshots VALUES(1,?)", ('{"summary":{"trial":1}}',)
            )
        self.client.get("/api/info")
        self.assertEqual(
            self.client.get("/api/report/1").json(),
            {"summary": {"trial": 1}, "journal": []},
        )
        self.assertEqual(self.client.get("/api/report/2").status_code, 404)

    def test_socket(self):
        with self.client.websocket_connect(
            "/ws", headers={"origin": "http://testserver"}
        ) as ws:
            self.assertFalse(ws.receive_json()["killed"])
