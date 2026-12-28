"""Standalone, offline, mobile-first replay report."""

from html import escape


def clock(i):
    return f"{i // 60:02}:{i % 60:02}"


def render(r):
    cards = []
    for m, s in r["summary"].items():
        fills = [e for e in r["events"] if e["model"] == m and "pnl" in e]
        net = s["net"]
        values = [
            sum(e.get("pnl", 0) for e in block["models"][m]) for block in r["blocks"]
        ]
        breakdown = " · ".join(f"{v:+.2f}" for v in values)
        rows = "".join(
            f"<tr><td>{e['day']}<br>{e['session']} · {e['symbol']}</td><td>{clock(e['fill'])} {'多' if e['side'] == 1 else '空'}<br>{e['entry']}</td><td>{clock(e['exit_minute'])} {e['reason']}<br>{e['exit']}</td><td>{e['pnl']:+.2f}</td></tr>"
            for e in reversed(fills)
        )
        cards.append(f"""<article><header>{escape(m)} <strong class="{"up" if net > 0 else "loss"}">{net:+,.2f}</strong></header>
  <div><span>成交<b>{len(fills)}</b></span><span>盈利笔数<b>{sum(e["pnl"] > 0 for e in fills)}</b></span><span>最大回撤<b>{s["max_drawdown"]:,.2f}</b></span></div>
  <p>回撤拦截 {s["blocked"]} 次 · 缺口 {s["gaps"]} 次<br>最后成交 {fills[-1]["day"] if fills else "—"}</p>
  <p>独立分段盈利 {sum(v > 0 for v in values)}/{len(values)} 段<br>{breakdown}</p><details><summary>逐笔模拟记录</summary><table><tr><th>纽约日期</th><th>入场</th><th>退出</th><th>净额</th></tr>{rows}</table></details></article>""")
    return f"""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Hera 4 · MNQ</title>
 <style>body{{background:#081420;color:#e9f1ff;margin:32px auto;padding:0 14px;max-width:680px;font:15px/1.6 system-ui;font-variant-numeric:tabular-nums}}small,summary,.up{{color:#57dfc4}}.loss{{color:#ff998e}}article{{background:#102335;border:1px solid #243d54;border-radius:16px;padding:16px;margin:14px 0}}header,div{{display:flex;justify-content:space-between}}header{{font-size:19px}}div{{margin-top:14px}}span,p{{color:#adc0d3;font-size:13px}}b{{display:block;color:white;font-size:17px}}summary{{cursor:pointer}}table{{width:100%;font-size:12px;text-align:left}}td{{border-top:1px solid #253e50;padding:8px 0}}h1{{margin:4px 0}}aside{{border-left:3px solid #ffbd66;padding-left:12px;color:#ffdbab}}</style>
 <small>HERA　 /　04　　MNQ · PAPER</small><h1>双时段策略回放</h1>
 <p>{r["start"]} — {r["end"]} · {r["days"]} 个开发样本日 · 美元</p>
 <aside>研究专用 · 未批准上线<br>分段诊断每 50 日重置，仅供比较。主结果不重置。五个独立模拟账户，盈亏不可相加。回撤额度不足时停止开仓，结果可能只覆盖少量日期。</aside>
 {"".join(cards)}
 <p>纽约时间 · 伦敦 03:00–04:00，纽约 09:30–10:00。每个模型每日最多一笔。3 手 MNQ，每手往返 $5，单边滑点 2 ticks。最大回撤按已平仓计算。退出时间为成交所在分钟的起始时间。</p>
 <p>数据来自 Branden Morris 在 Kaggle 发布的 MNQ 1m Q4 2022–Q4 2025，CC BY 4.0。按前日量选约并筛选开发日期。已使用样本，不是独立验证。此页面不连接账户。</p></html>"""
