"""Offline, single-contract research desk."""

import argparse
import csv
import json
import math
import os
import sqlite3
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
CONTRACTS = {
    "NQ": (0.25, 20),
    "MNQ": (0.25, 2),
    "ES": (0.25, 50),
    "MES": (0.25, 5),
    "GC": (0.1, 100),
    "MGC": (0.1, 10),
    "YM": (1, 5),
    "MYM": (1, 0.5),
}
STRATEGIES = [
    "TBR",
    "TBR23",
    "FVG",
    "IFVG",
    "MSS",
    "BOS",
    "OTE",
    "AsiaSweep",
    "VWAP",
    "MACD",
]


@dataclass(frozen=True)
class Bar:
    t: datetime
    o: float
    h: float
    l: float
    c: float
    v: float

    @property
    def day(self):
        local = self.t.astimezone(ET)
        return local.date() + timedelta(days=int(local.hour >= 18))


def load(path, symbol):
    with path.open() as f:
        rows = csv.DictReader(f) if path.suffix == ".csv" else map(json.loads, f)
        bars = []
        for r in rows:
            t = datetime.fromisoformat(r["timestamp"])
            if (
                t.tzinfo is None
                or t.second
                or t.microsecond
                or r.get("symbol", symbol) != symbol
            ):
                raise ValueError("Expected aware minute and matching symbol")
            b = Bar(
                t.astimezone(UTC),
                *(float(r[k]) for k in ("open", "high", "low", "close", "volume")),
            )
            if not all(map(math.isfinite, (b.o, b.h, b.l, b.c, b.v))) or not (
                0 < b.l <= min(b.o, b.c) <= max(b.o, b.c) <= b.h and b.v >= 0
            ):
                raise ValueError("Invalid OHLCV")
            if bars and b.t <= bars[-1].t:
                raise ValueError("Non-increasing time")
            bars.append(b)
    return bars


class MarketScout:
    def __init__(self):
        self.history = []
        self.volume = self.value = 0
        self.asia = []

    def observe(self, b):
        self.volume += b.v
        self.value += b.v * (b.h + b.l + b.c) / 3
        if b.t.astimezone(ET).hour >= 20:
            self.asia.append(b)
        self.history = (self.history + [b])[-21:]
        return self.value / self.volume if self.volume else None


class QuantResearcher:
    def __init__(self):
        self.ema = {}
        self.trend = 0
        self.gap = None
        self.count = 0

    def smooth(self, n, x):
        old = self.ema.get(n, x)
        self.ema[n] = old + 2 * (x - old) / (n + 1)
        return self.ema[n]

    def signals(self, scout, b):
        vwap = scout.observe(b)
        past = scout.history[:-1]
        self.count += 1
        macd = self.smooth(14, b.c) - self.smooth(53, b.c)
        signal = self.smooth(5, macd)
        out = {
            "MACD": (macd > signal) - (macd < signal) if self.count >= 57 else 0,
            "VWAP": (b.c > vwap) - (b.c < vwap) if vwap else 0,
        }
        if self.gap:
            side, edge = self.gap
            if side * (b.c - edge) < 0:
                out["IFVG"] = -side
                self.gap = None
        if len(past) >= 2:
            a = past[-2]
            if b.l > a.h or b.h < a.l:
                self.gap = (1, a.h) if b.l > a.h else (-1, a.l)
                out["FVG"] = self.gap[0]
        if len(past) == 20:
            hi = max(x.h for x in past)
            lo = min(x.l for x in past)
            direction = (b.c > hi) - (b.c < lo)
            if direction:
                out["MSS" if self.trend == -direction else "BOS"] = direction
                self.trend = direction
            elif hi > lo and self.trend:
                depth = (hi - b.c if self.trend > 0 else b.c - lo) / (hi - lo)
                if 0.62 <= depth <= 0.79:
                    out["OTE"] = self.trend
        if len(scout.asia) == 240 and b.t.astimezone(ET).hour < 12:
            hi = max(x.h for x in scout.asia)
            lo = min(x.l for x in scout.asia)
            if lo < b.c < hi:
                out["AsiaSweep"] = (b.l < lo) - (b.h > hi)
        return out


class MorningRange:
    """Opening timestamps in New York. A missing minute resets this object."""

    def __init__(self):
        self.count = 0
        self.high = -math.inf
        self.low = math.inf
        self.side = 0

    def observe(self, b, minute):
        if 492 <= minute < 552:
            self.count += 1
            self.high = max(self.high, b.h)
            self.low = min(self.low, b.l)
            return 0
        if self.count != 60 or self.low >= self.high or not 552 <= minute < 599:
            return 0
        high = b.h > self.high
        low = b.l < self.low
        if high and low:
            self.side = 0
            return 0
        if high or low:
            self.side = -1 if high else 1
        if self.low < b.c < self.high:
            signal = self.side
            self.side = 0
            return signal
        return 0

    def target(self, side):
        return self.low if side < 0 else self.high


@dataclass(frozen=True)
class ResearchOptions:
    min_points: float = 0
    max_points: float = 0
    wait_open: bool = True
    midpoint: bool = False

    def __post_init__(self):
        for x in (self.min_points, self.max_points):
            if type(x) not in (int, float) or not math.isfinite(x) or x < 0:
                raise ValueError("Invalid range size")
        if self.max_points and self.max_points < self.min_points:
            raise ValueError("Inverted limits")
        if type(self.wait_open) != bool or type(self.midpoint) != bool:
            raise ValueError("Expected switches")


class ResearchRange(MorningRange):
    """Experimental gates. Never used by the scheduled worker."""

    def __init__(self, options):
        super().__init__()
        self.options = options
        self.status = "incomplete"
        self.sweep = 0

    def observe(self, b, minute):
        if minute < 552:
            super().observe(b, minute)
            if self.count == 60:
                width = self.high - self.low
                if width <= 0 or width < self.options.min_points:
                    self.status = "narrow"
                elif self.options.max_points and width > self.options.max_points:
                    self.status = "wide"
                else:
                    self.status = "waiting"
            return 0
        if self.count != 60 or self.status in ("narrow", "wide") or minute >= 599:
            return 0
        if self.options.wait_open and minute < 570:
            return 0
        side = super().observe(b, minute)
        if self.side or side:
            self.sweep = self.side or side
            self.status = "swept"
        if side:
            if self.options.midpoint and side * (b.c - (self.high + self.low) / 2) >= 0:
                self.status = "midpoint"
                return 0
            self.status = "confirmed"
        return side


class StrategyValidator:
    def validate(self, signals, strategy):
        side = signals.get(strategy, 0)
        if strategy in ("TBR", "TBR23"):
            return side
        return side if side in (-1, 1) and signals["MACD"] != -side else 0


@dataclass(frozen=True)
class Rules:
    trade: int = 200
    daily: int = 500
    trailing: int = 1000
    contracts: int = 1
    trades: int = 5
    stop_ticks: int = 12
    slip_ticks: int = 2
    fee: float = 5
    target_usd: int | None = None
    trail_usd: int | None = None

    def __post_init__(self):
        if (self.target_usd is None) != (self.trail_usd is None):
            raise ValueError("Both target and trail required")
        for k, v in asdict(self).items():
            if k in ("target_usd", "trail_usd") and v is None:
                continue
            if (
                type(v) not in ((int, float) if k == "fee" else (int,))
                or not math.isfinite(v)
                or v <= 0
            ):
                raise ValueError(k)


def default_rules(symbol):
    if symbol == "MNQ":
        return Rules(contracts=3, trade=300, target_usd=1520, trail_usd=300)
    return Rules()


@dataclass
class Bracket:
    side: int
    entry: float
    stop: float
    target: float
    distance: float
    slip: float
    qty: int
    point: float
    fee: float
    reason: str = "stop"

    @staticmethod
    def offsets(r, tick, point):
        step = r.contracts * tick * point
        costs = r.contracts * r.fee + 2 * r.slip_ticks * step
        loss = math.floor((r.trade - costs) / step)
        gain = math.ceil((r.target_usd + costs) / step)
        trail = math.floor(r.trail_usd / step)
        if min(loss, trail) < 1:
            raise ValueError("Risk too small for costs and tick size")
        return loss * tick, gain * tick, trail * tick

    @classmethod
    def open(cls, price, side, r, tick, point):
        loss, gain, distance = cls.offsets(r, tick, point)
        slip = side * r.slip_ticks * tick
        return cls(
            side,
            price + slip,
            price - side * min(loss, distance),
            price + side * gain,
            distance,
            slip,
            r.contracts,
            point,
            r.fee,
        )

    def close(self, price, reason):
        exit_price = price - self.slip
        pnl = self.qty * (self.side * (exit_price - self.entry) * self.point - self.fee)
        return self.entry, exit_price, reason, round(pnl, 2)

    def advance(self, b, session_end=False):
        side = self.side
        best, worst = (b.h, b.l) if side > 0 else (b.l, b.h)
        if side * (b.o - self.stop) <= 0:
            return self.close(b.o, self.reason)
        if side * (b.o - self.target) >= 0:
            return self.close(self.target, "target")
        if side * (worst - self.stop) <= 0:
            return self.close(self.stop, self.reason)
        if side * (best - self.target) >= 0:
            return self.close(self.target, "target")
        if session_end:
            return self.close(b.c, "session")
        # This bar's favorable extreme can tighten only the next bar's stop.
        candidate = best - side * self.distance
        if side * (candidate - self.stop) > 0:
            self.stop = candidate
            self.reason = "trail"


class PortfolioManager:
    def size(self, r, tick, point):
        if r.target_usd:
            loss, _, distance = Bracket.offsets(r, tick, point)
            return r.contracts, (
                min(loss, distance) + 2 * r.slip_ticks * tick
            ) * point + r.fee
        cost = (r.stop_ticks + 2 * r.slip_ticks) * tick * point + r.fee
        return min(r.contracts, int(r.trade // cost)), cost


class RiskOfficer:
    def __init__(self, r, kill):
        self.r, self.kill = r, kill
        self.net = self.high = 0
        self.reset()

    def reset(self):
        self.high = max(self.high, self.net)
        self.today = self.count = 0

    def approve(self, qty, cost):
        r = self.r
        if self.kill.exists():
            return "kill"
        if not 0 < qty <= r.contracts or not 0 < qty * cost <= r.trade:
            return "size"
        if self.count >= r.trades:
            return "frequency"
        if self.today - qty * cost < -r.daily:
            return "daily"
        if self.net - qty * cost <= self.high - r.trailing:
            return "drawdown"
        return "approved"

    def settle(self, pnl):
        self.net = round(self.net + pnl, 2)
        self.today = round(self.today + pnl, 2)
        self.count += 1


class PaperExecutionTrader:
    def execute(self, b, side, qty, tick, point, r):
        slip = side * r.slip_ticks * tick
        entry = b.o + slip
        stop = b.o - side * r.stop_ticks * tick
        hit = b.l <= stop if side > 0 else b.h >= stop
        exit_price = (stop if hit else b.c) - slip
        pnl = round(qty * (side * (exit_price - entry) * point - r.fee), 2)
        return entry, exit_price, "stop" if hit else "close", pnl


class Commander:
    def __init__(self, db, kill):
        self.db, self.kill = db, kill
        db.executescript("""
  CREATE TABLE IF NOT EXISTS trials(id INTEGER PRIMARY KEY, created DEFAULT CURRENT_TIMESTAMP, mode, symbol, strategy, rules, status);
  CREATE TABLE IF NOT EXISTS journal(trial, signal_time, fill_bar, side, qty, decision, entry, exit, reason, pnl);
  """)

    def run(
        self,
        bars,
        symbol,
        strategy,
        r,
        mode,
        observe=None,
        start="",
        end="",
        options=None,
    ):
        if mode not in ("paper", "backtest") or strategy not in STRATEGIES:
            raise ValueError("Unsupported mode or strategy")
        experimental = strategy == "TBR23"
        tbr = strategy in ("TBR", "TBR23")
        if options and not experimental:
            raise ValueError("Research options require TBR23")
        options = ResearchOptions(**(options or {}))
        checklist = {}
        if experimental and symbol not in ("NQ", "MNQ", "ES", "MES"):
            raise ValueError("TBR23 requires Nasdaq or S&P futures")
        if strategy == "TBR" and symbol not in ("NQ", "MNQ"):
            raise ValueError("TBR supports NQ and MNQ")
        tick, point = CONTRACTS[symbol]
        days = sorted({b.day for b in bars})
        if len(days) < 2:
            raise ValueError("Need multiple sessions for holdout")
        split = days[len(days) * 7 // 10]
        if start or end:
            bars = [
                b
                for b in bars
                if b.day < split
                and (not start or str(b.day) >= start)
                and (not end or str(b.day) <= end)
            ]
            if not bars:
                raise ValueError("No development sessions in date range")
        trial = self.db.execute(
            "INSERT INTO trials(mode,symbol,strategy,rules,status) VALUES(?,?,?,?, 'started')",
            (
                mode,
                symbol,
                strategy,
                json.dumps(
                    {
                        **asdict(r),
                        **({"research": asdict(options)} if experimental else {}),
                    }
                ),
            ),
        ).lastrowid
        self.db.commit()
        risk = RiskOfficer(r, self.kill)
        qty, cost = PortfolioManager().size(r, tick, point)
        validator = StrategyValidator()
        trader = PaperExecutionTrader()
        position = None

        def settle(result):
            nonlocal position, fills
            risk.settle(result[-1])
            if experimental:
                audit.update(reason=result[2], pnl=result[3])
            self.db.execute(
                "INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?,?)", order + result
            )
            position = None
            fills += 1

        prev = None
        pending = processed = fills = rejected = 0
        status = "complete"
        for b in bars:
            if b.day >= split:
                break
            if self.kill.exists():
                status = "killed"
                break
            local = b.t.astimezone(ET)
            minute = local.hour * 60 + local.minute
            gap = not prev or prev.day != b.day or b.t - prev.t != timedelta(minutes=1)
            if gap:
                if position:
                    settle(position.close(b.o, "gap"))
                morning = ResearchRange(options) if experimental else MorningRange()
                scout, research = MarketScout(), QuantResearcher()
                pending = 0
            if not prev or prev.day != b.day:
                risk.reset()
            if experimental and local.weekday() < 5 and 492 <= minute < 600:
                audit = checklist.setdefault(
                    str(local.date()), {"status": "incomplete", "count": 0}
                )
                if gap and audit["count"] and "entry" not in audit:
                    audit["status"] = "gap"
            if (
                not position
                and pending
                and local.weekday() < 5
                and (553 <= minute < 600 if tbr else 570 <= minute < 960)
            ):
                decision = risk.approve(qty, cost)
                if tbr and decision == "approved":
                    target = morning.target(pending)
                    if (
                        not morning.low < b.o < morning.high
                        or pending * (target - b.o)
                        <= 2 * r.slip_ticks * tick + r.fee / point
                    ):
                        decision = "invalid_entry"
                if experimental:
                    audit["decision"] = decision
                    if decision == "approved":
                        audit.update(
                            entry=local.strftime("%H:%M"), target=target, side=pending
                        )
                order = (
                    trial,
                    prev.t.isoformat(),
                    b.t.isoformat(),
                    pending,
                    qty,
                    decision,
                )
                if decision != "approved":
                    rejected += 1
                    self.db.execute(
                        "INSERT INTO journal VALUES(?,?,?,?,?,?,?,?,?,?)",
                        order + (None,) * 4,
                    )
                    if decision == "kill":
                        status = "killed"
                        break
                elif tbr:
                    slip = pending * r.slip_ticks * tick
                    if r.target_usd:
                        loss, _, distance = Bracket.offsets(r, tick, point)
                    else:
                        loss, distance = r.stop_ticks * tick, math.inf
                    position = Bracket(
                        pending,
                        b.o + slip,
                        b.o - pending * min(loss, distance),
                        target,
                        distance,
                        slip,
                        qty,
                        point,
                        r.fee,
                    )
                elif r.target_usd:
                    position = Bracket.open(b.o, pending, r, tick, point)
                else:
                    settle(trader.execute(b, pending, qty, tick, point, r))
            if position:
                result = position.advance(b, local.hour == 15 and local.minute == 59)
                if result:
                    settle(result)
            signals = research.signals(scout, b)
            if tbr:
                if not risk.count and not position and local.weekday() < 5:
                    signals[strategy] = morning.observe(b, minute)
                    if experimental and 492 <= minute < 600 and morning.count:
                        audit.update(
                            status=morning.status,
                            count=morning.count,
                            sweep=morning.sweep,
                        )
                        if morning.count == 60:
                            audit.update(
                                high=morning.high,
                                low=morning.low,
                                width=morning.high - morning.low,
                                mid=(morning.high + morning.low) / 2,
                            )
                        if signals[strategy]:
                            audit["signal"] = local.strftime("%H:%M")
                if morning.count == 60 and 551 <= minute < 600:
                    signals["range_high"] = morning.high
                    signals["range_low"] = morning.low
            pending = validator.validate(signals, strategy)
            if observe:
                observe(b, signals, pending, scout, research, risk, qty, cost)
            prev = b
            processed += 1
        if position:
            settle(position.close(prev.c, "kill" if status == "killed" else "end"))
        self.db.execute("UPDATE trials SET status=? WHERE id=?", (status, trial))
        self.db.commit()
        return {
            **(
                {"checklist": checklist, "research": asdict(options)}
                if experimental
                else {}
            ),
            "today": risk.today,
            "drawdown": round(risk.high - risk.net, 2),
            "trial": trial,
            "status": status,
            "mode": mode,
            "symbol": symbol,
            "strategy": strategy,
            "holdout_start": str(split),
            "bars": processed,
            "fills": fills,
            "rejected": rejected,
            "net_usd": risk.net,
        }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["paper", "backtest"])
    p.add_argument("file", type=Path)
    p.add_argument("symbol", choices=CONTRACTS)
    p.add_argument("--strategy", choices=STRATEGIES, default="FVG")
    p.add_argument("--rules", type=Path)
    p.add_argument("--research", type=Path, help="TBR23 JSON gates")
    a = p.parse_args()
    r = Rules(**json.loads(a.rules.read_text())) if a.rules else default_rules(a.symbol)
    db = sqlite3.connect(os.getenv("HERA_DB", "hera.sqlite"))
    try:
        print(
            json.dumps(
                Commander(db, Path(os.getenv("HERA_KILL", "STOP"))).run(
                    load(a.file, a.symbol),
                    a.symbol,
                    a.strategy,
                    r,
                    a.mode,
                    options=json.loads(a.research.read_text()) if a.research else None,
                )
            )
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
