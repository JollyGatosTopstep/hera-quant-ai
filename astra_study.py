"""MNQ paper experiment. Compare session reclaims with Astra C1 on closed minutes."""

import argparse
import json
from collections import Counter
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from hera import (
    Bar,
    Bracket,
    MorningRange,
    PortfolioManager,
    RiskOfficer,
    default_rules,
    stats,
)

# Frozen before evaluating the yearly blocks. None means no C1 filter.
MODELS = {
    "session": None,
    "astra_cross": 70,
    "session_cross": 70,
    "session_50": 50,
    "session_60": 60,
    "session_70": 70,
}
# Exploratory only, excluded from the original ranking.
WAITS = {
    "wait5_60": (5, 60),
    "wait10_60": (10, 60),
    "wait5_70": (5, 70),
    "wait10_70": (10, 70),
}
RULES = default_rules("MNQ")


def rma(x):
    y = x.dropna().copy()
    if len(y) < 14:
        return x * float("nan")
    y.iloc[13] = y.iloc[:14].mean()
    return y.iloc[13:].ewm(alpha=1 / 14, adjust=False).mean().reindex(x.index)


def bias4h(c):
    # 18:00 ET futures anchor. Map the prior bucket's final close, never this bar's bucket end.
    wall = c.index.tz_convert("America/New_York").tz_localize(None)
    bucket = (wall - pd.Timedelta(hours=18)).floor("4h")
    closes = c.groupby(bucket).last()
    ema = closes.ewm(span=50, adjust=False).mean()
    prev = np.sign(closes - ema).shift()
    return pd.Series(bucket.map(prev), index=c.index)


def score(f):
    """C1 factors from the user's saved Astra Close v1. No webhook or broker code."""
    c, h, l = f.close, f.high, f.low

    def ema(n):
        return c.ewm(span=n, adjust=False).mean()

    fast, mid, slow = ema(20), ema(50), ema(200)
    macd = ema(12) - ema(26)
    hist = macd - macd.ewm(span=9, adjust=False).mean()
    delta = c.diff()
    gain, loss = rma(delta.clip(lower=0)), rma((-delta).clip(lower=0))
    rsi = 100 * gain / (gain + loss)
    up, dn = h.diff(), -l.diff()
    plus = rma(up.where((up > dn) & (up > 0), 0))
    minus = rma(dn.where((dn > up) & (dn > 0), 0))
    adx = rma(100 * (plus - minus).abs() / (plus + minus).replace(0, 1))
    atr = rma(
        pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(
            axis=1
        )
    )
    # Percent of the previous 100 ATR readings <= current.
    rank = atr.rolling(101).rank(method="max") - 1
    relative = f.volume / f.volume.rolling(20).mean()
    bias = bias4h(c)
    out = pd.DataFrame(index=c.index)
    for side, name in [(1, "long"), (-1, "short")]:
        trend = (
            7 * ((fast - mid) * side > 0)
            + 7 * ((mid - slow) * side > 0)
            + 6 * ((c - fast) * side > 0)
        )
        mom = (
            np.where((rsi - 50) * side > 0, np.where((rsi - 50) * side >= 25, 4, 10), 0)
            + 5 * (hist * side > 0)
            + 5 * (hist.diff() * side > 0)
        )
        strength = 10 * ((plus - minus) * side > 0) + 10 * (
            ((plus - minus) * side > 0) & (adx >= 20)
        )
        volume = np.where(
            (c - f.open) * side > 0,
            np.select([relative >= 1.5, relative >= 1], [20, 12], 6),
            0,
        )
        total = trend + mom + strength + volume + 10 * (1 + bias * side)
        against = ((c - slow) * side < 0) & (slow.diff(5) * side < 0) & (adx >= 20)
        valid = (rank < 90) & (atr > 0) & ~against
        out[name + "_valid"] = valid
        out[name] = total.where(valid, 0)
        out[name + "_cross"] = valid & (total >= 70) & (total.shift() < 70)
    return out


def sessions(path):
    f = pd.read_csv(path)
    f.index = pd.to_datetime(f.timestamp, utc=True)
    if (
        f.index.has_duplicates
        or not f.index.is_monotonic_increasing
        or not f.symbol.str.fullmatch(r"MNQ[HMUZ]\d").all()
    ):
        raise ValueError("Expected ordered MNQ outrights")
    if (
        not np.isfinite(f[["open", "high", "low", "close", "volume"]]).all().all()
        or not (
            (f.low > 0)
            & (f.volume >= 0)
            & (f.low <= f.open)
            & (f.low <= f.close)
            & (f.high >= f.open)
            & (f.high >= f.close)
        ).all()
    ):
        raise ValueError("Invalid OHLCV")
    days = sorted(f.loc[f.eligible, "day"].unique())
    if len(days) < 165:
        raise ValueError("Need 150 sessions plus warmup")
    local = f.index.tz_convert("America/New_York")
    f["minute"] = local.hour * 60 + local.minute
    f = f.join(score(f))
    grouped = f.loc[f.day.isin(days[-150:]) & f.minute.between(492, 959)].groupby("day")
    result = {}
    for day in days[-150:]:
        rows = []
        morning = MorningRange()
        if day in grouped.groups:
            for x in grouped.get_group(day).itertuples():
                b = Bar(
                    x.Index.to_pydatetime(), x.open, x.high, x.low, x.close, x.volume
                )
                if rows and b.t - rows[-1][0].t != timedelta(minutes=1):
                    morning = MorningRange()
                side = morning.observe(b, x.minute)

                cross = int(x.long_cross) - int(x.short_cross)
                rows.append(
                    (
                        b,
                        x.minute,
                        side,
                        morning.low,
                        morning.high,
                        cross,
                        x.long,
                        x.short,
                        x.long_valid,
                        x.short_valid,
                    )
                )
        result[day] = rows
    return result


def signal(model, side, cross, value):
    if model == "astra_cross":
        return cross
    if model == "session":
        return side
    if model == "session_cross":
        return side if side == cross else 0
    return side if value >= MODELS[model] else 0


def run(days, model, kill):
    risk = RiskOfficer(RULES, kill)
    qty, cost = PortfolioManager().size(RULES, 0.25, 2)
    ledger = []
    rejected = Counter()
    for day, rows in days:
        risk.reset()
        pending = pos = prev = None
        candidate = 0
        if not rows:
            raise ValueError("Missing session " + day)
        for (
            b,
            n,
            side,
            low,
            high,
            cross,
            long_score,
            short_score,
            long_ok,
            short_ok,
        ) in rows:
            if kill.exists():
                raise RuntimeError("STOP")
            if prev and b.t - prev.t != timedelta(minutes=1):
                pending = None
                candidate = 0
                if pos:
                    result = pos.close(b.o, "gap")
                    break
            if pending:
                direction, tp, lo, hi = pending
                pending = None
                decision = risk.approve(qty, cost)
                if tp is not None and (
                    not lo < b.o < hi
                    or direction * (tp - b.o)
                    <= 2 * RULES.slip_ticks * 0.25 + RULES.fee / 2
                ):
                    decision = "invalid_entry"
                if decision == "approved":
                    pos = Bracket.open(b.o, direction, RULES, 0.25, 2)
                    if tp is not None:
                        pos.target = tp
                    entry_time = b.t.isoformat()
                else:
                    rejected[decision] += 1
            if pos:
                result = pos.advance(b, n == 959)
                if result:
                    break
            elif 552 <= n < 599:
                if model in WAITS:
                    window, threshold = WAITS[model]
                    if b.h > high or b.l < low or not low < b.c < high:
                        candidate = 0
                    if side:
                        candidate, expires = side, n + window
                    direction = 0
                    if (
                        candidate
                        and n <= expires
                        and (long_score if candidate == 1 else short_score) >= threshold
                    ):
                        direction, candidate = candidate, 0
                elif model == "regime":
                    direction = side if (long_ok if side == 1 else short_ok) else 0
                else:
                    direction = signal(
                        model, side, cross, long_score if side == 1 else short_score
                    )
                if direction:
                    if model == "astra_cross":
                        pending = (direction, None, None, None)
                    else:
                        pending = (
                            direction,
                            high if direction == 1 else low,
                            low,
                            high,
                        )
            prev = b
        else:
            if not pos:
                continue
            raise ValueError("Session truncated " + day)
        risk.settle(result[-1])
        ledger.append(
            {
                "day": day,
                "entry_time": entry_time,
                "exit_time": b.t.isoformat(),
                "side": pos.side,
                "reason": result[2],
                "pnl": result[-1],
            }
        )
    return ledger, rejected


def study(paths, kill, ledger_path):
    report = {}
    combined = []
    with ledger_path.open("w") as audit:
        for yr, path in zip([2023, 2024, 2025], paths, strict=True):
            data = list(sessions(path).items())
            if any(not day.startswith(str(yr)) for day, _ in data):
                raise ValueError("Wrong year")
            combined.extend(data)
            results = {}
            for model in [*MODELS, "regime", *WAITS]:
                fills = []
                rejects = Counter()
                blocks = []
                for start in range(0, 150, 50):
                    trades, counts = run(data[start : start + 50], model, kill)
                    for trade in trades:
                        print(json.dumps(dict(model=model, **trade)), file=audit)
                    fills.extend(t["pnl"] for t in trades)
                    rejects.update(counts)
                    blocks.append(round(sum(t["pnl"] for t in trades), 2))
                results[model] = dict(
                    **stats(fills), blocks=blocks, rejections=dict(rejects)
                )
            report[yr] = {"first": data[0][0], "last": data[-1][0], "models": results}
            if yr == 2023:
                candidates = [
                    k
                    for k, r in results.items()
                    if k.startswith("session_") and r["trades"] >= 10
                ]
                report["selected"] = max(
                    candidates, key=lambda k: results[k]["net"], default=None
                )
    report["continuous"] = {}
    for model in [*MODELS, "regime", *WAITS]:
        trades, rejected = run(combined, model, kill)
        report["continuous"][model] = dict(
            **stats([t["pnl"] for t in trades]), rejections=dict(rejected)
        )
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("files", nargs=3)
    p.add_argument("--ledger", type=Path, default=Path("astra-trades.jsonl"))
    args = p.parse_args()
    print(json.dumps(study(args.files, Path("STOP"), args.ledger), indent=2))
