// Renders a scene page to an mp4, frame by frame (smooth at any machine speed).
// Usage: electron render.cjs <page.html | http://localhost...> [--from S --to S]
//   --from/--to: a partial render to check timing (written as <out>-part.mp4).
// The page must define (template/scene.js does):
//   window.__render = { width, height, fps?, out, music?, audioFrom?, poster? }   out and music are relative to the page
//   window.__duration (s), window.__ready (Promise), window.__seek(t) (Promise that resolves once the frame is painted)
// Frames are piped straight into ffmpeg, never stored, so a 10 minute video needs no extra disk.
// With `poster`, frame 0 shows the frame at that time (feeds use frame 0 as the thumbnail) and <out>.jpg is written.
// Needs ffmpeg on PATH. No network.
const { app, BrowserWindow } = require("electron");
const { spawn } = require("node:child_process");
const { once } = require("node:events");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const argv = process.argv.slice(2);
const target = argv.find((a) => a.endsWith(".html") || a.startsWith("http"));
if (!target) { console.error("usage: electron render.cjs <page.html | url> [--from S --to S]"); process.exit(2); }
const opt = (name) => { const i = argv.indexOf(name); return i >= 0 ? Number(argv[i + 1]) : null; };
const url = target.startsWith("http") ? target : pathToFileURL(path.resolve(target)).href;
const base = target.startsWith("http") ? process.cwd() : path.dirname(path.resolve(target));
const SCALE = 2;
app.commandLine.appendSwitch("force-device-scale-factor", String(SCALE));

function ffmpegDone(ff) {
  return new Promise((ok, no) => ff.on("close", (code) => (code === 0 ? ok() : no(new Error(`ffmpeg exited with ${code}`)))));
}

app.whenReady().then(async () => {
  const win = new BrowserWindow({ width: 960, height: 540, useContentSize: true, show: false, paintWhenInitiallyHidden: true, webPreferences: { backgroundThrottling: false } });
  const watch = (w) => w.webContents.on("console-message", (e) => { if (e.level === "error") console.log("PAGE ERROR:", e.message); });
  watch(win);
  await win.loadURL(url);
  const js = (s) => win.webContents.executeJavaScript(s);
  const timeout = new Promise((_, no) => setTimeout(() => no(new Error("page not ready after 60 s")), 60000));
  await Promise.race([js("window.__ready"), timeout]);
  const cfg = { fps: 30, audioFrom: 0, ...(await js("window.__render")) };
  win.setContentSize(Math.round(cfg.width / SCALE), Math.round(cfg.height / SCALE));
  await new Promise((r) => setTimeout(r, 600));
  const dur = await js("window.__duration");
  const from = opt("--from") ?? 0, to = Math.min(opt("--to") ?? dur, dur);
  const partial = from > 0 || opt("--to") != null;
  const n = Math.round((to - from) * cfg.fps);
  const out = path.resolve(base, partial ? cfg.out.replace(/\.mp4$/, "") + "-part.mp4" : cfg.out);
  fs.mkdirSync(path.dirname(out), { recursive: true });

  const shot = async (t) => { await js(`window.__seek(${t})`); return (await win.webContents.capturePage()).toPNG(); };
  let poster = null;
  if (cfg.poster != null && !partial) {
    // The poster comes from a second, fresh copy of the page, so the main render only ever seeks forward.
    // (Seeking back after a later frame can leave fromTo/to tweens on the same property in a wrong state.)
    const pw = new BrowserWindow({ width: Math.round(cfg.width / SCALE), height: Math.round(cfg.height / SCALE), useContentSize: true, show: false, paintWhenInitiallyHidden: true, webPreferences: { backgroundThrottling: false } });
    watch(pw);
    await pw.loadURL(url);
    await pw.webContents.executeJavaScript("window.__ready");
    await new Promise((r) => setTimeout(r, 600));
    await pw.webContents.executeJavaScript(`window.__seek(${cfg.poster})`);
    poster = (await pw.webContents.capturePage()).toPNG();
    pw.destroy();
    const jpg = spawn("ffmpeg", ["-loglevel", "error", "-y", "-f", "image2pipe", "-c:v", "png", "-i", "-", "-vf", `scale=${cfg.width}:${cfg.height}`, "-q:v", "3", out.replace(/\.mp4$/, ".jpg")]);
    jpg.stdin.end(poster);
    await ffmpegDone(jpg);
  }

  const music = cfg.music ? path.resolve(base, cfg.music) : null;
  const audio = music && fs.existsSync(music)
    ? ["-ss", String((cfg.audioFrom || 0) + from), "-i", music, "-map", "0:v", "-map", "1:a",
       "-af", `afade=t=out:st=${Math.max(0, n / cfg.fps - 1.5).toFixed(3)}:d=1.5`, "-c:a", "aac", "-b:a", "192k", "-shortest"]
    : [];
  const ff = spawn("ffmpeg", ["-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", String(cfg.fps), "-c:v", "png", "-i", "-", ...audio,
    "-vf", `scale=${cfg.width}:${cfg.height}:flags=lanczos,format=yuv420p`, "-c:v", "libx264", "-preset", "slow", "-crf", "20",
    "-movflags", "+faststart", out], { stdio: ["pipe", "inherit", "inherit"] });
  const done = ffmpegDone(ff);
  console.log(`rendering ${n} frames (${(n / cfg.fps).toFixed(1)} s of video), roughly ${Math.max(1, Math.round(n * 0.05))} s at 0.05 s a frame`);
  const started = Date.now();
  for (let i = 0; i < n; i++) {
    const png = i === 0 && poster ? poster : await shot(from + i / cfg.fps);
    if (!ff.stdin.write(png)) await once(ff.stdin, "drain");
    if (i % 150 === 0 && i > 0) {
      const left = ((Date.now() - started) / i) * (n - i) / 1000;
      console.log(`frame ${i} of ${n}, about ${left < 90 ? Math.round(left) + " s" : Math.round(left / 60) + " min"} left`);
    }
  }
  ff.stdin.end();
  await done;
  console.log(`wrote ${out} (${n} frames, ${(n / cfg.fps).toFixed(2)} s)`);
  app.quit();
}).catch((e) => { console.error("render failed: " + e.message); app.exit(1); });
