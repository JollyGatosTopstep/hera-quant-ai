import tempfile
import unittest
from pathlib import Path

import pandas as pd

from astra_study import bias4h, rma, run, signal


class AstraTests(unittest.TestCase):
    def test_closed_htf_only(self):
        index = pd.date_range(
            "2024-03-11 06:00", periods=12, freq="h", tz="America/New_York"
        )
        values = pd.Series(range(12), index=index, dtype=float)
        initial = bias4h(values)
        values.iloc[-1] = -50
        pd.testing.assert_series_equal(initial, bias4h(values))
        self.assertTrue(initial.iloc[:4].isna().all())
        self.assertTrue((initial.iloc[4:8] == 0).all())
        self.assertTrue((initial.iloc[8:] == 1).all())

    def test_wilder_seed(self):
        out = rma(pd.Series(range(15), dtype=float))
        self.assertTrue(out.iloc[:13].isna().all())
        self.assertEqual(out.iloc[13], 6.5)
        self.assertAlmostEqual(out.iloc[14], (13 * 6.5 + 14) / 14)

    def test_level_vs_cross(self):
        self.assertEqual(signal("session_cross", 1, 0, 80), 0)
        self.assertEqual(signal("session_70", 1, 0, 80), 1)
        self.assertEqual(signal("session_cross", -1, -1, 70), -1)
        self.assertEqual(signal("session_70", -1, 1, 69), 0)

    def test_missing_session(self):
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(ValueError):
            run([("missing", [])], "session", Path(temp) / "STOP")
