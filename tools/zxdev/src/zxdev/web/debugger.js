// ZX debugger page: talks to the DevBench REST API (/api/cmd/<session command>).
const $ = (id) => document.getElementById(id);
const hex = (v, n = 4) => (v >>> 0).toString(16).toUpperCase().padStart(n, "0");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const params = new URLSearchParams(location.search);
let state = null, busy = false, srcFile = null, srcLines = [], srcCache = {}, selLine = null, memAddr = "pc", logCursor = 0;

async function api(path, body, method) {
  const r = await fetch(path, {method: method || (body !== undefined ? "POST" : "GET"),
    headers: {"Content-Type": "application/json"}, body: body !== undefined ? JSON.stringify(body) : undefined});
  const t = r.headers.get("content-type") || "";
  const d = t.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw new Error(d.error || r.statusText);
  return d;
}
const cmd = (name, args) => api("/api/cmd/" + name, args || {});
function msg(t, bad) { $("msg").textContent = t; $("msg").className = "status" + (bad ? " err" : ""); }
function base(p) { return (p || "").split("/").pop(); }

async function act(fn) {
  if (busy) return;
  busy = true;
  document.body.dataset.busy = "1";
  try { await fn(); await refresh(); } catch (e) { msg(e.message, true); }
  busy = false;
  delete document.body.dataset.busy;
}

function stopText(r) {
  if (!r || !r.why) return "";
  const where = r.line ? ` at ${base(r.line)}` : "";
  return `${r.why}${r.symbol ? " in " + r.symbol : ""}${where}`;
}

async function loadSource(file) {
  if (!file) return;
  if (!srcCache[file]) {
    try { srcCache[file] = (await api(`/api/source?project=${encodeURIComponent($("projects").value)}&file=${encodeURIComponent(file)}`)).lines; }
    catch (e) { srcCache[file] = [`// source not available: ${e.message}`]; }
  }
  srcFile = file; srcLines = srcCache[file];
}

function renderSource() {
  const cur = state && state.source && state.source.file === srcFile ? state.source.line : -1;
  const bps = new Set((state ? state.breakpoints : []).map((b) => b.src).filter(Boolean));
  const el = $("source");
  const frag = document.createDocumentFragment();
  srcLines.forEach((text, i) => {
    const n = i + 1, row = document.createElement("div");
    row.className = "ln" + (n === cur ? " cur" : "") + (bps.has(`${srcFile}:${n}`) ? " bp" : "") + (n === selLine ? " sel" : "");
    row.dataset.line = n;
    const g = document.createElement("span"); g.className = "gut"; g.textContent = n;
    g.title = "toggle breakpoint";
    g.onclick = (ev) => { ev.stopPropagation(); toggleBp(n); };
    const c = document.createElement("span"); c.className = "code"; c.textContent = text;
    row.onclick = () => { selLine = n; renderSource(); };
    row.append(g, c);
    frag.append(row);
  });
  el.replaceChildren(frag);
  const curRow = el.querySelector(".cur");
  if (curRow) curRow.scrollIntoView({block: "center"});
  $("where").textContent = state && state.source ? `${state.source.function || ""} line ${state.source.line}` : (state && state.has_line_info ? "no source line at PC" : "no line info: build with -debug");
}

async function toggleBp(n) {
  await act(async () => {
    const key = `${srcFile}:${n}`;
    const have = (state.breakpoints || []).find((b) => b.src === key);
    if (have) await cmd("break_clear", {addr: have.addr});
    else await cmd("break_line", {file: srcFile, line: n});
  });
}

function renderRegs() {
  const r = state.regs, row = (a) => a.map((k) => `${k.padEnd(4)} ${hex(r[k] ?? 0)}`).join("   ");
  $("regs").textContent = [row(["PC", "SP"]), row(["AF", "BC"]), row(["DE", "HL"]), row(["IX", "IY"]),
    row(["AF'", "BC'"]), row(["DE'", "HL'"]), `I ${hex(r.I ?? 0, 2)}  R ${hex(r.R ?? 0, 2)}  IM ${r.IM}  IFF ${r.IFF}`,
    state.symbol ? `PC = ${state.symbol}` : ""].join("\n");
  $("flags").innerHTML = Object.entries(state.flags).map(([k, v]) => `<span class="${v ? "on" : ""}" title="flag ${k}">${k}</span>`).join("");
  $("stack").textContent = state.callstack.map((f, i) => i === 0
    ? `#0 ${hex(f.pc)} ${f.symbol || ""}${f.line ? "  " + base(f.line) : ""}`
    : `#${i} ${hex(f.call)} ${f.symbol || ""}${f.line ? "  " + base(f.line) : ""}  (ret ${hex(f.return)})`).join("\n")
    + (state.ix_frames.length ? "\n-- IX chain --\n" + state.ix_frames.map((f) => `IX=${hex(f.ix)} ret ${hex(f.return)} ${f.symbol || ""}`).join("\n") : "");
}

function renderLists() {
  $("watches").innerHTML = state.watches.map((w, i) => `<div class="w" data-i="${i}"><code>${esc(w.expr)}</code><b>${w.error ? `<span class="err">${esc(w.error)}</span>` : `${w.value} (${w.hex})`}</b><button data-rm="${esc(w.expr)}" title="remove">x</button></div>`).join("") || '<span class="status">none</span>';
  $("watches").querySelectorAll("[data-rm]").forEach((b) => b.onclick = () => act(() => cmd("unwatch_expr", {expr: b.dataset.rm})));
  const bps = state.breakpoints.map((b) => `<div class="w"><b>break $${hex(b.addr)} ${b.src ? esc(base(b.src)) : ""} ${b.cond ? "if " + esc(b.cond) : ""} (hits ${b.hits})</b><button data-bp="${b.addr}">x</button></div>`);
  const wps = state.watchpoints.map((w) => `<div class="w"><b>watch ${w.kind} $${hex(w.addr)}+${w.length}${w.value !== null && w.value !== undefined ? " == " + w.value : ""} (hits ${w.hits})</b><button data-wp="${w.addr}">x</button></div>`);
  $("bplist").innerHTML = bps.concat(wps).join("") || '<span class="status">none</span>';
  $("bplist").querySelectorAll("[data-bp]").forEach((b) => b.onclick = () => act(() => cmd("break_clear", {addr: +b.dataset.bp})));
  $("bplist").querySelectorAll("[data-wp]").forEach((b) => b.onclick = () => act(() => cmd("unwatch_ex", {addr: +b.dataset.wp})));
}

async function renderMem() {
  try {
    const m = await cmd("mem_view", {addr: memAddr, length: 256});
    $("mem").innerHTML = (m.symbol ? `<div class="s">${esc(m.symbol)}</div>` : "") + m.rows.map((r) =>
      `<div class="r"><span class="a">${hex(r.addr)}</span><span>${r.hex.padEnd(47)}</span><span>${esc(r.ascii)}</span><span class="s">${r.symbol ? esc(r.symbol) : ""}</span></div>`).join("");
    $("mem").dataset.addr = m.addr;
  } catch (e) { $("mem").textContent = e.message; }
}

async function renderHw() {
  try { $("hw").textContent = JSON.stringify(await cmd("hw_inspect"), (k, v) => (k === "regs" && Array.isArray(v) ? v.map((x) => hex(x, 2)).join(" ") : v), 1); }
  catch (e) { $("hw").textContent = e.message; }
}

async function refresh() {
  try { state = await cmd("debug_state"); } catch (e) { state = null; msg(e.message, true); return; }
  document.body.dataset.pc = hex(state.pc);
  $("rewind").checked = state.rewind.enabled;
  if (state.files && !$("files").options.length) {
    $("files").innerHTML = state.files.map((f) => `<option value="${esc(f)}">${esc(base(f))}</option>`).join("");
  }
  if (state.source && state.source.file !== srcFile) { await loadSource(state.source.file); $("files").value = state.source.file; }
  else if (!srcFile && state.files && state.files.length) { await loadSource(state.files[0]); }
  renderSource(); renderRegs(); renderLists();
  $("dis").textContent = (await cmd("disasm", {addr: "pc", count: 10})).listing;
  $("screen").src = "/api/screen.png?t=" + Date.now();
  await renderMem();
  const lg = await cmd("log", {all: true});
  $("log").textContent = lg.text.split("\n").slice(-60).join("\n");
  const ls = state.last_stop;
  msg(`frame ${state.frame} · ${stopText(ls)}${state.rewind.enabled ? ` · rewind ${state.rewind.snapshots} snaps` : ""}`);
}

async function projects() {
  const ps = await api("/api/projects");
  $("projects").innerHTML = ps.map((p) => `<option value="${p.name}">${p.name}</option>`).join("");
  if (params.get("project")) $("projects").value = params.get("project");
  if (params.get("ready")) $("ready").value = params.get("ready");
}

async function attach() {
  msg("booting…");
  state = await api("/api/debug/attach", {project: $("projects").value, program: params.get("program"), ready: $("ready").value || null});
  srcFile = null; srcCache = {}; $("files").innerHTML = "";
  await refresh();
}

$("attach").onclick = () => act(async () => { await attach(); });
$("run").onclick = () => act(async () => { const r = await cmd("dbg_resume", {max_frames: 500}); msg(stopText(r)); });
$("stepi").onclick = () => act(() => cmd("dbg_step"));
$("over").onclick = () => act(() => cmd("dbg_step_over"));
$("out").onclick = () => act(() => cmd("step_out"));
$("lover").onclick = () => act(() => cmd("step_line", {mode: "over"}));
$("linto").onclick = () => act(() => cmd("step_line", {mode: "into"}));
$("runto").onclick = () => act(async () => {
  if (!selLine) throw new Error("click a source line first");
  await cmd("run_to_line", {file: srcFile, line: selLine});
});
$("rwf").onclick = () => act(() => cmd("rewind", {unit: "frame", count: 1}));
$("rwi").onclick = () => act(() => cmd("rewind", {unit: "instruction", count: 1}));
$("rewind").onchange = () => act(() => cmd("rewind_enable", {on: $("rewind").checked}));
$("files").onchange = () => act(async () => { await loadSource($("files").value); renderSource(); });
$("wadd").onclick = () => act(async () => { await cmd("watch_expr", {expr: $("wexpr").value}); $("wexpr").value = ""; });
$("wexpr").onkeydown = (e) => { if (e.key === "Enter") $("wadd").click(); };
$("bpadd").onclick = () => act(() => cmd("break_if", {addr: $("bpaddr").value, condition: $("bpcond").value || null}));
$("wpadd").onclick = () => act(() => cmd("watch_ex", {addr: $("wpaddr").value, length: +$("wplen").value || 1, kind: $("wpkind").value, value: $("wpval").value || null}));
$("bpclear").onclick = () => act(async () => { await cmd("break_clear"); await cmd("unwatch_ex"); });
$("memgo").onclick = () => { memAddr = $("memaddr").value; renderMem(); };
$("memaddr").onkeydown = (e) => { if (e.key === "Enter") $("memgo").click(); };
const memMove = (d) => { const a = +($("mem").dataset.addr || 0) + d; memAddr = String(Math.max(0, a & 0xFFFF)); $("memaddr").value = "$" + hex(+memAddr); renderMem(); };
$("memprev").onclick = () => memMove(-256);
$("memnext").onclick = () => memMove(256);
$("hwrefresh").onclick = renderHw;
document.addEventListener("keydown", (e) => {
  if (/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)) return;
  if (e.key === "F5") { e.preventDefault(); $("run").click(); }
  else if (e.key === "F7") { e.preventDefault(); $("stepi").click(); }
  else if (e.key === "F10") { e.preventDefault(); $("over").click(); }
  else if (e.key === "F11" && e.shiftKey) { e.preventDefault(); $("out").click(); }
});

(async () => {
  try {
    await projects();
    $("disasm-link").onclick = () => { $("disasm-link").href = `/disasm?project=${encodeURIComponent($("projects").value)}&live=true`; };
    const ss = await api("/api/sessions");
    if (ss.length) await act(async () => {});          // join the running session
    else msg("press Attach to boot the project paused");
  } catch (e) { msg(e.message, true); }
})();
