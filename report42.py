"""Standalone Chinese report with continuous and isolated accounts."""


def render(r):
    def money(x):
        return f"{x:+,.2f}"

    def table(labels, rows):
        return (
            "<table><tr>"
            + "".join(f"<th>{x}</th>" for x in labels.split())
            + "</tr>"
            + "".join(
                "<tr>" + "".join(f"<td>{x}</td>" for x in row) + "</tr>" for row in rows
            )
            + "</table>"
        )

    def title(k):
        return f"{k[0]}手/{k[1]} · {k[2]}" if k else "空仓"

    c = r["continuous"]
    folds = table(
        "验证起日 训练选择 独立净额",
        [
            (
                x["date"],
                title(x["key"]),
                money(x["result"]["net"]) if x["result"] else "—",
            )
            for x in r["folds"]
        ],
    )
    groups = ""
    for budget in dict.fromkeys(t["key"][1] for t in r["results"]):
        items = [t for t in r["results"] if t["key"][1] == budget]
        rows = [
            (
                t["key"][2],
                t["trades"],
                money(t["net"]),
                t["max_drawdown"],
                t["denied"].get("drawdown", 0),
            )
            for t in items
        ]
        groups += (
            f"<section><h2>{items[0]['key'][0]} 手 MNQ · 风险上限 ${budget}</h2>"
            + table("变体 成交 净额 回撤 拦截", rows)
            + "</section>"
        )
    years = sorted({d[:4] for d, _, _ in r["journal"]})
    yearly = table(
        "C60 " + " ".join(years),
        [
            (
                t["key"][1],
                *[
                    money(sum(p for day, _, p in t["fills"] if day.startswith(y)))
                    for y in years
                ],
            )
            for t in r["results"]
            if t["key"][2] == "C60"
        ],
    )
    trades = table(
        "日期 选择 净额", [(day, title(key), money(p)) for day, key, p in c["fills"]]
    )
    return f"""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Hera 4.2</title><style>
 body{{background:#081725;color:#eef6ff;margin:24px auto;padding:0 14px;max-width:620px;font:14px/1.55 system-ui}}section,details{{background:#10283a;border-radius:14px;padding:12px;margin:14px 0}}section,tr{{break-inside:avoid}}small,summary{{color:#55dec1}}p{{color:#bfd1de}}strong{{color:#ffad87;font-size:30px}}table{{width:100%;font-size:12px;border-collapse:collapse;font-variant-numeric:tabular-nums}}td,th{{padding:6px 0;text-align:right;border-top:1px solid #284358}}td:first-child,th:first-child{{text-align:left}}h2{{font-size:16px}}</style>
 <small>HERA　/　04.2　　MNQ · PAPER</small><h1>纽约开盘风险实验</h1>
 <p>{r["days"]} 个开发样本日 · 42 组 · 金额为美元</p>
 <section>滚动选择 · 连续账户净额<br><strong>{money(c["net"])}</strong>
 <p>成交 {c["trades"]} 笔 · 已实现最大回撤 {c["max_drawdown"]}<br>回撤拦截 {c["denied"].get("drawdown", 0)} 次 · 未批准上线</p>{folds}
 <p>前 100 日至少 15 笔、净额为正且无回撤拦截，按净额 ÷（300 + 最大回撤）择优。后 50 日独立重置用于诊断，顶部账户持续记账。</p></section>
 <section><h2>C1 ≥ 60 · 按风险预算拆分年度净额</h2>{yearly}<p>事后对照，每年只含开发段。与滚动选择使用同一批数据，不能当作独立验证。</p></section>
 <h2>各变体单独回放</h2>
 <p>Base 为 CISD。Early、Late 按实际开仓分钟分为 09:45 前后。Narrow 要求箱宽小于 100 点。3CR 增加三根反转确认。C60／70／80 为方向评分下限。BE 达到 1R 后下一分钟保本。Pause 连亏三次后停两个样本日。Scale 在目标超过 1R 时先平一手，ScaleBE 同时保本。拦截仅计回撤拒绝。</p>
 {groups}<details><summary>滚动账户逐笔记录</summary>{trades}</details>
 <p>纽约时间 08:12–09:12 建箱，09:30 起确认，下一分钟开盘成交，10:00 前停止入场。每手往返费用 5 美元，单边滑点 2 跳。止损跳空可能超预算。Branden Morris · Kaggle MNQ 1m · CC BY 4.0。按前日成交量选约，年度开发段间有间隔，最后 30% 未使用。</p></html>"""
