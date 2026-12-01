// Stills of a scene page at given times plus one contact sheet, for checking before a render.
// Usage: electron stills.cjs <page.html | url> <out dir> t1 t2 ...   (up to 10 times per sheet row of 5)
// Vertical pages get the Shorts/Reels safe band drawn on the sheet: cyan = where text must stay
// (y 13% to 80%), magenta = the right-hand button column in the lower half (keep text out).
// Writes <out>/s-<t>.png and <out>/sheet.png. Needs ffmpeg. No network: http pages must be on localhost.
const { app, BrowserWindow } = require("electron");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const [target, outDir, ...times] = process.argv.slice(2).filter((a) => !a.startsWith("--") && !a.endsWith(".cjs") && a !== ".");
times.sort((x, y) => x - y); // seek forward only, like the render, whatever order the times were given in
const url = target.startsWith("http") ? target : pathToFileURL(path.resolve(target)).href;
if (/^https?:/.test(url) && !["localhost", "127.0.0.1", "[::1]"].includes(new URL(url).hostname)) { console.error("only localhost pages can be loaded, not " + new URL(url).hostname); process.exit(2); }
fs.mkdirSync(outDir, { recursive: true });
app.commandLine.appendSwitch("force-device-scale-factor", "2");
app.on("window-all-closed", () => {});
app.whenReady().then(async () => {
  const win = new BrowserWindow({ width: 960, height: 540, useContentSize: true, show: false, paintWhenInitiallyHidden: true, webPreferences: { backgroundThrottling: false, nodeIntegration: false, contextIsolation: true, sandbox: true } });
  win.webContents.on("console-message", (e) => { if (e.level === "error") console.log("PAGE ERROR:", e.message); });
  await win.loadURL(url);
  const js = (s) => win.webContents.executeJavaScript(s);
  await js("window.__ready");
  const { width: W, height: H } = await js("window.__render");
  win.setContentSize(W / 2, H / 2);
  await new Promise((r) => setTimeout(r, 600));
  console.log("duration", await js("window.__duration"));
  const files = [];
  for (const t of times) {
    await js(`window.__seek(${Number(t)})`);
    await js("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"); // let a busy page finish painting this frame
    const f = path.join(outDir, `s-${t}.png`);
    fs.writeFileSync(f, (await win.webContents.capturePage()).toPNG());
    files.push(f);
  }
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
    "-filter_complex", [...chains, ...blanks, `${all}xstack=inputs=${cols * rows}:grid=${cols}x${rows}`].join(";"),
    "-frames:v", "1", path.join(outDir, "sheet.png")]);
  console.log("wrote " + path.join(outDir, "sheet.png") + ", left to right, top to bottom: " + times.map((t) => t + " s").join(", "));
  app.quit();
}).catch((e) => { console.error(e.message); app.exit(1); });
