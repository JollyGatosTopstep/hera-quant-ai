"""Phone-sized, portable research report."""

from statistics import median


def render(r):
    c = r["continuous"]

    def fmt(x):
        return f"{x:+,.2f}"

    def name(k):
        return " / ".join(map(str, k)) if k else "未入选"

    def table(headers, rows):
        return (
            "<table><tr>"
            + "".join(f"<th>{x}</th>" for x in headers)
            + "</tr>"
            + "".join(
                "<tr>" + "".join(f"<td>{x}</td>" for x in row) + "</tr>" for row in rows
            )
            + "</table>"
        )

    fold = table(
        ["开始日", "模型 / 止损 / 手", "分段净额"],
        [
            (f["start"], name(f["pick"]), fmt(f["test"]["net"]) if f["test"] else "—")
            for f in r["folds"]
        ],
    )
    summary = []
    for i in range(4):
        for v in dict.fromkeys(x["config"][i] for x in r["results"]):
            subset = [x for x in r["results"] if x["config"][i] == v]
            summary.append(
                (
                    str(v) + (" 手" if i == 3 else ""),
                    fmt(median(x["net"] for x in subset)),
                    f"{sum(x['net'] > 0 for x in subset)}/{len(subset)}",
                    sum("drawdown" in x["denied"] for x in subset),
                )
            )
    groups = table(["分组", "净额中位数", "正收益组", "回撤拦截组"], summary)
    details = ""
    for sess in ("London", "NY"):
        for model in dict.fromkeys(x["config"][1] for x in r["results"]):
            rows = [
                (
                    x["config"][2],
                    x["config"][3],
                    x["trades"],
                    fmt(x["net"]),
                    x["max_drawdown"],
                )
                for x in r["results"]
                if x["config"][:2] == (sess, model) or x["config"][:2] == [sess, model]
            ]
            details += (
                f"<details><summary>{sess} · {model}</summary>"
                + table(["止损", "手", "笔", "净额", "回撤"], rows)
                + "</details>"
            )
    return f"""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Hera 4.1</title><style>
 body{{background:#091622;color:#edf6ff;max-width:620px;margin:24px auto;padding:0 14px;font:14px/1.6 system-ui}}section,details{{background:#10273a;padding:12px;border-radius:14px;margin:14px 0;break-inside:avoid}}summary,small{{color:#67e7cd;cursor:pointer}}p{{color:#b5cad9}}strong{{font-size:30px;color:#ffb199}}table{{width:100%;border-collapse:collapse;font-size:12px;font-variant-numeric:tabular-nums}}th,td{{text-align:right;border-top:1px solid #294158;padding:6px 1px}}td:first-child,th:first-child{{text-align:left}}h2{{font-size:16px}}</style>
 <small>HERA / 4.1　 ·　 MNQ PAPER</small><h1>滚动策略验证</h1>
 <p>{r["days"]} 个开发样本日 · 纽约时间 · 美元 · MES 过滤{"开" if r["peer"] else "关"}</p>
 <section>连续账户净额<br><strong>{fmt(c["net"])}</strong><p>成交 {c["trades"]} 笔 · 最大已实现回撤 {c["max_drawdown"]}<br>最后成交 {c["last"]} · 回撤拦截 {c["denied"].get("drawdown", 0)} 次</p>研究结果，未批准自动执行。</section>
 <section><h2>每次用前 100 日选一组，后 50 日检验</h2>{fold}<p>每行单独重置账户便于比较。顶部账户连续计入风险，不可把各行直接相加。</p></section>
 <section><h2>全样本对照 · 90 个独立账户</h2>{groups}<p>按四个维度重复分组，不可相加。各组使用相同历史，未做多重检验校正。</p></section>
 <h2>展开查看全部配置</h2>{details}
 <p>25pt 固定 25 点。Swing 使用扫单或信号极值。ATR 使用 14 分钟平均真实波幅的 1.5 倍。每手往返 5 美元，双边各 2 跳滑点，单笔预算 300 美元。来源为 Branden Morris 的 Kaggle MNQ 1m 数据，CC BY 4.0，按前日量选约。2023–2025 各年仅取开发段末 150 个可用交易日，跨年不连续。保留集未启用。</p></html>"""
