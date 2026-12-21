"""Forward-only MNQ paper worker. No broker or order transport."""

import json
import os
import sqlite3
import time
from contextlib import closing
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import pandas_market_calendars as calendars

from hera import (
    CONTRACTS,
    ET,
    Bracket,
    MorningRange,
    PortfolioManager,
    RiskOfficer,
    StrategyValidator,
    default_rules,
    load,
)

URL = "https://query1.finance.yahoo.com/v8/finance/chart/MNQ=F?interval=1m&range=1d"
MINUTE = timedelta(minutes=1)
RULES = default_rules("MNQ")
TICK, POINT = CONTRACTS["MNQ"]
DONE = ("closed", "no_trade", "halted", "missed")


@lru_cache(maxsize=10)
def end_minute(day):
    schedule = calendars.get_calendar("CME_Equity").schedule(day, day)
    if schedule.empty:
        return 0
    row = schedule.iloc[0]
    start = row.market_open.astimezone(ET)
    if start.date() == day and (start.hour, start.minute) > (8, 12):
        return 0
    end = row.market_close.astimezone(ET)
    return min(960, end.hour * 60 + end.minute)


def yahoo_rows(payload):
    result = payload["chart"]["result"][0]
    if result["meta"]["symbol"] != "MNQ=F" or result["meta"]["dataGranularity"] != "1m":
        raise ValueError("Incorrect instrument or interval")
    # The final provider observation can still be a partial minute.
    quote = result["indicators"]["quote"][0]
    for i, t in enumerate(result["timestamp"][:-1]):
        if t % 60:
            continue
        row = {k: quote[k][i] for k in ("open", "high", "low", "close", "volume")}
        if None not in row.values():
            yield dict(
                row, symbol="MNQ", timestamp=datetime.fromtimestamp(t, UTC).isoformat()
            )


def fetch(source):
    if source == "delayed":
        response = httpx.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        response.raise_for_status()
        rows = yahoo_rows(response.json())
    elif source == "file":
        path = Path(os.getenv("HERA_FEED_FILE", "/feed/MNQ.jsonl"))
        rows = map(json.loads, path.read_text().splitlines())
    else:
        raise ValueError("Unknown data source")
    with TemporaryDirectory() as folder:
        path = Path(folder) / "feed.jsonl"
        with path.open("w") as f:
            for row in rows:
                if row.get("symbol") != "MNQ":
                    raise ValueError("Missing MNQ symbol")
                print(json.dumps(row), file=f)
        return load(path, "MNQ")


def initialize(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS daily(day TEXT PRIMARY KEY, body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS heartbeat(id INTEGER PRIMARY KEY, at TEXT, state TEXT, source TEXT);
    """)


def finish(s, stamp, result):
    _, price, reason, pnl = result
    s.update(exit_time=stamp, exit=price, reason=reason, pnl=pnl, position=None)


def advance(s, bars, now, end, kill, prior, peak):
    """Consume contiguous closed minutes. Never open on a backfilled signal."""
    latest = bars[-1]
    max_age = 1200 if s["source"] == "delayed" else 120
    age = (now - latest.t - MINUTE).total_seconds()
    fresh = 0 <= age <= max_age
    lookup = {b.t: b for b in bars}
    first = (
        now.astimezone(ET)
        .replace(hour=8, minute=12, second=0, microsecond=0)
        .astimezone(UTC)
    )
    cursor = datetime.fromisoformat(s["last"]) + MINUTE if "last" in s else first
    morning = MorningRange()
    morning.__dict__.update(s.get("range", {}))
    qty, cost = PortfolioManager().size(RULES, TICK, POINT)
    risk = RiskOfficer(RULES, kill)
    risk.net, risk.high = prior, peak
    while cursor <= latest.t:
        if kill.exists():
            return "halted"
        b = lookup.get(cursor)
        if b is None:
            return "gap"
        local = cursor.astimezone(ET)
        minute = local.hour * 60 + local.minute
        if minute >= end:
            break
        side = s.pop("pending", 0)
        if side and minute < 600 and not s.get("entry_time"):
            target = morning.target(side)
            decision = risk.approve(qty, cost)
            if (
                now.astimezone(ET).hour >= 10
                or not fresh
                or b != latest
                or age > s["signal_age"] + 90
            ):
                decision = "late"
            elif (
                not morning.low < b.o < morning.high
                or side * (target - b.o)
                <= 2 * RULES.slip_ticks * TICK + RULES.fee / POINT
            ):
                decision = "invalid_entry"
            s.setdefault("decisions", []).append([cursor.isoformat(), side, decision])
            if decision == "approved":
                pos = Bracket.open(b.o, side, RULES, TICK, POINT)
                pos.target = target
                s.update(
                    entry_time=cursor.isoformat(),
                    side=side,
                    entry=pos.entry,
                    qty=qty,
                    target=target,
                    position=asdict(pos),
                )
        if s.get("position"):
            pos = Bracket(**s["position"])
            result = pos.advance(b, minute == end - 1)
            if result:
                finish(s, cursor.isoformat(), result)
            else:
                s["position"] = asdict(pos)
        if not s.get("entry_time"):
            signal = morning.observe(b, minute)
            if signal and fresh and b == latest and now.astimezone(ET).hour < 10:
                s["pending"] = StrategyValidator().validate({"TBR": signal}, "TBR")
                s["signal_age"] = age
        s.update(last=cursor.isoformat(), mark=b.c, range=vars(morning).copy())
        cursor += MINUTE
        if "pnl" in s:
            return "closed"
        if minute >= 599 and not s.get("position"):
            return "no_trade"
    if not fresh:
        return "stale"
    if s.get("position"):
        return "position"
    if s.get("pending"):
        return "signal"
    return "watch" if morning.count == 60 else "building"


def tick(db, now, source, kill, reader=fetch):
    local = now.astimezone(ET)
    minute = local.hour * 60 + local.minute
    day = str(local.date())
    end = end_minute(local.date())
    existing = db.execute("SELECT body FROM daily WHERE day=?", (day,)).fetchone()
    old = json.loads(existing[0]) if existing else {}
    bars = []
    error = None
    # Network requests must not block a SQLite writer.
    if (
        end
        and 480 <= minute < end + 21
        and not kill.exists()
        and not old.get("final")
        and old.get("state") not in DONE
    ):
        try:
            bars = [
                b
                for b in reader(source)
                if b.t + MINUTE <= now and b.t.astimezone(ET).date() == local.date()
            ]
        except (
            httpx.HTTPError,
            OSError,
            ValueError,
            IndexError,
            TypeError,
            KeyError,
            OverflowError,
        ) as exc:
            error = type(exc).__name__
    with db:
        db.execute("BEGIN IMMEDIATE")
        history = [
            json.loads(x[0])
            for x in db.execute(
                "SELECT body FROM daily WHERE day<? ORDER BY day", (day,)
            )
        ]
        row = db.execute("SELECT body FROM daily WHERE day=?", (day,)).fetchone()
        s = (
            json.loads(row[0])
            if row
            else {
                "day": day,
                "source": source,
                "final": False,
                "started": now.isoformat(),
            }
        )
        prior = peak = 0
        for prev in history:
            prior = round(prior + prev.get("pnl", 0), 2)
            peak = max(peak, prior)
            if not prev["final"]:
                prev["final"] = True
                if prev["state"] not in DONE:
                    prev["state"] = "incomplete"
                db.execute(
                    "UPDATE daily SET body=? WHERE day=?",
                    (json.dumps(prev), prev["day"]),
                )
        previous = db.execute("SELECT at FROM heartbeat WHERE id=1").fetchone()
        if not end or minute < 480:
            state = "holiday" if not end else "standby"
        elif s["final"]:
            state = s["state"]
        else:
            # Count only full, continuously monitored sessions toward validation.
            if not s.get("state") and minute > 492:
                s["partial"] = True
            if (
                s.get("state") not in DONE
                and previous
                and (now - datetime.fromisoformat(previous[0])).total_seconds() > 165
            ):
                s["partial"] = True
            if s["source"] != source or any(x.get("position") for x in history):
                state = "blocked"
            elif s.get("state") in DONE:
                state = s["state"]
            elif kill.exists():
                state = "halted"
            elif error or not bars:
                state = "feed_error"
            elif minute < 493:
                state = "preflight"
            else:
                state = advance(s, bars, now, end, kill, prior, peak)
                if (
                    state == "no_trade"
                    and datetime.fromisoformat(s["started"]).astimezone(ET).hour >= 10
                ):
                    state = "missed"
            if state in ("gap", "stale", "feed_error", "blocked") and minute >= 552:
                s["partial"] = True
            if state == "halted" and s.get("position"):
                finish(s, s["last"], Bracket(**s["position"]).close(s["mark"], "kill"))
            if minute >= end and (state in DONE or minute >= end + 21):
                s["final"] = True
                if state not in DONE:
                    state = "incomplete"
            s.update(
                state=state,
                updated=now.isoformat(),
                error=error,
                account_net=round(prior + s.get("pnl", 0), 2),
            )
            db.execute(
                "INSERT OR REPLACE INTO daily VALUES (?,?)",
                (day, json.dumps(s, allow_nan=False)),
            )
        db.execute(
            "INSERT OR REPLACE INTO heartbeat VALUES(1,?,?,?)",
            (now.isoformat(), state, source),
        )
    return state


def main():
    source = os.getenv("HERA_FEED", "delayed")
    kill = Path(os.getenv("HERA_KILL", "STOP"))
    with closing(
        sqlite3.connect(os.getenv("HERA_DB", "hera.sqlite"), timeout=15)
    ) as db:
        initialize(db)
        failures = 0
        while True:
            state = tick(db, datetime.now(UTC), source, kill)
            print(datetime.now(UTC).isoformat(), state, flush=True)
            failures = min(4, failures + 1) if state == "feed_error" else 0
            delay = (
                min(120, 10 * 2**failures)
                if failures
                else (45 if source == "delayed" else 10)
            )
            for _ in range(delay):
                time.sleep(1)
                if kill.exists() and state in (
                    "signal",
                    "position",
                    "building",
                    "watch",
                    "stale",
                    "gap",
                    "feed_error",
                ):
                    break


if __name__ == "__main__":
    main()
