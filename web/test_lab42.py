import unittest
from pathlib import Path
from unittest.mock import patch

import lab42 as lab


class BudgetTests(unittest.TestCase):
    def test_whole_contract(self):
        self.assertEqual(len(set(lab.GRID)), 42)
        self.assertTrue(all(q == 3 for q, _, a in lab.GRID if a.startswith("Scale")))

    def test_no_trade(self):
        r = lab.evaluate([(i, {}) for i in range(150)], Path("not-a-stop-file"))
        self.assertIsNone(r["folds"][0]["key"])
        self.assertEqual(r["continuous"]["trades"], 0)

    def test_pause(self):
        with patch.object(Path, "exists", return_value=False):
            r = lab.account(
                ((i, (1, 50, "Pause"), {"risk": 50, "pnl": -50}) for i in range(6)),
                Path("STOP"),
            )
        self.assertEqual([f[0] for f in r["fills"]], [0, 1, 2, 5])

    def test_budget(self):
        with (
            patch.object(Path, "exists", return_value=False),
            self.assertRaises(ValueError),
        ):
            lab.account([(0, (1, 50, "Base"), {"risk": 51, "pnl": 1})], Path("STOP"))

    def test_gap(self):
        self.assertEqual(
            lab.simulate({}, (570, 1, 0, 0), lab.GRID[0], None)["reason"], "gap"
        )

    def test_kill(self):
        with (
            patch.object(Path, "exists", return_value=True),
            self.assertRaises(RuntimeError),
        ):
            lab.account([(0, None, None)], Path("STOP"))
