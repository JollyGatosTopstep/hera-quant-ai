import unittest
from unittest.mock import patch

import desk4 as d


class DeskTests(unittest.TestCase):
    def test_missing(self):
        self.assertEqual(d.scan({}, d.WINDOWS[0], {}), ({}, "gap"))

    def test_no_entry_gap_fill(self):
        self.assertEqual(
            d.execute({}, {"minute": 180, "side": 1}, 480, None)["reason"], "entry_gap"
        )

    def test_mood_debounce(self):
        from types import SimpleNamespace

        rows = {i: (SimpleNamespace(c=None),) for i in range(240)}
        with patch.object(
            d, "mood", side_effect=["CALM", "CALM", "NERVOUS", "NERVOUS"]
        ):
            r = d.moods(rows)
        self.assertEqual(
            [r[i][1] for i in (59, 119, 179, 239, 299)],
            ["UNKNOWN", "CALM", "CALM", "NERVOUS", "UNKNOWN"],
        )

    def test_duplicate_date(self):
        with (
            patch.object(
                d, "load_days", return_value=[("2024-01-02", "MNQH4", {})] * 2
            ),
            patch.object(d.Path, "exists", return_value=False),
            self.assertRaises(ValueError),
        ):
            d.run(["x"], d.Path("STOP"))

    def test_stop(self):
        with (
            patch.object(d, "load_days", return_value=[("2024-01-02", "MNQH4", {})]),
            patch.object(d.Path, "exists", return_value=True),
            self.assertRaises(RuntimeError),
        ):
            d.run(["x"], d.Path("STOP"))
