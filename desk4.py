"""Offline MNQ development replay. No broker transports."""

import argparse
import itertools
import json
import sqlite3
from datetime import timedelta
from math import isfinite
from pathlib import Path
from statistics import pstdev

import pandas as pd

from astra_study import RULES, score
from hera import ET, Bar, Bracket, PortfolioManager, RiskOfficer, stats

WINDOWS = (("London", 72, 180, 240, 480), ("NY", 492, 570, 600, 960))
MODELS = ("CISD", "MSS", "CHoCH", "CISD+C1", "CISD+Mood")
MIN = timedelta(minutes=1)


def load_days(path):
    f = pd.read_csv(path)
    f.index = pd.to_datetime(f.timestamp, utc=True)
    local = f.index.tz_convert(ET)
    if (
        f.empty
        or f.index.has_duplicates
        or not f.index.is_monotonic_increasing
        or not (f.index == f.index.floor("min")).all()
        or not f.symbol.str.fullmatch(r"MNQ[HMUZ]\d", na=False).all()
        or f.eligible.dtype != bool
    ):
        raise ValueError("Expected astra_data MNQ minutes")
    for row in f.itertuples():
        if not all(
            isfinite(x) for x in (row.open, row.close, row.high, row.low, row.volume)
        ) or not (
            0
            < row.low
            <= min(row.open, row.close)
            <= max(row.open, row.close)
            <= row.high
            and row.volume >= 0
        ):
            raise ValueError("Invalid OHLCV")
    f["minute"] = local.hour * 60 + local.minute
    f = f.join(score(f))
    days = sorted(f.loc[f.eligible, "day"].unique())
    if len(days) < 165:
        raise ValueError("Need warmup and development days")
    for day, g in f[f.day.isin(days[-150:]) & f.minute.between(0, 959)].groupby("day"):
        if (
            g.symbol.nunique() != 1
            or not (g.index.tz_convert(ET).strftime("%Y-%m-%d") == day).all()
        ):
            raise ValueError("Mixed contract or date")
        yield (
            day,
            g.symbol.iloc[0],
            {
                x.minute: (
                    Bar(
                        x.Index.to_pydatetime(),
                        x.open,
                        x.high,
                        x.low,
                        x.close,
                        x.volume,
                    ),
                    int(x.long),
                    int(x.short),
                )
                for x in g.itertuples()
            },
        )


def mood(closes):
    changes = [(b / a - 1) * 10000 for a, b in itertools.pairwise(closes)]
    if sum(changes) <= -100:
        return "FREE FALL"
    if pstdev(changes) >= 8:
        return "NERVOUS"
    return "CALM" if abs(sum(changes)) > 0.25 * sum(map(abs, changes)) else "RANGING"


def moods(rows):
    last = active = "UNKNOWN"
    out = {}
    for end in range(59, 960, 60):
        vals = [rows[i][0].c for i in range(end - 59, end + 1) if i in rows]
        raw = mood(vals) if len(vals) == 60 else "UNKNOWN"
        if raw == "UNKNOWN" or raw == last:
            active = raw
        last = raw
        out[end] = (raw, active)
    return out


def structure(history, d, method):
    # Called only when a new sweep extreme closes.
    if method == "CISD":
        level = None
        for b in reversed(history[-151:]):
            if d * (b.c - b.o) < 0:
                level = b.o
            elif level is not None:
                break
        return level
    k = 3 if method == "MSS" else 1
    v = [b.h if d == 1 else -b.l for b in history[-151 - k :]]
    for j in range(len(v) - 1 - k, k - 1, -1):
        if v[j] > max(v[j - k : j]) and v[j] > max(v[j + 1 : j + k + 1]):
            return d * v[j]
    return None


def scan(rows, window, states):
    name, start, opening, cut, _end = window
    hist = []
    hi = lo = None
    d = 0
    ext = None
    levels = {}
    signals = {}
    for i in range(start, cut - 1):
        if i not in rows:
            return signals, "gap"
        b, long, short = rows[i]
        hist.append(b)
        if i < start + 60:
            hi = max(hi, b.h) if i > start else b.h
            lo = min(lo, b.l) if i > start else b.l
            continue
        up = b.h > hi
        down = b.l < lo
        if hi <= lo or (up and down) or (up and d == 1) or (down and d == -1):
            return signals, "invalid"
        if up or down:
            d = -1 if up else 1
        if not d:
            continue
        edge = b.l if d == 1 else b.h
        if ext is None or d * (edge - ext) < 0:
            ext = edge
            levels = {m: structure(hist, d, m) for m in MODELS[:3]}
        if i < opening:
            continue
        raw, active = states[(i + 1) // 60 * 60 - 1]
        c1 = long if d == 1 else short
        for m in MODELS:
            level = levels[m.split("+")[0]]
            if (
                m in signals
                or level is None
                or d * (level - ext) <= 0
                or d * (b.c - level) <= 0
            ):
                continue
            if m.endswith("C1") and c1 < 70:
                continue
            if m.endswith("Mood") and (
                active != "RANGING" or raw in ("FREE FALL", "NERVOUS")
            ):
                continue
            signals[m] = {
                "session": name,
                "minute": i,
                "side": d,
                "stop": ext,
                "target": level + 2 * (level - ext),
                "mood": active,
                "c1": c1,
            }
    return signals, "end"


def execute(rows, s, end, risk):
    i = s["minute"] + 1
    d = s["side"]
    if i not in rows:
        return {"reason": "entry_gap"}
    b = rows[i][0]
    qty, cost = PortfolioManager().size(RULES, 0.25, 2)
    decision = risk.approve(qty, cost)
    if decision != "approved":
        return {"reason": decision}
    pos = Bracket.open(b.o, d, RULES, 0.25, 2)
    if (
        d * (b.o - s["stop"]) <= 0
        or d * (s["target"] - b.o) <= 2 * RULES.slip_ticks * 0.25 + RULES.fee / 2
    ):
        return {"reason": "invalid_open"}
    if d * (s["stop"] - pos.stop) > 0:
        pos.stop = s["stop"]
    if d * (s["target"] - pos.target) < 0:
        pos.target = s["target"]
    initial = pos.stop
    for j in range(i, end):
        if risk.kill.exists():
            raise RuntimeError("STOP")
        if j not in rows:
            raise ValueError(f"Open position data gap {b.t} minute {j}")
        r = pos.advance(rows[j][0], j == end - 1)
        if r:
            entry, exit_price, reason, pnl = r
            risk.settle(pnl)
            return {
                "fill": i,
                "exit_minute": j,
                "entry": entry,
                "exit": exit_price,
                "initial_stop": initial,
                "tp": pos.target,
                "reason": reason,
                "pnl": pnl,
            }


def run(paths, kill):
    risks = {m: RiskOfficer(RULES, kill) for m in MODELS}
    blocks = []
    events = []
    days = []
    regimes = []
    for path in paths:
        for day, symbol, rows in load_days(path):
            if kill.exists():
                raise RuntimeError("STOP")
            if days and day <= days[-1]:
                raise ValueError("Overlapping dates")
            if len(days) % 50 == 0:
                diagnostic = {m: RiskOfficer(RULES, kill) for m in MODELS}
                blocks.append({"start": day, "models": {m: [] for m in MODELS}})
            days.append(day)
            states = moods(rows)
            regimes.append([day, states])
            for risk in [*risks.values(), *diagnostic.values()]:
                risk.reset()
            for w in WINDOWS:
                signals, status = scan(rows, w, states)
                for m, signal in signals.items():
                    if not diagnostic[m].count:
                        outcome = execute(rows, signal, w[-1], diagnostic[m])
                        blocks[-1]["models"][m].append(
                            {"day": day, **signal, **outcome}
                        )
                for m, risk in risks.items():
                    if risk.count:
                        continue
                    s = signals.get(m)
                    result = execute(rows, s, w[-1], risk) if s else {"reason": status}
                    events.append(
                        dict(
                            day=day,
                            symbol=symbol,
                            model=m,
                            session=w[0],
                            **(
                                {}
                                if not s
                                else {k: v for k, v in s.items() if k != "session"}
                            ),
                            **result,
                        )
                    )
    summary = {}
    for m in MODELS:
        ledger = [e for e in events if e["model"] == m]
        summary[m] = dict(
            **stats([e["pnl"] for e in ledger if "pnl" in e]),
            blocked=sum(e["reason"] == "drawdown" for e in ledger),
            gaps=sum("gap" in e["reason"] for e in ledger),
        )
    return {
        "blocks": blocks,
        "days": len(days),
        "start": days[0],
        "end": days[-1],
        "summary": summary,
        "events": events,
        "regimes": regimes,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("paths", type=Path, nargs="+")
    p.add_argument("--out", type=Path, default=Path("reports4"))
    args = p.parse_args()
    args.out.mkdir(exist_ok=True)
    with sqlite3.connect(args.out / "lab.sqlite") as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS replay(id INTEGER PRIMARY KEY, created DEFAULT CURRENT_TIMESTAMP, status, result)"
        )
        key = db.execute("INSERT INTO replay(status) VALUES('started')").lastrowid
        db.commit()
        try:
            r = run(args.paths, Path("STOP"))
        except Exception as exc:
            db.execute(
                "UPDATE replay SET status='failed',result=? WHERE id=?", (str(exc), key)
            )
            db.commit()
            raise
        db.execute(
            "UPDATE replay SET status='research',result=? WHERE id=?",
            (json.dumps(r), key),
        )
    print(r["summary"])
    from report4 import render

    (args.out / "index.html").write_text(render(r), encoding="utf8")
