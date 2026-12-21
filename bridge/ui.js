const el = (id) => document.getElementById(id);
let source,
  target,
  data,
  epoch = 0,
  busy = false;
function stop(msg) {
  epoch++;
  source = target = data = null;
  el("state").textContent = msg;
  el("report").textContent = "同步已停止";
  el("download").disabled = el("write").disabled = true;
}
const encode = (rows) => rows.map((r) => JSON.stringify(r)).join("\n") + "\n";
async function refresh() {
  if (!source || busy) return;
  busy = true;
  const id = epoch;
  try {
    const file = await source.getFile();
    if (file.size > 25000000) throw Error();
    const result = parseFeed(await file.text(), el("symbol").value, Date.now());
    if (id !== epoch) return;
    data = result;
    el("report").textContent = data.report;
    el("download").disabled = false;
    const ready =
      data.current && data.continuous && el("symbol").value === "MNQ";
    el("write").disabled = !ready || !!target;
    el("state").textContent = !data.current
      ? "历史 / 行情过期 · 暂停输出"
      : !data.continuous
        ? "分钟缺口 · 暂停输出"
        : "仅查看 · 文件最近有行情";
    if (ready && target) {
      const stream = await target.createWritable();
      await stream.write(encode(data.today));
      if (id !== epoch) {
        await stream.abort();
        return;
      }
      await stream.close();
      if (id === epoch)
        el("state").textContent = "已写入模拟文件 · " + file.name;
    }
  } catch {
    if (id === epoch) stop("读取或写入失败，请检查格式、权限和品种后重选");
  } finally {
    busy = false;
  }
}
el("stop").onclick = el("symbol").onchange = () => stop("已停止");
el("pick").onclick = async () => {
  stop("等待选择");
  const id = epoch;
  try {
    const [handle] = await showOpenFilePicker();
    if (id === epoch) {
      source = handle;
      await refresh();
    }
  } catch {
    if (id === epoch) stop("未选择文件");
  }
};
el("write").onclick = async () => {
  const id = epoch;
  try {
    const handle = await showSaveFilePicker({
      suggestedName: "Hera-MNQ.jsonl",
    });
    if (id !== epoch) return;
    if ((await handle.isSameEntry(source)) || (await handle.getFile()).size)
      throw Error();
    if (id === epoch) {
      target = handle;
      await refresh();
    }
  } catch {
    if (id === epoch)
      el("state").textContent = "请选择新的空文件，不能覆盖源文件";
  }
};
el("download").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([encode(data.rows)]));
  a.download = el("symbol").value + ".jsonl";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
};
setInterval(refresh, 10000);
