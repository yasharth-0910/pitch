// Stills of a scene page at given times plus one contact sheet, for checking before a render.
// Usage: electron stills.cjs <page.html | url> <out dir> t1 t2 ...   (up to 10 times per sheet row of 5)
// Vertical pages get the Shorts/Reels safe band drawn on the sheet: cyan = where text must stay
// (y 13% to 80%), magenta = the right-hand button column in the lower half (keep text out).
// Writes <out>/s-<t>.png and <out>/sheet.png. Needs ffmpeg. No network: http pages must be on localhost.
// Prints FONT FALLBACK for any font the page names but can't use (a gate failure, see steps/render.md).
// --audit: pass ONE settled time per scene, in order; prints a line per still and a summary, writes <out>/audit.json,
// and exits 1 on any BLOCKING problem:
//   BLANK FRAME 0 (t=0 shows nothing: feeds autoplay from frame 0; a still at t=0 is taken even when not listed),
//   LOW CONTRAST (washed out: darkest and brightest 0.5% of pixels are too close. Thin bright text on dark passes),
//   EDGE CLIPPED (text, badge, card or window running off the frame; data-pitch-bleed="true" marks intended bleed),
//   TEXT OVERFLOW (text cut off inside an overflow hidden/clip/scroll/auto box),
//   UNDERSIZED HERO (content spans under 18% of the frame; a centered hero on dark negative space may go down to 6%;
//     data-pitch-minimal="true" for a sparse punchline),
//   OVERLAP (two foreground things covering each other, such as a counter over a card or a bottom bar over the UI;
//     data-pitch-overlap="ok" for things meant to sit on top, data-pitch-layer="bg" for backdrops and decoration),
//   FLOATING OVERLAY (a hand-placed line, ring or translucent box over a screenshot: mark the live page with
//     capture.cjs --highlight/--strike/--underline instead, or data-pitch-overlay="ok"),
//   DEAD BAND (a screenshot frame with one flat, empty band over 45% of the frame on a side; data-pitch-minimal="true".
//     Dark bands of about the same size on opposite sides are a centered composition, not a dead band),
//   NOT FITTED (the stage is laid out at full size, not scaled into the window: the page lost the template's #fit).
// Advisory (exit 0, fix or explain): NEAR EMPTY, SAME LAYOUT (as the scene before), PURPLE GLOW (the default AI SaaS
// look), SAME PACING (every scene gap within 0.15 s), DEAD HOLD (frames sampled 0.5 s apart inside the beat barely
// change for over 1.2 s: it plays as a frozen slide), REPEATED LAYOUT (the same arrangement of 3+ boxes in 3 or more
// scenes), DEBUG CHROME (a breadcrumb like "real app · ..." left in the frame), LEGAL TEXT (multi-line fine print in
// a beat before the last). --json prints only the report as one JSON line.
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

const [target, outDir, ...times] = process.argv.slice(2).filter((a) => !a.startsWith("--") && !a.endsWith(".cjs") && a !== ".");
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
function audit(shots, zero) {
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
  for (const [k, { file, t, dom, still }] of shots.entries()) {
    const a = analyze(file), { Y, n, violet, edges } = a, contrast = dom.minimal ? a.sparse : a.contrast, frame = { t, file: path.basename(file), issues: [] };
    if (contrast < 0.25) add(frame, "LOW CONTRAST", true);
    if (edges < 0.004 && contrast < 0.25 && !dom.minimal) add(frame, "NEAR EMPTY", false);
    if (violet / n > 0.35) add(frame, "PURPLE GLOW", false);
    if (prev && Y.reduce((s, v, k) => s + Math.abs(v - prev[k]), 0) / (n * 255) < 0.035) add(frame, "SAME LAYOUT as the scene before", false);
    const dark = Float64Array.from(Y).sort()[n >> 1] < 60, { share, centered } = dom.hero;
    if (!dom.minimal && share < 0.18 && !(centered && dark && share >= 0.06))
      add(frame, "UNDERSIZED HERO", true, `content covers ${Math.round(share * 100)}% of the frame (18% or more, 6% for a centered hero on dark space, or mark it data-pitch-minimal)`);
    if (still > MOTION.LIMIT) add(frame, "DEAD HOLD", false, `${still.toFixed(1)} s with almost no pixel change from t=${t}: keep something alive (a slow push, a cursor, a counter, a drift)`);
    if (dom.layout) {
      const seen = [...(layouts.get(dom.layout) || []), t];
      layouts.set(dom.layout, seen);
      if (seen.length >= 3) add(frame, "REPEATED LAYOUT", false, `the same arrangement of boxes as t=${seen.slice(0, -1).join(", t=")}: vary the composition`);
    }
    for (const d of dom.advice) if (d.code !== "LEGAL TEXT" || k < shots.length - 1) add(frame, d.code, false, d.detail);
    if (dom.shot && !dom.minimal) {
      const band = deadBand(Y);
      if (band.share > 0.45 && !band.framed) add(frame, "DEAD BAND", true, `${Math.round(band.share * 100)}% of the frame is empty on the ${band.side} of the screenshot: crop the shot to the component (capture.cjs --selector) and size it to the frame`);
    }
    for (const d of dom.found) add(frame, d.code, true, d.detail);
    prev = Y;
    row(path.basename(file), frame, `contrast ${contrast.toFixed(2)}, edges ${edges.toFixed(3)}`);
  }
  const issues = frames.flatMap((f) => f.issues);
  const gaps = shots.slice(1).map((s, i) => s.t - shots[i].t);
  if (gaps.length >= 3 && Math.max(...gaps) - Math.min(...gaps) < 0.15) {
    issues.push({ code: "SAME PACING", blocking: false });
    lines.push(`audit pacing: every scene is ${gaps[0].toFixed(2)} s apart  SAME PACING (vary shot lengths)`);
  }
  const blocking = issues.filter((i) => i.blocking).length;
  lines.push(`anti-slop audit: ${issues.length ? `${issues.length} flag(s), ${blocking} blocking: fix them, or say in the plan why each advisory one is intended` : "clean"}`);
  return { report: { ok: !blocking, blocking, flags: issues.length, frames }, lines };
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
  const still = new Map(); // seconds without motion inside each audited beat
  const small = async () => (await win.webContents.capturePage()).resize({ width: 64 }).toBitmap();
  const shot = async (t, beat = false, next = null) => {
    await js(`window.__seek(${Number(t)})`);
    await js("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"); // let a busy page finish painting this frame
    await fontcheck();
    if (auditing) {
      const d = await js(DOMCHECK), fit = await js(FITCHECK);
      if (fit) d.found.push({ code: "NOT FITTED", detail: fit });
      dom.set(t, d);
    }
    const f = path.join(outDir, `s-${t}.png`), img = await win.webContents.capturePage();
    fs.writeFileSync(f, srgbPNG(img));
    if (auditing && beat) { // after the still, so every seek still goes forward
      const samples = [{ t: Number(t), px: img.resize({ width: 64 }).toBitmap() }];
      for (const u of MOTION.times(Number(t), next, duration).slice(1)) {
        await js(`window.__seek(${u})`);
        await js("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))");
        samples.push({ t: u, px: await small() });
      }
      still.set(t, MOTION.stillFor(samples));
    }
    return f;
  };
  const files = [];
  const zero = auditing && !times.some((t) => Number(t) === 0) ? await shot(0) : null; // first, so seeks stay forward; not on the sheet
  for (const [k, t] of times.entries()) files.push(await shot(t, true, k + 1 < times.length ? Number(times[k + 1]) : null));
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
  const { report, lines } = audit(files.map((file, i) => ({ file, t: Number(times[i]), dom: dom.get(times[i]), still: still.get(times[i]) || 0 })), zero || files[0]);
  const full = { ...report, page: /^http/.test(url) ? url : path.resolve(target), fonts_missing: [...missing] };
  fs.writeFileSync(path.join(outDir, "audit.json"), JSON.stringify(full, null, 1));
  process.stdout.write((asJson ? JSON.stringify(full) : lines.join("\n")) + "\n", () => app.exit(report.ok ? 0 : 1));
}).catch((e) => { console.error(e.message); app.exit(1); });
