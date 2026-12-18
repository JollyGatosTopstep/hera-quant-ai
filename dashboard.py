"""Single-user dashboard. No external price feeds or order routing."""

import asyncio
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from datetime import UTC, datetime
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from dataclasses import asdict
from hera import (
    reference_symbol,
    default_rules,
    CONTRACTS,
    STRATEGIES,
    Commander,
    Rules,
    load,
)

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
db_path = os.getenv("HERA_DB", "hera.sqlite")
kill = Path(os.getenv("HERA_KILL", "STOP"))
lock = Lock()
progress = 0
limit = 32 * 1024 * 1024


def connect():
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    db.execute(
        "CREATE TABLE IF NOT EXISTS snapshots(trial INTEGER PRIMARY KEY, payload TEXT)"
    )
    return db


def state():
    return {"killed": kill.exists(), "busy": lock.locked(), "processed": progress}


@app.get("/api/daily")
def daily_status():
    with closing(connect()) as db:
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='heartbeat'"
        ).fetchone():
            return {"online": False, "reports": []}
        hb = db.execute("SELECT at,state,source FROM heartbeat WHERE id=1").fetchone()
        reports = [
            json.loads(x[0])
            for x in db.execute("SELECT body FROM daily ORDER BY day DESC LIMIT 30")
        ]
        online = bool(
            hb
            and (datetime.now(UTC) - datetime.fromisoformat(hb["at"])).total_seconds()
            < 165
        )
        completed = db.execute(
            """SELECT COUNT(*) FROM daily
            WHERE json_extract(body,'$.final')=1
            AND json_extract(body,'$.state') IN ('no_trade','closed')
            AND coalesce(json_extract(body,'$.partial'),0)=0
            AND json_extract(body,'$.source')=?""",
            (hb["source"] if hb else "",),
        ).fetchone()[0]
        return {
            "completed": completed,
            "online": online,
            "reports": reports,
            **(dict(hb) if hb else {}),
        }


@app.get("/api/info")
def info():
    with closing(connect()) as db:
        Commander(db, kill)
        history = db.execute("""SELECT id,created,symbol,strategy,mode,status FROM trials
            JOIN snapshots ON trials.id=snapshots.trial ORDER BY id DESC LIMIT 50""")
        return dict(
            **state(),
            history=[dict(row) for row in history],
            symbols=list(CONTRACTS),
            mnq={
                k: v
                for k, v in asdict(default_rules("MNQ")).items()
                if k != "stop_ticks"
            },
            strategies=STRATEGIES,
            rules=json.loads(Path("rules.json").read_text()),
        )


@app.get("/api/report/{trial}")
def report(trial: int):
    with closing(connect()) as db:
        row = db.execute(
            "SELECT payload FROM snapshots WHERE trial=?", (trial,)
        ).fetchone()
        if not row:
            raise HTTPException(404)
        journal = db.execute(
            "SELECT * FROM journal WHERE trial=? ORDER BY rowid", (trial,)
        )
        return dict(**json.loads(row[0]), journal=[dict(x) for x in journal])


@app.websocket("/ws")
async def status(ws: WebSocket):
    if urlsplit(ws.headers.get("origin", "")).netloc != ws.headers.get("host"):
        return await ws.close()
    await ws.accept()
    try:
        while True:
            await ws.send_json(state())
            try:
                event = await asyncio.wait_for(ws.receive(), timeout=0.5)
                if event["type"] == "websocket.disconnect":
                    break
            except TimeoutError:
                pass
    except (WebSocketDisconnect, OSError):
        pass


def guard(request):
    if request.headers.get("x-hera") != "paper":
        raise HTTPException(403)


@app.post("/api/stop")
def stop(request: Request, enabled: bool):
    guard(request)
    if enabled:
        kill.touch()
    elif lock.acquire(False):
        try:
            kill.unlink(missing_ok=True)
        finally:
            lock.release()
    else:
        raise HTTPException(409)
    return state()


def replay(data):
    global progress
    progress = 0
    symbol, strategy, mode = data["symbol"], data["strategy"], data["mode"]
    if symbol not in CONTRACTS or data["format"] not in ("csv", "jsonl"):
        raise ValueError
    rules = Rules(**data["rules"])
    with TemporaryDirectory() as folder:
        path = Path(folder) / ("bars." + data["format"])
        path.write_text(data["text"].lstrip("\ufeff"))
        bars = load(path, symbol)
        ref = None
        if strategy == "TBR24" and data.get("research", {}).get("smt"):
            if data["ref_format"] not in ("csv", "jsonl"):
                raise ValueError
            ref_path = Path(folder) / ("reference." + data["ref_format"])
            ref_path.write_text(data["reference"].lstrip("\ufeff"))
            ref = load(ref_path, reference_symbol(symbol), require_symbol=True)
    start, end = data.get("start", ""), data.get("end", "")
    chart = []
    metrics = {
        "today": 0,
        "drawdown": 0,
        "qty": 0,
        "cost": 0,
        "signals": 0,
        "validated": 0,
    }

    def record(b, signals, pending, scout, research, risk, qty, cost):
        global progress
        macd = research.ema[14] - research.ema[53]
        chart.append(
            [
                int(b.t.timestamp()),
                b.o,
                b.h,
                b.l,
                b.c,
                b.v,
                scout.value / scout.volume if scout.volume else None,
                macd,
                research.ema[5],
                signals.get(strategy, 0),
                pending,
                signals.get("range_high"),
                signals.get("range_low"),
                (signals["range_high"] + signals["range_low"]) / 2
                if "range_low" in signals
                else None,
            ]
        )
        metrics.update(
            today=risk.today,
            drawdown=round(risk.high - risk.net, 2),
            qty=qty,
            cost=cost,
            signals=metrics["signals"] + bool(signals.get(strategy)),
            validated=metrics["validated"] + bool(pending),
        )
        progress = len(chart)

    with closing(connect()) as db:
        summary = Commander(db, kill).run(
            bars,
            symbol,
            strategy,
            rules,
            mode,
            record,
            start,
            end,
            data.get("research"),
            reference=ref,
        )
        metrics.update(today=summary["today"], drawdown=summary["drawdown"])
        payload = {
            "summary": summary,
            "chart": chart,
            "metrics": metrics,
            "rules": data["rules"],
        }
        db.execute(
            "INSERT INTO snapshots VALUES(?,?)",
            (summary["trial"], json.dumps(payload, allow_nan=False)),
        )
        db.commit()
        return summary


@app.post("/api/run")
async def run(request: Request):
    guard(request)
    if not lock.acquire(False):
        raise HTTPException(409)
    try:
        if kill.exists():
            raise HTTPException(409)
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > limit:
                raise HTTPException(413)
        return await run_in_threadpool(replay, json.loads(raw))
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
        raise HTTPException(422, "Invalid history, date range or rules") from None
    finally:
        lock.release()


app.mount("/", StaticFiles(directory="dist", html=True, check_dir=False))
