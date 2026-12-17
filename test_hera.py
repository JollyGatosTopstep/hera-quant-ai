import sqlite3
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import hera as h


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.kill = Path(temp.name) / "STOP"
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.desk = h.Commander(self.db, self.kill)
        self.rules = h.Rules()
        self.risk = h.RiskOfficer(self.rules, self.kill)

    def test_invalid_limits(self):
        for v in [False, 0, -1, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                h.Rules(fee=v)

    def test_daily(self):
        self.risk.settle(-450)
        self.assertEqual(self.risk.approve(1, 85), "daily")
        self.risk.reset()
        self.assertEqual(self.risk.approve(1, 85), "approved")

    def test_trailing(self):
        self.risk.settle(300)
        self.risk.reset()
        self.risk.settle(-920)
        self.risk.reset()
        self.assertEqual(self.risk.approve(1, 85), "drawdown")

    def test_limits(self):
        for qty, cost in [(0, 85), (2, 85), (1, 201)]:
            self.assertEqual(self.risk.approve(qty, cost), "size")
        for _ in range(5):
            self.risk.settle(1)
        self.assertEqual(self.risk.approve(1, 85), "frequency")

    def test_kill(self):
        self.kill.touch()
        self.assertEqual(self.risk.approve(1, 85), "kill")

    def test_contracts(self):
        for symbol, expected in zip(
            ["NQ", "MNQ", "ES", "MES", "GC", "MGC", "YM", "MYM"],
            [85, 13, 205, 25, 165, 21, 85, 13],
        ):
            qty, cost = h.PortfolioManager().size(self.rules, *h.CONTRACTS[symbol])
            self.assertEqual(cost, expected)
            self.assertEqual(qty, int(cost <= 200))

    def test_no_live(self):
        with self.assertRaises(ValueError):
            self.desk.run([], "NQ", "FVG", self.rules, "live")

    def test_macd_veto(self):
        self.assertEqual(
            h.StrategyValidator().validate({"FVG": 1, "MACD": -1}, "FVG"), 0
        )

    def test_naive_time(self):
        self.kill.write_text("timestamp\n2024-01-01T00:00\n")
        csv = self.kill.with_suffix(".csv")
        self.kill.rename(csv)
        with self.assertRaises(ValueError):
            h.load(csv, "NQ")

    @patch.object(
        h.PaperExecutionTrader, "execute", return_value=(None, None, "mock", 0)
    )
    @patch.object(h.QuantResearcher, "signals", return_value={"FVG": 1, "MACD": 0})
    def test_sequence(self, signals, execute):
        # Clock tokens only. No quotes or market outcomes.
        start = datetime(2024, 1, 2, 15, tzinfo=UTC)
        tokens = [
            h.Bar(start + timedelta(minutes=i), *[None] * 5) for i in (0, 1, 3, 1440)
        ]
        report = self.desk.run(tokens, "NQ", "FVG", self.rules, "backtest")
        self.assertEqual(report["bars"], 3)
        self.assertEqual(signals.call_count, 3)
        execute.assert_called_once()
        self.assertIs(execute.call_args.args[0], tokens[1])
        self.assertEqual(
            self.db.execute("select signal_time,fill_bar from journal").fetchone(),
            tuple(b.t.isoformat() for b in tokens[:2]),
        )


class MNQTests(unittest.TestCase):
    def test_offsets(self):
        r = h.default_rules("MNQ")
        self.assertEqual(h.PortfolioManager().size(r, *h.CONTRACTS["MNQ"]), (3, 100))
        self.assertEqual(h.Bracket.offsets(r, *h.CONTRACTS["MNQ"]), (46.5, 257, 50))
        self.assertIsNone(h.default_rules("NQ").target_usd)

    def test_order_math(self):
        # Relative tick offsets only, no historical quotes.
        from types import SimpleNamespace

        for side in (1, -1):

            def position():
                return h.Bracket.open(0, side, h.default_rules("MNQ"), 0.25, 2)

            def movement(a, b, opening=0):
                return SimpleNamespace(
                    o=opening * side,
                    l=min(a * side, b * side),
                    h=max(a * side, b * side),
                )

            self.assertEqual(position().advance(movement(-47, 258))[2:], ("stop", -300))
            self.assertEqual(position().advance(movement(0, 257))[2:], ("target", 1521))
            self.assertEqual(
                position().advance(movement(-60, -52, -55))[2:], ("stop", -351)
            )
            pos = position()
            self.assertIsNone(pos.advance(movement(-10, 60)))
            self.assertEqual(pos.stop, 10 * side)
            self.assertEqual(pos.advance(movement(9, 30, 20))[2:], ("trail", 39))

    def test_reject_insufficient_budget(self):
        with self.assertRaises(ValueError):
            h.PortfolioManager().size(
                h.Rules(trade=1, target_usd=1520, trail_usd=300), 0.25, 2
            )


class MorningRangeTests(unittest.TestCase):
    # Normalized boundary comparisons, no market quotes or performance claims.
    def setUp(self):
        from types import SimpleNamespace

        self.inside = SimpleNamespace(h=1, l=-1, c=0)
        self.above = SimpleNamespace(h=2, l=0, c=2)
        self.below = SimpleNamespace(h=0, l=-2, c=0)
        self.both = SimpleNamespace(h=2, l=-2, c=0)
        self.range = h.MorningRange()
        for minute in range(492, 552):
            self.assertEqual(self.range.observe(self.inside, minute), 0)

    def test_failed_high(self):
        self.assertEqual(self.range.observe(self.above, 555), 0)
        self.assertEqual(self.range.observe(self.inside, 556), -1)
        self.assertEqual(self.range.target(-1), -1)
        self.assertEqual(self.range.observe(self.inside, 557), 0)

    def test_failed_low_without_macd_filter(self):
        side = self.range.observe(self.below, 552)
        self.assertEqual(side, 1)
        self.assertEqual(self.range.target(side), 1)
        self.assertEqual(
            h.StrategyValidator().validate({"TBR": side, "MACD": -1}, "TBR"), 1
        )

    def test_no_trade(self):
        self.assertEqual(self.range.observe(self.inside, 552), 0)
        self.assertEqual(self.range.observe(self.both, 553), 0)
        self.assertEqual(self.range.observe(self.below, 599), 0)
        incomplete = h.MorningRange()
        for minute in range(493, 552):
            incomplete.observe(self.inside, minute)
        self.assertEqual(incomplete.observe(self.below, 552), 0)

    def test_one_per_day(self):
        # Normalized offsets and mocked execution only.
        start = datetime(2024, 7, 2, 8, 12, tzinfo=h.ET)
        bars = [
            h.Bar(start + timedelta(minutes=i), 0, 10, -11 if i >= 60 else -10, 0, 0)
            for i in [*range(70), 1440]
        ]
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(h.Bracket, "advance", return_value=(None, None, "mock", 0)),
        ):
            report = h.Commander(db, Path(tmp) / "STOP").run(
                bars, "MNQ", "TBR", h.default_rules("MNQ"), "paper"
            )
        self.assertEqual(report["fills"], 1)
        self.assertEqual(
            db.execute("select fill_bar from journal").fetchone()[0],
            bars[61].t.isoformat(),
        )


class ResearchTests(unittest.TestCase):
    # Relative boundaries, not market observations.
    def box(self, **kwargs):
        from types import SimpleNamespace

        box = h.ResearchRange(h.ResearchOptions(**kwargs))
        for m in range(492, 552):
            box.observe(SimpleNamespace(h=1, l=-1), m)
        return box

    def test_window(self):
        from types import SimpleNamespace

        high = SimpleNamespace(h=2, l=0, c=0.5)
        box = self.box()
        self.assertEqual(box.observe(high, 555), 0)
        self.assertEqual(box.observe(SimpleNamespace(h=1, l=0, c=0.5), 570), 0)
        self.assertEqual(box.observe(high, 571), -1)
        self.assertEqual(self.box(wait_open=False).observe(high, 555), -1)
        self.assertEqual(self.box().observe(high, 599), 0)

    def test_width(self):
        self.assertEqual(self.box(min_points=3).status, "narrow")
        self.assertEqual(self.box(max_points=1).status, "wide")
        self.assertEqual(self.box(min_points=2, max_points=2).status, "waiting")
        for x in [-1, float("inf"), True]:
            with self.assertRaises(ValueError):
                self.box(min_points=x)
        with self.assertRaises(ValueError):
            self.box(min_points=2, max_points=1)

    def test_midpoint(self):
        from types import SimpleNamespace

        for side in (-1, 1):
            for c in [-0.5, 0, 0.5]:
                box = self.box(midpoint=True)
                result = box.observe(
                    SimpleNamespace(
                        h=2 if side < 0 else 1, l=-2 if side > 0 else -1, c=c
                    ),
                    570,
                )
                self.assertEqual(result, side if c * side < 0 else 0)
