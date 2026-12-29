const $ = (id) => document.getElementById(id);
const worker = new Worker("worker.js?v=0d0b4332");

let nextId = 1;
const pending = new Map();
worker.onmessage = (e) => {
  const { id, result, error } = e.data;
  const p = pending.get(id);
  pending.delete(id);
  if (p) error ? p.reject(new Error(error)) : p.resolve(result);
};
function call(msg) {
  return new Promise((resolve, reject) => {
    const id = nextId++;
    pending.set(id, { resolve, reject });
    worker.postMessage({ id, ...msg });
  });
}

let imageBytes = null;
let originalUrl = null;
let urls = [];
let timer = null;
let runToken = 0;
let custom = null;        // null = use the detected grid, else [columns, rows]
let detected = null;      // [columns, rows] found by Python
let lastResult = null;
let swaps = {};           // {"rrggbb": bead ref} chosen in the color swap panel
let board = [0, 0];       // pegboard [width, height] in cells; [0, 0] = don't split. Custom sizes apply on "Apply"
let beadOrder = "code";   // bead list (and saved sheet) sorted by "code" or "count"
let sortRef = {};        // {"rrggbb": bead ref} the rows are grouped under; moves only on "Reorder"
let openRow = null;       // hex of the swap row whose picker is open
let fileStem = "";        // uploaded file name without its extension
let brandInfo = {};       // key -> {symbols: bool}

// kind: "loading" (floating pill with a spinner at the top), "error" (red, at the bottom, goes
// away by itself), or none
let statusTimer = null;
function setStatus(text, kind) {
  const s = $("status");
  clearTimeout(statusTimer);
  s.textContent = text;
  s.className = kind || "";
  s.hidden = !text;
  if (kind === "error") statusTimer = setTimeout(() => { s.hidden = true; }, 9000);
}

// The Python engine's state in the top bar: "loading", "ready" or "error".
let engineState = "loading";
function setEngine(state, detail) {
  engineState = state;
  $("engine").dataset.state = state;
  $("engine-label").textContent = state === "ready" ? t("engine_ready")
    : state === "error" ? t("engine_error") : t("loading_python");
  if (detail) $("engine").title = detail;
}

// Radio groups (cell labels, bead list order) read and set like a select
const radio = (name) => document.querySelector(`input[name=${name}]:checked`).value;
function setRadio(name, value) {
  for (const r of document.querySelectorAll(`input[name=${name}]`)) r.checked = r.value === value;
}

const blobUrl = (data, type) => {
  const url = URL.createObjectURL(new Blob([data], { type }));
  urls.push(url);
  return url;
};

async function refresh(quiet = false) {
  if (!imageBytes) return;
  if (!$("brand").value) {   // Python is still loading; the startup code calls refresh() again
    setStatus(t("loading_python"), "loading");
    return;
  }
  const token = ++runToken;
  if (!quiet) {
    if (!$("output").hidden) $("output").classList.add("busy");   // keep the old chart, dimmed
    setStatus(t("working"), "loading");
  }
  try {
    const r = await call({
      type: "run",
      data: imageBytes.slice(),
      brand: $("brand").value,
      cx: custom ? custom[0] : 0,
      cy: custom ? custom[1] : 0,
      tol: parseFloat($("tol").value),
      board: board[0],
      boardH: board[1],
      order: beadOrder,
      clean: $("clean").checked,
      mirror: $("mirror").checked,
      labels: radio("labels"),
      swaps: JSON.stringify(swaps),
      texts: JSON.stringify({   // wording of the saved sheet, which Python draws
        brand: brandLabel($("brand").value),
        title: t("sheet_title"),
        subtitle: t("sheet_size"),
      }),
    });
    if (token !== runToken) return;
    show(r, quiet);
    setStatus("");
  } catch (err) {
    if (token === runToken) {
      $("output").hidden = true;
      setStatus(t("err_process") + err.message, "error");
    }
  } finally {
    if (token === runToken) $("output").classList.remove("busy");
  }
}

// ---- pixel grid panel ----

let lockRatio = null;   // rows per column fixed when the lock was switched on; null = the detected ratio
const ratio = () => lockRatio ?? (detected ? detected[1] / detected[0] : 1);

function setCustomInputs(cols, rows) {
  $("cx").value = cols;
  $("cy").value = rows;
  $("use-custom").disabled = !(cols > 0 && rows > 0);
}

// With the lock on, changing one custom dimension sets the other from the detected proportions.
const locked = () => $("lock").checked;
const rowsFor = (cols) => Math.max(1, Math.round(cols * ratio()));
const colsFor = (rows) => Math.max(1, Math.round(rows / ratio()));

$("cx").addEventListener("input", () => {
  const c = parseInt($("cx").value, 10);
  const rows = locked() ? (c > 0 ? rowsFor(c) : "") : $("cy").value;
  setCustomInputs(c > 0 ? c : "", rows);
});
$("cy").addEventListener("input", () => {
  const r = parseInt($("cy").value, 10);
  const cols = locked() ? (r > 0 ? colsFor(r) : "") : $("cx").value;
  setCustomInputs(cols, r > 0 ? r : "");
});
// Locking keeps the proportions the boxes have at that moment, not the detected ones.
$("lock").addEventListener("change", () => {
  const c = parseInt($("cx").value, 10), r = parseInt($("cy").value, 10);
  lockRatio = locked() && c > 0 && r > 0 ? r / c : null;
});
$("use-custom").addEventListener("click", () => {
  const c = parseInt($("cx").value, 10), r = parseInt($("cy").value, 10);
  if (c > 0 && r > 0) {
    custom = [Math.min(c, 200), Math.min(r, 200)];
    refresh();
  }
});
$("use-detected").addEventListener("click", () => {
  custom = null;
  lockRatio = null;
  if (detected) setCustomInputs(detected[0], detected[1]);
  refresh();
});

// One line for the grid panel ("30 × 29, detected"), the full sentence under the preview.
function gridShort(r) {
  const g = r.grid;
  const key = g.manual ? "gs_custom" : r.kind === "photo" ? "gs_photo" : r.kind === "pixels" ? "gs_pixels" : "gs_detected";
  return t(key, { nx: g.detected[0], ny: g.detected[1], p: g.period.toFixed(1) });
}

function describeGrid(r) {
  const g = r.grid, [dx, dy] = g.detected;
  if (g.manual) return t("g_custom_used", { nx: g.nx, ny: g.ny });
  if (r.kind === "photo") return t("g_photo", { dx, dy });
  if (r.kind === "pixels") return t("g_pixels", { dx, dy });
  const cropped = g.nx !== dx || g.ny !== dy ? t("g_cropped", { nx: g.nx, ny: g.ny }) : "";
  return t("g_detected_used", { p: g.period.toFixed(2), cropped });
}

// ---- chart: one zoomable viewer per part, shown one at a time or all ----

let viewers = [];
let figures = [];
let captions = [];
let positions = [];
let active = 0;
let viewAll = false;

function buildTiles(r, quiet = false) {
  const tiles = $("tiles");
  // Same parts as before (a color swap): swap the images in place so zoom and position stay.
  if (quiet && viewers.length === r.tiles.length) {
    r.tiles.forEach((tile, i) => viewers[i].setUrl(blobUrl(tile.svg, "image/svg+xml")));
    return;
  }
  tiles.replaceChildren();
  viewers = [];
  figures = [];
  const n = r.tiles.length;
  positions = r.tiles.map((tile, i) =>
    n < 2 ? "" : t("pos_board", { i: i + 1, n }));
  captions = r.tiles.map((tile, i) => {
    if (n < 2) return "";   // nothing to number
    const [x0, y0, x1, y1] = tile.box;
    const range = { c0: x0 + 1, c1: x1, r0: y0 + 1, r1: y1 };
    return t("cap_board", { i: i + 1, n, r: tile.board[0], c: tile.board[1], ...range });
  });
  r.tiles.forEach((tile, i) => {
    const fig = document.createElement("figure");
    fig.className = "tile";
    const cap = document.createElement("figcaption");
    cap.textContent = captions[i];
    const v = new Viewer(blobUrl(tile.svg, "image/svg+xml"), { onKey: (d) => go(active + d) });
    fig.append(cap, v.el);
    tiles.append(fig);
    viewers.push(v);
    figures.push(fig);
  });
  active = Math.min(active, viewers.length - 1);
  updateView();
}

function go(i) {
  if (viewAll || i < 0 || i >= viewers.length) return;
  active = i;
  updateView();
  viewers[i].el.focus({ preventScroll: true });
}

function updateView() {
  const n = viewers.length;
  $("pager").hidden = n < 2;
  $("tiles").classList.toggle("slide", n > 1 && !viewAll);
  $("view-one").setAttribute("aria-pressed", String(!viewAll));
  $("view-all").setAttribute("aria-pressed", String(viewAll));
  $("nav").hidden = viewAll;
  $("pos").textContent = positions[active] ?? "";
  $("prev").disabled = active === 0;
  $("next").disabled = active === n - 1;
  figures.forEach((f, i) => f.classList.toggle("active", i === active));
  requestAnimationFrame(() => viewers.forEach((v) => v.layout()));
}

$("prev").addEventListener("click", () => go(active - 1));
$("next").addEventListener("click", () => go(active + 1));
$("view-one").addEventListener("click", () => { viewAll = false; updateView(); });
$("view-all").addEventListener("click", () => { viewAll = true; updateView(); });

// ---- results ----

// Empty the page while a different image is processed.
function clearResult() {
  $("output").hidden = true;
  $("output").classList.remove("busy");
  $("tiles").replaceChildren();
  viewers = []; figures = []; captions = []; positions = []; active = 0;
  for (const id of ["orig", "cleaned", "preview"]) $(id).removeAttribute("src");
  $("legend").tBodies[0].replaceChildren();
  $("swap-table").tBodies[0].replaceChildren();
  $("save-png").disabled = $("save-pdf").disabled = $("save-oxs").disabled = true;
  $("rail").hidden = true;
  $("chart-panel").hidden = true;
  urls.forEach(URL.revokeObjectURL);
  urls = [];
  lastResult = null;
  $("gridbox").disabled = true;
  $("gridinfo").textContent = t("grid_empty");
  $("use-detected").hidden = true;
  setCustomInputs("", "");
}

function show(r, quiet = false) {
  urls.forEach(URL.revokeObjectURL);
  urls = [];
  const g = r.grid;
  const firstTime = !detected || detected[0] !== g.detected[0] || detected[1] !== g.detected[1];
  detected = g.detected;
  if (firstTime && !custom) setCustomInputs(detected[0], detected[1]);

  $("gridbox").disabled = false;
  $("use-detected").hidden = !custom;
  $("gridinfo").textContent = gridShort(r);
  // the full sentence only when it says more than the grid panel: a photo, 1:1 pixels, a crop
  const plain = r.kind === "grid" && !g.manual && g.nx === g.detected[0] && g.ny === g.detected[1];
  $("gridnote").textContent = plain ? "" : describeGrid(r);
  $("gridnote").hidden = plain;

  $("orig").src = originalUrl;
  $("preview").src = blobUrl(r.preview, "image/png");
  $("cleaned").src = blobUrl(r.cleaned, "image/png");
  $("cap-orig").textContent = t("cap_original", { w: r.original[0], h: r.original[1] });
  $("cap-cleaned").textContent = t("cap_cleaned", { nx: g.nx, ny: g.ny });
  $("cap-preview").textContent = t("cap_pattern", { brand: brandLabel($("brand").value) });
  $("orig").alt = t("alt_original");
  $("cleaned").alt = t("alt_cleaned");
  $("preview").alt = t("alt_preview");
  const stats = [["stat_colors", { n: r.legend.length }], ["stat_beads", { n: r.total }]];
  if (r.tiles.length > 1 && r.tiles[0].board) stats.push(["stat_boards", { n: r.tiles.length }]);
  $("stats").replaceChildren(...stats.map(([key, v]) => {
    const chip = document.createElement("span");
    chip.className = "stat";
    // the number in bold, the rest muted: "**637** beads"
    const text = t(key, v), num = String(v.n ?? `${v.nx} × ${v.ny}`), at = text.indexOf(num);
    const b = document.createElement("b");
    b.textContent = num;
    if (at < 0) chip.textContent = text;
    else chip.append(text.slice(0, at), b, text.slice(at + num.length));
    return chip;
  }));

  buildTiles(r, quiet);
  $("pt-title").textContent = r.title;
  $("pt-sub").textContent = r.subtitle;

  const body = $("legend").tBodies[0];
  body.replaceChildren();
  for (const c of r.legend) {
    const tr = body.insertRow();
    const sw = document.createElement("span");
    sw.className = "swatch";
    sw.style.background = `rgb(${c.rgb.join(",")})`;
    if (radio("labels") === "symbol") {
      sw.textContent = c.symbol;
      sw.style.color = textOn(c.rgb);
    }
    tr.insertCell().append(sw);
    tr.insertCell().textContent = c.name === c.ref ? c.ref : `${c.ref} ${c.name}`;
    const n = tr.insertCell();
    n.className = "num";
    n.textContent = c.count;
  }
  $("total").textContent = r.total;

  lastResult = r;
  renderSwap();
  preparePng();
  $("save-png").disabled = $("save-pdf").disabled = $("save-oxs").disabled = false;
  $("empty").hidden = true;
  $("output").hidden = false;
  $("rail").hidden = false;
  $("chart-panel").hidden = false;
}

// ---- color swap ----

const hexOf = (rgb) => rgb.map((v) => v.toString(16).padStart(2, "0")).join("");
// Black or white, whichever has the higher WCAG contrast ratio (same rule as core/render.py)
const luminance = (rgb) => {
  const [r, g, b] = rgb.map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const textOn = (rgb) => (luminance(rgb) > Math.sqrt(1.05 * 0.05) - 0.05 ? "#000" : "#fff");

function swatch(rgb, text) {
  const s = document.createElement("span");
  s.className = "swatch";
  s.style.background = `rgb(${rgb.join(",")})`;
  if (text) {
    s.textContent = text;
    s.style.color = textOn(rgb);
  }
  return s;
}

// Text of a picker button: cut with "…" instead of spilling out of its cell
function cellText(text) {
  const s = document.createElement("span");
  s.className = "t";
  s.textContent = text.trim();
  s.title = text.trim();
  return s;
}

function applySwap(hex, ref, auto) {
  if (ref === auto) delete swaps[hex];
  else swaps[hex] = ref;
  refresh(true);   // quiet: no dimming, and the chart keeps its zoom
}

// Outline the cells of the open row's color on the cleaned image and the pattern preview.
function highlight() {
  for (const id of ["frame-cleaned", "frame-preview"]) $(id).querySelector(".marks")?.remove();
  const r = lastResult;
  const row = r && r.conversions.find((c) => hexOf(c.src) === openRow);
  if (!row) return;
  const nx = r.grid.nx;
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("class", "marks");
  svg.setAttribute("viewBox", `0 0 ${nx} ${r.grid.ny}`);
  svg.setAttribute("preserveAspectRatio", "none");
  const path = document.createElementNS(NS, "path");
  path.setAttribute("d", row.cells.map((c) => `M${c % nx} ${Math.floor(c / nx)}h1v1h-1z`).join(""));
  svg.append(path);
  $("frame-preview").append(svg);
  $("frame-cleaned").append(svg.cloneNode(true));
}

function renderSwap() {
  const r = lastResult;
  $("swap-reset").disabled = Object.keys(swaps).length === 0;
  highlight();
  const body = $("swap-table").tBodies[0];
  body.replaceChildren();
  if (!r) return;
  const palRgb = Object.fromEntries(r.palette.map((p) => [p.ref, p.rgb]));
  // grouped by bead code, biggest color first in each group. Rows stay under the bead they were
  // automatically matched to, so swapping does not make them jump; "Reorder" regroups them.
  const group = (row) => sortRef[hexOf(row.src)] ?? row.auto;
  const rows = [...r.conversions].sort((a, b) =>
    group(a).localeCompare(group(b), undefined, { numeric: true }) || b.count - a.count);
  $("swap-reorder").disabled = rows.every((row) => group(row) === row.ref);
  for (const row of rows) {
    const hex = hexOf(row.src);
    const tr = body.insertRow();
    tr.className = "swaprow" + (row.swapped ? " swapped" : "") + (openRow === hex ? " open" : "");
    tr.tabIndex = 0;
    tr.setAttribute("role", "button");
    const toggle = () => { openRow = openRow === hex ? null : hex; renderSwap(); };
    tr.addEventListener("click", toggle);
    tr.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } });
    const a = tr.insertCell();
    a.append(swatch(row.src), ` #${hex}`);
    const b = tr.insertCell();
    b.append(swatch(palRgb[row.ref]), ` ${row.ref}`);
    if (row.swapped) b.append(t("swap_swapped"));
    const n = tr.insertCell();
    n.className = "num";
    n.textContent = row.count;
    if (openRow !== hex) continue;

    const pr = body.insertRow();
    pr.className = "picker";
    const cell = pr.insertCell();
    cell.colSpan = 3;
    const intro = document.createElement("p");
    intro.className = "note";
    intro.textContent = t("swap_replace", { ref: row.ref });
    cell.append(intro);
    const list = document.createElement("div");
    list.className = "cands";
    for (const c of row.candidates) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.setAttribute("aria-pressed", String(c.ref === row.ref));
      btn.append(swatch(c.rgb), cellText(` ${c.ref} · ${c.de}`));
      btn.addEventListener("click", (e) => { e.stopPropagation(); applySwap(hex, c.ref, row.auto); });
      list.append(btn);
    }
    cell.append(list);
    // A <details> of swatch buttons rather than a <select>: Edge and Chrome ignore colors on options
    const any = document.createElement("details");
    any.className = "anycolor";
    const label = document.createElement("summary");
    label.textContent = t("swap_any");
    const all = document.createElement("div");
    all.className = "cands";
    for (const p of r.palette) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.setAttribute("aria-pressed", String(p.ref === row.ref));
      btn.append(swatch(p.rgb), cellText(` ${p.ref}`));
      btn.addEventListener("click", (e) => { e.stopPropagation(); applySwap(hex, p.ref, row.auto); });
      all.append(btn);
    }
    any.append(label, all);
    cell.append(any);
  }
}

$("swap-reset").addEventListener("click", () => { swaps = {}; sortRef = {}; openRow = null; refresh(); });
$("swap-reorder").addEventListener("click", () => {
  for (const row of lastResult.conversions) sortRef[hexOf(row.src)] = row.ref;
  renderSwap();
});

// ---- outputs: the PNG opens in a new tab to be saved; the PDF goes through the print dialog ----

const outputName = () => `${$("brand").value}_${fileStem || "pattern"}`;

// Draw an SVG onto a canvas. Safari on iOS cannot make a canvas above about 16 million pixels,
// so the scale is lowered for big sheets.
async function svgToCanvas(svg, scale, maxPixels) {
  const m = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/);
  const w = parseFloat(m[1]), h = parseFloat(m[2]);
  scale = Math.min(scale, 12000 / Math.max(w, h), Math.sqrt(maxPixels / (w * h)));
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(w * scale);
    canvas.height = Math.round(h * scale);
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    return canvas;
  } finally {
    URL.revokeObjectURL(url);
  }
}

async function makePng(svg) {
  for (let scale = 3; scale >= 0.75; scale /= 2) {   // smaller if the browser refuses
    try {
      const blob = await new Promise((resolve) =>
        svgToCanvas(svg, scale, 12e6).then((c) => c.toBlob(resolve, "image/png")));
      if (blob) return blob;
    } catch (err) { /* try a smaller canvas */ }
  }
  return null;
}

// The PNG is made once per result, shortly after it appears, so a click finds it ready.
let pngJob = { result: null };
function pngFor(result) {
  if (pngJob.result !== result) {
    pngJob = { result, made: makePng(result.sheet) };
  }
  return pngJob.made;
}
let prepareTimer = null;
function preparePng() {
  clearTimeout(prepareTimer);
  prepareTimer = setTimeout(() => { if (lastResult) pngFor(lastResult); }, 800);
}

// ---- saving a split pattern: one PNG per board, chosen in a dialog ----

// Every PNG is made once per result and cached on it, so a click finds them ready.
function pngBlob(result, key, svg) {
  result.pngs ??= new Map();
  if (!result.pngs.has(key)) result.pngs.set(key, makePng(svg));
  return result.pngs.get(key);
}

// The same board description the PDF shows above each chart, drawn at the top of the image.
function captioned(svg, text) {
  const m = svg.match(/viewBox="0 0 ([\d.]+) ([\d.]+)"/);
  const w = parseFloat(m[1]), h = parseFloat(m[2]);
  const size = 22, pad = 24, head = 62;
  const width = Math.max(w + 2 * pad, text.length * size * 0.62 + 2 * pad);
  const esc = text.replace(/&/g, "&amp;").replace(/</g, "&lt;");
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${h + head + pad}" ` +
    `width="${width}" height="${h + head + pad}"><rect width="100%" height="100%" fill="#fff"/>` +
    `<text x="${pad}" y="${head - 20}" font-size="${size}" fill="#191919" ` +
    `font-family="system-ui, -apple-system, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif">${esc}</text>` +
    `<g transform="translate(${(width - w) / 2} ${head})">${svg}</g></svg>`;
}

function saveItems(r) {
  const items = r.tiles.map((tile, i) => ({
    key: "t" + i,
    svg: captioned(tile.svg, captions[i]),
    label: positions[i],
    file: `board_${tile.board[0]}-${tile.board[1]}`,
  }));
  items.push({ key: "sheet", svg: r.sheet, label: t("dlg_sheet"), file: "sheet" });
  return items;
}

const dlg = $("savedlg");
let dlgItems = [];   // {item, box, file: Promise<File|null>}

function dlgUpdate() {
  const picked = dlgItems.filter((x) => x.box.checked);
  $("dlg-save").textContent = t("dlg_save", { n: picked.length });
  $("dlg-save").disabled = picked.length === 0 || picked.some((x) => !x.ready);
  if (picked.some((x) => !x.ready)) $("dlg-save").textContent = t("dlg_preparing");
}

function openSaveDialog() {
  const r = lastResult;
  const list = $("dlg-list");
  list.replaceChildren();
  dlgItems = saveItems(r).map((item) => {
    const row = document.createElement("label");
    row.className = "dlg-item";
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = true;
    const img = document.createElement("img");
    img.alt = "";
    img.src = blobUrl(item.svg, "image/svg+xml");   // shown at once; the PNG replaces it
    const name = document.createElement("span");
    name.textContent = item.label;
    row.append(box, img, name);
    list.append(row);
    const x = { item, box, ready: false };
    x.file = pngBlob(r, item.key, item.svg).then((blob) => {
      x.ready = true;
      if (!blob) return null;
      img.src = blobUrl(blob, "image/png");   // long-press saves a real PNG on a phone
      dlgUpdate();
      return new File([blob], `${outputName()}_${item.file}.png`, { type: "image/png" });
    });
    box.addEventListener("change", dlgUpdate);
    return x;
  });
  dlgUpdate();
  dlg.showModal();
}

$("dlg-all").addEventListener("click", () => { dlgItems.forEach((x) => (x.box.checked = true)); dlgUpdate(); });
$("dlg-none").addEventListener("click", () => { dlgItems.forEach((x) => (x.box.checked = false)); dlgUpdate(); });
$("dlg-cancel").addEventListener("click", () => dlg.close());

// Save files: on a phone the share sheet takes them all at once (iOS: Save N Images), elsewhere
// each is downloaded (the browser may ask once to allow several downloads). True if saved.
async function saveFiles(files) {
  if (matchMedia("(pointer: coarse)").matches && navigator.canShare?.({ files })) {
    try {
      await navigator.share({ files });
      return true;
    } catch (err) {
      if (err.name !== "AbortError") setStatus(t("err_file"), "error");
      return false;
    }
  }
  for (const [i, f] of files.entries()) {
    if (i) await new Promise((res) => setTimeout(res, 400));
    const a = document.createElement("a");
    a.href = blobUrl(f, f.type);
    a.download = f.name;
    document.body.append(a);
    a.click();
    a.remove();
  }
  return true;
}

$("dlg-save").addEventListener("click", async () => {
  const files = (await Promise.all(dlgItems.filter((x) => x.box.checked).map((x) => x.file))).filter(Boolean);
  if (files.length && await saveFiles(files)) dlg.close();
});

// One board: the sheet (chart and bead list) is downloaded straight away. Split: pick boards.
$("save-png").addEventListener("click", async () => {
  if (lastResult.tiles.length > 1) { openSaveDialog(); return; }
  const btn = $("save-png");
  btn.disabled = true;
  try {
    const blob = await pngFor(lastResult);
    if (!blob) throw new Error("no file");
    await saveFiles([new File([blob], outputName() + ".png", { type: "image/png" })]);
  } catch (err) {
    setStatus(t("err_file"), "error");
  } finally {
    btn.disabled = false;
  }
});

// One .oxs file of the whole pattern, whatever the pegboard size
$("save-oxs").addEventListener("click", () => {
  saveFiles([new File([lastResult.oxs], outputName() + ".oxs", { type: "application/octet-stream" })]);
});

// "Save as PDF" in the print dialog proposes the page title as the file name.
$("save-pdf").addEventListener("click", () => {
  const title = document.title;
  document.title = outputName();
  window.addEventListener("afterprint", () => { document.title = title; }, { once: true });
  window.print();
});

// ---- wiring ----

function schedule() {
  clearTimeout(timer);
  timer = setTimeout(refresh, 250);
}

// A new image from the user. It is kept uncropped, so the crop can be changed or undone.
async function loadImage(blob, name) {
  if (cropDlg.open) cropDlg.close();
  sourceBlob = blob;
  crop = null;
  fileStem = name.replace(/\.[^.]*$/, "").replace(/[^\w.-]+/g, "-");
  await setImage(blob, name);
}

// Start over with this image: the user's file, or the cropped part of it.
async function setImage(blob, name) {
  imageBytes = new Uint8Array(await blob.arrayBuffer());
  if (originalUrl) URL.revokeObjectURL(originalUrl);
  originalUrl = URL.createObjectURL(blob);
  showPicked(name);
  $("empty").hidden = true;
  custom = null;
  lockRatio = null;
  detected = null;
  swaps = {};
  sortRef = {};
  openRow = null;
  clearResult();
  refresh();
}

// The picker in the sidebar shows the loaded file; "Choose image…" until there is one.
let pickedName = "";
function showPicked(name) {
  pickedName = name;
  const thumb = $("thumb");
  thumb.hidden = !originalUrl;
  if (originalUrl) thumb.src = originalUrl;
  $("file-name").textContent = name || t("choose");
  $("file-meta").textContent = name ? t("change_image") : t("drop_hint");
  $("crop-open").hidden = !originalUrl;
  $("crop-open").classList.toggle("on", !!crop);
}

// ---- crop: a box over the uploaded image, in its pixels ----

const cropDlg = $("cropdlg");
const CROP_MIN = 4;       // smallest side of the box, in image pixels
let sourceBlob = null;    // the image as uploaded
let crop = null;          // [left, top, right, bottom] in use, or null = the whole image
let box = [0, 0, 0, 0];   // the box in the dialog
let cropW = 0, cropH = 0; // size of the uploaded image

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

function setBox(b) {
  box = b;
  const [x0, y0, x1, y1] = b;
  const s = $("crop-stage").style;
  s.setProperty("--l", `${(x0 / cropW) * 100}%`);
  s.setProperty("--t", `${(y0 / cropH) * 100}%`);
  s.setProperty("--w", `${((x1 - x0) / cropW) * 100}%`);
  s.setProperty("--h", `${((y1 - y0) / cropH) * 100}%`);
  $("crop-size").textContent = `${x1 - x0} × ${y1 - y0} px`;
  $("crop-reset").disabled = x1 - x0 === cropW && y1 - y0 === cropH;
}

// Box b with the sides named in dir ("n", "se"...) moved by dx, dy; no dir moves all of it.
function movedBox(b, dir, dx, dy) {
  let [x0, y0, x1, y1] = b;
  dx = Math.round(dx);
  dy = Math.round(dy);
  if (!dir) {
    dx = clamp(dx, -x0, cropW - x1);
    dy = clamp(dy, -y0, cropH - y1);
    return [x0 + dx, y0 + dy, x1 + dx, y1 + dy];
  }
  const minW = Math.min(CROP_MIN, cropW), minH = Math.min(CROP_MIN, cropH);
  if (dir.includes("w")) x0 = clamp(x0 + dx, 0, x1 - minW);
  if (dir.includes("e")) x1 = clamp(x1 + dx, x0 + minW, cropW);
  if (dir.includes("n")) y0 = clamp(y0 + dy, 0, y1 - minH);
  if (dir.includes("s")) y1 = clamp(y1 + dy, y0 + minH, cropH);
  return [x0, y0, x1, y1];
}

// The box between two corners, at least the minimum size and inside the image.
function boxBetween(ax, ay, bx, by) {
  const span = (a, b, size) => {
    const min = Math.min(CROP_MIN, size);
    const lo = clamp(Math.round(Math.min(a, b)), 0, size - min);
    return [lo, clamp(Math.round(Math.max(a, b)), lo + min, size)];
  };
  const [x0, x1] = span(ax, bx, cropW), [y0, y1] = span(ay, by, cropH);
  return [x0, y0, x1, y1];
}

$("crop-open").addEventListener("click", async () => {
  const blob = sourceBlob;
  const img = $("crop-img");
  const url = URL.createObjectURL(blob);
  try {
    img.src = url;
    await img.decode();
  } catch (err) {
    if (blob === sourceBlob) setStatus(t("err_process") + err.message, "error");
    return;
  } finally {
    URL.revokeObjectURL(url);   // the decoded image stays
  }
  if (blob !== sourceBlob || cropDlg.open) return;
  cropW = img.naturalWidth;
  cropH = img.naturalHeight;
  // as large as fits, so small pixel art is scaled up
  $("crop-stage").style.aspectRatio = `${cropW} / ${cropH}`;
  $("crop-stage").style.width = `min(100%, calc((100vh - 16rem) * ${cropW / cropH}))`;
  setBox(crop ?? [0, 0, cropW, cropH]);
  cropDlg.showModal();
  $("crop-box").focus({ preventScroll: true });
});

// Drag a handle to resize, inside the box to move it, outside to draw a new one.
$("crop-stage").addEventListener("pointerdown", (e) => {
  if (e.button !== 0 || !e.isPrimary) return;
  const stage = $("crop-stage");
  const rect = stage.getBoundingClientRect();
  const k = cropW / rect.width;   // image pixels per screen pixel
  const start = box;
  const dir = e.target.dataset.dir;
  const draw = !$("crop-box").contains(e.target);
  const ax = (e.clientX - rect.left) * k, ay = (e.clientY - rect.top) * k;
  const move = (m) => {
    if (m.pointerId !== e.pointerId) return;
    const dx = m.clientX - e.clientX, dy = m.clientY - e.clientY;
    if (!draw) setBox(movedBox(start, dir, dx * k, dy * k));
    else if (Math.hypot(dx, dy) > 4) setBox(boxBetween(ax, ay, ax + dx * k, ay + dy * k));
  };
  const end = (m) => {
    if (m.pointerId !== e.pointerId) return;
    stage.removeEventListener("pointermove", move);
    stage.removeEventListener("pointerup", end);
    stage.removeEventListener("pointercancel", end);
  };
  stage.setPointerCapture(e.pointerId);
  stage.addEventListener("pointermove", move);
  stage.addEventListener("pointerup", end);
  stage.addEventListener("pointercancel", end);
});
$("crop-box").addEventListener("keydown", (e) => {
  const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
  if (!step) return;
  e.preventDefault();
  setBox(movedBox(box, e.shiftKey ? "se" : "", ...step));
});

$("crop-reset").addEventListener("click", () => setBox([0, 0, cropW, cropH]));
$("crop-cancel").addEventListener("click", () => cropDlg.close());
$("crop-apply").addEventListener("click", async () => {
  const [x0, y0, x1, y1] = box;
  const whole = x1 - x0 === cropW && y1 - y0 === cropH;
  const next = whole ? null : box;
  const source = sourceBlob;
  if (String(next) === String(crop)) { cropDlg.close(); return; }   // nothing changed
  let blob = source;
  if (!whole) {
    const canvas = document.createElement("canvas");
    canvas.width = x1 - x0;
    canvas.height = y1 - y0;
    canvas.getContext("2d").drawImage($("crop-img"), -x0, -y0);
    blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
  }
  if (source !== sourceBlob) return;   // another image was dropped or pasted meanwhile
  cropDlg.close();
  if (!blob) { setStatus(t("err_file"), "error"); return; }
  crop = next;
  await setImage(blob, pickedName);
});

$("file").addEventListener("change", (e) => {
  const f = e.target.files[0];
  if (f) loadImage(f, f.name);
});
$("empty-choose").addEventListener("click", () => $("file").click());
$("sample").addEventListener("click", async () => {
  try {
    const res = await fetch("sample.jpg");
    if (!res.ok) throw new Error(res.status);
    $("file").value = "";
    await loadImage(await res.blob(), "sample.jpg");
  } catch (err) {
    setStatus(t("err_process") + err.message, "error");
  }
});

// Drag an image anywhere onto the page, or paste one (Ctrl/⌘ + V).
const isImage = (f) => f && f.type.startsWith("image/");
let dragDepth = 0;
const hasFiles = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
window.addEventListener("dragenter", (e) => {
  if (!hasFiles(e)) return;
  e.preventDefault();
  dragDepth++;
  $("dropcover").hidden = false;
});
window.addEventListener("dragover", (e) => { if (hasFiles(e)) e.preventDefault(); });
window.addEventListener("dragleave", () => {
  if (--dragDepth <= 0) { dragDepth = 0; $("dropcover").hidden = true; }
});
window.addEventListener("drop", (e) => {
  if (!hasFiles(e)) return;
  e.preventDefault();
  dragDepth = 0;
  $("dropcover").hidden = true;
  const f = [...e.dataTransfer.files].find(isImage);
  if (f) { $("file").value = ""; loadImage(f, f.name); }
  else setStatus(t("err_not_image"), "error");
});
window.addEventListener("paste", (e) => {
  if (e.target.closest?.("input, textarea")) return;
  const f = [...(e.clipboardData?.files || [])].find(isImage);
  if (!f) return;
  e.preventDefault();
  $("file").value = "";
  loadImage(f, f.name && f.name !== "image.png" ? f.name : t("pasted_name"));
});
function applyBrandDefaults() {
  // brands with long codes (Perler's 80-15179) read better as symbols
  setRadio("labels", brandInfo[$("brand").value]?.symbols ? "symbol" : "code");
}
$("brand").addEventListener("change", () => {
  swaps = {};   // swaps name beads of the old brand
  sortRef = {};
  openRow = null;
  applyBrandDefaults();
  schedule();
});
$("mirror").addEventListener("change", schedule);
for (const r of document.querySelectorAll("input[name=labels]")) r.addEventListener("change", schedule);
// Bead list: click the Code or Count header to sort (the saved sheet's list follows)
function markSort() {
  for (const b of document.querySelectorAll("button.sort")) {
    b.closest("th").setAttribute("aria-sort", b.dataset.order === beadOrder
      ? (beadOrder === "count" ? "descending" : "ascending") : "none");
  }
}
for (const b of document.querySelectorAll("button.sort")) {
  b.addEventListener("click", () => {
    if (beadOrder === b.dataset.order) return;
    beadOrder = b.dataset.order;
    markSort();
    refresh(true);
  });
}
// Pegboard: a preset applies at once; "Custom size…" shows width × height boxes that apply only
// with the Apply button (or Enter), so typing a size does not redraw the chart on every key.
const boardInput = () => [parseInt($("board").value, 10), parseInt($("board-h").value, 10)];
const boardValid = ([w, h]) => w >= 4 && h >= 4 && w <= 200 && h <= 200;
function markBoardApply() {
  const v = boardInput();
  $("board-apply").disabled = !boardValid(v) || (v[0] === board[0] && v[1] === board[1]);
}
$("board-preset").addEventListener("change", () => {
  const v = $("board-preset").value;
  $("board-custom").hidden = v !== "custom";
  if (v === "custom") {
    if (board[0] > 0) { $("board").value = board[0]; $("board-h").value = board[1]; }
    markBoardApply();
    $("board").focus();
    $("board").select();
    return;
  }
  board = [+v, +v];
  schedule();
});
function applyBoard() {
  const v = boardInput();
  if (!boardValid(v)) return;
  board = v;
  markBoardApply();
  refresh();
}
$("board-apply").addEventListener("click", applyBoard);
for (const id of ["board", "board-h"]) {
  $(id).addEventListener("input", markBoardApply);
  $(id).addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); applyBoard(); } });
}
$("clean").addEventListener("change", () => {
  custom = null;   // the trimmed art changes, so a custom size no longer means the same thing
  lockRatio = null;
  detected = null;
  schedule();
});
$("tol").addEventListener("input", () => {
  $("tolout").textContent = $("tol").value;
  schedule();
});

// ---- language ----

const brandLabel = (key) =>
  I18N[lang]["brand_" + key] ?? I18N.en["brand_" + key] ?? brandInfo[key]?.label ?? key;

function relabelBrands() {
  for (const opt of $("brand").options) opt.textContent = brandLabel(opt.value);
}

function markLanguage() {
  for (const b of document.querySelectorAll("#lang button")) {
    b.setAttribute("aria-pressed", String(b.dataset.lang === lang));
  }
}

function changeLanguage(l) {
  if (l === lang) return;
  setLang(l);
  markLanguage();
  relabelBrands();
  setEngine(engineState);
  showPicked(pickedName);
  if (!imageBytes) $("gridinfo").textContent = t("grid_empty");
  if (imageBytes) refresh();   // redraw the captions, the legend and the saved sheet
}

for (const b of document.querySelectorAll("#lang button")) {
  b.addEventListener("click", () => changeLanguage(b.dataset.lang));
}

initLang();
applyStatic();
markLanguage();
setEngine("loading");
(async () => {
  try {
    const brands = await call({ type: "brands" });
    const sel = $("brand");
    for (const b of brands) {
      brandInfo[b.key] = b;
      sel.add(new Option(brandLabel(b.key), b.key));
    }
    sel.disabled = false;
    applyBrandDefaults();
    setEngine("ready");
    if (imageBytes) refresh();
  } catch (err) {
    setEngine("error", err.message);
    setStatus(t("err_start") + err.message, "error");
  }
})();
