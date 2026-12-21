const ny = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "America/New_York",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
function parseFeed(raw, symbol, now) {
  const lines = raw.trim().split(/\r?\n/),
    csv = !lines[0].startsWith("{");
  const fields = csv
    ? lines
        .shift()
        .split(",")
        .map((x) => x.trim())
    : [];
  const rows = [],
    keys = ["open", "high", "low", "close", "volume"];
  let prev = -Infinity;
  for (const line of lines) {
    const cells = csv ? line.split(",") : [];
    if (csv && cells.length !== fields.length) throw Error("CSV 列数不符");
    const r = csv
      ? Object.fromEntries(fields.map((k, i) => [k, cells[i].trim()]))
      : JSON.parse(line);
    const t = Date.parse(r.timestamp);
    if (
      r.symbol !== symbol ||
      !/^\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::00(?:\.0+)?)?(Z|[+-]\d\d:\d\d)$/.test(
        r.timestamp,
      ) ||
      !Number.isFinite(t) ||
      t % 60000 ||
      t <= prev ||
      t > now
    )
      throw Error("品种或时间不符");
    prev = t;
    const values = keys.map((k) =>
      (typeof r[k] === "string" && r[k].trim()) || typeof r[k] === "number"
        ? Number(r[k])
        : NaN,
    );
    const [o, h, l, c, v] = values;
    if (
      !values.every(Number.isFinite) ||
      l <= 0 ||
      v < 0 ||
      l > Math.min(o, c) ||
      h < Math.max(o, c) ||
      values.slice(0, 4).some((p) => !Number.isInteger(p * 4))
    )
      throw Error("OHLCV 或最小跳动不符");
    if (t + 60000 <= now)
      rows.push({
        timestamp: new Date(t).toISOString(),
        symbol,
        open: o,
        high: h,
        low: l,
        close: c,
        volume: v,
      });
  }
  if (!rows.length) throw Error("没有收盘数据");
  const last = rows.at(-1),
    end = Date.parse(last.timestamp),
    stamp = ny.format(end);
  const day = stamp.slice(0, 10),
    minute = Number(stamp.slice(11, 13)) * 60 + Number(stamp.slice(14));
  const today = rows.filter(
    (r) =>
      Date.parse(r.timestamp) >= end - 26 * 3600000 &&
      ny.format(Date.parse(r.timestamp)).startsWith(day),
  );
  const byMinute = new Map(
    today.map((r) => {
      let s = ny.format(Date.parse(r.timestamp));
      return [Number(s.slice(11, 13)) * 60 + Number(s.slice(14)), r];
    }),
  );
  if (byMinute.size !== today.length) throw Error("重复纽约分钟");
  function box(start) {
    if (minute < start) return "等待";
    const bars = [];
    for (let i = start; i <= Math.min(minute, start + 59); i++) {
      if (!byMinute.has(i)) return "数据缺失";
      bars.push(byMinute.get(i));
    }
    return (
      bars.length +
      "/60　高 " +
      Math.max(...bars.map((r) => r.high)) +
      "　低 " +
      Math.min(...bars.map((r) => r.low))
    );
  }
  const current = now - end < 180000;
  const continuous = today.every(
    (r, i) =>
      !i ||
      Date.parse(r.timestamp) - Date.parse(today[i - 1].timestamp) === 60000,
  );
  return {
    rows,
    today,
    current,
    continuous,
    report:
      symbol +
      "　" +
      stamp +
      " ET　收盘 " +
      last.close +
      "\nLondon  01:12　" +
      box(72) +
      "\nNY      08:12　" +
      box(492) +
      "\n已验证 " +
      rows.length +
      " 根分钟线",
  };
}
if (typeof module !== "undefined") module.exports = parseFeed;
