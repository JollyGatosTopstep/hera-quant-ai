"""Convert the public Branden Morris MNQ archive to a 2024 research input."""

import argparse
import zipfile
import pandas as pd
import pandas_market_calendars as calendars


def prepare(archive, output):
    with zipfile.ZipFile(archive) as z, z.open("mnq-1m/mnq-ohlcv-1m.csv") as raw:
        frames = []
        for chunk in pd.read_csv(raw, chunksize=100000):
            frames.append(
                chunk.loc[
                    chunk.timestamp.str[:7].between("2023-12", "2024-12")
                    & chunk.symbol.str.fullmatch(r"MNQ[HMUZ]\d")
                ]
            )
    df = pd.concat(frames)
    df.timestamp = pd.to_datetime(df.timestamp, utc=True, format="ISO8601")
    local = df.timestamp.dt.tz_convert("America/New_York")
    df["day"] = (local + pd.Timedelta(hours=6)).dt.date
    volume = df.groupby(["day", "symbol"]).volume.sum().unstack()
    # Contract is fixed before the session starts. Do not select by current volume.
    chosen = volume.idxmax(axis=1).shift()
    schedule = calendars.get_calendar("CME_Equity").schedule("2024-01-01", "2024-12-31")
    full = schedule.index[
        schedule.market_close.dt.tz_convert("America/New_York").dt.hour >= 16
    ].date
    df = df.loc[
        df.day.isin(full)
        & df.symbol.eq(df.day.map(chosen))
        & (local.dt.hour >= 8)
        & (local.dt.hour < 16)
    ].sort_values("timestamp")
    if df.timestamp.duplicated().any():
        raise ValueError("Duplicate minute")
    print(df.groupby("symbol").day.nunique(), len(df))
    df.rename(columns={"symbol": "contract"}).assign(symbol="MNQ").to_csv(
        output,
        columns=[
            "timestamp",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "symbol",
            "contract",
        ],
        index=False,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archive")
    p.add_argument("output")
    args = p.parse_args()
    prepare(args.archive, args.output)
