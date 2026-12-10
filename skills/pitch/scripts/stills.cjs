// Stills of a scene page at given times plus one contact sheet, for checking before a render.
// Usage: electron stills.cjs <page.html | url> <out dir> t1 t2 ...   (up to 10 times per sheet row of 5)
// Vertical pages get the Shorts/Reels safe band drawn on the sheet: cyan = where text must stay
// (y 13% to 80%), magenta = the right-hand button column in the lower half (keep text out).
// Writes <out>/s-<t>.png and <out>/sheet.png. Needs ffmpeg. No network: http pages must be on localhost.
// Prints FONT FALLBACK for any font the page names but can't use (a gate failure, see steps/render.md).
// --audit: pass ONE settled time per scene, in order; prints a line per still and a summary, writes <out>/audit.json,
// and exits 1 on any BLOCKING problem. --scenes <script.json | scenes.json> gives the real scene spans ("scenes":
// [{start, end}], as mix.py reads them); without it a beat runs from its time (0 for the first) to the next time.
// BLOCKING:
//   BLANK FRAME 0 (t=0 shows nothing: feeds autoplay from frame 0; a still at t=0 is taken even when not listed),
//   LOW CONTRAST (washed out: darkest and brightest 0.5% of pixels are too close. Thin bright text on dark passes),
//   EDGE CLIPPED (text, badge, card or window running off the frame; data-pitch-bleed="true" marks intended bleed),
//   TEXT OVERFLOW (text cut off inside an overflow hidden/clip/scroll/auto box),
//   UNDERSIZED HERO (content spans under 18% of the frame; a centered hero on dark negative space may go down to 6%;
//     data-pitch-minimal="true" for a sparse punchline, which only counts while the beat moves: frozen over 1.2 s, the
//     opt-out is ignored here, for VOID, NEAR EMPTY and DEAD BAND),
//   VOID (over 65% of the frame is flat backdrop: a lone strip, a lone digit, a small card on a big empty field; a
//     centered hero with some mass, at least a fifth of the frame each way, on dark space is a composition),
//   EMPTY HALF (one half of the frame is one flat color with nothing on it while the other half holds the content:
//     a split screen with a dead pane; data-pitch-minimal never excuses it),
//   CAPTION CONTRAST (a caption word, the spoken one included, under 4.5:1 against the real pixels behind it),
//   OVERLAP (two foreground things covering each other, such as a counter over a card or a bottom bar over the UI;
//     data-pitch-overlap="ok" for things meant to sit on top, data-pitch-layer="bg" for backdrops and decoration),
//   FLOATING OVERLAY (a hand-placed line, ring or translucent box over a screenshot: mark the live page with
//     capture.cjs --highlight/--strike/--underline instead, or data-pitch-overlay="ok"),
//   DEAD BAND (a screenshot frame with one flat, empty band over 45% of the frame on a side; data-pitch-minimal="true".
//     Dark bands of about the same size on opposite sides are a centered composition, not a dead band),
//   NOT FITTED (the stage is laid out at full size, not scaled into the window: the page lost the template's #fit),
//   DEAD HOLD over 2.5 s (frames sampled 0.5 s apart across the beat's whole span barely change: a sleepy opening, a
//     frozen stamp or stat),
//   SAME SHOT over 5 s for the first shot (frames drift but nothing new arrives: the opening must hook).
// VOID, EMPTY HALF and CAPTION CONTRAST are also checked on every 0.5 s sample, not only the settled still, and block
// when they last 1 s or more (a quick transition through an empty frame passes).
// Advisory (exit 0, fix or explain): NEAR EMPTY, SAME LAYOUT (as the scene before), PURPLE GLOW (the default AI SaaS
// look), SAME PACING (every scene gap within 0.15 s), DEAD HOLD of 1.2 to 2.5 s (it plays as a frozen slide), REPEATED LAYOUT (the same arrangement of 3+ boxes in 3 or more
// scenes), DEBUG CHROME (a breadcrumb like "real app · ..." left in the frame), LEGAL TEXT (multi-line fine print in
// a beat before the last), SAME SHOT over 5 s after the first shot (the end card may hold), STALE BLOCK (a block in the
// scene's folder differs from the skill's copy, so it misses later fixes). --json prints only the report as one JSON line.
require("./help.cjs")(__filename);
const { app, BrowserWindow } = require("electron");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const FONTCHECK = require("./fontcheck.cjs");
const DOMCHECK = require("./domcheck.cjs");
const FITCHECK = require("./fitcheck.cjs");
const MOTION = require("./motioncheck.cjs");
const srgbPNG = require("./srgb.cjs");

const argv = process.argv.slice(2), sceneArg = argv.indexOf("--scenes");
const SCENES = sceneArg >= 0 ? argv[sceneArg + 1] : null;
const [target, outDir, ...times] = argv.filter((a, i) => !(sceneArg >= 0 && i === sceneArg + 1) && !a.startsWith("--") && !a.endsWith(".cjs") && a !== ".");
times.sort((x, y) => x - y); // seek forward only, like the render, whatever order the times were given in
const url = target.startsWith("http") ? target : pathToFileURL(path.resolve(target)).href;
if (/^https?:/.test(url) && !["localhost", "127.0.0.1", "[::1]"].includes(new URL(url).hostname)) { console.error("only localhost pages can be loaded, not " + new URL(url).hostname); process.exit(2); }
fs.mkdirSync(outDir, { recursive: true });
const auditing = process.argv.includes("--audit"), asJson = process.argv.includes("--json");
const log = asJson ? () => {} : console.log;
app.commandLine.appendSwitch("force-device-scale-factor", "2");
app.commandLine.appendSwitch("force-color-profile", "srgb"); // pixels match the page's hex colors, whatever the display's profile
app.on("window-all-closed", () => {});
// A square, shrunk copy of a still, from ffmpeg (no image libraries needed).
const raw = (f, size, fmt) => execFileSync("ffmpeg", ["-loglevel", "error", "-i", f, "-vf", `scale=${size}:${size}:flags=area`, "-f", "rawvideo", "-pix_fmt", fmt, "-"], { maxBuffer: 1 << 22 });
const spread = (values, cut) => { const v = Float64Array.from(values).sort(); return (v[Math.floor(v.length * (1 - cut))] - v[Math.floor(v.length * cut)]) / 255; };
function analyze(f) { // brightness per cell of a 32x32 picture, violet cells, edge strength, contrast
  const px = raw(f, 32, "rgb24"), n = px.length / 3, Y = [];
  let violet = 0, edges = 0;
  for (let k = 0; k < n; k++) {
    const [r, g, b] = [px[3 * k], px[3 * k + 1], px[3 * k + 2]];
    Y.push(0.2126 * r + 0.7152 * g + 0.0722 * b);
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b);
    if (mx < 150 && mx - mn > 30 && b === mx && r > g + 10) violet++;
  }
  for (let y = 0; y < 32; y++) for (let x = 0; x < 31; x++) edges += Math.abs(Y[y * 32 + x + 1] - Y[y * 32 + x]) + Math.abs((Y[(y + 1) * 32 + x] ?? Y[y * 32 + x]) - Y[y * 32 + x]);
  // The 32x32 cells average thin text on a dense dark terminal into the background, so a finer picture counts too.
  const fine = raw(f, 480, "gray");
  const contrast = Math.max(spread(Y, 0.01), spread(fine, 0.005));
  return { Y, n, violet, contrast, sparse: Math.max(contrast, spread(fine, 0.001)), edges: edges / (32 * 31 * 2 * 255) };
}
// The widest flat band (one color, nothing on it) running in from any side, as a share of the frame, on the 32x32
// brightness grid. A row or column counts as flat when its cells differ by under 4 of 255.
function deadBand(Y) {
  const flat = (cells) => Math.max(...cells) - Math.min(...cells) < 4;
  const row = (y) => Y.slice(y * 32, y * 32 + 32), col = (x) => Array.from({ length: 32 }, (_, y) => Y[y * 32 + x]);
  const run = (get, order) => { let k = 0; for (const i of order) { if (!flat(get(i))) break; k++; } return k / 32; };
  const fwd = [...Array(32).keys()], back = [...fwd].reverse();
  const sides = { top: run(row, fwd), bottom: run(row, back), left: run(col, fwd), right: run(col, back) };
  const [side, share] = Object.entries(sides).sort((a, b) => b[1] - a[1])[0];
  // A dark band matched on the opposite side frames a centered hero (Raycast, Apple): negative space, not a bad crop.
  const opposite = sides[{ top: "bottom", bottom: "top", left: "right", right: "left" }[side]];
  const edge = { top: row(0), bottom: row(31), left: col(0), right: col(31) }[side];
  return { side, share, framed: opposite >= share * 0.6 && edge.reduce((a, b) => a + b, 0) / 32 < 60 };
}
// Featureless void on a 12x12 grid of the frame (8x8 cells of a 96x96 gray copy g, which averages grain away). A cell
// is void when it is flat (under 10 levels from darkest to brightest) in the backdrop's color (within 20 of the most
// common flat cell). share: void cells over all cells. halves: per side, the share of void cells judged on that
// half's own color (a dead pane of a split).
function voids(g) {
  const N = 12, cells = [];
  for (let cy = 0; cy < N; cy++) for (let cx = 0; cx < N; cx++) {
    let lo = 255, hi = 0, sum = 0;
    for (let y = cy * 8; y < cy * 8 + 8; y++) for (let x = cx * 8; x < cx * 8 + 8; x++) { const v = g[y * 96 + x]; lo = Math.min(lo, v); hi = Math.max(hi, v); sum += v; }
    cells.push({ flat: hi - lo < 10, mean: sum / 64 });
  }
  const backdrop = (list) => {
    const n = new Map();
    for (const c of list) if (c.flat) n.set(Math.round(c.mean / 8), (n.get(Math.round(c.mean / 8)) || 0) + 1);
    const top = [...n].sort((a, b) => b[1] - a[1])[0];
    return top ? top[0] * 8 : null;
  };
  const empty = (list) => { const b = backdrop(list); return list.map((c) => b !== null && c.flat && Math.abs(c.mean - b) < 20); };
  const sides = { left: (i) => i % N < N / 2, right: (i) => i % N >= N / 2, top: (i) => i < (N * N) / 2, bottom: (i) => i >= (N * N) / 2 };
  const halves = Object.fromEntries(Object.entries(sides).map(([side, inside]) => {
    const half = empty(cells.filter((_, i) => inside(i)));
    return [side, half.filter(Boolean).length / half.length];
  }));
  return { share: empty(cells).filter(Boolean).length / (N * N), halves };
}
// The 96x96 gray copy (and its 32x32 average, for deadBand) of a captured frame, without leaving the process: the
// 0.5 s samples are checked too, and a file plus ffmpeg for each would be slow.
function grays(img) {
  const b = img.resize({ width: 96, height: 96, quality: "best" }).toBitmap(), g = new Uint8Array(96 * 96), Y = new Array(32 * 32).fill(0);
  if (b.length !== 96 * 96 * 4) throw new Error(`unexpected bitmap size ${b.length}`);
  for (let i = 0; i < 96 * 96; i++) g[i] = Math.round(0.299 * b[4 * i + 2] + 0.587 * b[4 * i + 1] + 0.114 * b[4 * i]); // BGRA
  for (let i = 0; i < 96 * 96; i++) Y[Math.floor(Math.floor(i / 96) / 3) * 32 + Math.floor((i % 96) / 3)] += g[i] / 9;
  return { g, Y };
}
const OPPOSITE = { left: "right", right: "left", top: "bottom", bottom: "top" };
const deadHalf = (v) => Object.keys(OPPOSITE).find((side) => v.halves[side] >= 0.9 && v.halves[OPPOSITE[side]] <= 0.7);
// The problems found on the 0.5 s samples of every beat, kept when they last RUN seconds or more: [{ k, code, detail }]
// with k the audited beat the stretch starts in. checks: time-ordered [{ t, k, v, minimal, shot, centered, dark, Y, caps }].
const RUN = 1;
function sampled(checks, hold) {
  const found = (c) => {
    const ok = c.minimal && hold[c.k][1] - hold[c.k][0] <= MOTION.LIMIT, out = new Map();
    if (!ok && !(c.centered && c.dark) && c.v.share > 0.65) out.set("VOID", `${Math.round(c.v.share * 100)}% of the frame is flat backdrop`);
    const dead = deadHalf(c.v), band = c.shot && !ok ? deadBand(c.Y) : null;
    if (dead && !(band && band.share > 0.45 && !band.framed)) out.set("EMPTY HALF", `the ${dead} half is one flat color with nothing on it`);
    if (c.caps.length) out.set("CAPTION CONTRAST", c.caps[0].detail);
    return out;
  };
  const per = checks.map(found), out = [];
  for (const code of ["VOID", "EMPTY HALF", "CAPTION CONTRAST"]) {
    for (let i = 0; i < checks.length; i++) {
      if (!per[i].has(code) || (i && per[i - 1].has(code) && checks[i].t - checks[i - 1].t <= MOTION.STEP + 0.05)) continue;
      let j = i;
      while (j + 1 < checks.length && per[j + 1].has(code) && checks[j + 1].t - checks[j].t <= MOTION.STEP + 0.05) j++;
      if (checks[j].t - checks[i].t >= RUN - 1e-9) out.push({ k: checks[i].k, code, detail: `from ${checks[i].t} to ${checks[j].t} s: ${per[i].get(code)}` });
    }
  }
  return out;
}
// WCAG 2 contrast.
const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
const lum = (c) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
const hex = (c) => "#" + c.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");
// Each caption word (domcheck.cjs) against the real pixels behind it: the most common color in its box that isn't
// the text's own. Under 4.5:1 is CAPTION CONTRAST, for the spoken (highlighted) word as much as the others.
function captionContrast(img, caps, cssWidth) {
  const { width, height } = img.getSize(), bmp = img.toBitmap(), k = Math.sqrt(bmp.length / 4 / (width * height));
  const BW = Math.round(width * k), BH = Math.round(height * k), s = BW / cssWidth, out = [];
  for (const c of caps) {
    const x0 = Math.max(0, Math.floor(c.rect[0] * s)), y0 = Math.max(0, Math.floor(c.rect[1] * s));
    const x1 = Math.min(BW, Math.ceil(c.rect[2] * s)), y1 = Math.min(BH, Math.ceil(c.rect[3] * s)), bins = new Map();
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
      const i = (y * BW + x) * 4, p = [bmp[i + 2], bmp[i + 1], bmp[i]]; // BGRA
      if (Math.abs(p[0] - c.color[0]) + Math.abs(p[1] - c.color[1]) + Math.abs(p[2] - c.color[2]) < 60) continue; // the glyphs
      const key = (p[0] >> 4) * 256 + (p[1] >> 4) * 16 + (p[2] >> 4), b = bins.get(key) || [0, 0, 0, 0];
      b[0] += p[0]; b[1] += p[1]; b[2] += p[2]; b[3]++;
      bins.set(key, b);
    }
    const top = [...bins.values()].sort((a, b) => b[3] - a[3])[0];
    if (!top) continue;
    const bg = top.slice(0, 3).map((v) => v / top[3]), a = c.color[3];
    const r = ratio([0, 1, 2].map((j) => c.color[j] * a + bg[j] * (1 - a)), bg);
    if (r < 4.5) out.push({ code: "CAPTION CONTRAST", detail: `"${c.word}"${c.on ? " (the spoken word)" : ""} is ${r.toFixed(1)}:1 on ${hex(bg)} behind it, needs 4.5:1: let captions.js brighten it (Captions.mount contrast), or give the captions a plate` });
  }
  return out;
}
function audit(shots, zero, runs = [], stale = []) {
  const frames = [], lines = [];
  let prev = null;
  const add = (frame, code, blocking, detail = "") => frame.issues.push({ code, blocking, detail });
  const row = (name, frame, stats) => {
    frames.push(frame);
    const seen = new Map(); // one entry per code on the summary line, up to 3 examples under it
    for (const i of frame.issues) seen.set(i.code, [...(seen.get(i.code) || []), i.detail]);
    lines.push(`audit ${name}: ${stats}${seen.size ? "  " + [...seen.keys()].join(", ") : "  ok"}`);
    for (const [code, details] of seen) for (const d of details.filter(Boolean).slice(0, 3)) lines.push(`    ${code}: ${d}`);
  };
  const z = analyze(zero), first = { t: 0, file: path.basename(zero), issues: [] };
  if (z.edges < 0.004 && z.contrast < 0.25) { add(first, "BLANK FRAME 0", true); }
  row("frame 0", first, `edges ${z.edges.toFixed(3)}`);
  const layouts = new Map();
  for (const [k, { file, t, dom, hold }] of shots.entries()) {
    const a = analyze(file), { Y, n, violet, edges } = a, contrast = dom.minimal ? a.sparse : a.contrast, frame = { t, file: path.basename(file), issues: [] };
    const still = hold[1] - hold[0], minimal = dom.minimal && still <= MOTION.LIMIT; // a sparse beat that sits frozen is a dead frame, not a punchline
    const frozen = dom.minimal && !minimal ? `; data-pitch-minimal doesn't excuse a beat frozen for ${still.toFixed(1)} s` : "";
    const v = voids(raw(file, 96, "gray"));
    if (contrast < 0.25) add(frame, "LOW CONTRAST", true);
    if (edges < 0.004 && contrast < 0.25 && !minimal) add(frame, "NEAR EMPTY", false);
    if (violet / n > 0.35) add(frame, "PURPLE GLOW", false);
    if (prev && Y.reduce((s, v, k) => s + Math.abs(v - prev[k]), 0) / (n * 255) < 0.035) add(frame, "SAME LAYOUT as the scene before", false);
    const dark = Float64Array.from(Y).sort()[n >> 1] < 60, { share, centered } = dom.hero;
    const undersized = !minimal && share < 0.18 && !(centered && dark && share >= 0.06);
    if (undersized)
      add(frame, "UNDERSIZED HERO", true, `content covers ${Math.round(share * 100)}% of the frame (18% or more, 6% for a centered hero on dark space, or mark it data-pitch-minimal)${frozen}`);
    if (!minimal && !undersized && !(centered && dom.hero.solid && dark) && contrast >= 0.25 && v.share > 0.65) // one flag per cause; a centered hero on dark space is a composition
      add(frame, "VOID", true, `${Math.round(v.share * 100)}% of the frame is flat backdrop: give the hero the frame (bigger type, a staged screen, a crop of the real UI)${frozen}`);
    if (still > MOTION.LIMIT) add(frame, "DEAD HOLD", still > MOTION.FROZEN, `${still.toFixed(1)} s with almost no pixel change (${hold[0]} to ${hold[1]} s): keep something alive (a slow push, a cursor, a counter, a drift)${still > MOTION.FROZEN ? ", or cut the beat shorter" : ""}`);
    if (dom.layout) {
      const seen = [...(layouts.get(dom.layout) || []), t];
      layouts.set(dom.layout, seen);
      if (seen.length >= 3) add(frame, "REPEATED LAYOUT", false, `the same arrangement of boxes as t=${seen.slice(0, -1).join(", t=")}: vary the composition`);
    }
    for (const d of dom.advice) if (d.code !== "LEGAL TEXT" || k < shots.length - 1) add(frame, d.code, false, d.detail);
    let banded = false;
    if (dom.shot && !minimal) {
      const band = deadBand(Y);
      banded = band.share > 0.45 && !band.framed;
      if (banded) add(frame, "DEAD BAND", true, `${Math.round(band.share * 100)}% of the frame is empty on the ${band.side} of the screenshot: crop the shot to the component (capture.cjs --selector) and size it to the frame`);
    }
    const dead = deadHalf(v);
    if (dead && !banded && contrast >= 0.25)
      add(frame, "EMPTY HALF", true, `the ${dead} half is one flat color with nothing on it: put content in both panes of a split, or recompose (crop to the card, center the hero)`);
    for (const d of dom.found) add(frame, d.code, true, d.detail);
    for (const r of runs.filter((r) => r.k === k)) {
      const same = { "SAME SHOT": "DEAD HOLD", VOID: "UNDERSIZED HERO" }[r.code];
      if (frame.issues.some((i) => i.code === r.code || i.code === same)) continue; // one flag per cause
      add(frame, r.code, r.blocking ?? true, r.detail);
    }
    prev = Y;
    row(path.basename(file), frame, `contrast ${contrast.toFixed(2)}, edges ${edges.toFixed(3)}, void ${Math.round(v.share * 100)}%`);
  }
  const issues = frames.flatMap((f) => f.issues);
  const gaps = shots.slice(1).map((s, i) => s.t - shots[i].t);
  if (gaps.length >= 3 && Math.max(...gaps) - Math.min(...gaps) < 0.15) {
    issues.push({ code: "SAME PACING", blocking: false });
    lines.push(`audit pacing: every scene is ${gaps[0].toFixed(2)} s apart  SAME PACING (vary shot lengths)`);
  }
  for (const f of stale) {
    issues.push({ code: "STALE BLOCK", blocking: false });
    lines.push(`audit blocks: ${f} differs from the skill's copy  STALE BLOCK (copy it in fresh from $SK/blocks: an old copy misses fixes such as caption contrast)`);
  }
  const blocking = issues.filter((i) => i.blocking).length;
  lines.push(`anti-slop audit: ${issues.length ? `${issues.length} flag(s), ${blocking} blocking: fix them, or say in the plan why each advisory one is intended` : "clean"}`);
  return { report: { ok: !blocking, blocking, flags: issues.length, frames, stale_blocks: stale }, lines };
}

app.whenReady().then(async () => {
  const win = new BrowserWindow({ width: 960, height: 540, useContentSize: true, show: false, paintWhenInitiallyHidden: true, webPreferences: { backgroundThrottling: false, nodeIntegration: false, contextIsolation: true, sandbox: true } });
  win.webContents.on("console-message", (e) => { if (e.level === "error") log("PAGE ERROR:", e.message); });
  await win.loadURL(url);
  const js = (s) => win.webContents.executeJavaScript(s);
  await js("window.__ready");
  const missing = new Set(); // checked on every still: text often only exists once its scene is seeked
  const fontcheck = async () => { await js("document.fonts.ready.then(() => true)"); for (const f of await js(FONTCHECK)) missing.add(f); };
  const { width: W, height: H } = await js("window.__render");
  win.setContentSize(W / 2, H / 2);
  await new Promise((r) => setTimeout(r, 600));
  const duration = await js("window.__duration");
  log("duration", duration);
  const dom = new Map(); // the DOM check of each still, taken while the page still shows that time
  const hold = new Map(); // [from, to] of the longest stretch without motion inside each audited beat
  const seek = async (t) => {
    await js(`window.__seek(${Number(t)})`);
    await js("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"); // let a busy page finish painting this frame
  };
  const shot = async (t) => {
    await seek(t);
    await fontcheck();
    let d = null;
    if (auditing) {
      d = await js(DOMCHECK);
      const fit = await js(FITCHECK);
      if (fit) d.found.push({ code: "NOT FITTED", detail: fit });
      dom.set(t, d);
    }
    const f = path.join(outDir, `s-${t}.png`), img = await win.webContents.capturePage();
    fs.writeFileSync(f, srgbPNG(img));
    const caps = d ? captionContrast(img, d.captions, W / 2) : [];
    if (d) d.found.push(...caps);
    return { f, img, d, caps };
  };
  const checks = [], everyPx = []; // every 0.5 s sample: its checks, and its small picture for SAME SHOT
  const check = (t, k, img, d, caps) => { const { g, Y } = grays(img); checks.push({ t, k, v: voids(g), Y, minimal: d.minimal, shot: d.shot, centered: d.hero.centered && d.hero.solid, dark: [...g].sort((a, b) => a - b)[g.length >> 1] < 60, caps }); };
  // Each audited beat's span: its scene from --scenes, else from its time (0 for the first, so the opening counts) to
  // the next time. Spans never overlap, so every seek goes forward.
  const sceneJson = SCENES ? JSON.parse(fs.readFileSync(SCENES, "utf8")) : [];
  const scenes = Array.isArray(sceneJson) ? sceneJson : sceneJson.scenes || [];
  let prevEnd = 0;
  const spans = times.map((t, k) => {
    const T = Number(t), s = scenes.find((x) => x.start <= T && T < x.end), next = k + 1 < times.length ? Number(times[k + 1]) : duration;
    const span = [Math.min(T, Math.max(s ? s.start : k ? T : 0, prevEnd)), Math.min(s ? s.end : next, next)];
    prevEnd = span[1];
    return span;
  });
  const files = [];
  const zero = auditing && !times.some((t) => Number(t) === 0) ? (await shot(0)).f : null; // first, so seeks stay forward; not on the sheet
  for (const [k, t] of times.entries()) {
    if (!auditing) { files.push((await shot(t)).f); continue; }
    const T = Math.round(Number(t) * 1000) / 1000, samples = [];
    for (const u of MOTION.times(spans[k][0], spans[k][1], duration, T)) {
      if (u === T) {
        const { f, img, d, caps } = await shot(t);
        files.push(f);
        samples.push({ t: u, px: img.resize({ width: 64 }).toBitmap() });
        check(u, k, img, d, caps);
      } else {
        await seek(u);
        const img = await win.webContents.capturePage(), d = await js(DOMCHECK);
        samples.push({ t: u, px: img.resize({ width: 64 }).toBitmap() });
        check(u, k, img, d, captionContrast(img, d.captions, W / 2));
      }
    }
    hold.set(t, MOTION.stillSpan(samples));
    everyPx.push(...samples);
  }
  for (const f of missing) log(`FONT FALLBACK: "${f}" is not available, so that text uses a fallback font`);
  const vertical = H > W;
  const band = vertical
    ? `,drawbox=x=0:y=${Math.round(H * 0.13)}:w=${W}:h=${Math.round(H * 0.67)}:color=cyan@0.6:t=4,drawbox=x=${W - 140}:y=${H / 2}:w=140:h=${Math.round(H * 0.3)}:color=magenta@0.5:t=4`
    : "";
  const cols = Math.min(5, files.length), rows = Math.ceil(files.length / cols);
  const pad = files.length < cols * rows ? cols * rows - files.length : 0;
  const tw = vertical ? 300 : 480;
  const chains = files.map((_, i) => `[${i}]scale=${W}:${H}${band},scale=${tw}:-2[v${i}]`); // no drawtext: many ffmpeg builds lack it
  const blanks = Array.from({ length: pad }, (_, i) => `color=black:s=${tw}x${Math.round((tw * H) / W / 2) * 2}:d=1[b${i}]`);
  const all = files.map((_, i) => `[v${i}]`).concat(blanks.map((_, i) => `[b${i}]`)).join("");
  execFileSync("ffmpeg", ["-loglevel", "error", "-y", ...files.flatMap((f) => ["-i", f]),
    "-filter_complex", cols * rows === 1 ? chains[0].replace(/\[v0\]$/, "") // one still: no grid (xstack needs 2 or more)
      : [...chains, ...blanks, `${all}xstack=inputs=${cols * rows}:grid=${cols}x${rows}`].join(";"),
    "-frames:v", "1", path.join(outDir, "sheet.png")]);
  log("wrote " + path.join(outDir, "sheet.png") + ", left to right, top to bottom: " + times.map((t) => t + " s").join(", "));
  if (!auditing) return app.quit();
  const holds = times.map((t) => hold.get(t) || [0, 0]), runs = sampled(checks, holds);
  const beatOf = (u) => Math.max(0, spans.findIndex(([a, b]) => a <= u && u < b));
  for (const [a, b] of MOTION.sameShots(everyPx)) {
    const k = beatOf(a), opening = a === everyPx[0].t; // the first shot: it has to hook
    if (k === times.length - 1 && !opening) continue; // the end card may hold
    runs.push({ k, code: "SAME SHOT", blocking: opening, detail: `${(b - a).toFixed(1)} s (${a} to ${b} s) with nothing new: ${opening ? "the opening must hook within 2.5 s: " : ""}cut to the next idea sooner, or bring something new in (a reveal, a cut, a real moment)` });
  }
  const BLOCKS = path.join(__dirname, "..", "blocks"), here = /^http/.test(url) ? null : path.dirname(path.resolve(target));
  const stale = here ? fs.readdirSync(BLOCKS).filter((f) => f.endsWith(".js") && fs.existsSync(path.join(here, f)) && !fs.readFileSync(path.join(here, f)).equals(fs.readFileSync(path.join(BLOCKS, f)))) : [];
  const { report, lines } = audit(files.map((file, i) => ({ file, t: Number(times[i]), dom: dom.get(times[i]), hold: holds[i] })), zero || files[0], runs, stale);
  const full = { ...report, page: /^http/.test(url) ? url : path.resolve(target), fonts_missing: [...missing] };
  fs.writeFileSync(path.join(outDir, "audit.json"), JSON.stringify(full, null, 1));
  process.stdout.write((asJson ? JSON.stringify(full) : lines.join("\n")) + "\n", () => app.exit(report.ok ? 0 : 1));
}).catch((e) => { console.error(e.message); app.exit(1); });
