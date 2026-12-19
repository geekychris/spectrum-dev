// Disassembler page: virtual-scrolled listing over /api/disasm/range, xrefs, annotations, export, trace capture.
const $ = (id) => document.getElementById(id);
const hex = (v, n = 4) => (v >>> 0).toString(16).toUpperCase().padStart(n, "0");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const ROW = 18, CHUNK = 400;
const params = new URLSearchParams(location.search);
let total = 0, chunks = {}, sel = null, spec = {}, bps = new Set(), epoch = 0;

async function api(path, body) {
  const r = await fetch(path, {method: body !== undefined ? "POST" : "GET", headers: {"Content-Type": "application/json"},
    body: body !== undefined ? JSON.stringify(body) : undefined});
  const t = r.headers.get("content-type") || "";
  const d = t.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw new Error(d.error || r.statusText);
  return d;
}
function msg(t, bad) { $("msg").textContent = t; $("msg").className = "status" + (bad ? " err" : ""); }
function qs(extra) {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries({...spec, ...(extra || {})})) if (v !== undefined && v !== null && v !== "" && v !== false) p.set(k, v);
  return p.toString();
}
async function chunk(i) {
  const key = `${epoch}:${i}`;
  if (!chunks[key]) chunks[key] = api(`/api/disasm/range?${qs({offset: i * CHUNK, count: CHUNK})}`);
  return chunks[key];
}
async function renderRows() {
  const sc = $("scroller"), first = Math.max(0, Math.floor(sc.scrollTop / ROW) - 10);
  const last = Math.min(total, first + Math.ceil(sc.clientHeight / ROW) + 20);
  const need = new Set();
  for (let i = first; i < last; i += 1) need.add(Math.floor(i / CHUNK));
  const data = {};
  for (const c of need) data[c] = (await chunk(c)).lines;
  const out = [];
  for (let i = first; i < last; i++) {
    const l = (data[Math.floor(i / CHUNK)] || [])[i % CHUNK];
    if (!l) continue;
    const t = l.target !== null && l.target !== undefined ? esc(l.text).replace(/(\S+)$/, `<a data-go="${l.target}">$1</a>`) : esc(l.text);
    out.push(`<div class="dl ${l.kind === "code" ? "code" : "data"} ${l.source === "trace" ? "trace" : ""} ${sel === l.addr ? "sel" : ""}" data-a="${l.addr}">` +
      `<span class="bp" data-bp="${l.addr}">${bps.has(l.addr) ? "●" : ""}</span><span class="ad">${hex(l.addr)}</span><span class="by">${esc(l.bytes)}</span>` +
      `<span class="lb">${l.label ? esc(l.label) + ":" : ""}</span><span class="tx">${t}</span><span class="cm">${l.comment ? "; " + esc(l.comment) : (l.xrefs ? `; ${l.xrefs} xref${l.xrefs > 1 ? "s" : ""}` : "")}</span></div>`);
  }
  const rows = $("rows");
  rows.style.top = `${first * ROW}px`;
  rows.innerHTML = out.join("");
}
async function open(extra) {
  spec = {project: params.get("project") || undefined};
  if ($("live").checked) spec = {live: "true"}; else if ($("file").value) spec = {file: $("file").value, load: $("load").value || undefined};
  else spec = {project: $("projects").value};
  if ($("z80n").checked) spec.z80n = "true";
  epoch++; chunks = {};
  const d = await chunk(0);
  total = d.total;
  $("spacer").style.height = `${total * ROW}px`;
  const m = d.meta;
  $("meta").textContent = `${m.source} · ${total} items · ${m.z80n ? "Z80N" : "Z80"}${m.entries.length ? " · entry $" + hex(m.entries[0]) : ""}` +
    `${m.trace_quality ? " · trace " + m.trace_quality : ""}${m.annotated ? " · annotated" : ""}${m.notes.length ? " · " + m.notes.join("; ") : ""}`;
  $("export").href = `/api/disasm/export?${qs()}`;
  $("dbglink").href = m.project ? `/debug?project=${encodeURIComponent(m.project)}` : "/debug";
  $("scroller").scrollTop = 0;
  await renderRows();
  if (extra && extra.start !== undefined) await goTo(extra.start);
  msg("");
}
async function goTo(addr) {
  const d = await api(`/api/disasm/range?${qs({start: addr, count: 1})}`);
  $("scroller").scrollTop = d.offset * ROW;
  await renderRows();
  select(typeof addr === "number" ? addr : null);
}
async function resolveAddr(t) {
  t = t.trim();
  if (/^(\$|0x)?[0-9a-f]+$/i.test(t) && !/^[a-f]+$/i.test(t)) return parseInt(t.replace(/^\$/, "0x").replace(/^(?!0x)/, "0x"), 16);
  const all = await api(`/api/disasm/range?${qs({offset: 0, count: 2000})}`);
  for (let o = 0; o < total; o += 2000) {
    const w = o ? await api(`/api/disasm/range?${qs({offset: o, count: 2000})}`) : all;
    const hit = w.lines.find((l) => l.label === t);
    if (hit) return hit.addr;
  }
  throw new Error(`no label ${t}`);
}
async function select(addr) {
  sel = addr;
  $("selinfo").textContent = addr === null ? "" : `$${hex(addr)}`;
  await renderRows();
  if (addr === null) return;
  $("dbghere").href = `/debug?${new URLSearchParams({project: (await chunk(0)).meta.project || ""})}`;
  const x = await api(`/api/disasm/xrefs?${qs({addr})}`);
  $("xrefs").innerHTML = (x.label ? `<div class="status">${esc(x.label)}</div>` : "") +
    (x.xrefs.map((r) => `<div class="x" data-go="${r.from}">${r.kind.padEnd(8)} from $${hex(r.from)}</div>`).join("") || '<span class="status">no references</span>');
}
const guard = async (fn) => { try { await fn(); } catch (e) { msg(e.message, true); } };
$("scroller").addEventListener("scroll", () => guard(renderRows));
document.addEventListener("click", (ev) => {
  const t = ev.target;
  if (t.dataset && t.dataset.go) return guard(() => goTo(+t.dataset.go));
  if (t.dataset && t.dataset.bp) {
    const a = +t.dataset.bp;
    return guard(async () => {
      if (!$("live").checked) throw new Error("breakpoints need a live session (tick live)");
      if (bps.has(a)) { await api("/api/cmd/break_clear", {addr: a}); bps.delete(a); }
      else { await api("/api/cmd/break_if", {addr: a}); bps.add(a); }
      await renderRows();
    });
  }
  const row = t.closest && t.closest(".dl");
  if (row) guard(() => select(+row.dataset.a));
});
const annotate = async (body) => { await api("/api/disasm/annotate?" + qs(), {...body}); epoch++; chunks = {}; await renderRows(); };
$("open").onclick = () => guard(() => open());
$("gobtn").onclick = () => guard(async () => goTo(await resolveAddr($("goto").value)));
$("goto").onkeydown = (e) => { if (e.key === "Enter") $("gobtn").click(); };
$("blabel").onclick = () => guard(async () => {
  if (sel === null) throw new Error("select a line");
  const v = prompt("Label for $" + hex(sel) + " (empty removes it)", "");
  if (v !== null) { await annotate({addr: sel, label: v}); await select(sel); }
});
$("bcomment").onclick = () => guard(async () => {
  if (sel === null) throw new Error("select a line");
  const v = prompt("Comment for $" + hex(sel), "");
  if (v !== null) await annotate({addr: sel, comment: v});
});
$("bregion").onclick = () => guard(async () => {
  if (sel === null || !$("region").value) throw new Error("select a line and a region type");
  await annotate({region: $("region").value, start: sel, end: $("rend").value || sel + 1});
});
$("bbreak").onclick = () => guard(async () => { if (sel === null) throw new Error("select a line"); document.querySelector(`[data-bp="${sel}"]`)?.click(); });
$("capture").onclick = () => guard(async () => {
  if (!$("live").checked) throw new Error("tick live: the trace comes from the running session");
  msg("capturing 300 frames…");
  const r = await api("/api/disasm/coverage", {action: "capture", frames: 300});
  msg(`trace: ${r.addresses} addresses (${r.trace_quality})`);
  await open();
});
$("upload").onchange = () => guard(async () => {
  const f = $("upload").files[0];
  if (!f) return;
  const r = await fetch(`/api/disasm/upload?name=${encodeURIComponent(f.name)}`, {method: "POST", body: await f.arrayBuffer()});
  const d = await r.json();
  if (!r.ok) throw new Error(d.error);
  $("file").value = d.file; $("live").checked = false;
  await open();
});
(async () => {
  const ps = await api("/api/projects");
  $("projects").innerHTML = ps.map((p) => `<option value="${p.name}">${p.name}</option>`).join("");
  if (params.get("project")) $("projects").value = params.get("project");
  if (params.get("live") === "true") $("live").checked = true;
  if (params.get("file")) $("file").value = params.get("file");
  await guard(() => open(params.get("addr") ? {start: parseInt(params.get("addr"), 0)} : undefined));
})();
