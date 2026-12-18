import unittest
from types import SimpleNamespace
from datetime import datetime, UTC, timedelta
import hera as h


class AdvancedTests(unittest.TestCase):
    """Normalized offsets for boundary tests only."""

    def bar(self, minute, high=4, low=-4, close=0):
        return SimpleNamespace(
            t=datetime(2024, 1, 1, tzinfo=UTC) + timedelta(minutes=minute),
            h=high,
            l=low,
            c=close,
        )

    def box(self, **opts):
        box = h.AdvancedRange(h.AdvancedOptions(**opts), 1)
        for i in range(492, 552):
            bar = self.bar(i)
            box.check(bar, i, {}, bar)
        return box

    def test_shallow_and_dual(self):
        for high, low, reason in [(5, -3, "shallow"), (7, -7, "ambiguous")]:
            box = self.box()
            self.assertEqual(
                box.check(self.bar(570, high, low), 570, {"MSS": -1}, None), 0
            )
            self.assertEqual(box.status, reason)

    def test_confirmation_and_expiry(self):
        for key in ("MSS", "IFVG", "FVG"):
            box = self.box()
            self.assertEqual(box.check(self.bar(570, 6), 570, {key: 1}, None), 0)
            self.assertEqual(box.check(self.bar(571), 571, {key: -1}, None), -1)
            self.assertEqual(box.check(self.bar(572), 572, {key: -1}, None), 0)
        box = self.box(confirm_bars=1)
        box.check(self.bar(570, 6), 570, {}, None)
        self.assertEqual(box.check(self.bar(571), 571, {"MSS": -1}, None), 0)
        self.assertEqual(box.status, "expired")

    def test_smt(self):
        for ref, side in [
            (self.bar(570), 1),
            (self.bar(570, 4, -5), 0),
            (None, 0),
            (self.bar(569), 0),
        ]:
            box = self.box(smt=True)
            self.assertEqual(
                box.check(self.bar(570, 4, -6), 570, {"IFVG": 1}, ref), side
            )

    def test_preopen(self):
        for wait, want in [(True, 0), (False, -1)]:
            box = self.box(wait_open=wait, confirmation="off")
            self.assertEqual(box.check(self.bar(555, 6), 555, {}, None), want)

    def test_cost_aware_breakeven(self):
        for side in (-1, 1):
            pos = h.Bracket.open(0, side, h.default_rules("MNQ"), 0.25, 2)
            original = pos.stop
            b = self.bar(570, 60, -60)
            h.protect(pos, b, 0.25, 100, 0)
            self.assertEqual(pos.stop, original)
            h.protect(pos, b, 0.25, 100, 1)
            self.assertEqual(pos.close(pos.stop, pos.reason)[-1], 0)
            pos.stop = side * 10
            h.protect(pos, b, 0.25, 100, 1)
            self.assertEqual(pos.stop, side * 10)

    def test_summary(self):
        self.assertEqual(
            h.stats([5, -4, -2, 3]),
            {"trades": 4, "net": 2, "win_pct": 50, "payoff": 1.333, "max_drawdown": 6},
        )
        self.assertIsNone(h.stats([])["win_pct"])

    def test_bad_config(self):
        for kwargs in [
            {"confirmation": "other"},
            {"sweep_ticks": 0},
            {"breakeven_r": -1},
            {"confirm_bars": 1.2},
            {"min_rr": float("nan")},
        ]:
            with self.assertRaises(ValueError):
                h.AdvancedOptions(**kwargs)
