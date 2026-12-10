// Renders a scene page to an mp4, frame by frame (smooth at any machine speed).
// Usage: electron render.cjs <page.html | http://localhost...> [--from S --to S] [--still S --out file.jpg|png] [--audio-only] [--preview]
//   --preview: a fast draft (<out>-preview.mp4) at two thirds size (1280x720 for 1080p), 15 fps, ultrafast encode, no
//   poster: watch motion, pacing and transitions in seconds before committing to the full render. Combines with --from/--to.
//   --from/--to: a partial render to check timing (written as <out>-part.mp4).
//   --audio-only: keep the picture of the existing <out> (copied, not re-encoded) and rebuild only its audio from the
//   page's current music and sfx: for "swap the song" edits, in seconds instead of a full render.
//   --still: one frame at time S as an image (thumbnails, social cards), plus <file>-small.png at YouTube's
//   small thumbnail size (168 px wide) to check it still reads.
// The page must define (template/scene.js does):
//   window.__render = { width, height, fps?, out, music?, audioFrom?, poster?, sfx?, genre? }   out and music are relative to the page
//   sfx: [{ name, t, gain }]: a sound from $SK/assets/sfx/<name>.ogg (or a path relative to the page) at time t,
//   mixed over the music (template scene.js fills it with sfx(name, at, gain)). genre: the music's genre; on a sparse
//   bed (config.json audio.sparse_genres: noir-minimal, calm, ambient-pulse) the foley transients (audio.foley: paper
//   slides, scan sweeps, whooshes, tactile clicks) go audio.sparse_foley_db (-5 dB) quieter, so they stay tactile
//   instead of hissy; dense genres (kinetic, cinematic-pulse) keep their full punch.
//   window.__duration (s), window.__ready (Promise), window.__seek(t) (Promise that resolves once the frame is painted)
// Frames are piped straight into ffmpeg, never stored, so a 10 minute video needs no extra disk.
// With `poster`, frame 0 shows the frame at that time (feeds use frame 0 as the thumbnail) and <out>.jpg is written.
// AAC can overshoot the limiter on loud or sharp sounds, so the encoded file's true peak is measured and, if it is
// over -1 dB, the audio is encoded again with a lower ceiling (the picture is copied). With music, a result outside
// -16 to -12 LUFS is brought to -14 the same way.
// Fonts: frame 0 waits for document.fonts.ready; any font a text element names first but the page can't use prints a
// FONT FALLBACK line (the render goes on, but the stills gate treats it as a failure).
// The page must scale its stage into the window (the template's #fit wrapper; thumbnails and social cards too):
// render.cjs opens it at half size and stops with NOT FITTED when a stage-sized box is not scaled.
// SLOW RENDER lines name a full-frame CSS blur or SVG feTurbulence noise (perfcheck.cjs): they slow every frame and
// blur-fades look mushy; use clip-path, opacity, transform and a pre-baked grain image instead.
// Needs ffmpeg on PATH. No network: http pages must be on localhost.
require("./help.cjs")(__filename);
const { app, BrowserWindow } = require("electron");
const { spawn, spawnSync } = require("node:child_process");
const { once } = require("node:events");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const FONTCHECK = require("./fontcheck.cjs");
const FITCHECK = require("./fitcheck.cjs");
const PERFCHECK = require("./perfcheck.cjs");
const PREVIEW = require("./preview.cjs");
const srgbPNG = require("./srgb.cjs");
const AUDIO = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "config.json"), "utf8")).audio;

const argv = process.argv.slice(2);
const target = argv.find((a) => a.endsWith(".html") || a.startsWith("http"));
if (!target) { console.error("usage: electron render.cjs <page.html | url> [--from S --to S]"); process.exit(2); }
const opt = (name) => { const i = argv.indexOf(name); return i >= 0 ? Number(argv[i + 1]) : null; };
const url = target.startsWith("http") ? target : pathToFileURL(path.resolve(target)).href;
if (/^https?:/.test(url) && !["localhost", "127.0.0.1", "[::1]"].includes(new URL(url).hostname)) { console.error("only localhost pages can be loaded, not " + new URL(url).hostname); process.exit(2); }
const base = target.startsWith("http") ? process.cwd() : path.dirname(path.resolve(target));
const SCALE = 2; // the window is half the stage in CSS pixels; captured at 2x that is full size
const preview = argv.includes("--preview");
app.commandLine.appendSwitch("force-device-scale-factor", String(preview ? PREVIEW.scale : SCALE));
app.commandLine.appendSwitch("force-color-profile", "srgb"); // pixels match the page's hex colors, whatever the display's profile

function ffmpegDone(ff) {
  return new Promise((ok, no) => ff.on("close", (code) => (code === 0 ? ok() : no(new Error(`ffmpeg exited with ${code}`)))));
}

// Integrated LUFS and true peak (dBFS) of a file's audio; null when there is nothing to measure (silence reads -inf).
function levels(file) {
  const r = spawnSync("ffmpeg", ["-hide_banner", "-nostats", "-i", file, "-vn", "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"], { encoding: "utf8" });
  const last = (re) => { const m = [...(r.stderr || "").matchAll(re)].pop(); return m ? Number(m[1]) : null; };
  return { lufs: last(/I:\s+(-?[\d.]+) LUFS/g), peak: last(/Peak:\s+(-?[\d.]+) dBFS/g) };
}

app.whenReady().then(async () => {
  const win = new BrowserWindow({ width: 960, height: 540, useContentSize: true, show: false, paintWhenInitiallyHidden: true, webPreferences: { backgroundThrottling: false, nodeIntegration: false, contextIsolation: true, sandbox: true } });
  const watch = (w) => w.webContents.on("console-message", (e) => { if (e.level === "error") console.log("PAGE ERROR:", e.message); });
  watch(win);
  await win.loadURL(url);
  const js = (s) => win.webContents.executeJavaScript(s);
  const timeout = new Promise((_, no) => setTimeout(() => no(new Error("page not ready after 60 s")), 60000));
  await Promise.race([js("window.__ready"), timeout]);
  await js("document.fonts.ready.then(() => true)");
  const missing = new Set(); // sampled through the video: text often only exists once its scene is seeked
  const fontcheck = async () => {
    for (const f of await js(FONTCHECK)) if (!missing.has(f)) { missing.add(f); console.log(`FONT FALLBACK: "${f}" is not available, so that text uses a fallback font. Ship the font file next to the page (@font-face) or change the stack.`); }
    for (const p of await js(PERFCHECK)) if (!missing.has(p)) { missing.add(p); console.log(`SLOW RENDER: ${p}`); }
  };
  const cfg = { fps: 30, audioFrom: 0, ...(await js("window.__render")) };
  win.setContentSize(Math.round(cfg.width / SCALE), Math.round(cfg.height / SCALE));
  await new Promise((r) => setTimeout(r, 600));
  const unfit = await js(FITCHECK); // a stage laid out at full size would render zoomed in on its top-left corner
  if (unfit) { console.error("NOT FITTED: " + unfit); app.exit(1); return; }
  const pv = preview ? PREVIEW.plan(cfg) : null;
  if (pv) Object.assign(cfg, { fps: pv.fps, width: pv.width, height: pv.height });
  const dur = await js("window.__duration");
  const from = opt("--from") ?? 0, to = Math.min(opt("--to") ?? dur, dur);
  const partial = from > 0 || opt("--to") != null;
  const audioOnly = argv.includes("--audio-only");
  const n = Math.round((to - from) * cfg.fps);
  const full = pv ? pv.out : cfg.out;
  const out = path.resolve(base, partial ? full.replace(/\.mp4$/, "") + "-part.mp4" : full);
  fs.mkdirSync(path.dirname(out), { recursive: true });

  // After the page's own seek, wait two more frames: a page doing real work each frame (canvas grain, particles,
  // reactive moves) can otherwise hand back the previous frame, shifting the whole video by one.
  const settle = () => js("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))");
  const shot = async (t, check = false) => { await js(`window.__seek(${t})`); await settle(); if (check) await fontcheck(); return srgbPNG(await win.webContents.capturePage()); };
  if (opt("--still") != null) {
    const i = argv.indexOf("--out");
    const file = path.resolve(i >= 0 ? argv[i + 1] : path.resolve(base, cfg.out.replace(/\.mp4$/, "-still.png")));
    fs.mkdirSync(path.dirname(file), { recursive: true });
    const png = await shot(opt("--still"), true);
    for (const [dst, vf] of [[file, `scale=${cfg.width}:${cfg.height}:flags=lanczos`], [file.replace(/\.(jpg|jpeg|png)$/i, "") + "-small.png", "scale=168:-2:flags=lanczos"]]) {
      const ff = spawn("ffmpeg", ["-loglevel", "error", "-y", "-f", "image2pipe", "-c:v", "png", "-i", "-", "-vf", vf, ...(/\.jpe?g$/i.test(dst) ? ["-q:v", "2"] : []), dst]);
      ff.stdin.end(png);
      await ffmpegDone(ff);
    }
    console.log(`wrote ${file} (${cfg.width}x${cfg.height}) and its 168 px preview`);
    app.quit();
    return;
  }
  let poster = null;
  if (cfg.poster != null && !partial && !audioOnly && !pv) {
    // The poster comes from a second, fresh copy of the page, so the main render only ever seeks forward.
    // (Seeking back after a later frame can leave fromTo/to tweens on the same property in a wrong state.)
    const pw = new BrowserWindow({ width: Math.round(cfg.width / SCALE), height: Math.round(cfg.height / SCALE), useContentSize: true, show: false, paintWhenInitiallyHidden: true, webPreferences: { backgroundThrottling: false, nodeIntegration: false, contextIsolation: true, sandbox: true } });
    watch(pw);
    await pw.loadURL(url);
    await pw.webContents.executeJavaScript("window.__ready");
    await new Promise((r) => setTimeout(r, 600));
    await pw.webContents.executeJavaScript(`window.__seek(${cfg.poster})`);
    await pw.webContents.executeJavaScript("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))");
    poster = srgbPNG(await pw.webContents.capturePage());
    pw.destroy();
    const jpg = spawn("ffmpeg", ["-loglevel", "error", "-y", "-f", "image2pipe", "-c:v", "png", "-i", "-", "-vf", `scale=${cfg.width}:${cfg.height}`, "-q:v", "3", out.replace(/\.mp4$/, ".jpg")]);
    jpg.stdin.end(poster);
    await ffmpegDone(jpg);
  }

  // Audio: the music (from audioFrom) plus each sound effect at its time, mixed, faded out at the end.
  const len = n / cfg.fps;
  const music = cfg.music ? path.resolve(base, cfg.music) : null;
  const ins = [], chains = [];
  if (music && fs.existsSync(music)) {
    ins.push("-ss", String((cfg.audioFrom || 0) + from), "-i", music);
    chains.push("[1:a]aresample=48000,aformat=channel_layouts=stereo[m0]");
  }
  const sfxDir = path.join(__dirname, "..", "assets", "sfx");
  const sparse = AUDIO.sparse_genres.includes(cfg.genre);
  if (sparse && (cfg.sfx || []).some((s) => AUDIO.foley.includes(s.name))) console.log(`sparse bed (${cfg.genre}): foley sound effects ${AUDIO.sparse_foley_db} dB`);
  for (const s of cfg.sfx || []) {
    const at = s.t - from;
    if (at < 0 || at >= len) continue;
    const file = fs.existsSync(path.join(sfxDir, `${s.name}.ogg`)) ? path.join(sfxDir, `${s.name}.ogg`) : path.resolve(base, s.name);
    if (!fs.existsSync(file)) { console.log(`sound effect not found: ${s.name}`); continue; }
    const k = ins.filter((x) => x === "-i").length + 1;
    ins.push("-i", file);
    const ms = Math.round(at * 1000);
    chains.push(`[${k}:a]aresample=48000,aformat=channel_layouts=stereo,volume=${((s.gain ?? 0.8) * (sparse && AUDIO.foley.includes(s.name) ? 10 ** (AUDIO.sparse_foley_db / 20) : 1)).toFixed(4)},adelay=${ms}|${ms}[m${chains.length}]`);
  }
  // Input 0 is the picture; the sounds are inputs 1 and up.
  const audio = (gain = 0, limit = 0.89) => chains.length
    ? [...ins, "-filter_complex", chains.join(";") + ";" + chains.map((_, i) => `[m${i}]`).join("") +
        `amix=inputs=${chains.length}:normalize=0:duration=longest,apad,atrim=0:${len.toFixed(3)},` +
        `afade=t=out:st=${Math.max(0, len - 1.5).toFixed(3)}:d=1.5,volume=${gain.toFixed(2)}dB,alimiter=limit=${limit.toFixed(4)}:level=0,aresample=48000[aout]`,
       "-map", "0:v", "-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    : [];
  if (audioOnly) {
    if (!fs.existsSync(out)) throw new Error(`--audio-only needs an existing render at ${out}`);
    if (!chains.length) throw new Error("--audio-only: the page has no music and no sound effects");
    const tmp = out.replace(/\.mp4$/, "") + "-audio.mp4";
    await ffmpegDone(spawn("ffmpeg", ["-loglevel", "error", "-y", "-i", out, ...audio(), "-c:v", "copy", "-movflags", "+faststart", tmp], { stdio: ["ignore", "inherit", "inherit"] }));
    fs.renameSync(tmp, out);
  }
  const ff = audioOnly ? null : spawn("ffmpeg", ["-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", String(cfg.fps), "-c:v", "png", "-i", "-", ...audio(),
    "-vf", `scale=${cfg.width}:${cfg.height}:flags=lanczos,format=yuv420p`, "-c:v", "libx264", ...(pv ? pv.x264 : ["-preset", "slow", "-crf", "20"]),
    "-movflags", "+faststart", out], { stdio: ["pipe", "inherit", "inherit"] });
  const done = audioOnly ? null : ffmpegDone(ff);
  if (!audioOnly) console.log(`rendering ${n} frames (${(n / cfg.fps).toFixed(1)} s of video), roughly ${Math.max(1, Math.round(n * 0.12))} s at 0.12 s a frame`);
  const started = Date.now();
  for (let i = 0; i < (audioOnly ? 0 : n); i++) {
    const png = i === 0 && poster ? poster : await shot(from + i / cfg.fps, i % 30 === 1);
    if (!ff.stdin.write(png)) await once(ff.stdin, "drain");
    if (i % 150 === 0 && i > 0) {
      const left = ((Date.now() - started) / i) * (n - i) / 1000;
      console.log(`frame ${i} of ${n}, about ${left < 90 ? Math.round(left) + " s" : Math.round(left / 60) + " min"} left`);
    }
  }
  if (!audioOnly) { ff.stdin.end(); await done; }
  const hasMusic = music && fs.existsSync(music);
  for (let pass = 0, gain = 0, limit = 0.89; chains.length; pass++) {
    const { lufs, peak } = levels(out);
    const loud = hasMusic && lufs !== null && lufs > -50 && (lufs < -16 || lufs > -12); // a near-silent bed is left alone
    const clips = peak !== null && peak > -1;
    if (!loud && !clips) break;
    if (pass === 4) { console.log(`WARNING: audio is still at ${lufs} LUFS, true peak ${peak} dBFS: turn the music or sound effects down, or pick another track`); break; }
    if (loud) gain += -14 - lufs;
    if (clips) limit = Math.max(0.0625, limit * 10 ** (-(peak + 1.2) / 20));
    console.log(`encoded audio at ${lufs} LUFS, true peak ${peak} dBFS: re-encoding (gain ${gain.toFixed(1)} dB, ceiling ${limit.toFixed(2)})`);
    const tmp = out.replace(/\.mp4$/, "") + "-peak.mp4";
    await ffmpegDone(spawn("ffmpeg", ["-loglevel", "error", "-y", "-i", out, ...audio(gain, limit), "-c:v", "copy", "-movflags", "+faststart", tmp], { stdio: ["ignore", "inherit", "inherit"] }));
    fs.renameSync(tmp, out);
  }
  console.log(audioOnly ? `wrote ${out} (new audio, picture copied)` : `wrote ${out} (${n} frames, ${(n / cfg.fps).toFixed(2)} s)`);
  app.quit();
}).catch((e) => { console.error("render failed: " + e.message); app.exit(1); });
