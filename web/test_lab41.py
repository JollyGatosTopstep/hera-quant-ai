import unittest
from pathlib import Path
from unittest.mock import patch

import lab41 as lab


class LabTests(unittest.TestCase):
    def test_grid(self):
        self.assertEqual(len(set(lab.GRID)), 90)

    def test_walk_prefix(self):
        data = [(i, {}) for i in range(450)]
        with patch.object(lab, "choose", return_value=None) as choose:
            folds, chain = lab.walk(data, Path("STOP"))
        self.assertEqual(chain["trades"], 0)
        self.assertEqual(len(folds), 7)
        for call, fold in zip(choose.call_args_list, folds, strict=True):
            self.assertEqual(
                [i for i, _ in call.args[0]],
                list(range(fold["start"] - 100, fold["start"])),
            )
            self.assertEqual(fold["end"], fold["start"] + 49)

    def test_smt_missing(self):
        self.assertFalse(
            lab.peer_filter({}, {}, lab.WINDOWS[0], {"minute": 180, "side": 1})
        )

    def test_no_gap_entry(self):
        self.assertEqual(
            lab.simulate({}, {"minute": 180, "side": 1}, 480, "25pt", 3, Path("STOP"))[
                "reason"
            ],
            "missing",
        )

    def test_risk_reserve(self):
        records = [(i, 3, {"risk": 300, "pnl": -300}) for i in range(5)]
        with patch.object(Path, "exists", return_value=False):
            result = lab.account(records, Path("STOP"))
        self.assertEqual(result["net"], -900)
        self.assertEqual(result["denied"]["drawdown"], 2)

    def test_no_data_no_selection(self):
        self.assertIsNone(lab.choose([], Path("STOP")))
