"""Hera 4.1. Predefined MNQ research grid, no deployment path."""

import argparse
import json
import math
import sqlite3
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path
from statistics import mean

from desk4 import RULES, WINDOWS, load_days, moods, scan
from hera import ET, Bracket, RiskOfficer, load, stats

MODELS = ("CISD", "CISD+C1", "MSS", "Break", "Retest")
STOPS = ("25pt", "Swing", "ATR")
GRID = list(product(("London", "NY"), MODELS, STOPS, (1, 2, 3)))


def breakout(rows, w):
    name, start, opening, cut, _ = w
    box = [rows[i][0] for i in range(start, start + 60) if i in rows]
    if len(box) != 60:
        return {}
    h = max(b.h for b in box)
    l = min(b.l for b in box)
    if h <= l:
        return {}
    out = {}
    side = 0
    armed = False
    for i in range(start + 60, cut - 1):
        if i not in rows:
            break
        b = rows[i][0]
        prev = rows[i - 1][0]
        if (b.h > h and (side < 0 or b.l < l)) or (b.l < l and side > 0):
            break
        if b.h > h:
            side = 1
        if b.l < l:
            side = -1
        if not side or i < opening:
            continue
        edge = h if side == 1 else l
        if side * (b.c - edge) <= 0:
            armed = False
            continue

        def signal(bar, minute, direction, edge=edge):
            return {
                "session": name,
                "edge": edge,
                "minute": minute,
                "side": direction,
                "stop": bar.l if direction == 1 else bar.h,
            }

        if (
            armed
            and side * ((b.l if side == 1 else b.h) - edge) <= 0.15 * (h - l)
            and side * (b.c - b.o) > 0
        ):
            out["Retest"] = signal(b, i, side)
            break
        if (
            i > opening
            and side * (prev.c - edge) > 0
            and side * (b.c - (prev.h if side == 1 else prev.l)) > 0
        ):
            armed = True
            out.setdefault("Break", signal(b, i, side))
    return out


def peer_filter(rows, peer, w, s):
    # Exact closed minutes only. Require divergence on reversals, agreement on breaks.
    start = w[1]
    end = s["minute"]
    d = s["side"]
    if any(i not in peer or peer[i].t != rows[i][0].t for i in range(start, end + 1)):
        return False
    box = [peer[i] for i in range(start, start + 60)]
    after = [peer[i] for i in range(start + 60, end + 1)]
    high = max(b.h for b in after) > max(b.h for b in box)
    low = min(b.l for b in after) < min(b.l for b in box)
    if "target" in s:
        return not (low if d == 1 else high)
    return (high and not low) if d == 1 else (low and not high)


def simulate(rows, s, end, stop, q, kill):
    i = s["minute"] + 1
    d = s["side"]
    if i not in rows:
        return {"reason": "missing"}
    price = rows[i][0].o
    if "edge" in s and d * (price - s["edge"]) <= 0:
        return {"reason": "back_inside"}
    if stop == "ATR":
        tr = []
        for j in range(i - 14, i):
            b = rows[j][0]
            c = rows[j - 1][0].c
            tr.append(max(b.h, c) - min(b.l, c))
        distance = math.ceil(6 * mean(tr)) / 4
    else:
        distance = 25 if stop == "25pt" else d * (price - s["stop"])
    rules = replace(RULES, contracts=q)
    cost = q * (2 * distance + rules.fee + rules.slip_ticks)
    if distance <= 0 or cost > rules.trade:
        return {"reason": "budget"}
    target = s.get("target", price + 2 * d * distance)
    if d * (target - price) * 2 <= rules.fee + rules.slip_ticks:
        return {"reason": "target"}
    pos = Bracket.open(price, d, rules, 0.25, 2)
    pos.stop = price - d * distance
    if d * (pos.target - target) > 0:
        pos.target = target
    for j in range(i, end):
        if kill.exists():
            raise RuntimeError("STOP")
        if j not in rows:
            raise ValueError(f"Missing open position minute {rows[i][0].t} {j}")
        result = pos.advance(rows[j][0], j == end - 1)
        if result:
            entry, exit_price, reason, pnl = result
            return {
                "reason": reason,
                "risk": cost,
                "pnl": pnl,
                "side": d,
                "signal": i - 1,
                "fill": i,
                "exit_minute": j,
                "entry": entry,
                "exit": exit_price,
                "tp": pos.target,
                "distance": distance,
            }
    raise ValueError("Invalid window")


def account(records, kill):
    risk = RiskOfficer(RULES, kill)
    fills = []
    denied = Counter()
    for day, q, event in records:
        if kill.exists():
            raise RuntimeError("STOP")
        risk.reset()
        if "pnl" not in event:
            denied[event["reason"]] += 1
            continue
        result = risk.approve(q, event["risk"] / q)
        if result != "approved":
            denied[result] += 1
            continue
        risk.settle(event["pnl"])
        fills.append((day, event["pnl"]))
    return {
        **stats([x[1] for x in fills]),
        "last": fills[-1][0] if fills else None,
        "denied": dict(denied),
        "fills": fills,
    }


def evaluate(data, key, kill):
    return account(
        ((day, key[-1], events.get(key, {"reason": "none"})) for day, events in data),
        kill,
    )


def choose(training, kill):
    candidates = []
    for key in GRID:
        r = evaluate(training, key, kill)
        if r["trades"] >= 15 and r["net"] > 0 and not r["denied"].get("drawdown"):
            candidates.append((r["net"] / (300 + r["max_drawdown"]), key))
    return max(candidates)[1] if candidates else None


def walk(data, kill):
    folds = []
    chain = []
    for i in range(100, len(data) - 49, 50):
        k = choose(data[i - 100 : i], kill)
        test = data[i : i + 50]
        folds.append(
            {
                "start": test[0][0],
                "end": test[-1][0],
                "pick": k,
                "test": evaluate(test, k, kill) if k else None,
            }
        )
        if k:
            chain.extend(
                (day, k[-1], ev.get(k, {"reason": "none"})) for day, ev in test
            )
    return folds, account(chain, kill)


def load_peer(path):
    days = {}
    for b in load(path, "MES", require_symbol=True):
        t = b.t.astimezone(ET)
        days.setdefault(t.date().isoformat(), {})[60 * t.hour + t.minute] = b
    if not days:
        raise ValueError("Empty MES feed")
    return days


def research(paths, kill, peers=None):
    data = []
    symbols = {}
    for path in paths:
        for day, symbol, rows in load_days(path):
            if kill.exists():
                raise RuntimeError("STOP")
            if data and day <= data[-1][0]:
                raise ValueError("Dates out of order")
            symbols[day] = symbol
            states = moods(rows)
            events = {}
            for w in WINDOWS:
                sig, _status = scan(rows, w, states)
                sig.update(breakout(rows, w))
                for model in MODELS:
                    s = sig.get(model)
                    if not s:
                        continue
                    if peers is not None and not peer_filter(
                        rows, peers.get(day, {}), w, s
                    ):
                        continue
                    for stop, q in product(STOPS, (1, 2, 3)):
                        events[(w[0], model, stop, q)] = simulate(
                            rows, s, w[-1], stop, q, kill
                        )
            data.append((day, events))
    if not data or len(data) % 150:
        raise ValueError("Incomplete development set")
    folds, continuous = walk(data, kill)
    results = []
    for k in GRID:
        result = evaluate(data, k, kill)
        blocks = [
            evaluate(data[i : i + 50], k, kill)["net"] for i in range(0, len(data), 50)
        ]
        results.append({"config": k, "blocks": blocks, **result})
    return {
        "days": len(data),
        "symbols": symbols,
        "folds": folds,
        "continuous": continuous,
        "results": results,
        "peer": peers is not None,
        "journal": [[day, list(k), e] for day, ev in data for k, e in ev.items()],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("paths", nargs="+")
    p.add_argument("--mes", type=Path)
    args = p.parse_args()
    dest = Path("reports4")
    dest.mkdir(exist_ok=True)
    with sqlite3.connect(dest / "lab41.sqlite") as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS trials(id INTEGER PRIMARY KEY, created DEFAULT CURRENT_TIMESTAMP, status, payload)"
        )
        key = db.execute("INSERT INTO trials(status) VALUES('started')").lastrowid
        db.commit()
        try:
            r = research(
                args.paths, Path("STOP"), load_peer(args.mes) if args.mes else None
            )
            db.execute(
                "UPDATE trials SET status='development',payload=? WHERE id=?",
                (json.dumps(r), key),
            )
        except Exception as exc:
            db.execute(
                "UPDATE trials SET status='failed',payload=? WHERE id=?",
                (str(exc), key),
            )
            db.commit()
            raise
    from report41 import render

    (dest / "lab41.html").write_text(render(r), encoding="utf8")
    print(
        r["days"],
        len(r["results"]),
        {k: v for k, v in r["continuous"].items() if k != "fills"},
    )
