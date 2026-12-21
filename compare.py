"""Fixed variants, chronological internal validation, final holdout untouched."""

import argparse, json, sqlite3
from pathlib import Path
from hera import Commander, load, default_rules, stats

VARIANTS = {
    "v23": ("TBR23", {}),
    "v24": ("TBR24", {}),
    "no_be": ("TBR24", {"breakeven_r": 0}),
    "early": ("TBR24", {"wait_open": False}),
    "no_confirmation": ("TBR24", {"confirmation": "off"}),
}


def compare(bars, symbol, db, kill):
    days = sorted({b.day for b in bars})
    dev = days[: len(days) * 7 // 10]
    if len(dev) < 90:
        raise ValueError("Need at least 90 development sessions plus holdout")
    desk = Commander(db, kill)
    result = {"symbol": symbol, "holdout": str(days[len(dev)]), "windows": {}}
    for label, d in [
        ("selection60", dev[-90:-30]),
        ("validation30", dev[-30:]),
        ("60", dev[-60:]),
        ("90", dev[-90:]),
    ]:
        block = {"from": str(d[0]), "to": str(d[-1]), "variants": {}}
        result["windows"][label] = block
        for name, (strategy, opts) in VARIANTS.items():
            s = desk.run(
                bars,
                symbol,
                strategy,
                default_rules(symbol),
                "backtest",
                start=str(d[0]),
                end=str(d[-1]),
                options=opts,
            )
            if s["status"] != "complete":
                raise RuntimeError("Interrupted")
            block["variants"][name] = dict(s["stats"], rejected=s["rejected"])
        if label == "selection60":
            result["selected"] = max(
                block["variants"], key=lambda k: block["variants"][k]["net"]
            )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    p.add_argument("--symbol", default="MNQ")
    p.add_argument("--db", default="research.sqlite")
    args = p.parse_args()
    print(
        json.dumps(
            compare(
                load(args.file, args.symbol),
                args.symbol,
                sqlite3.connect(args.db),
                Path("STOP"),
            ),
            indent=2,
        )
    )
