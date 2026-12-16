import json
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

import daily as d


class TestDaily(unittest.TestCase):
    def setUp(self):
        self.folder = self.enterContext(tempfile.TemporaryDirectory())
        self.kill = Path(self.folder) / "STOP"
        self.db = sqlite3.connect(Path(self.folder) / "audit.sqlite")
        self.addCleanup(self.db.close)
        d.initialize(self.db)
        self.reader = Mock(return_value=[])

    def run_at(self, stamp):
        return d.tick(
            self.db,
            datetime.fromisoformat(stamp).replace(tzinfo=d.ET),
            "file",
            self.kill,
            self.reader,
        )

    def session(self):
        return json.loads(
            self.db.execute(
                "SELECT body FROM daily ORDER BY day DESC LIMIT 1"
            ).fetchone()[0]
        )

    def test_calendar_and_early_close(self):
        self.assertEqual(self.run_at("2026-12-25T09:15"), "holiday")
        self.assertEqual(self.run_at("2026-12-26T09:15"), "holiday")
        self.reader.assert_not_called()
        self.assertEqual(d.end_minute(datetime(2026, 12, 24).date()), 780)

    def test_dst(self):
        for dt in ["2026-07-07", "2026-12-10"]:
            self.assertEqual(self.run_at(dt + "T07:59"), "standby")
            self.assertEqual(self.run_at(dt + "T08:00"), "feed_error")

    def test_halt_latches_for_day(self):
        self.kill.touch()
        self.assertEqual(self.run_at("2026-12-10T09:15"), "halted")
        self.kill.unlink()
        self.assertEqual(self.run_at("2026-12-10T09:16"), "halted")
        self.reader.assert_not_called()
        self.assertEqual(self.run_at("2026-12-11T09:16"), "feed_error")

    def test_failure_and_idempotence(self):
        self.reader.side_effect = OSError("sensitive details")
        self.assertEqual(self.run_at("2026-12-10T09:15"), "feed_error")
        self.assertNotIn("sensitive", str(self.session()))
        for _ in range(2):
            self.assertEqual(self.run_at("2026-12-10T16:21"), "incomplete")
        self.assertTrue(self.session()["final"])
        self.assertNotIn("pnl", self.session())
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM daily").fetchone()[0], 1)

    def test_unresolved_position_blocks_new_day(self):
        self.db.execute(
            "INSERT INTO daily VALUES(?,?)",
            (
                "2026-12-09",
                json.dumps(
                    {
                        "day": "2026-12-09",
                        "position": {"qty": 3},
                        "state": "incomplete",
                        "final": True,
                    }
                ),
            ),
        )
        self.db.commit()
        self.assertEqual(self.run_at("2026-12-10T09:16"), "blocked")

    def test_wrong_symbol(self):
        with self.assertRaises(ValueError):
            list(d.yahoo_rows({"chart": {"result": [{"meta": {"symbol": "NQ=F"}}]}}))

    def test_restart_with_same_date(self):
        self.run_at("2026-12-10T08:00")
        with sqlite3.connect(Path(self.folder) / "audit.sqlite") as second:
            d.initialize(second)
            d.tick(
                second,
                datetime(2026, 12, 10, 8, 1, tzinfo=d.ET),
                "file",
                self.kill,
                self.reader,
            )
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM daily").fetchone()[0], 1)
        self.assertEqual(self.session()["started"][:16], "2026-12-10T08:00")
