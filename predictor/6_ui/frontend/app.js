/* NMS Spawn Predictor — front end. No build step, no dependencies.
 *
 * State lives in `S`; each view has a render function that rebuilds its HTML.
 * All clicks go through one delegated handler keyed on data-act.
 */
"use strict";

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = n => Number(n).toLocaleString("en-US");

const GALAXIES = ["Euclid", "Hilbert Dimension", "Calypso", "Hesperius Dimension", "Hyades", "Ickjamatew", "Budullangr", "Kikolgallr", "Eltiensleen", "Eissentam"];
const BIOME_COLOR = { Lush: "#4ade80", Toxic: "#a3e635", Scorched: "#fb923c", Radioactive: "#facc15", Frozen: "#7dd3fc", Barren: "#d6b88a",
  Dead: "#9ca3af", Weird: "#e879f9", Red: "#f87171", Green: "#34d399", Blue: "#60a5fa", Swamp: "#84a45a", Lava: "#ef4444", Waterworld: "#38bdf8", GasGiant: "#c4a5ff" };
const STAR_COLOR = { Yellow: "#fde047", Green: "#4ade80", Blue: "#60a5fa", Red: "#f87171", Purple: "#c084fc" };
const SHIP_COLOR = { Exotic: "#8b7bff", Fighter: "#ef4444", Hauler: "#f59e0b", Explorer: "#22d3ee", Shuttle: "#a3a3a3", "Living Ship": "#f472b6", "Solar Ship": "#facc15" };
const SHIP_ORDER = ["Exotic", "Living Ship", "Solar Ship", "Fighter", "Hauler", "Explorer", "Shuttle"];
const CLASS_ORDER = "SABC";
const LAYER_COLORS = ["#22d3ee", "#f472b6", "#a3e635", "#fb923c", "#e879f9", "#facc15", "#34d399", "#f87171"];
// Building classes worth offering as map layers, most useful first; the rest follow alphabetically.
const LAYER_FIRST = ["Monolith", "Plaque", "Ruin", "TreasureRuins", "Factory", "Harvester", "Observatory", "RadioTower", "Outpost", "Shop",
  "Depot", "Shelter", "Abandoned", "CrashedFreighter", "NPCDistressSignal", "DroneHive", "Settlement_Hub", "LargeBuilding"];
const MINOR_PART = /^_(LOGO|LETTER|NUMBER|RECT|DECAL|CDECAL|CORNERDECAL|SMALLSIGN|SIDE[LR]|PROCDUMMY|JNT|ROOTJNT)/;

const S = {
  tab: "system", sys: null, planet: null,
  crash: {},          // planet index -> /api/crash-sites response
  layers: {},         // planet index -> {class: [[lat, long], ...]}
  layerOn: {},        // planet index -> [class, ...] in colour order
  pf: { types: new Set(), classes: new Set(), pool: "", me: null, sel: null, sort: "type" },
  summary: null,
  region: { rows: [], loaded: [], loading: false, sort: "system", dir: 1,
            f: { race: "", wealth: "", economy: "", conflict: "", star: "", flag: "", biomes: new Set(), part: "", style: "" } },
};
let map = null;

// --- small helpers ------------------------------------------------------------

async function api(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  let d;
  try { d = await r.json(); } catch (e) { throw new Error("The server returned " + r.status); }
  if (d.error) throw new Error(d.error);
  return d;
}
let toastTimer = 0;
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg; t.classList.remove("hidden");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.add("hidden"), 2200);
}
async function copy(text) {
  try { await navigator.clipboard.writeText(text); toast("Copied " + text); }
  catch (e) { toast("Copy failed — select the text instead"); }
}
const store = {
  get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private mode */ } },
};
const words = s => String(s).replace(/([a-z])([A-Z])/g, "$1 $2");
const plural = (n, word) => `${fmt(n)} ${word}${n === 1 ? "" : "s"}`;
const dot = (color, size = 9) => `<span class="dot" style="background:${color};width:${size}px;height:${size}px"></span>`;
const typeRank = t => (SHIP_ORDER.indexOf(t) + 99) % 99;
const oddsHtml = o => CLASS_ORDER.split("").map(c => `${cls(c)} ${o[c]}%`).join(" &nbsp;");
const cls = c => `<span class="cls ${esc(c)}">${esc(c)}</span>`;
const biomeColor = b => BIOME_COLOR[b] || "#8892a6";
const galaxyName = g => GALAXIES[g] || "Galaxy " + (g + 1);
function partChips(parts) {
  return `<div class="parts">${parts.map(p => `<span class="part${MINOR_PART.test(p) ? " minor" : ""}">${esc(p.replace(/^_/, ""))}</span>`).join("")}</div>`;
}
function setHash() {
  if (!S.sys) return;
  const h = S.tab === "region" ? `#/region/${S.region.loaded[0] ? S.region.loaded[0].join("/") : ""}`
    : `#/${S.tab}/${S.sys.glyphs}/${S.sys.galaxy}` + (S.tab === "planet" && S.planet ? "/" + S.planet : "");
  if (location.hash !== h) history.replaceState(null, "", h);
}

// --- tabs and address bar -----------------------------------------------------

function setTab(t) {
  S.tab = t;
  $$("#tabs button").forEach(b => b.classList.toggle("on", b.dataset.tab === t));
  $$(".view").forEach(v => v.classList.toggle("on", v.id === "view-" + t));
  if (t === "planet") renderPlanet();
  if (t === "region") renderRegion();
  setHash();
}

function initAddressBar() {
  const g = $("#galaxy");
  for (let i = 0; i < 256; i++) g.add(new Option(`${i + 1} · ${galaxyName(i)}`, i));
  const grid = $("#padGrid");
  "0123456789ABCDEF".split("").forEach(h => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = h; b.dataset.act = "pad-key"; b.dataset.k = h;
    grid.appendChild(b);
  });
  $("#addr").addEventListener("input", drawSlots);
  $("#padBtn").addEventListener("click", () => {
    const open = $("#pad").classList.toggle("hidden") === false;
    $("#padBtn").setAttribute("aria-expanded", open);
    drawSlots();
  });
  document.addEventListener("click", e => {
    if (!e.target.closest("#addrForm")) { $("#pad").classList.add("hidden"); $("#padBtn").setAttribute("aria-expanded", false); }
  });
  $("#addrForm").addEventListener("submit", e => { e.preventDefault(); $("#pad").classList.add("hidden"); loadSystem($("#addr").value, +g.value); });
  $("#theme").addEventListener("click", () => {
    const cur = document.documentElement.dataset.theme || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
    const next = cur === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next; store.set("nms.theme", next);
    if (map) map.draw();
  });
  const th = store.get("nms.theme", null);
  if (th) document.documentElement.dataset.theme = th;
}
function drawSlots() {
  const v = $("#addr").value.replace(/\s/g, "").toUpperCase();
  const glyphs = /^[0-9A-F]{0,12}$/.test(v) ? v : "";
  const kinds = "psssyyzzzxxx";
  $("#slots").innerHTML = kinds.split("").map((k, i) => `<span class="${k}">${esc(glyphs[i] || "")}</span>`).join("");
}

// --- system -------------------------------------------------------------------

async function loadSystem(address, galaxy, opts = {}) {
  const btn = $("#go");
  btn.disabled = true;
  try {
    const d = await api("/api/system", typeof address === "object" ? { ...address, galaxy } : { address, galaxy });
    S.sys = d; S.crash = {}; S.layers = {}; S.layerOn = {}; S.summary = null;
    S.pf = { types: new Set(), classes: new Set(), pool: "", me: null, sel: null, sort: "type" };
    S.planet = opts.planet || d.requested_planet || null;
    if (S.planet && !d.planets.some(p => p.index === S.planet)) S.planet = null;
    $("#addr").value = d.glyphs; $("#galaxy").value = d.galaxy;
    remember(d);
    renderSystem();
    setTab(opts.tab || (S.tab === "planet" && S.planet ? "planet" : "system"));
  } catch (e) {
    $("#view-system").innerHTML = `<div class="card"><div class="note err"><b>Couldn't read that address.</b> ${esc(e.message)}</div>
      <p class="dim">Accepted forms: 12 portal glyphs as hex digits (<span class="mono">00A3FC164930</span>), signal-booster coordinates
      (<span class="mono">012F:007B:0963:00A3</span>), or a packed address starting with <span class="mono">0x</span>.</p></div>`;
    setTab("system");
  } finally { btn.disabled = false; }
}
function remember(d) {
  const label = `${d.race} · ${d.planets.length} bodies`;
  const list = store.get("nms.recent", []).filter(r => !(r.glyphs === d.glyphs && r.galaxy === d.galaxy));
  list.unshift({ glyphs: d.glyphs, galaxy: d.galaxy, label });
  store.set("nms.recent", list.slice(0, 8));
}
function recentChips() {
  const list = store.get("nms.recent", []);
  if (!list.length) return "";
  return list.map(r => `<span class="chip btnlike" data-act="open" data-a="${esc(r.glyphs)}" data-g="${r.galaxy}" title="${esc(galaxyName(r.galaxy))}">
    <span class="mono">${esc(r.glyphs)}</span><span class="dim">${esc(r.label)}</span></span>`).join("");
}
function welcome() {
  const rec = recentChips();
  $("#view-system").innerHTML = `<div class="card empty">
    <h2>Enter a portal address</h2>
    <div>See the system the game generates there: whether it exists, who lives in it, its planets, the ships that fly in it, and every crashed ship.</div>
    <div class="examples"><span class="chip btnlike" data-act="open" data-a="00A3FC164930" data-g="0"><span class="mono">00A3FC164930</span><span class="dim">example</span></span>
      <span class="chip btnlike" data-act="open" data-a="012F:007B:0963:0001" data-g="0"><span class="mono">012F:007B:0963:0001</span><span class="dim">coordinates</span></span></div>
    ${rec ? `<div class="dim small" style="margin-top:22px">Recent</div><div class="examples" style="margin-top:6px">${rec}</div>` : ""}
  </div>`;
}

function orbitSvg(s) {
  const W = 500, H = 400, cx = W / 2, cy = H / 2;
  const main = s.planets.filter(p => !p.moon);
  const dist = p => Math.hypot(p.position[0], p.position[2]);
  const maxD = Math.max(1, ...main.map(dist));
  // Orbits are spread by rank so inner bodies don't collapse onto the star; the angle is the real one.
  const sorted = [...main].sort((a, b) => dist(a) - dist(b));
  const rank = new Map(sorted.map((p, i) => [p.index, i]));
  const rMax = Math.min(cx, cy) - 30, rMin = 46;
  const ringR = p => main.length === 1 ? (rMin + rMax) / 2 : rMin + (rMax - rMin) * (0.35 * rank.get(p.index) / (main.length - 1) + 0.65 * dist(p) / maxD);
  const size = p => Math.max(5, Math.min(17, 4 + p.radius / 10500));
  const pos = {};
  let out = `<circle cx="${cx}" cy="${cy}" r="13" fill="${STAR_COLOR[s.star] || "#fde047"}"/><circle cx="${cx}" cy="${cy}" r="22" fill="${STAR_COLOR[s.star] || "#fde047"}" opacity=".15"/>`;
  for (const p of main) {
    const r = ringR(p), a = Math.atan2(p.position[0], p.position[2]);
    pos[p.index] = [cx + Math.sin(a) * r, cy - Math.cos(a) * r, size(p)];
    out += `<circle class="ring" cx="${cx}" cy="${cy}" r="${r.toFixed(1)}"/>`;
  }
  const moons = {};
  for (const p of s.planets.filter(p => p.moon)) (moons[p.parent] = moons[p.parent] || []).push(p);
  for (const [parent, list] of Object.entries(moons)) {
    const pp = pos[parent]; if (!pp) continue;
    list.forEach((m, i) => {
      const a = Math.atan2(pp[0] - cx, cy - pp[1]) + Math.PI / 2 + (i - (list.length - 1) / 2) * 0.9;
      const d = pp[2] + size(m) + 7;
      pos[m.index] = [pp[0] + Math.sin(a) * d, pp[1] - Math.cos(a) * d, size(m)];
    });
  }
  for (const p of s.planets) {
    const q = pos[p.index]; if (!q) continue;
    out += `<circle class="body${S.planet === p.index ? " sel" : ""}" data-act="planet" data-p="${p.index}" cx="${q[0].toFixed(1)}" cy="${q[1].toFixed(1)}" r="${q[2].toFixed(1)}" fill="${biomeColor(p.biome)}"><title>${p.index} · ${esc(p.biome)} ${p.moon ? "moon" : "planet"}</title></circle>
      <text x="${q[0].toFixed(1)}" y="${(q[1] + q[2] + 12).toFixed(1)}">${p.index}</text>`;
  }
  return `<svg class="orbit" viewBox="0 0 ${W} ${H}" role="img" aria-label="Top-down sketch of the system">${out}
    <text class="lbl" x="${W - 8}" y="${H - 8}" style="text-anchor:end">top-down sketch · true angles, spacing compressed</text></svg>`;
}

function planetRows(s) {
  const order = [];
  for (const p of s.planets.filter(p => !p.moon)) { order.push(p); order.push(...s.planets.filter(m => m.moon && m.parent === p.index)); }
  for (const p of s.planets) if (!order.includes(p)) order.push(p);
  return order.map(p => `<div class="prow${p.moon ? " moon" : ""}${S.planet === p.index ? " sel" : ""}" data-act="planet" data-p="${p.index}" tabindex="0" role="button">
    <span class="n" style="background:${biomeColor(p.biome)}">${p.index}</span>
    <div style="min-width:0"><div class="t">${esc(p.biome)} ${p.moon ? "moon" : "planet"}
        ${p.start_planet ? '<span class="tag">start</span>' : ""}${p.prime ? ' <span class="tag">extra</span>' : ""}</div>
      <div class="m">${esc(p.size)} · radius ${(p.radius / 1000).toFixed(1)} ku · <span class="mono">${esc(p.glyphs)}</span></div></div>
    <span class="btn sm">Crashed ships →</span></div>`).join("");
}

function poolHtml(s) {
  const groups = {};
  s.pool.forEach((e, i) => (groups[e.type] = groups[e.type] || []).push({ ...e, n: i + 1 }));
  const types = Object.keys(groups).sort((a, b) => (SHIP_ORDER.indexOf(a) + 99) % 99 - (SHIP_ORDER.indexOf(b) + 99) % 99);
  const bar = types.map(t => `<span style="width:${100 * groups[t].length / s.pool.length}%;background:${SHIP_COLOR[t] || "#888"}" title="${esc(t)} × ${groups[t].length}"></span>`).join("");
  const chips = types.map(t => `<span class="chip">${dot(SHIP_COLOR[t] || "#888")}${esc(t)} × ${groups[t].length}</span>`).join("");
  const cards = types.map(t => groups[t].map(e => {
    const special = e.type_id >= 6;
    const body = e.parts && e.parts.length ? (special ? partChips(e.parts)
      : `<details><summary class="dim small" style="cursor:pointer;margin-top:4px">${e.parts.length} parts</summary>${partChips(e.parts)}</details>`) : "";
    return `<div class="ship${special ? " exotic" : ""}"><div class="h"><span class="dim small">#${e.n}</span>${dot(SHIP_COLOR[e.type] || "#888")}<b>${esc(e.type)}</b>
      ${e.style ? `<span class="tag">${esc(e.style)}</span>` : ""}${special ? cls("S") : ""}
      <span class="seed copy" data-act="copy" data-v="${esc(e.seed)}" title="Ship seed — click to copy">${esc(e.seed)}</span></div>${body}${crashedAt(e.n - 1)}</div>`;
  }).join("")).join("");
  return `<div class="card"><h2>Ship pool · ${s.pool.length} ships <span class="tag v">live-verified</span><span class="sp"></span></h2>
    <div class="chips">${chips}</div><div class="bar">${bar}</div>
    <div class="dim small" style="margin-bottom:10px">These are the ship designs that fly and land in this system. Which one arrives when isn't deterministic, and each arrival rolls its own class — except Exotics, which are always S.</div>
    <div class="pool">${cards}</div></div>`;
}

function crashedAt(i) {
  if (!S.summary || S.summary === "loading") return "";
  const where = S.summary.planets.filter(p => p.by_pool[i]).map(p => {
    const by = CLASS_ORDER.split("").map(c => [c, (p.by_pool_class || {})[`${i}:${c}`] || 0]).filter(([, n]) => n);
    return `<span class="chip btnlike" data-act="find-design" data-p="${p.planet}" data-i="${i}" title="${by.map(([c, n]) => `${n} ${c}-class`).join(", ")}">planet ${p.planet} × ${p.by_pool[i]}${by.some(([c]) => c === "S" || c === "A") ? " · " + by.filter(([c]) => c === "S" || c === "A").map(([c, n]) => `${n}${cls(c)}`).join(" ") : ""}</span>`;
  });
  return `<div class="chips" style="margin-top:6px"><span class="dim small">Crashed on</span>${where.length ? where.join("") : '<span class="dim small">no planet</span>'}</div>`;
}
function summaryHtml() {
  if (!S.summary) return "";
  if (S.summary === "loading") return `<div class="dim" style="margin-top:10px"><span class="spin"></span> Rolling every building site on every planet…</div>`;
  const types = [...new Set(S.summary.planets.flatMap(p => Object.keys(p.by_type)))].sort((a, b) => typeRank(a) - typeRank(b));
  const rows = S.summary.planets.map(p => {
    const pl = S.sys.planets.find(q => q.index === p.planet);
    return `<tr class="click" data-act="planet" data-p="${p.planet}"><td>${dot(biomeColor(pl.biome))} ${p.planet} · ${esc(pl.biome)}</td>
      <td class="num">${fmt(p.crash_sites)}</td>${types.map(t => `<td class="num">${p.by_type[t] ? fmt(p.by_type[t]) : "·"}</td>`).join("")}</tr>`;
  }).join("");
  return `<div class="tablewrap" style="margin-top:10px"><table><tr><th>Planet</th><th class="num">Crash sites</th>${types.map(t => `<th class="num">${dot(SHIP_COLOR[t] || "#888")} ${esc(t)}</th>`).join("")}</tr>${rows}</table></div>
    <div class="dim small" style="margin-top:6px">Rolled sites before terrain checks. Type, design and class follow the game's crash-site code; checked against 3 sightings (types), 2 designs and 2 classes.</div>`;
}

function renderSystem() {
  const s = S.sys;
  if (!s) return welcome();
  const purple = s.kind === "purple";
  const flags = [s.abandoned && "abandoned", s.empty && "uninhabited", s.pirate && "pirate-controlled"].filter(Boolean);
  const html = `
  <div class="card">
    <div class="hero">
      <div>
        <h2>System ${s.system} <span class="dim" style="font-weight:400">· ${esc(s.kind)}</span></h2>
        <div class="codes">
          <span>Glyphs <b class="copy" data-act="copy" data-v="${esc(s.glyphs)}">${esc(s.glyphs)}</b></span>
          <span>Coordinates <b class="copy" data-act="copy" data-v="${esc(s.coords)}">${esc(s.coords)}</b></span>
          <span>Region <b>${s.region.join(", ")}</b></span>
          <span>${esc(galaxyName(s.galaxy))}</span>
        </div>
        <div class="chips" style="margin-top:10px">
          ${s.exists ? `<span class="chip ok">exists · region has ${s.region_system_count} systems</span>` : `<span class="chip bad">does not exist · region has ${s.region_system_count} systems</span>`}
          ${flags.map(f => `<span class="chip warn">${f}</span>`).join("")}
          ${purple ? '<span class="chip warn">purple system · not modelled</span>' : ""}
        </div>
      </div>
      <div class="nav2">
        <button class="btn sm" data-act="step" data-d="-1" title="Previous system in this region">← ${s.system - 1}</button>
        <button class="btn sm" data-act="step" data-d="1" title="Next system in this region">${s.system + 1} →</button>
        <button class="btn sm" data-act="region-here">Browse region</button>
      </div>
    </div>
    ${!s.exists ? `<div class="note">The game rejects this portal address: this region only has systems 1–${s.region_system_count}. What follows is what the generator would produce, but you can't travel there.</div>` : ""}
    ${purple ? `<div class="note">Purple systems use rules that aren't ported yet (gas giants, purple-star biomes). Expect errors below.</div>` : ""}
    <div class="facts">
      <div class="fact"><div class="k">Race</div><div class="v">${esc(s.race)}</div></div>
      <div class="fact"><div class="k">Economy</div><div class="v">${esc(words(s.economy))}</div></div>
      <div class="fact"><div class="k">Wealth</div><div class="v">${esc(s.wealth)}</div></div>
      <div class="fact" title="Chance of each class for any ship generated in this system. Exotics and Living Ships are always S."><div class="k">Ship class odds</div><div class="v small" style="font-weight:500">${oddsHtml(s.class_odds)}</div></div>
      <div class="fact"><div class="k">Conflict</div><div class="v">${esc(s.conflict)}</div></div>
      <div class="fact"><div class="k">Star</div><div class="v">${dot(STAR_COLOR[s.star] || "#fde047", 11)}${esc(s.star)}</div></div>
      <div class="fact"><div class="k">Bodies</div><div class="v">${plural(s.planets.filter(p => !p.moon).length, "planet")}${s.planets.some(p => p.moon) ? " · " + plural(s.planets.filter(p => p.moon).length, "moon") : ""}</div></div>
    </div>
  </div>
  <div class="grid two" style="margin-top:14px">
    <div class="card"><h2>Layout</h2>${orbitSvg(s)}</div>
    <div class="card"><h2>Planets and moons <span class="tag v">live-verified</span></h2>${planetRows(s)}
      <div style="margin-top:12px"><button class="btn sm" data-act="summary">Find crashed ships on every planet</button>
        <span class="dim small">about a second</span></div>
      <div id="summary">${summaryHtml()}</div></div>
  </div>
  ${poolHtml(s)}
  <div class="card"><h2>Sentinel crash site</h2>
    <div>Interceptor seed <b class="mono copy" data-act="copy" data-v="${esc(s.sentinel_crash_seed)}">${esc(s.sentinel_crash_seed)}</b></div>
    <div class="dim small">One crashed Interceptor design per system, used on planets with corrupted Sentinels.</div></div>`;
  $("#view-system").innerHTML = html;
}

async function loadSummary() {
  S.summary = "loading"; $("#summary").innerHTML = summaryHtml();
  try { S.summary = await api("/api/system-crashes", { address: S.sys.ua }); }
  catch (e) { S.summary = null; toast(e.message); }
  if (S.tab === "system") { const y = scrollY; renderSystem(); scrollTo(0, y); }
}

// --- planet -------------------------------------------------------------------

function selectPlanet(p) {
  S.planet = p; S.pf.sel = null;
  renderSystem();
  setTab("planet");
}
function gcKm(lat1, lon1, lat2, lon2, radius) {
  const r = Math.PI / 180, a = lat1 * r, b = lat2 * r, d = (lon2 - lon1) * r;
  return Math.acos(Math.max(-1, Math.min(1, Math.sin(a) * Math.sin(b) + Math.cos(a) * Math.cos(b) * Math.cos(d)))) * radius / 1000;
}
function filteredSites() {
  const d = S.crash[S.planet]; if (!d || d.loading) return [];
  const f = S.pf;
  const rows = d.crash_sites.filter(c => (!f.types.size || f.types.has(c.type)) && (!f.classes.size || f.classes.has(c.class)) && (f.pool === "" || c.pool === +f.pool));
  if (f.me) rows.forEach(c => { c.km = gcKm(f.me[0], f.me[1], c.lat, c.long, d.radius); });
  const byType = (a, b) => typeRank(a.type) - typeRank(b.type);
  const byCls = (a, b) => CLASS_ORDER.indexOf(a.class) - CLASS_ORDER.indexOf(b.class);
  const cmp = { cls: (a, b) => byCls(a, b) || byType(a, b), type: (a, b) => byType(a, b) || byCls(a, b) || b.lat - a.lat, near: (a, b) => a.km - b.km, lat: (a, b) => b.lat - a.lat }[f.sort === "near" && !f.me ? "type" : f.sort];
  return rows.sort(cmp);
}
function fmtLL(v) { return (v >= 0 ? "+" : "") + v.toFixed(2); }

function renderPlanet() {
  const el = $("#view-planet"), s = S.sys;
  if (!s) { el.innerHTML = `<div class="card empty"><h2>No system loaded</h2>Enter an address above first.</div>`; return; }
  if (!S.planet) S.planet = s.planets[0].index;
  const p = s.planets.find(q => q.index === S.planet);
  const d = S.crash[S.planet];
  const pills = s.planets.map(q => `<span class="pill${q.index === S.planet ? " on" : ""}" data-act="planet" data-p="${q.index}" role="button" tabindex="0">${dot(biomeColor(q.biome))}${q.index} · ${esc(q.biome)}${q.moon ? " moon" : ""}</span>`).join("");
  let body;
  if (!d) { loadCrash(S.planet); body = `<div class="card"><span class="spin"></span> Rolling every building site on this planet…</div>`; }
  else if (d.loading) body = `<div class="card"><span class="spin"></span> Rolling every building site on this planet…</div>`;
  else if (d.error) body = `<div class="card"><div class="note err">${esc(d.error)}</div></div>`;
  else body = planetBody(d);
  el.innerHTML = `
  <div class="card">
    <div class="hero">
      <div><h2>${dot(biomeColor(p.biome), 14)} Planet ${p.index} <span class="dim" style="font-weight:400">· ${esc(p.biome)} ${p.moon ? "moon" : "planet"}</span></h2>
        <div class="codes"><span>Portal glyphs <b class="copy" data-act="copy" data-v="${esc(p.glyphs)}">${esc(p.glyphs)}</b></span>
          <span>Radius <b>${fmt(p.radius)} u</b></span><span>Size <b>${esc(p.size)}</b></span>
          <span>Seed <b class="copy" data-act="copy" data-v="${esc(p.seed)}">${esc(p.seed)}</b></span></div></div>
      <div class="nav2"><button class="btn sm" data-act="tab" data-t="system">← System ${s.system}</button></div>
    </div>
    <div class="pills" style="margin-top:12px">${pills}</div>
  </div>${body}`;
  if (d && !d.loading && !d.error) mountMap();
}

function planetBody(d) {
  const f = S.pf, rows = filteredSites();
  const counts = {};
  d.crash_sites.forEach(c => { counts[c.type] = (counts[c.type] || 0) + 1; });
  const types = Object.keys(counts).sort((a, b) => typeRank(a) - typeRank(b));
  const on = S.layerOn[S.planet] || [];
  const names = Object.keys(d.building_counts).filter(n => n !== "DistressSignal");
  names.sort((a, b) => ((LAYER_FIRST.indexOf(a) + 999) % 999) - ((LAYER_FIRST.indexOf(b) + 999) % 999) || a.localeCompare(b));
  const layerChips = names.map(n => {
    const i = on.indexOf(n);
    return `<span class="chip btnlike${i >= 0 ? " on" : ""}" data-act="layer" data-n="${esc(n)}">${i >= 0 ? dot(LAYER_COLORS[i % LAYER_COLORS.length]) : ""}${esc(n.replace(/_/g, " "))} <span class="dim">${fmt(d.building_counts[n])}</span></span>`;
  }).join("");
  const sel = f.sel && d.crash_sites.find(c => c.id === f.sel);
  const selCard = sel ? `<div class="sel-card"><div class="big">${dot(SHIP_COLOR[sel.type] || "#888", 11)} ${esc(sel.type)} ${cls(sel.class)}
      <button class="btn sm" style="margin-left:auto" data-act="copy" data-v="${fmtLL(sel.lat)}, ${fmtLL(sel.long)}">Copy coordinates</button></div>
      <div class="kv"><span>Latitude, longitude</span><span class="mono">${fmtLL(sel.lat)}, ${fmtLL(sel.long)}</span>
        ${f.me ? `<span>From you</span><span>${fmt(Math.round(gcKm(f.me[0], f.me[1], sel.lat, sel.long, d.radius) * 1000))} u · latitude ${fmtLL(sel.lat - f.me[0])}, longitude ${fmtLL(((sel.long - f.me[1] + 540) % 360) - 180)}</span>` : ""}
        ${sel.pool >= 0 ? `<span>Ship</span><span>pool ship #${sel.pool + 1} · <span class="mono copy" data-act="copy" data-v="${esc(S.sys.pool[sel.pool].seed)}">${esc(S.sys.pool[sel.pool].seed)}</span></span>` : ""}
        <span>Class</span><span>${cls(sel.class)} ${sel.type === "Exotic" ? "· Exotics are always S" : "· rolled from the site id with the system's odds"}</span>
        <span>Site id</span><span class="mono copy" data-act="copy" data-v="${esc(sel.id)}">${esc(sel.id)}</span></div>
      ${sel.pool >= 0 && S.sys.pool[sel.pool].parts ? partChips(S.sys.pool[sel.pool].parts) : ""}</div>` : "";
  const shown = rows.slice(0, 600);
  return `
  <div class="grid map" style="margin-top:14px">
    <div class="card">
      <h2>Crashed ships · ${fmt(d.crash_sites.length)} sites <span class="tag v">positions verified</span><span class="tag d">ship draft</span><span class="sp"></span>
        <span class="dim small" style="text-transform:none;letter-spacing:0">${fmt(d.sites_rolled)} building sites rolled</span></h2>
      <div class="mapbox" id="mapbox"><canvas id="map"></canvas>
        <div class="maptools"><button data-act="zoom" data-z="1.6" title="Zoom in">+</button><button data-act="zoom" data-z="0.625" title="Zoom out">−</button><button data-act="zoom" data-z="0" title="Reset view">⌂</button></div>
        <div class="tip hidden" id="tip"></div></div>
      <div class="legend">${types.map(t => `<span>${dot(SHIP_COLOR[t] || "#888", t === "Exotic" ? 11 : 8)} ${esc(t)} · ${fmt(counts[t])}</span>`).join("")}
        <span>✚ you</span><span class="dim">scroll to zoom · drag to pan · click a ship</span></div>
      <div style="margin-top:12px"><div class="dim small" style="margin-bottom:5px">Other buildings on this planet (click to plot; rolled sites, same caveats)</div>
        <div class="layers">${layerChips}</div></div>
    </div>
    <div class="card">
      <h2>Find a ship</h2>
      ${selCard}
      <div class="filters">
        <div><label>Type</label><div class="chips">${types.map(t => `<span class="chip btnlike${f.types.has(t) ? " on" : ""}" data-act="ftype" data-t="${esc(t)}">${dot(SHIP_COLOR[t] || "#888")}${esc(t)}</span>`).join("")}</div></div>
        <div><label>Class</label><div class="chips">${CLASS_ORDER.split("").map(c => `<span class="chip btnlike${f.classes.has(c) ? " on" : ""}" data-act="fcls" data-c="${c}">${cls(c)} <span class="dim">${fmt(d.crash_sites.filter(x => x.class === c).length)}</span></span>`).join("")}</div></div>
        <div><label>Ship design</label><select id="fPool"><option value="">Any</option>${[...new Set(d.crash_sites.map(c => c.pool).concat(f.pool === "" ? [] : [+f.pool]))].filter(i => i >= 0).sort((a, b) => a - b)
          .map(i => `<option value="${i}"${String(i) === String(f.pool) ? " selected" : ""}>#${i + 1} ${esc(S.sys.pool[i].type)} · ${esc(S.sys.pool[i].seed.slice(-6))}</option>`).join("")}</select></div>
        <div><label>Your position (lat, long)</label><input id="fMe" placeholder="-26.67, 97.93" value="${f.me ? f.me.join(", ") : ""}" style="width:150px"></div>
        <div><label>Sort</label><select id="fSort">${[["type", "Type"], ["cls", "Best class"], ["near", "Nearest"], ["lat", "Latitude"]].map(([v, l]) => `<option value="${v}"${v === f.sort ? " selected" : ""}>${l}</option>`).join("")}</select></div>
      </div>
      <div class="dim small" style="margin-bottom:6px">${fmt(rows.length)} match${rows.length === 1 ? "" : "es"}${rows.length > shown.length ? ` · showing the first ${shown.length}` : ""}
        · <a href="#" data-act="csv">Download CSV</a></div>
      <div class="tablewrap listwrap"><table id="siteTable"><tr><th>Type</th><th>Class</th><th class="num">Ship</th><th class="num">Lat</th><th class="num">Long</th>${f.me ? '<th class="num">Distance</th>' : ""}</tr>
        ${shown.map(c => `<tr class="click${c.id === f.sel ? " sel" : ""}" data-act="site" data-id="${c.id}"><td>${dot(SHIP_COLOR[c.type] || "#888")} ${esc(c.type)}</td><td>${cls(c.class)}</td><td class="num">${c.pool >= 0 ? "#" + (c.pool + 1) : "—"}</td>
          <td class="num mono">${fmtLL(c.lat)}</td><td class="num mono">${fmtLL(c.long)}</td>${f.me ? `<td class="num">${fmt(Math.round(c.km * 1000))} u</td>` : ""}</tr>`).join("")}
      </table></div>
      <div class="note" style="margin-bottom:0">Positions come from the game's building lattice and are exact for the sites it rolls. Some sites will be empty in game: the terrain check
        (under water, too steep) isn't modelled, and each planet has one extra crash site that isn't listed. The ship follows the game's crash-site code: its type and class come from the same roll on the site id, and it is one of the system's 21 pool ships, the same design for every crashed ship of a type in the system. Checked in game: 3 types, 2 designs, 2 classes (one also read from game memory).</div>
    </div>
  </div>`;
}

async function loadCrash(planet) {
  const ua = S.sys.ua;
  S.crash[planet] = { loading: true };
  try { const d = await api("/api/crash-sites", { address: ua, planet }); if (S.sys.ua === ua) S.crash[planet] = d; }
  catch (e) { if (S.sys.ua === ua) S.crash[planet] = { error: e.message }; }
  if (S.tab === "planet" && S.planet === planet && S.sys.ua === ua) renderPlanet();
}
async function toggleLayer(name) {
  const planet = S.planet, on = S.layerOn[planet] = S.layerOn[planet] || [];
  const i = on.indexOf(name);
  if (i >= 0) on.splice(i, 1);
  else {
    if (on.length >= 8) { toast("Up to 8 building layers at once"); return; }
    S.layers[planet] = S.layers[planet] || {};
    if (!S.layers[planet][name]) {
      try { const d = await api("/api/buildings", { address: S.sys.ua, planet, classes: [name] }); S.layers[planet][name] = d.buildings[name]; }
      catch (e) { toast(e.message); return; }
    }
    on.push(name);
  }
  if (S.planet === planet) renderPlanet();
}
function downloadCsv() {
  const d = S.crash[S.planet], rows = filteredSites();
  const lines = ["type,class,pool_ship,ship_seed,latitude,longitude,site_id" + (S.pf.me ? ",distance_u" : "")]
    .concat(rows.map(c => [c.type, c.class, c.pool + 1, c.pool >= 0 ? S.sys.pool[c.pool].seed : "", c.lat, c.long, c.id].concat(S.pf.me ? [Math.round(c.km * 1000)] : []).join(",")));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([lines.join("\n") + "\n"], { type: "text/csv" }));
  a.download = `crashed-ships-${S.sys.planets.find(p => p.index === d.planet).glyphs}.csv`;
  a.click(); URL.revokeObjectURL(a.href);
}

// Equirectangular planet map on a canvas: longitude across, latitude up.
class PlanetMap {
  constructor(canvas, tip) {
    this.c = canvas; this.tip = tip; this.zoom = 1; this.lon = 0; this.lat = 0;
    this.points = []; this.layers = []; this.me = null; this.sel = null; this.onPick = null;
    const ro = new ResizeObserver(() => this.resize()); ro.observe(canvas.parentElement);
    canvas.addEventListener("wheel", e => { e.preventDefault(); this.zoomAt(e.deltaY < 0 ? 1.25 : 0.8, e.offsetX, e.offsetY); }, { passive: false });
    let drag = null, moved = false;
    canvas.addEventListener("pointerdown", e => { drag = [e.clientX, e.clientY, this.lon, this.lat]; moved = false; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", e => {
      if (drag) {
        const dx = e.clientX - drag[0], dy = e.clientY - drag[1];
        if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
        this.lon = drag[2] - dx / this.scale; this.lat = drag[3] + dy / this.scale; this.clamp(); this.draw(); this.hideTip();
      } else this.hover(e.offsetX, e.offsetY);
    });
    canvas.addEventListener("pointerup", e => { if (!moved) { const p = this.pick(e.offsetX, e.offsetY); if (this.onPick) this.onPick(p, this.unproject(e.offsetX, e.offsetY)); } drag = null; });
    canvas.addEventListener("pointerleave", () => this.hideTip());
    canvas.addEventListener("dblclick", e => this.zoomAt(2, e.offsetX, e.offsetY));
    this.resize();
  }
  get scale() { return this.w / 360 * this.zoom; }
  resize() {
    const w = this.c.parentElement.clientWidth; if (!w) return;
    const dpr = window.devicePixelRatio || 1;
    this.w = w; this.h = Math.round(w / 2);
    this.c.width = Math.round(w * dpr); this.c.height = Math.round(this.h * dpr); this.c.style.height = this.h + "px";
    this.draw();
  }
  clamp() {
    this.zoom = Math.max(1, Math.min(60, this.zoom));
    const hw = 180 / this.zoom, hh = 90 / this.zoom;
    this.lon = Math.max(-180 + hw, Math.min(180 - hw, this.lon)); this.lat = Math.max(-90 + hh, Math.min(90 - hh, this.lat));
  }
  project(lat, lon) { return [this.w / 2 + (lon - this.lon) * this.scale, this.h / 2 - (lat - this.lat) * this.scale]; }
  unproject(x, y) { return [this.lat - (y - this.h / 2) / this.scale, this.lon + (x - this.w / 2) / this.scale]; }
  zoomAt(k, x, y) {
    if (k === 0) { this.zoom = 1; this.lon = 0; this.lat = 0; }
    else {
      const [lat, lon] = this.unproject(x ?? this.w / 2, y ?? this.h / 2);
      this.zoom *= k; this.clamp();
      this.lon = lon - ((x ?? this.w / 2) - this.w / 2) / this.scale; this.lat = lat + ((y ?? this.h / 2) - this.h / 2) / this.scale;
    }
    this.clamp(); this.draw();
  }
  focus(lat, lon) { if (this.zoom < 4) this.zoom = 4; this.lat = lat; this.lon = lon; this.clamp(); this.draw(); }
  pick(x, y) {
    let best = null, bd = 11 * 11;
    for (const p of this.points) { const [px, py] = this.project(p.lat, p.long); const d = (px - x) ** 2 + (py - y) ** 2; if (d < bd) { bd = d; best = p; } }
    return best;
  }
  hover(x, y) {
    const p = this.pick(x, y), [lat, lon] = this.unproject(x, y);
    this.tip.innerHTML = p ? `${dot(SHIP_COLOR[p.type] || "#888")} <b>${esc(p.type)}</b> ${cls(p.class)}${p.pool >= 0 ? ` #${p.pool + 1}` : ""} &nbsp;<span class="mono">${fmtLL(p.lat)}, ${fmtLL(p.long)}</span>` : `<span class="mono dim">${fmtLL(lat)}, ${fmtLL(lon)}</span>`;
    this.tip.classList.remove("hidden");
    const tw = this.tip.offsetWidth;
    this.tip.style.left = Math.max(4, Math.min(this.w - tw - 4, x + 14)) + "px"; this.tip.style.top = Math.max(4, y - 34) + "px";
    this.c.style.cursor = p ? "pointer" : "crosshair";
  }
  hideTip() { this.tip.classList.add("hidden"); }
  draw() {
    if (!this.w) return;
    const g = this.c.getContext("2d"), dpr = window.devicePixelRatio || 1, css = getComputedStyle(document.documentElement);
    const v = n => css.getPropertyValue(n).trim();
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = v("--bg"); g.fillRect(0, 0, this.w, this.h);
    const step = this.zoom >= 12 ? 5 : this.zoom >= 5 ? 10 : this.zoom >= 2 ? 15 : 30;
    g.lineWidth = 1; g.font = "10px system-ui, sans-serif"; g.textBaseline = "top";
    for (let lon = -180; lon <= 180; lon += step) {
      const x = Math.round(this.project(0, lon)[0]) + .5; if (x < -1 || x > this.w + 1) continue;
      g.strokeStyle = lon === 0 ? v("--line2") : v("--line"); g.beginPath(); g.moveTo(x, 0); g.lineTo(x, this.h); g.stroke();
      g.fillStyle = v("--faint"); g.fillText(lon, x + 3, this.h - 13);
    }
    for (let lat = -90; lat <= 90; lat += step) {
      const y = Math.round(this.project(lat, 0)[1]) + .5; if (y < -1 || y > this.h + 1) continue;
      g.strokeStyle = lat === 0 ? v("--line2") : v("--line"); g.beginPath(); g.moveTo(0, y); g.lineTo(this.w, y); g.stroke();
      g.fillStyle = v("--faint"); g.fillText(lat, 3, y + 2);
    }
    const ls = Math.max(1.2, Math.min(3, 0.9 + this.zoom * 0.18));
    this.layers.forEach(layer => {
      g.fillStyle = layer.color; g.globalAlpha = 0.75;
      for (const [lat, lon] of layer.points) {
        const [x, y] = this.project(lat, lon); if (x < -3 || y < -3 || x > this.w + 3 || y > this.h + 3) continue;
        g.fillRect(x - ls / 2, y - ls / 2, ls, ls);
      }
    });
    g.globalAlpha = 1;
    const zr = Math.min(2.2, 1 + (this.zoom - 1) * 0.08) * Math.max(0.55, Math.min(1, this.w / 700));
    const order = [...new Set(this.points.map(p => p.type))].sort((a, b) => typeRank(b) - typeRank(a));
    for (const t of order) {                                    // rarest types drawn last, on top
      g.fillStyle = SHIP_COLOR[t] || "#888";
      const special = t === "Exotic" || t === "Living Ship" || t === "Solar Ship", r = (special ? 4.2 : 2.6) * zr;
      for (const p of this.points) {
        if (p.type !== t) continue;
        const [x, y] = this.project(p.lat, p.long); if (x < -6 || y < -6 || x > this.w + 6 || y > this.h + 6) continue;
        g.beginPath(); g.arc(x, y, r, 0, 6.2832); g.fill();
        if (special) { g.strokeStyle = v("--text"); g.lineWidth = 1; g.stroke(); }
      }
    }
    if (this.sel) {
      const [x, y] = this.project(this.sel.lat, this.sel.long);
      g.strokeStyle = v("--text"); g.lineWidth = 2; g.beginPath(); g.arc(x, y, 9, 0, 6.2832); g.stroke();
    }
    if (this.me) {
      const [x, y] = this.project(this.me[0], this.me[1]);
      g.strokeStyle = v("--accent"); g.lineWidth = 2; g.beginPath(); g.moveTo(x - 8, y); g.lineTo(x + 8, y); g.moveTo(x, y - 8); g.lineTo(x, y + 8); g.stroke();
    }
  }
}

function mountMap() {
  const d = S.crash[S.planet], f = S.pf;
  const keep = map && map.planetKey === S.sys.ua + "/" + S.planet ? { zoom: map.zoom, lon: map.lon, lat: map.lat } : null;
  map = new PlanetMap($("#map"), $("#tip"));
  map.planetKey = S.sys.ua + "/" + S.planet;
  if (keep) Object.assign(map, keep);
  map.points = filteredSites();
  const on = S.layerOn[S.planet] || [];
  map.layers = on.map((n, i) => ({ color: LAYER_COLORS[i % LAYER_COLORS.length], points: (S.layers[S.planet] || {})[n] || [] }));
  map.me = f.me; map.sel = f.sel ? d.crash_sites.find(c => c.id === f.sel) : null;
  map.onPick = (p, ll) => {
    if (p) { S.pf.sel = p.id; renderPlanet(); const row = $(`#siteTable tr[data-id="${p.id}"]`); if (row) row.scrollIntoView({ block: "nearest" }); }
    else if (S.pf.sel) { S.pf.sel = null; renderPlanet(); }
  };
  map.clamp(); map.draw();
  $("#fSort").addEventListener("change", e => { S.pf.sort = e.target.value; renderPlanet(); });
  $("#fPool").addEventListener("change", e => { S.pf.pool = e.target.value; renderPlanet(); });
  $("#fMe").addEventListener("change", e => {
    const m = e.target.value.split(/[\s,;]+/).filter(Boolean).map(Number);
    const ok = m.length === 2 && m.every(Number.isFinite) && Math.abs(m[0]) <= 90 && Math.abs(m[1]) <= 180;
    if (e.target.value.trim() && !ok) { toast("Enter latitude, longitude like -26.67, 97.93"); return; }
    S.pf.me = ok ? m : null; if (ok) S.pf.sort = "near";
    renderPlanet();
  });
}

// --- region -------------------------------------------------------------------

const BIOME_LIST = ["Lush", "Toxic", "Scorched", "Radioactive", "Frozen", "Barren", "Dead", "Weird", "Swamp", "Lava", "Waterworld", "Red", "Green", "Blue"];
function regionFiltered() {
  const R = S.region, f = R.f;
  const parts = f.part.toUpperCase().split(",").map(x => x.trim()).filter(Boolean);
  let rows = R.rows.filter(r =>
    (!f.race || r.race === f.race) && (!f.wealth || r.wealth === f.wealth) && (!f.economy || r.economy === f.economy) &&
    (!f.conflict || r.conflict === f.conflict) && (!f.star || r.star === f.star) &&
    (!f.flag || (f.flag === "normal" ? !(r.abandoned || r.empty || r.pirate) : r[f.flag])) &&
    [...f.biomes].every(b => r.biomes.includes(b)) &&
    (!f.style || (r.exotic_parts[0] || "").endsWith(f.style)) &&
    parts.every(q => r.exotic_parts.some(p => p.includes(q))));
  const key = { system: r => r.gi * 1e6 + r.system, race: r => r.race, economy: r => r.wealth + r.economy, conflict: r => r.conflict, star: r => r.star,
    planets: r => r.biomes.length }[R.sort];
  rows.sort((a, b) => { const x = key(a), y = key(b); return (x < y ? -1 : x > y ? 1 : a.gi * 1e6 + a.system - b.gi * 1e6 - b.system) * R.dir; });
  return rows;
}
function renderRegion() {
  const R = S.region, f = R.f, el = $("#view-region");
  const def = R.loaded[0] || (S.sys ? [...S.sys.region, S.sys.galaxy] : [-1744, -4, 356, 0]);
  const opt = (id, label, values) => `<div><label>${label}</label><select data-f="${id}"><option value="">Any</option>${values.map(v => Array.isArray(v) ? v : [v, v]).map(([v, l]) => `<option value="${esc(v)}"${f[id] === v ? " selected" : ""}>${esc(words(l))}</option>`).join("")}</select></div>`;
  const uniq = k => [...new Set(R.rows.map(r => r[k]))].sort();
  const rows = regionFiltered(), shown = rows.slice(0, 500);
  const th = (k, label) => `<th data-sort="${k}" class="${R.sort === k ? (R.dir > 0 ? "asc" : "desc") : ""}">${label}</th>`;
  el.innerHTML = `
  <div class="card">
    <h2>Region</h2>
    <form class="filters" id="regionForm">
      <div><label>X</label><input type="number" id="rx" value="${def[0]}" min="-2047" max="2047"></div>
      <div><label>Y</label><input type="number" id="ry" value="${def[1]}" min="-127" max="127"></div>
      <div><label>Z</label><input type="number" id="rz" value="${def[2]}" min="-2047" max="2047"></div>
      <div><label>Galaxy</label><input type="number" id="rg" value="${def[3] + 1}" min="1" max="256"></div>
      <div><label>Also load</label><select id="rr"><option value="0">this region only</option><option value="1">+ 26 neighbours</option></select></div>
      <button class="btn primary" ${R.loading ? "disabled" : ""}>Load systems</button>
      ${S.sys ? `<button type="button" class="btn" data-act="region-here">Use current system's region</button>` : ""}
    </form>
    <div class="dim small">A region is the X/Y/Z part of an address and holds a few hundred systems. Only systems that exist are listed. Loaded regions are cached on disk, so repeat searches are instant.</div>
    <div class="progress${R.loading ? "" : " hidden"}"><i id="rprog"></i></div>
  </div>
  ${R.rows.length ? `<div class="card">
    <h2>${fmt(rows.length)} of ${fmt(R.rows.length)} systems <span class="dim" style="text-transform:none;letter-spacing:0">· ${R.loaded.length} region${R.loaded.length > 1 ? "s" : ""}</span></h2>
    <div class="filters" id="rfilters">
      ${opt("race", "Race", uniq("race"))}${opt("wealth", "Wealth", uniq("wealth"))}${opt("economy", "Economy", uniq("economy"))}
      ${opt("conflict", "Conflict", uniq("conflict"))}${opt("star", "Star", uniq("star"))}
      ${opt("flag", "Kind", [["normal", "Inhabited, lawful"], ["pirate", "Pirate"], ["abandoned", "Abandoned"], ["empty", "Uninhabited"]])}
      ${opt("style", "Exotic body", [["ROY", "Royal (ball)"], ["SQU", "Squid"]])}
      <div><label>Exotic parts contain</label><input data-f="part" value="${esc(f.part)}" placeholder="WINGS_C, COCKPIT_A" style="width:190px"></div>
    </div>
    <div class="dim small" style="margin-bottom:4px">Has a planet of every selected biome:</div>
    <div class="chips" style="margin-bottom:12px">${BIOME_LIST.map(b => `<span class="chip btnlike${f.biomes.has(b) ? " on" : ""}" data-act="fbiome" data-b="${b}">${dot(biomeColor(b))}${b}</span>`).join("")}</div>
    <div class="tablewrap" style="max-height:70vh"><table><tr>${th("system", "Glyphs")}<th class="num">Sys</th>${th("race", "Race")}${th("economy", "Economy")}${th("conflict", "Conflict")}${th("star", "Star")}${th("planets", "Planets")}<th>Exotic</th></tr>
      ${shown.map(r => `<tr class="click" data-act="open" data-a="${r.glyphs}" data-g="${r.galaxy}"><td class="mono">${r.glyphs}</td><td class="num">${r.system}</td>
        <td>${esc(r.race)}${r.pirate ? ' <span class="tag d">pirate</span>' : ""}${r.abandoned ? ' <span class="tag">abandoned</span>' : ""}</td>
        <td>${esc(r.wealth)} · ${esc(words(r.economy))}</td><td>${esc(r.conflict)}</td><td class="nowrap">${dot(STAR_COLOR[r.star] || "#fde047")} ${esc(r.star)}</td>
        <td title="${esc(r.biomes.join(", "))}">${r.biomes.map(b => dot(biomeColor(b), 10)).join(" ")}</td>
        <td class="mono small">${r.exotic_parts.length ? esc(r.exotic_parts.map(p => p.replace(/^_/, "").replace("SCLASSSHIP_", "")).join(" ")) : "—"}</td></tr>`).join("")}
    </table></div>
    ${rows.length > shown.length ? `<div class="dim small" style="margin-top:6px">Showing the first ${shown.length}. Add a filter to narrow it down.</div>` : ""}
  </div>` : (R.loading ? "" : `<div class="card empty"><h2>Search a region</h2>Load a region to list its systems, then filter by race, economy, biomes or the parts of its Exotic ship.</div>`)}`;
  $("#regionForm").addEventListener("submit", e => { e.preventDefault(); loadRegion(+$("#rx").value, +$("#ry").value, +$("#rz").value, +$("#rg").value - 1, +$("#rr").value); });
  $$("#rfilters [data-f]").forEach(c => c.addEventListener("change", () => { f[c.dataset.f] = c.value; renderRegion(); }));
}
async function loadRegion(x, y, z, g, radius) {
  const R = S.region;
  if (R.loading) return;
  const list = [[x, y, z, g]];
  if (radius) for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) for (let dz = -1; dz <= 1; dz++)
    if (dx || dy || dz) list.push([x + dx, y + dy, z + dz, g]);
  R.loading = true; R.rows = []; R.loaded = []; renderRegion();
  let failed = 0;
  for (let i = 0; i < list.length; i++) {
    const [rx, ry, rz] = list[i];
    try {
      const d = await api("/api/region", { x: rx, y: ry, z: rz, galaxy: g });
      d.systems.forEach(r => { r.galaxy = g; r.gi = i; });
      R.rows.push(...d.systems); R.loaded.push([rx, ry, rz, g]);
    } catch (e) { failed++; if (i === 0) toast(e.message); }
    const bar = $("#rprog"); if (bar) bar.style.width = (100 * (i + 1) / list.length) + "%";
  }
  R.loading = false; renderRegion(); setHash();
  if (failed && list.length > 1) toast(`${failed} neighbouring region${failed > 1 ? "s" : ""} could not be loaded (outside the galaxy)`);
}

// --- events -------------------------------------------------------------------

const ACTIONS = {
  copy: el => copy(el.dataset.v),
  open: el => loadSystem(el.dataset.a, +el.dataset.g, { tab: "system" }),
  planet: el => selectPlanet(+el.dataset.p),
  tab: el => setTab(el.dataset.t),
  step: el => { const s = S.sys, n = s.system + (+el.dataset.d); if (n < 1 || n > 4095) return;
    loadSystem({ x: s.region[0], y: s.region[1], z: s.region[2], system: n }, s.galaxy, { tab: "system" }); },
  summary: () => loadSummary(),
  "find-design": el => { S.planet = +el.dataset.p; S.pf = { types: new Set(), classes: new Set(), pool: el.dataset.i, me: S.pf.me, sel: null, sort: S.pf.me ? "near" : "type" }; renderSystem(); setTab("planet"); },
  "region-here": () => { const s = S.sys; setTab("region"); loadRegion(s.region[0], s.region[1], s.region[2], s.galaxy, 0); },
  layer: el => toggleLayer(el.dataset.n),
  fcls: el => { const c = el.dataset.c, set = S.pf.classes; set.has(c) ? set.delete(c) : set.add(c); renderPlanet(); },
  ftype: el => { const t = el.dataset.t, set = S.pf.types; set.has(t) ? set.delete(t) : set.add(t); renderPlanet(); },
  fbiome: el => { const b = el.dataset.b, set = S.region.f.biomes; set.has(b) ? set.delete(b) : set.add(b); renderRegion(); },
  site: el => { S.pf.sel = el.dataset.id; const c = S.crash[S.planet].crash_sites.find(x => x.id === S.pf.sel); renderPlanet(); if (map && c) map.focus(c.lat, c.long); },
  zoom: el => map && map.zoomAt(+el.dataset.z),
  csv: () => downloadCsv(),
  "pad-key": el => { const a = $("#addr"); if (!/^[0-9A-Fa-f]{0,11}$/.test(a.value.replace(/\s/g, ""))) a.value = ""; a.value = (a.value.replace(/\s/g, "") + el.dataset.k).toUpperCase(); drawSlots(); },
  "pad-back": () => { const a = $("#addr"); a.value = a.value.slice(0, -1); drawSlots(); },
  "pad-clear": () => { $("#addr").value = ""; drawSlots(); },
};
document.addEventListener("click", e => {
  const el = e.target.closest("[data-act]");
  if (el && ACTIONS[el.dataset.act]) { if (el.tagName === "A") e.preventDefault(); ACTIONS[el.dataset.act](el); return; }
  const th = e.target.closest("th[data-sort]");
  if (th) { const R = S.region; if (R.sort === th.dataset.sort) R.dir = -R.dir; else { R.sort = th.dataset.sort; R.dir = 1; } renderRegion(); }
});
document.addEventListener("keydown", e => {
  if ((e.key === "Enter" || e.key === " ") && e.target.matches("[data-act][tabindex]")) { e.preventDefault(); e.target.click(); }
  if (e.key === "Escape") $("#pad").classList.add("hidden");
});
$("#tabs").addEventListener("click", e => { const b = e.target.closest("button[data-tab]"); if (b) setTab(b.dataset.tab); });

function fromHash() {
  const m = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  if (m[0] === "region" && m.length >= 5) { setTab("region"); loadRegion(+m[1], +m[2], +m[3], +m[4], 0); return true; }
  if ((m[0] === "system" || m[0] === "planet") && m[1]) {
    loadSystem(m[1], +(m[2] || 0), { tab: m[0], planet: m[0] === "planet" && m[3] ? +m[3] : null });
    return true;
  }
  return false;
}

initAddressBar();
fetch("/api/health").then(r => r.json()).then(d => { $("#ver").textContent = "offline · from the address alone · engine " + d.engine_version; }).catch(() => {});
if (!fromHash()) welcome();
window.addEventListener("hashchange", fromHash);
