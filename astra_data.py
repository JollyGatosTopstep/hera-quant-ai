"""Prepare independent yearly development slices. Keep overnight bars for Astra."""

import argparse
import zipfile

import pandas as pd
import pandas_market_calendars as calendars


def prepare(archive, year, output):
    cal = calendars.get_calendar("CME_Equity")
    schedule = cal.schedule(f"{year}-01-01", f"{year}-12-31")
    full = schedule.index[
        schedule.market_close.dt.tz_convert("America/New_York").dt.hour >= 16
    ]
    cutoff = full[len(full) * 7 // 10]
    # Allow indicator warmup, but never import the preceding year's reserved tail.
    first = f"{year}-01-01"
    last = str(cutoff.date())
    frames = []
    with zipfile.ZipFile(archive) as z, z.open("mnq-1m/mnq-ohlcv-1m.csv") as raw:
        for chunk in pd.read_csv(raw, chunksize=100000):
            dates = chunk.timestamp.str[:10]
            part = chunk.loc[
                (dates >= first)
                & (dates < last)
                & chunk.symbol.str.fullmatch(r"MNQ[HMUZ]\d")
            ]
            if len(part):
                frames.append(part)
    df = pd.concat(frames)
    df.timestamp = pd.to_datetime(df.timestamp, utc=True, format="ISO8601")
    local = df.timestamp.dt.tz_convert("America/New_York").dt.tz_localize(None)
    df["day"] = (local + pd.Timedelta(hours=6)).dt.normalize()
    chosen = df.groupby(["day", "symbol"]).volume.sum().unstack().idxmax(axis=1).shift()
    df = df.loc[(df.day < cutoff) & df.symbol.eq(df.day.map(chosen))].sort_values(
        "timestamp"
    )
    if df.timestamp.duplicated().any():
        raise ValueError("Duplicate minute")
    df["eligible"] = df.day.isin(full)
    df.to_csv(
        output,
        columns=[
            "timestamp",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "symbol",
            "day",
            "eligible",
        ],
        index=False,
    )
    print(year, last, len(df), df[df.eligible].day.nunique(), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive")
    p.add_argument("year", type=int)
    p.add_argument("output")
    args = p.parse_args()
    prepare(args.archive, args.year, args.output)
