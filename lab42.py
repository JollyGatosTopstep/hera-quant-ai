"""MNQ NY controlled ablations. Offline, one attempt per sample day."""

import argparse
import json
import sqlite3
from collections import Counter
from dataclasses import replace
from pathlib import Path

from desk4 import RULES, load_days, structure
from hera import Bracket, RiskOfficer, stats

BUDGETS = ((1, 50), (1, 75), (1, 100), (3, 300))
ARMS = ("Base", "Early", "Late", "Narrow", "3CR", "C60", "C70", "C80", "BE", "Pause")
GRID = [(q, b, a) for q, b in BUDGETS for a in ARMS] + [
    (3, 300, "Scale"),
    (3, 300, "ScaleBE"),
]


def signals(rows):
    hist = []
    out = {}
    d = 0
    ext = level = pivot = None
    for i in range(492, 599):
        if i not in rows:
            break
        b, long, short = rows[i]
        hist.append(b)
        if i < 552:
            if i == 551:
                hi = max(x.h for x in hist)
                lo = min(x.l for x in hist)
                if hi <= lo:
                    break
            continue
        up = b.h > hi
        down = b.l < lo
        if (up and down) or (up and d == 1) or (down and d == -1):
            break
        if up or down:
            d = -1 if up else 1
        if not d:
            continue
        edge = b.l if d == 1 else b.h
        if ext is None or d * (edge - ext) < 0:
            ext = edge
            level = structure(hist, d, "CISD")
            pivot = None
        left, mid = hist[-3:-1]
        if d == 1 and mid.l == ext and mid.l < min(left.l, b.l):
            pivot = mid.h
        if d == -1 and mid.h == ext and mid.h > max(left.h, b.h):
            pivot = mid.l
        if i < 570 or level is None or d * (level - ext) <= 0 or d * (b.c - level) <= 0:
            continue
        c1 = long if d == 1 else short
        arms = [
            "Base",
            "BE",
            "Pause",
            "Scale",
            "ScaleBE",
            "Early" if i + 1 < 585 else "Late",
        ]
        if hi - lo < 100:
            arms.append("Narrow")
        if pivot is not None and d * (b.c - pivot) > 0 and lo < b.c < hi:
            arms.append("3CR")
        arms.extend(f"C{x}" for x in (60, 70, 80) if c1 >= x)
        for a in arms:
            out.setdefault(a, (i, d, ext, level + 2 * (level - ext)))
    return out


def simulate(rows, s, key, kill):
    q, budget, arm = key
    i, d, ext, target = s
    if i + 1 not in rows:
        return {"reason": "gap"}
    raw = rows[i + 1][0].o
    r = replace(RULES, contracts=q, trade=budget)
    pos = Bracket.open(raw, d, r, 0.25, 2)
    if d * (raw - ext) <= 0 or d * (target - raw) <= 3.5:
        return {"reason": "invalid"}
    pos.stop = raw - d * min(abs(raw - pos.stop), abs(raw - ext))
    pos.target = raw + d * min(abs(pos.target - raw), abs(target - raw))
    risk = -pos.close(pos.stop, "stop")[-1]
    one = raw + d * (risk / (2 * q) + 3.5)
    scale = arm.startswith("Scale") and d * (pos.target - one) > 0
    initial = pos.stop
    partial = 0
    partial_at = None
    for j in range(i + 1, 960):
        if kill.exists():
            raise RuntimeError("STOP")
        if j not in rows:
            raise ValueError("Gap during trade")
        bar = rows[j][0]
        result = pos.advance(bar, False)
        # The shared bracket resolves stop before target. Never book partials on ambiguous stops.
        hit = d * ((bar.h if d == 1 else bar.l) - one) >= 0
        if hit and (not result or result[2] == "target"):
            if scale:
                partial = replace(pos, qty=1).close(one, "partial")[-1]
                partial_at = j
                pos.qty -= 1
                scale = False
                if result:
                    result = pos.close(pos.target, "target")
            if arm in ("BE", "ScaleBE") and d * (pos.stop - raw) < 3.5:
                pos.stop = raw + d * 3.5
                pos.reason = "breakeven"
        if not result and j == 959:
            result = pos.close(bar.c, "session")
        if result:
            entry, exit_price, reason, pnl = result
            return {
                "reason": reason,
                "signal": i,
                "fill": i + 1,
                "side": d,
                "entry": entry,
                "stop": initial,
                "target": pos.target,
                "exit": exit_price,
                "end": j,
                "partial": partial,
                "partial_at": partial_at,
                "pnl": pnl + partial,
                "risk": risk,
            }
    raise ValueError("Missing exit")


def account(records, kill):
    risk = RiskOfficer(RULES, kill)
    losses = skip = 0
    denied = Counter()
    fills = []
    for day, key, e in records:
        if kill.exists():
            raise RuntimeError("STOP")
        risk.reset()
        if skip:
            skip -= 1
            denied["pause"] += 1
            continue
        if not e or "risk" not in e:
            denied[e["reason"] if e else "none"] += 1
            continue
        q, budget, a = key
        if e["risk"] > budget:
            raise ValueError("Excess initial risk")
        check = risk.approve(q, e["risk"] / q)
        if check != "approved":
            denied[check] += 1
            continue
        risk.settle(e["pnl"])
        fills.append([day, key, e["pnl"]])
        losses = losses + 1 if e["pnl"] < 0 else 0
        if losses >= 3 and a == "Pause":
            skip = 2
            losses = 0
    return {**stats([f[2] for f in fills]), "denied": dict(denied), "fills": fills}


def evaluate(data, kill):
    def replay(chunk, k):
        return account(((day, k, events.get(k)) for day, events in chunk), kill)

    results = [{"key": k, **replay(data, k)} for k in GRID]
    chain = []
    folds = []
    for i in range(100, len(data) - 49, 50):
        options = []
        for k in GRID:
            t = replay(data[i - 100 : i], k)
            if t["trades"] >= 15 and t["net"] > 0 and not t["denied"].get("drawdown"):
                options.append((t["net"] / (300 + t["max_drawdown"]), k))
        pick = max(options)[1] if options else None
        chunk = data[i : i + 50]
        folds.append(
            {
                "date": chunk[0][0],
                "key": pick,
                "result": replay(chunk, pick) if pick else None,
            }
        )
        chain.extend((day, pick, events.get(pick)) for day, events in chunk)
    return {
        "days": len(data),
        "results": results,
        "folds": folds,
        "continuous": account(chain, kill),
        "journal": [[day, k, e] for day, events in data for k, e in events.items()],
    }


def run(paths, kill):
    data = []
    for path in paths:
        for day, _, rows in load_days(path):
            if kill.exists():
                raise RuntimeError("STOP")
            if data and day <= data[-1][0]:
                raise ValueError("Dates out of order")
            sig = signals(rows)
            data.append(
                (
                    day,
                    {
                        k: simulate(rows, sig[k[2]], k, kill)
                        for k in GRID
                        if k[2] in sig
                    },
                )
            )
    if not data or len(data) != 150 * len(paths):
        raise ValueError("Incomplete development sample")
    return evaluate(data, kill)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("paths", nargs="+")
    args = p.parse_args()
    dest = Path("reports4")
    dest.mkdir(exist_ok=True)
    with sqlite3.connect(dest / "lab42.sqlite") as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS trials(id INTEGER PRIMARY KEY, created DEFAULT CURRENT_TIMESTAMP,status,payload)"
        )
        key = db.execute("INSERT INTO trials(status) VALUES('started')").lastrowid
        db.commit()
        try:
            r = run(args.paths, Path("STOP"))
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
    print({k: v for k, v in r["continuous"].items() if k != "fills"})
    from report42 import render

    (dest / "lab42.html").write_text(render(r), encoding="utf8")
