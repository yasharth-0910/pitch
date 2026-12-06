// Stills of a scene page at given times plus one contact sheet, for checking before a render.
// Usage: electron stills.cjs <page.html | url> <out dir> t1 t2 ...   (up to 10 times per sheet row of 5)
// Vertical pages get the Shorts/Reels safe band drawn on the sheet: cyan = where text must stay
// (y 13% to 80%), magenta = the right-hand button column in the lower half (keep text out).
// Writes <out>/s-<t>.png and <out>/sheet.png. Needs ffmpeg. No network: http pages must be on localhost.
// Prints FONT FALLBACK for any font the page names but can't use (a gate failure, see steps/render.md).
// --audit: pass ONE settled time per scene, in order; prints an anti-slop line per still and a summary:
//   LOW CONTRAST (the 1st and 99th percentile of brightness are too close: washed out. Small dark ink on pale paper
//   passes), NEAR EMPTY (almost no edges), BLANK FRAME 0 (t=0 is near empty: feeds autoplay from frame 0, so it must
//   already show the opening visual; a still at t=0 is taken for this even when you did not list it),
//   SAME LAYOUT (the frame is nearly the same picture as the scene before), PURPLE GLOW (mostly dark violet: the
//   default AI SaaS look), and SAME PACING when every scene gap is within 0.15 s of the others.
require("./help.cjs")(__filename);
const { app, BrowserWindow } = require("electron");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const FONTCHECK = require("./fontcheck.cjs");

const [target, outDir, ...times] = process.argv.slice(2).filter((a) => !a.startsWith("--") && !a.endsWith(".cjs") && a !== ".");
times.sort((x, y) => x - y); // seek forward only, like the render, whatever order the times were given in
const url = target.startsWith("http") ? target : pathToFileURL(path.resolve(target)).href;
if (/^https?:/.test(url) && !["localhost", "127.0.0.1", "[::1]"].includes(new URL(url).hostname)) { console.error("only localhost pages can be loaded, not " + new URL(url).hostname); process.exit(2); }
fs.mkdirSync(outDir, { recursive: true });
app.commandLine.appendSwitch("force-device-scale-factor", "2");
app.on("window-all-closed", () => {});
// 32x32 RGB of a still, from ffmpeg (no image libraries needed).
const tiny = (f) => execFileSync("ffmpeg", ["-loglevel", "error", "-i", f, "-vf", "scale=32:32:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]);
function analyze(f) { // brightness per cell of the 32x32 picture, violet cells, edge strength
  const px = tiny(f), n = px.length / 3, Y = [];
  let violet = 0, edges = 0;
  for (let k = 0; k < n; k++) {
    const [r, g, b] = [px[3 * k], px[3 * k + 1], px[3 * k + 2]];
    Y.push(0.2126 * r + 0.7152 * g + 0.0722 * b);
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b);
    if (mx < 150 && mx - mn > 30 && b === mx && r > g + 10) violet++;
  }
  for (let y = 0; y < 32; y++) for (let x = 0; x < 31; x++) edges += Math.abs(Y[y * 32 + x + 1] - Y[y * 32 + x]) + Math.abs((Y[(y + 1) * 32 + x] ?? Y[y * 32 + x]) - Y[y * 32 + x]);
  return { Y, n, violet, edges: edges / (32 * 31 * 2 * 255) };
}
function audit(files, times, zero) {
  let flags = 0, prev = null;
  const e0 = analyze(zero).edges;
  if (e0 < 0.004) { flags++; console.log(`audit frame 0: edges ${e0.toFixed(3)}  BLANK FRAME 0 (show the opening visual or headline at t=0, not a fade-in from empty)`); }
  else console.log(`audit frame 0: edges ${e0.toFixed(3)}  ok`);
  files.forEach((f, i) => {
    const { Y, n, violet, edges } = analyze(f), issues = [];
    const sorted = [...Y].sort((a, c) => a - c);
    const contrast = (sorted[Math.floor(n * 0.99)] - sorted[Math.floor(n * 0.01)]) / 255;
    if (contrast < 0.25) issues.push("LOW CONTRAST");
    if (edges < 0.004) issues.push("NEAR EMPTY");
    if (violet / n > 0.35) issues.push("PURPLE GLOW");
    if (prev) {
      const diff = Y.reduce((s, v, k) => s + Math.abs(v - prev[k]), 0) / (n * 255);
      if (diff < 0.035) issues.push("SAME LAYOUT as the scene before");
    }
    prev = Y;
    flags += issues.length;
    console.log(`audit ${path.basename(f)}: contrast ${contrast.toFixed(2)}, edges ${edges.toFixed(3)}${issues.length ? "  " + issues.join(", ") : "  ok"}`);
  });
  const gaps = times.slice(1).map((t, i) => t - times[i]);
  if (gaps.length >= 3 && Math.max(...gaps) - Math.min(...gaps) < 0.15) { flags++; console.log(`audit pacing: every scene is ${gaps[0].toFixed(2)} s apart  SAME PACING (vary shot lengths)`); }
  console.log(`anti-slop audit: ${flags ? flags + " flag(s): fix them, or say in the plan why each one is intended" : "clean"}`);
}

app.whenReady().then(async () => {
  const win = new BrowserWindow({ width: 960, height: 540, useContentSize: true, show: false, paintWhenInitiallyHidden: true, webPreferences: { backgroundThrottling: false, nodeIntegration: false, contextIsolation: true, sandbox: true } });
  win.webContents.on("console-message", (e) => { if (e.level === "error") console.log("PAGE ERROR:", e.message); });
  await win.loadURL(url);
  const js = (s) => win.webContents.executeJavaScript(s);
  await js("window.__ready");
  const missing = new Set(); // checked on every still: text often only exists once its scene is seeked
  const fontcheck = async () => { await js("document.fonts.ready.then(() => true)"); for (const f of await js(FONTCHECK)) missing.add(f); };
  const { width: W, height: H } = await js("window.__render");
  win.setContentSize(W / 2, H / 2);
  await new Promise((r) => setTimeout(r, 600));
  console.log("duration", await js("window.__duration"));
  const shot = async (t) => {
    await js(`window.__seek(${Number(t)})`);
    await js("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"); // let a busy page finish painting this frame
    await fontcheck();
    const f = path.join(outDir, `s-${t}.png`);
    fs.writeFileSync(f, (await win.webContents.capturePage()).toPNG());
    return f;
  };
  const files = [], auditing = process.argv.includes("--audit");
  const zero = auditing && !times.some((t) => Number(t) === 0) ? await shot(0) : null; // first, so seeks stay forward; not on the sheet
  for (const t of times) files.push(await shot(t));
  for (const f of missing) console.log(`FONT FALLBACK: "${f}" is not available, so that text uses a fallback font`);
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
  console.log("wrote " + path.join(outDir, "sheet.png") + ", left to right, top to bottom: " + times.map((t) => t + " s").join(", "));
  if (auditing) audit(files, times.map(Number), zero || files[0]);
  app.quit();
}).catch((e) => { console.error(e.message); app.exit(1); });
