import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  createChart,
  CandlestickSeries,
  LineSeries,
  HistogramSeries,
  createSeriesMarkers,
  UTCTimestamp,
} from "lightweight-charts";
import {
  ShieldCheck,
  Network,
  ScanLine,
  FlaskConical,
  Scale,
  BriefcaseBusiness,
  ArrowLeftRight,
  OctagonPause,
  Play,
  Upload,
  History,
  Globe2,
  SlidersHorizontal,
  X,
  ChartCandlestick,
} from "lucide-react";
import "./app.css";

type Row = number[];
type Rules = Record<string, number>;
type Trade = {
  fill_bar: string;
  side: number;
  qty: number;
  entry: number | null;
  exit: number | null;
  pnl: number | null;
  decision: string;
  reason: string;
};
type Research = {
  min_points: number;
  max_points: number;
  wait_open: boolean;
  midpoint: boolean;
};
type Report = {
  summary: {
    stats?: {
      win_pct: number | null;
      payoff: number | null;
      max_drawdown: number;
    };
    research?: Research;
    checklist?: Record<
      string,
      {
        status: string;
        count: number;
        width?: number;
        mid?: number;
        entry?: string;
        decision?: string;
        signal?: string;
        target?: number;
        reason?: string;
        pnl?: number;
        sweep?: number;
        rr?: number;
        confirmation?: string;
      }
    >;
    trial: number;
    mode: string;
    status: string;
    symbol: string;
    strategy: string;
    net_usd: number;
    fills: number;
    rejected: number;
    bars: number;
    holdout_start: string;
  };
  metrics: Rules;
  chart: Row[];
  journal: Trade[];
  rules: Rules;
};
type Info = {
  mnq: Rules;
  symbols: string[];
  strategies: string[];
  rules: Rules;
  history: (Report["summary"] & { id: number; created: string })[];
};
const green = "#34dbb1",
  red = "#fa7185",
  blue = "#8195ff";
const usd = (n: number) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD" });
const stamp = (n: number) =>
  new Date(n * 1000).toISOString().slice(0, 16).replace("T", " ");
const time = (b: Row) => b[0] as UTCTimestamp;
const color = (b: Row) => (b[4] >= b[1] ? green : red);
function Chart({
  data,
  marks,
  vwap,
  macd,
  focus,
}: {
  data: Report;
  marks: boolean;
  vwap: boolean;
  macd: boolean;
  focus: number;
}) {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const bars = data.chart;
    if (!el.current || !bars.length) return;
    const chart = createChart(el.current, {
      autoSize: true,
      layout: {
        background: { color: "transparent" },
        textColor: "#8795ab",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: "#1a2535" },
        horzLines: { color: "#1a2535" },
      },
      rightPriceScale: { borderVisible: false },
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
        borderVisible: false,
      },
    });
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: green,
      downColor: red,
      wickUpColor: green,
      wickDownColor: red,
      borderVisible: false,
    });
    candles.setData(
      bars.map((b) => ({
        time: time(b),
        open: b[1],
        high: b[2],
        low: b[3],
        close: b[4],
      })),
    );
    if (marks)
      createSeriesMarkers(
        candles,
        bars
          .filter((b) => b[9])
          .map((b) => ({
            time: time(b),
            position: b[9] > 0 ? "belowBar" : "aboveBar",
            shape: b[9] > 0 ? "arrowUp" : "arrowDown",
            color: b[10] ? blue : "#697489",
            size: 0.65,
          })),
      );
    function line(i: number, c: string, pane = 0) {
      const s = chart.addSeries(
        LineSeries,
        {
          color: c,
          lineWidth: 1,
          priceLineVisible: false,
          lastValueVisible: false,
        },
        pane,
      );
      s.setData(
        bars
          .filter((b) => b[i] != null)
          .map((b) => ({ time: time(b), value: b[i] })),
      );
    }
    const tbr = data.summary.strategy.startsWith("TBR");
    if (tbr && marks) {
      // Extend each completed range over its build window for display only.
      for (const column of data.summary.research ? [11, 12, 13] : [11, 12]) {
        const points: { time: UTCTimestamp; value: number }[] = [];
        for (let i = 0; i < bars.length; i++) {
          if (bars[i][column] == null) continue;
          if (i === 0 || bars[i - 1][column] == null) {
            for (let j = Math.max(0, i - 59); j < i; j++)
              points.push({ time: time(bars[j]), value: bars[i][column] });
          }
          points.push({ time: time(bars[i]), value: bars[i][column] });
          if (bars[i + 1]?.[column] == null) {
            const level = chart.addSeries(LineSeries, {
              color: column === 13 ? "#edb56d" : column === 11 ? red : green,
              lineStyle: column === 13 ? 2 : 0,
              lineWidth: 2,
              priceLineVisible: false,
              lastValueVisible: false,
              crosshairMarkerVisible: false,
            });
            level.setData(points.splice(0));
          }
        }
      }
    }
    if (vwap) line(6, "#e8af64");
    const hist = chart.addSeries(
      HistogramSeries,
      {
        priceScaleId: macd ? "right" : "vol",
        lastValueVisible: false,
        priceLineVisible: false,
      },
      macd ? 1 : 0,
    );
    if (macd) {
      line(7, blue, 1);
      line(8, "#e8af64", 1);
      chart.panes()[1].setHeight(85);
    } else
      hist
        .priceScale()
        .applyOptions({ scaleMargins: { top: 0.85, bottom: 0 } });
    hist.setData(
      bars.map((b) => ({
        time: time(b),
        value: macd ? b[7] - b[8] : b[5],
        color: macd ? (b[7] > b[8] ? green : red) : color(b) + "55",
      })),
    );
    const selected =
      focus ||
      (tbr ? Date.parse(data.journal.at(-1)?.fill_bar || "") / 1000 : 0);
    let ix = bars.findIndex((b) => b[0] === selected);
    if (tbr && ix < 0)
      for (let i = bars.length - 1; i >= 0; i--) {
        if (bars[i][11] != null) {
          ix = i;
          break;
        }
      }
    const to = ix < 0 ? bars.length + 2 : Math.min(ix + 38, bars.length + 2);
    chart.timeScale().setVisibleLogicalRange({
      from: Math.max(-1, to - (tbr ? 150 : innerWidth < 650 ? 47 : 100)),
      to,
    });
    return () => chart.remove();
  }, [data, marks, vwap, macd, focus]);
  return <div className="plot" ref={el} />;
}
async function api(path: string, body?: unknown) {
  const res = await fetch(
    "/api/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "X-Hera": "paper", "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (!res.ok) throw Error(String(res.status));
  return res.json();
}
const names = [
  "Commander",
  "Market Scout",
  "Quant Researcher",
  "Strategy Validator",
  "Portfolio Manager",
  "Risk Officer",
  "Paper Execution Trader",
];
const icons = [
  Network,
  ScanLine,
  FlaskConical,
  Scale,
  BriefcaseBusiness,
  ShieldCheck,
  ArrowLeftRight,
];
type Session = {
  day: string;
  state: string;
  final: boolean;
  range?: { count: number; low: number; high: number };
  entry?: number;
  exit?: number;
  side?: number;
  target?: number;
  position?: { stop: number };
  reason?: string;
  pnl?: number;
  account_net: number;
  last?: string;
  error?: string;
  decisions?: [string, number, string][];
};
type Worker = {
  completed?: number;
  online: boolean;
  at?: string;
  state?: string;
  source?: string;
  reports: Session[];
};
function Daily({ en }: { en: boolean }) {
  const [worker, update] = useState<Worker>();
  const t = (cn: string, eng: string) => (en ? eng : cn);
  useEffect(() => {
    let active = true;
    function refresh() {
      api("daily")
        .then((x) => {
          if (active) update(x);
        })
        .catch(() => {
          if (active) update(undefined);
        });
    }
    refresh();
    const timer = setInterval(refresh, 10000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);
  const names: Record<string, string> = {
    standby: "等待 08:00",
    holiday: "休市",
    building: "构建区间",
    watch: "观察突破",
    position: "模拟持仓",
    signal: "信号待确认",
    gap: "行情缺口",
    stale: "行情过期",
    feed_error: "行情连接异常",
    closed: "已平仓",
    no_trade: "当日无成交",
    missed: "错过入场时段",
    blocked: "暂停，需检查历史持仓或行情源",
    incomplete: "数据不完整",
    halted: "当日已停止",
    preflight: "盘前检查",
  };
  const label = (s: string) => (en ? s.replaceAll("_", " ") : names[s] || s);
  const clock = (date?: string) =>
    date
      ? new Date(date).toLocaleString("en-US", {
          timeZone: "America/New_York",
          hourCycle: "h23",
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
          month: "2-digit",
          day: "2-digit",
        })
      : "—";
  return (
    <details className="daily">
      <summary>
        <b>MNQ × 3 · TBR</b> &nbsp; {t("每日模拟", "Daily paper")} ·{" "}
        {worker?.source === "delayed"
          ? t("延迟行情", "Delayed feed")
          : worker?.source === "file"
            ? t("外部文件行情", "File feed")
            : "—"}{" "}
        ·{" "}
        <strong
          role="status"
          style={{
            color:
              worker?.online &&
              !["blocked", "stale", "gap", "incomplete", "feed_error"].includes(
                worker.state || "",
              )
                ? green
                : red,
          }}
        >
          {worker?.online
            ? label(worker.state || "")
            : t("任务离线", "Worker offline")}
        </strong>{" "}
        · {t("验证天数", "Validation days")} {worker?.completed ?? 0}/20 ·{" "}
        {clock(worker?.at)} ET　{t("查看日报", "Reports")}
      </summary>
      <p>
        {t(
          "独立模拟账户 · 纽约 08:00 启动 · 10:00 停止开仓 · 默认参数固定，回放设置不影响每日任务。",
          "Separate paper account · 08:00 ET start · entries end at 10:00 · replay settings do not affect this worker.",
        )}
      </p>
      {worker?.reports.map((x) => (
        <section key={x.day}>
          <b>
            {x.day} · {label(x.state)} ·{" "}
            {x.final ? t("日报", "Final") : t("盘中", "Intraday")}
          </b>
          <p>
            {t("最近 K 线", "Latest bar")} {clock(x.last)} ET ·{" "}
            {x.range?.count ?? 0}/60{" "}
            {x.range?.count === 60 && (
              <>
                · {x.range.low} — {x.range.high}
              </>
            )}{" "}
            · {t("账户累计", "Account total")} {usd(x.account_net)}
          </p>
          {x.entry && (
            <p>
              {x.side === 1 ? t("做多", "Long") : t("做空", "Short")} {x.entry}{" "}
              → {x.exit ?? "…"} · TP {x.target} ·{" "}
              {x.position ? "SL " + x.position.stop : x.reason} ·{" "}
              {x.pnl != null ? usd(x.pnl) : "—"}
            </p>
          )}
          {x.decisions?.map(([stamp, , decision]) => (
            <small key={stamp}>
              {clock(stamp)} ET · {decision}　
            </small>
          ))}
          {x.error && <small>{x.error}</small>}
        </section>
      ))}
    </details>
  );
}

function App() {
  const [en, lang] = useState(localStorage.lang === "en"),
    t = (cn: string, eng: string) => (en ? eng : cn);
  const [info, setInfo] = useState<Info>(),
    [data, setData] = useState<Report>(),
    [modal, show] = useState(""),
    [error, err] = useState(""),
    [symbol, sym] = useState("MNQ"),
    [strategy, strat] = useState("TBR24"),
    [advanced, setAdvanced] = useState({
      sweep_ticks: 2,
      confirmation: "any",
      confirm_bars: 3,
      min_rr: 1,
      breakeven_r: 1,
      smt: false,
    }),
    [reference, selectReference] = useState<File>(),
    [research, setResearch] = useState<Research>({
      min_points: 0,
      max_points: 0,
      wait_open: true,
      midpoint: false,
    }),
    [mode, setMode] = useState("paper"),
    [rules, configure] = useState<Rules>({}),
    [file, choose] = useState<File>(),
    [start, from] = useState(""),
    [end, to] = useState("");
  const [status, setStatus] = useState({
      busy: false,
      killed: false,
      processed: 0,
    }),
    [waiting, wait] = useState(false),
    [marks, mark] = useState(true),
    [vwap, vw] = useState(false),
    [macd, mc] = useState(false),
    [focus, point] = useState(0),
    [filter, select] = useState("approved"),
    [page, paginate] = useState(0);
  const failure = (e: Error) => err(e.message);
  async function view(id: number, initial = false) {
    const d = await api("report/" + id);
    setData(d);
    point(0);
    paginate(0);
    if (!initial) show("");
    err("");
  }
  useEffect(() => {
    api("info")
      .then((i) => {
        setInfo(i);
        configure(i.mnq);
        setStatus(i);
        if (i.history.length) return view(i.history[0].id, true);
      })
      .catch(failure);
    const ws = new WebSocket(location.origin.replace("http", "ws") + "/ws");
    ws.onmessage = (e) => setStatus(JSON.parse(e.data));
    let timer: number;
    ws.onclose = () => {
      timer = window.setInterval(
        () => api("info").then(setStatus).catch(failure),
        2500,
      );
    };
    return () => {
      ws.onclose = null;
      ws.close();
      clearInterval(timer);
    };
  }, []);
  async function run() {
    if (!file) return;
    wait(true);
    err("");
    show("");
    try {
      const summary = await api("run", {
        symbol,
        strategy,
        mode,
        start,
        end,
        rules,
        research:
          strategy === "TBR24"
            ? { ...research, ...advanced }
            : strategy === "TBR23"
              ? research
              : undefined,
        reference:
          strategy === "TBR24" && advanced.smt
            ? await reference?.text()
            : undefined,
        ref_format: reference?.name.split(".").pop()?.toLowerCase(),
        text: await file.text(),
        format: file.name.split(".").pop()?.toLowerCase(),
      });
      setInfo(await api("info"));
      await view(summary.trial);
    } catch (e) {
      failure(e as Error);
      show("run");
    } finally {
      wait(false);
    }
  }
  const s = data?.summary,
    m = data?.metrics,
    r = data?.rules,
    last = data?.chart.at(-1);
  const rows =
    data?.journal.filter(
      (x) =>
        filter === "all" ||
        (filter === "approved") === (x.decision === "approved"),
    ) || [];
  const notes =
    s && m
      ? [
          t("处理", "Processed") + " " + s.bars + t(" 根", " bars"),
          s.symbol + " · 1m",
          s.strategy + " · " + m.signals + t(" 信号", " signals"),
          m.validated + t(" 通过", " passed"),
          m.qty +
            t(" 手", " contracts") +
            " · " +
            usd(m.cost) +
            t("/手", " each"),
          s.rejected + t(" 拒绝", " declined"),
          s.fills + t(" 笔模拟", " paper fills"),
        ]
      : [];
  const reasons: Record<string, string> = {
    reward: t("盈亏比不足", "Low reward/risk"),
    breakeven: t("保本", "Breakeven"),
    target: t("止盈", "Take profit"),
    trail: t("移动止损", "Trailing stop"),
    session: t("日内平仓", "Session end"),
    gap: t("行情缺口", "Data gap"),
    end: t("回放结束", "Replay end"),
    invalid_entry: t("开盘越界或目标不足", "Invalid open or reward"),
    stop: t("止损", "Stop"),
    close: t("收盘", "Close"),
    frequency: t("交易次数上限", "Trade cap"),
    daily: t("日亏损限制", "Daily loss"),
    drawdown: t("回撤限制", "Drawdown"),
    size: t("仓位限制", "Size"),
    kill: t("紧急停止", "Halt"),
  };
  const labels: Record<string, string> = {
    target_usd: t("止盈 TP $", "Take profit $"),
    trail_usd: t("移动止损 $", "Trailing stop $"),
    trade:
      symbol === "MNQ"
        ? t("止损 SL $", "Stop loss $")
        : t("每笔风险 $", "Trade risk $"),
    daily: t("日亏损 $", "Daily loss $"),
    trailing: t("账户追踪回撤 $", "Trailing drawdown $"),
    contracts:
      symbol === "MNQ"
        ? t("固定手数", "Fixed contracts")
        : t("合约上限", "Contracts"),
    trades: t("每日笔数", "Trades/day"),
    stop_ticks: t("止损跳数", "Stop ticks"),
    slip_ticks: t("滑点跳数", "Slip ticks"),
    fee: t("每手往返费用 $", "Round trip $"),
  };
  const net = [0];
  for (const x of data?.journal || [])
    if (x.pnl !== null) net.push(net.at(-1)! + x.pnl);
  const low = Math.min(...net),
    high = Math.max(...net);
  const msg =
    error === "413"
      ? t("文件过大", "File too large")
      : error === "422"
        ? t(
            "检查 OHLCV、时区、日期与风控参数，至少需要两个交易日。",
            "Check OHLCV, timezone, dates and rules. Include at least two sessions.",
          )
        : t(
            "请求失败，请检查连接或停止状态。",
            "Request failed. Check connection or halt status.",
          );
  const isRun = modal === "run";
  return (
    <>
      <header>
        <div className="wrap flex">
          <strong className="brand">
            <i />
            HERA <small>QUANT AI</small>
          </strong>
          <span className="tag">● {t("仅模拟", "PAPER ONLY")}</span>
          <div className="grow" />
          <button
            onClick={() => {
              localStorage.lang = en ? "zh" : "en";
              lang(!en);
            }}
          >
            <Globe2 />
            {en ? "中文" : "EN"}
          </button>
          <button
            className="halt"
            onClick={() => {
              if (!status.killed || confirm(t("解除停止？", "Resume?")))
                api("stop?enabled=" + !status.killed, {})
                  .then(setStatus)
                  .catch(failure);
            }}
          >
            <OctagonPause />
            {status.killed ? t("解除停止", "Resume") : t("紧急停止", "Halt")}
          </button>
        </div>
      </header>
      <main className="wrap">
        <section className="flex top">
          <div>
            <small>WORKSPACE &nbsp; / &nbsp; V2.4</small>
            <h1>{t("交易控制台", "Trading desk")}</h1>
          </div>
          <div className="grow" />
          <button onClick={() => show("history")}>
            <History />
            {t("历史记录", "History")}
          </button>
          <button
            className="primary"
            disabled={waiting || status.busy}
            onClick={() => show("run")}
          >
            <Play />
            {t("新建回放", "New replay")}
          </button>
        </section>
        <Daily en={en} />
        {(status.killed || status.busy || waiting || error) && (
          <p className="notice">
            {status.killed
              ? t("系统已停止", "System halted")
              : status.busy || waiting
                ? t("处理中", "Running") + " · " + status.processed
                : error
                  ? msg
                  : ""}
          </p>
        )}
        {data && s && m && r ? (
          <>
            <div className="flex meta">
              #{s.trial} ·{" "}
              {s.mode === "paper"
                ? t("模拟交易", "Paper")
                : t("回测", "Backtest")}{" "}
              ·{" "}
              {s.status === "complete"
                ? t("已完成", "Complete")
                : t("已停止", "Stopped")}{" "}
              · {last && stamp(data.chart[0][0])} — {last && stamp(last[0])} UTC
              · {t("留出集起始", "Holdout from")} {s.holdout_start}
            </div>
            <section className="stats">
              {[
                t("模拟净盈亏", "Net P&L"),
                t("成交笔数", "Fills"),
                t("风控拒绝", "Rejected"),
                t("处理 K 线", "Bars processed"),
              ].map((title, i) => (
                <article key={title}>
                  {title}
                  <b style={{ color: i ? "" : s.net_usd < 0 ? red : green }}>
                    {
                      [
                        usd(s.net_usd),
                        s.fills,
                        s.rejected,
                        s.bars.toLocaleString(),
                      ][i]
                    }
                  </b>
                  {!i && net.length > 1 && (
                    <svg viewBox="0 0 100 40">
                      <polyline
                        fill="none"
                        stroke={s.net_usd < 0 ? red : green}
                        strokeWidth="2"
                        points={net
                          .map(
                            (v, j) =>
                              (100 * j) / (net.length - 1) +
                              "," +
                              (38 - (36 * (v - low)) / (high - low || 1)),
                          )
                          .join(" ")}
                      />
                    </svg>
                  )}
                </article>
              ))}
            </section>
            <div className="grid">
              <article id="price">
                <h3>
                  <ChartCandlestick />
                  {s.symbol} <small>1m · UTC</small>
                  <span className="grow" />
                  <button
                    className={marks ? "active" : ""}
                    onClick={() => mark(!marks)}
                  >
                    {s.strategy} ↕
                  </button>
                  <button
                    className={vwap ? "active" : ""}
                    onClick={() => vw(!vwap)}
                  >
                    VWAP
                  </button>
                  <button
                    className={macd ? "active" : ""}
                    onClick={() => mc(!macd)}
                  >
                    MACD
                  </button>
                </h3>
                <Chart {...{ data, marks, vwap, macd, focus }} />
                {s.stats && (
                  <footer>
                    {t("胜率", "Win rate")}{" "}
                    {s.stats.win_pct == null ? "—" : s.stats.win_pct + "%"} ·{" "}
                    {t("平均盈亏比", "Payoff")} {s.stats.payoff ?? "—"} ·{" "}
                    {t("最大已实现回撤", "Max realized drawdown")}{" "}
                    {usd(s.stats.max_drawdown)}
                  </footer>
                )}
                {s.checklist && s.research && (
                  <details className="daily" open>
                    <summary>
                      {t("研究版 · 入场检查表", "Research · entry checks")} ·{" "}
                      {s.research.wait_open ? "09:30" : "09:12"} ET ·{" "}
                      {s.research.min_points || 0} –{" "}
                      {s.research.max_points || "∞"} pt · {t("中线", "Mid")}{" "}
                      {s.research.midpoint ? "ON" : "OFF"}
                    </summary>
                    <div className="scroll" style={{ maxHeight: 220 }}>
                      <table>
                        <thead>
                          <tr>
                            {[
                              t("日期", "Day"),
                              t("宽度", "Width"),
                              t("中线", "Mid"),
                              t("扫单", "Sweep"),
                              t("信号", "Signal"),
                              ...(s.strategy === "TBR24"
                                ? [t("确认", "Confirm"), "R"]
                                : []),
                              t("入场", "Entry"),
                              t("结果", "Result"),
                            ].map((x) => (
                              <th key={x}>{x}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {Object.entries(s.checklist).map(([day, c]) => (
                            <tr key={day}>
                              <td>{day}</td>
                              <td>{c.width ?? "—"}</td>
                              <td>{c.mid ?? "—"}</td>
                              <td>
                                {c.sweep === 1
                                  ? t("低", "Low")
                                  : c.sweep === -1
                                    ? t("高", "High")
                                    : "—"}
                              </td>
                              <td>{c.signal || "—"}</td>
                              {s.strategy === "TBR24" && (
                                <>
                                  <td>{c.confirmation || "—"}</td>
                                  <td>{c.rr ?? "—"}</td>
                                </>
                              )}
                              <td>{c.entry || "—"}</td>
                              <td>
                                {c.entry
                                  ? t("目标 ", "Target ") +
                                    c.target +
                                    " · " +
                                    (reasons[c.reason || ""] ||
                                      c.reason ||
                                      "") +
                                    " " +
                                    (c.pnl == null ? "" : usd(c.pnl))
                                  : c.decision
                                    ? reasons[c.decision] || c.decision
                                    : en
                                      ? c.status
                                      : (
                                          {
                                            shallow: "扫单过浅",
                                            unconfirmed: "未确认",
                                            ambiguous: "双向扫单",
                                            expired: "确认超时",
                                            missing_reference: "对照数据缺失",
                                            no_smt: "无背离",
                                            wide: "区间过宽",
                                            narrow: "区间过窄",
                                            swept: "未收回",
                                            midpoint: "中线过滤",
                                            waiting: "未扫单",
                                            incomplete: "区间不完整",
                                            gap: "数据缺口",
                                            confirmed: "已确认",
                                          } as Record<string, string>
                                        )[c.status]}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </details>
                )}
                {s.strategy.startsWith("TBR") && (
                  <footer>
                    {t(
                      "纽约 08:12–09:12 · 红线为区间高点，绿线为低点 · 止盈看另一端",
                      "08:12–09:12 ET · Red high / green low · Opposite boundary target",
                    )}
                  </footer>
                )}
                <footer>
                  {t(
                    "蓝色箭头为通过验证的信号，灰色为否决。",
                    "Blue arrows passed validation. Gray signals were vetoed.",
                  )}{" "}
                  ·{" "}
                  <a
                    href="https://www.tradingview.com/"
                    target="_blank"
                    rel="noreferrer"
                  >
                    TradingView Lightweight Charts™
                  </a>
                </footer>
              </article>
              <article>
                <h3>
                  <Network />
                  {t("智能体决策", "Agent decisions")}
                  <span className="grow" />
                  <small>07</small>
                </h3>
                {names.map((n, i) => {
                  const Icon = icons[i];
                  return (
                    <div className="agent" key={n}>
                      <Icon />
                      <span>
                        {en
                          ? n
                          : [
                              "总指挥",
                              "市场侦察",
                              "量化研究",
                              "策略验证",
                              "组合管理",
                              "风险控制",
                              "模拟执行",
                            ][i]}
                      </span>
                      <small>{notes[i]}</small>
                    </div>
                  );
                })}
              </article>
              <article>
                <h3>
                  <ArrowLeftRight />
                  {t("交易日志", "Journal")}
                  <span className="grow" />
                  <select
                    value={filter}
                    onChange={(e) => {
                      select(e.target.value);
                      paginate(0);
                    }}
                  >
                    <option value="approved">{t("成交", "Fills")}</option>
                    <option value="other">{t("拒绝", "Rejected")}</option>
                    <option value="all">{t("全部", "All")}</option>
                  </select>
                </h3>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        {[
                          "UTC",
                          t("方向", "Side"),
                          t("手数", "Qty"),
                          t("入场", "Entry"),
                          t("出场", "Exit"),
                          t("原因", "Reason"),
                          t("盈亏", "P&L"),
                        ].map((x) => (
                          <th key={x}>{x}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {rows.slice(page, page + 8).map((x) => (
                        <tr
                          key={x.fill_bar}
                          onClick={() => {
                            point(Date.parse(x.fill_bar) / 1000);
                            document
                              .getElementById("price")
                              ?.scrollIntoView({ behavior: "smooth" });
                          }}
                        >
                          <td>{x.fill_bar.slice(5, 16).replace("T", " ")}</td>
                          <td style={{ color: x.side > 0 ? green : red }}>
                            {x.side > 0 ? t("多", "Long") : t("空", "Short")}
                          </td>
                          <td>{x.qty}</td>
                          <td>{x.entry ?? "—"}</td>
                          <td>{x.exit ?? "—"}</td>
                          <td>{reasons[x.reason || x.decision]}</td>
                          <td style={{ color: (x.pnl ?? 0) < 0 ? red : green }}>
                            {x.pnl === null ? "—" : usd(x.pnl)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <footer className="flex">
                  {rows.length
                    ? t("点击交易定位 K 线", "Select a trade to locate its bar")
                    : t("无记录", "No records")}
                  <span className="grow" />
                  <button disabled={!page} onClick={() => paginate(page - 8)}>
                    ‹
                  </button>
                  {page / 8 + 1} / {Math.ceil(rows.length / 8) || 1}
                  <button
                    disabled={page + 8 >= rows.length}
                    onClick={() => paginate(page + 8)}
                  >
                    ›
                  </button>
                </footer>
              </article>
              <article>
                <h3>
                  <ShieldCheck />
                  {t("风控监测", "Risk monitor")}
                </h3>
                {[
                  t("末交易日亏损", "Final session loss"),
                  t("距追踪底线的剩余额度", "Trailing cushion"),
                  t("单笔计划风险", "Planned trade risk"),
                ].map((title, i) => {
                  const n = [
                      Math.max(0, -m.today),
                      r.trailing - m.drawdown,
                      m.qty * m.cost,
                    ][i],
                    cap = [r.daily, r.trailing, r.trade][i];
                  return (
                    <div className="risk" key={title}>
                      {title}
                      <b>
                        {usd(n)} / {usd(cap)}
                      </b>
                      <progress max={cap} value={Math.max(0, n)} />
                    </div>
                  );
                })}
                {r.target_usd && (
                  <footer>
                    MNQ × {r.contracts} · SL {usd(r.trade)} · TP{" "}
                    {s.strategy.startsWith("TBR")
                      ? t("区间另一端", "Opposite boundary")
                      : usd(r.target_usd)}{" "}
                    · {t("移动止损", "Trail")} {usd(r.trail_usd)}
                  </footer>
                )}
                <footer>
                  {t(
                    "自定义 Topstep 风格规则 · 每次回放独立计账",
                    "Custom Topstep-style limits · fresh account per replay",
                  )}
                </footer>
              </article>
            </div>
          </>
        ) : (
          <article className="empty">
            <ChartCandlestick />
            <h2>{t("导入历史行情", "Import historical prices")}</h2>
            <p>
              {t(
                "上传至少两个交易日的 1 分钟 CSV 或 JSONL。",
                "Upload at least two sessions of one-minute CSV or JSONL.",
              )}
            </p>
            <button
              className="primary"
              disabled={waiting || status.busy}
              onClick={() => show("run")}
            >
              <Upload />
              {t("选择数据", "Choose data")}
            </button>
          </article>
        )}
      </main>
      {modal && (
        <div className="overlay">
          <article className="modal">
            <h3>
              {isRun ? <SlidersHorizontal /> : <History />}
              {isRun ? t("新建回放", "New replay") : t("历史记录", "History")}
              <span className="grow" />
              <button onClick={() => show("")}>
                <X />
              </button>
            </h3>
            {isRun ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  run();
                }}
              >
                <label className="upload">
                  <Upload />
                  {file?.name ||
                    t("选择 1 分钟 CSV / JSONL", "Choose 1m CSV / JSONL")}
                  <input
                    type="file"
                    accept=".csv,.jsonl"
                    hidden
                    onChange={(e) => choose(e.target.files?.[0])}
                  />
                </label>
                <p>
                  timestamp, open, high, low, close, volume · ISO 8601 + UTC
                  offset
                </p>
                <div className="fields">
                  <select
                    value={mode}
                    onChange={(e) => setMode(e.target.value)}
                  >
                    <option value="paper">{t("模拟交易", "Paper")}</option>
                    <option value="backtest">{t("回测", "Backtest")}</option>
                  </select>
                  <select
                    value={symbol}
                    onChange={(e) => {
                      sym(e.target.value);
                      selectReference(undefined);
                      if (
                        strategy.startsWith("TBR") &&
                        !(
                          ["TBR23", "TBR24"].includes(strategy)
                            ? ["NQ", "MNQ", "ES", "MES"]
                            : ["NQ", "MNQ"]
                        ).includes(e.target.value)
                      )
                        strat("FVG");
                      if (info)
                        configure(
                          e.target.value === "MNQ" ? info.mnq : info.rules,
                        );
                    }}
                  >
                    {info?.symbols.map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                  <select
                    value={strategy}
                    onChange={(e) => strat(e.target.value)}
                  >
                    {info?.strategies
                      .filter((x) =>
                        ["TBR23", "TBR24"].includes(x)
                          ? ["NQ", "MNQ", "ES", "MES"].includes(symbol)
                          : x !== "TBR" || ["NQ", "MNQ"].includes(symbol),
                      )
                      .map((x) => (
                        <option key={x}>{x}</option>
                      ))}
                  </select>
                </div>
                <p>
                  {t(
                    "可选交易日范围 · 保留最后 30%",
                    "Optional session range · final 30% reserved",
                  )}
                </p>
                <div className="fields">
                  <input
                    type="date"
                    value={start}
                    onChange={(e) => from(e.target.value)}
                  />
                  <input
                    type="date"
                    value={end}
                    onChange={(e) => to(e.target.value)}
                  />
                </div>
                <div className="fields">
                  {symbol === "MNQ" && (
                    <small style={{ gridColumn: "1/-1" }}>
                      {t(
                        "整仓美元，止损止盈含费用和滑点。入场即跟踪，按已完成 K 线更新，跳空可能超损。",
                        "USD per position including costs. Trail from entry using completed bars. Gaps can exceed SL.",
                      )}
                    </small>
                  )}
                  {strategy === "TBR24" && (
                    <>
                      {(
                        [
                          "sweep_ticks",
                          "confirm_bars",
                          "min_rr",
                          "breakeven_r",
                        ] as const
                      ).map((k, i) => (
                        <label key={k}>
                          {
                            [
                              t("扫单深度（跳）", "Sweep ticks"),
                              t("确认窗口（分钟）", "Confirmation bars"),
                              t("最低净盈亏比", "Min net R"),
                              t("保本触发 R · 0 关", "Breakeven R · 0 off"),
                            ][i]
                          }
                          <input
                            type="number"
                            min={i < 2 ? 1 : 0}
                            step={i < 2 ? 1 : "any"}
                            required
                            value={advanced[k]}
                            onChange={(e) =>
                              setAdvanced({ ...advanced, [k]: +e.target.value })
                            }
                          />
                        </label>
                      ))}
                      <label>
                        {t("二次确认", "Confirmation")}{" "}
                        <select
                          value={advanced.confirmation}
                          onChange={(e) =>
                            setAdvanced({
                              ...advanced,
                              confirmation: e.target.value,
                            })
                          }
                        >
                          {["any", "MSS", "FVG", "IFVG", "off"].map((x) => (
                            <option key={x} value={x}>
                              {x === "any"
                                ? t("任一", "Any")
                                : x === "off"
                                  ? t("关闭", "Off")
                                  : x}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        <input
                          type="checkbox"
                          checked={advanced.smt}
                          onChange={(e) =>
                            setAdvanced({ ...advanced, smt: e.target.checked })
                          }
                        />{" "}
                        SMT ·{" "}
                        {
                          (
                            {
                              MNQ: "MES",
                              NQ: "ES",
                              ES: "NQ",
                              MES: "MNQ",
                            } as Record<string, string>
                          )[symbol]
                        }
                      </label>
                      {advanced.smt && (
                        <label
                          className="upload"
                          style={{ gridColumn: "1/-1" }}
                        >
                          {reference?.name ||
                            t(
                              "选择同步对照文件（需 symbol 列）",
                              "Select aligned reference with symbol",
                            )}
                          <input
                            hidden
                            type="file"
                            accept=".csv,.jsonl"
                            onChange={(e) =>
                              selectReference(e.target.files?.[0])
                            }
                          />
                        </label>
                      )}
                    </>
                  )}
                  {["TBR23", "TBR24"].includes(strategy) && (
                    <>
                      <small style={{ gridColumn: "1/-1" }}>
                        {t(
                          "研究版 · 纽约时间。区间宽度按指数点计算，0 关闭该项。仅影响本次回放。",
                          "Research · ET. Range limits in points, 0 disables a bound. Replay only.",
                        )}
                      </small>
                      {(["min_points", "max_points"] as const).map((k, i) => (
                        <label key={k}>
                          {i
                            ? t("最大宽度", "Max width")
                            : t("最小宽度", "Min width")}
                          <input
                            type="number"
                            min="0"
                            step="any"
                            required
                            value={research[k]}
                            onChange={(e) =>
                              setResearch({ ...research, [k]: +e.target.value })
                            }
                          />
                        </label>
                      ))}
                      {(["wait_open", "midpoint"] as const).map((k, i) => (
                        <label key={k}>
                          <input
                            type="checkbox"
                            checked={research[k]}
                            onChange={(e) =>
                              setResearch({
                                ...research,
                                [k]: e.target.checked,
                              })
                            }
                          />
                          {i
                            ? t(
                                "下半区做多，上半区做空",
                                "Long below / short above mid",
                              )
                            : t("09:30 起观察扫单", "Watch from 09:30")}
                        </label>
                      ))}
                      {research.max_points > 0 &&
                        research.min_points > research.max_points && (
                          <small>
                            {t("最小宽度不能大于最大宽度", "Inverted bounds")}
                          </small>
                        )}
                    </>
                  )}
                  {strategy.startsWith("TBR") && (
                    <small style={{ gridColumn: "1/-1" }}>
                      {t(
                        "纽约 08:12–09:12 定区间，扫高收回做空，扫低收回做多。止盈看另一端，每天最多一笔，10:00 后不开仓。",
                        "08:12–09:12 ET range. Fade the reclaim toward the opposite boundary. One trade daily before 10:00.",
                      )}
                    </small>
                  )}
                  {Object.keys(rules)
                    .filter(
                      (k) =>
                        !strategy.startsWith("TBR") ||
                        !["target_usd", "trades"].includes(k),
                    )
                    .map((k) => (
                      <label key={k}>
                        {labels[k]}
                        <input
                          type="number"
                          required
                          min={k === "fee" ? 0.01 : 1}
                          step={k === "fee" ? 0.01 : 1}
                          value={rules[k] || ""}
                          onChange={(e) =>
                            configure({ ...rules, [k]: +e.target.value })
                          }
                        />
                      </label>
                    ))}
                </div>
                {error && <p className="notice">{msg}</p>}
                <button
                  className="primary"
                  disabled={
                    !file ||
                    (strategy === "TBR24" && advanced.smt && !reference) ||
                    waiting ||
                    status.busy ||
                    status.killed
                  }
                >
                  <Play />
                  {waiting
                    ? t("处理中", "Processing")
                    : t("开始回放", "Start replay")}
                </button>
              </form>
            ) : (
              <div className="list">
                {!info?.history.length && t("暂无记录", "No runs")}
                {info?.history.map((x) => (
                  <button key={x.id} onClick={() => view(x.id).catch(failure)}>
                    #{x.id} · {x.symbol} · {x.strategy} · {x.mode} · {x.created}{" "}
                    UTC
                  </button>
                ))}
              </div>
            )}
          </article>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
