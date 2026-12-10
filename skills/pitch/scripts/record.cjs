// Records a live interaction (clicks, typing, scrolling) as timed frames plus a manifest that blocks/footage.js and
// blocks/ui-stage.js play back frame-exact. One code path, the Chrome DevTools Protocol, for both modes:
// Usage: electron record.cjs --url <http://localhost:3000/> --actions actions.json --out <dir>
//        electron record.cjs --cdp-url http://127.0.0.1:9222 [--target <url part>] --actions actions.json --out <dir>
//        [--viewport 1440x900] [--dpr 2] [--fps 30 | --interval 33] [--format jpg|png] [--cursor] [--allow-remote]
// --url: opens the page in a fresh in-memory Electron window (no cookies, nothing left on disk).
// --cdp-url: attaches to a dev build that is already running with --remote-debugging-port (Electron, Chromium). It
//   only talks to that port: the user's own browser profile and Keychain are never opened. --target picks the page
//   whose URL contains that text (default: the first page). The viewport override is cleared again when done.
// Both modes force the viewport and the device scale factor (default 1440x900 at 2x: 2880x1800 frames), so a
// recording never comes out at the display's own scale. --url paints offscreen and keeps up with 30 fps at 2x;
// --cdp-url keeps 3 CDP screenshots in flight (PNG with optimizeForSpeed), so the app's encode, the transfer and the
// decode here overlap: a heavy canvas at 2880x1800 went from 3.2 to 7.6 fps captured, a light page keeps up with 30.
// Frames carry their real times, so playback stays exact. PNG on purpose: CDP's JPEG and screencast
// frames come out in the display's profile (P3 on a Mac) and lose the page's true sRGB colors.
// actions.json: { "allow": [], "allow_hosts": [], "actions": [
//   { "do": "goto", "url": "http://localhost:3000/" },
//   { "do": "waitForSelector", "selector": "#search", "timeout": 10000 },
//   { "do": "click", "selector": "#search", "ms": 700, "pre": 250, "post": 300, "label": "focus" },
//   { "do": "type", "text": "rate limits", "delay": 70 },
//   { "do": "key", "key": "Enter" },                       // also Tab, Escape, Backspace, Arrow*, "Meta+k", "Control+a"
//   { "do": "wait", "ms": 800 },
//   { "do": "hover", "selector": ".result", "ms": 600, "dwell": 400 },
//   { "do": "move", "to": [0.5, 0.4], "ms": 500 },           // a selector, or [x, y] fractions of the viewport
//   { "do": "scroll", "dy": 600, "ms": 900, "label": "results" } ] }
// The cursor glides on an eased path (ms, default 600). click: pre is the dwell before the press, post after it.
// A selector that matches nothing waits (timeout, default 5000 ms), then stops with its name.
// Writes into --out: f00001.jpg ... and manifest.json (plus manifest.js for scene pages, which can't fetch files):
//   { source: "cdp", width, height, dpr, fps, duration, audio: null, frames: [{ file, t }],
//     events: [{ type, t, x, y, selector, label }] }
// width and height are the viewport in CSS px (frames are width*dpr pixels); t is seconds from the first frame, the
// real time of each capture; event x, y are fractions of the viewport, exactly where the input was sent.
// footage.js draws its own crisp cursor and click ripple from the events; --cursor bakes a cursor into the frames too.
// Privacy, as capture.cjs: localhost and local files inside the project only (a remote host needs "allow_hosts" in
// actions.json AND --allow-remote); the page text and form values are scanned after every action with scan.json, and a
// match stops the recording, deletes its frames and names the pattern (never the value). "allow": ["email"] lets a
// checked demo value through.
require("./help.cjs")(__filename);
const { app, BrowserWindow, nativeImage, session } = require("electron");
const { spawn } = require("node:child_process");
const { once } = require("node:events");
const fs = require("node:fs");
const path = require("node:path");
const { fileURLToPath, pathToFileURL } = require("node:url");

const argv = process.argv.slice(2);
const opt = (name, d = null) => { const i = argv.indexOf(name); return i >= 0 && i + 1 < argv.length ? argv[i + 1] : d; };
const fail = (msg) => { console.error("record failed: " + msg); app.exit(1); };
const START = opt("--url"), CDP = opt("--cdp-url"), ACTIONS = opt("--actions"), OUT = opt("--out");
if (!ACTIONS || !OUT || !START === !CDP) {
  console.error("usage: electron record.cjs (--url <url> | --cdp-url <http://127.0.0.1:9222>) --actions actions.json --out <dir>");
  process.exit(2);
}
const spec = JSON.parse(fs.readFileSync(ACTIONS, "utf8"));
const steps = Array.isArray(spec) ? spec : spec.actions ?? [];
const [VW, VH] = opt("--viewport", "1440x900").split("x").map(Number);
const DPR = Number(opt("--dpr", 2));
const FPS = opt("--interval") ? 1000 / Number(opt("--interval")) : Number(opt("--fps", 30));
const FORMAT = opt("--format", "jpg") === "png" ? "png" : "jpg";
const BAKE = argv.includes("--cursor");
if (!(VW > 0 && VH > 0 && DPR > 0 && FPS > 0 && FPS <= 60)) { console.error("--viewport WxH, --dpr and --fps (up to 60) must be positive"); process.exit(2); }
const out = path.resolve(OUT);
const PW = Math.round(VW * DPR), PH = Math.round(VH * DPR);
const PATTERNS = JSON.parse(fs.readFileSync(path.join(__dirname, "scan.json"), "utf8")).patterns;
const sleep = (ms) => new Promise((r) => setTimeout(r, Math.max(0, ms)));
const ease = (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
const r5 = (v) => Math.round(v * 1e5) / 1e5;

// The same URL rules as capture.cjs.
const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]", "::1"]);
const inside = (root, p) => { const rel = path.relative(fs.realpathSync(root), fs.realpathSync(p)); return rel === "" || (!rel.startsWith("..") && !path.isAbsolute(rel)); };
function allowedUrl(u) {
  const url = new URL(u);
  if (url.protocol === "file:") { try { const f = fileURLToPath(url); return inside(process.cwd(), f) || inside(path.dirname(path.resolve(ACTIONS)), f); } catch { return false; } }
  if (url.protocol !== "http:" && url.protocol !== "https:") return false;
  return LOCAL_HOSTS.has(url.hostname) || (argv.includes("--allow-remote") && (spec.allow_hosts ?? []).includes(url.hostname));
}
const toUrl = (u) => (/^https?:|^file:/.test(u) ? u : pathToFileURL(path.resolve(path.dirname(path.resolve(ACTIONS)), u)).href);

// Runs in the page: the names of the scan.json patterns found in its visible text and form values.
const scanSource = `(() => {
  const P = ${JSON.stringify(PATTERNS)};
  const text = document.body.innerText + "\\n" + [...document.querySelectorAll("input, textarea")].map((e) => e.value).join("\\n");
  return Object.entries(P).filter(([, p]) => { const ci = p.startsWith("(?i)"); return new RegExp(ci ? p.slice(4) : p, ci ? "i" : "").test(text); }).map(([n]) => n);
})()`;
const cursorSource = `(() => { if (document.getElementById("__pitch_cursor")) return;
  const d = document.createElement("div"); d.id = "__pitch_cursor";
  d.style.cssText = "position:fixed;left:0;top:0;width:22px;height:28px;z-index:2147483647;pointer-events:none;transform-origin:2px 2px";
  d.innerHTML = '<svg width="22" height="28" viewBox="0 0 24 30"><path d="M2 2 L2 24 L8 18.5 L12.5 28 L16.5 26.2 L12 17 L20 17 Z" fill="#fff" stroke="#111" stroke-width="2" stroke-linejoin="round"/></svg>';
  document.documentElement.append(d); })()`;

// A CDP session on an Electron window (--url) or on a running app's debug port (--cdp-url).
async function local(win) {
  const d = win.webContents.debugger;
  d.attach("1.3");
  return { send: (m, p = {}) => d.sendCommand(m, p), close: () => d.detach() };
}
async function remote(base) {
  const host = new URL(base).hostname;
  if (!LOCAL_HOSTS.has(host)) throw new Error(`--cdp-url must be on this machine (localhost or 127.0.0.1), not ${host}`);
  const list = await (await fetch(new URL("/json/list", base))).json();
  const want = opt("--target");
  const page = list.find((t) => t.type === "page" && t.webSocketDebuggerUrl && (!want || t.url.includes(want)));
  if (!page) throw new Error(`no page${want ? ` whose URL contains "${want}"` : ""} at ${base}`);
  if (!LOCAL_HOSTS.has(new URL(page.webSocketDebuggerUrl).hostname)) throw new Error("the debug socket is not on this machine");
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error("could not open the debug socket")); });
  let id = 0;
  const waiting = new Map();
  ws.onmessage = (m) => {
    const j = JSON.parse(m.data);
    if (!waiting.has(j.id)) return;
    const { ok, no } = waiting.get(j.id);
    waiting.delete(j.id);
    j.error ? no(new Error(j.error.message)) : ok(j.result);
  };
  return { send: (method, params = {}) => new Promise((ok, no) => { waiting.set(++id, { ok, no }); ws.send(JSON.stringify({ id, method, params })); }), close: () => ws.close() };
}

const KEYS = { Enter: [13, "\r"], Tab: [9, ""], Escape: [27, ""], Backspace: [8, ""], Delete: [46, ""], Space: [32, " "], Home: [36, ""], End: [35, ""],
  PageUp: [33, ""], PageDown: [34, ""], ArrowLeft: [37, ""], ArrowUp: [38, ""], ArrowRight: [39, ""], ArrowDown: [40, ""] };
const MODS = { Alt: 1, Control: 2, Ctrl: 2, Meta: 4, Cmd: 4, Shift: 8 };

app.commandLine.appendSwitch("force-color-profile", "srgb"); // pixels match the page's hex colors, whatever the display's profile
app.on("window-all-closed", () => {});
app.whenReady().then(async () => {
  let win = null, cdp, painted = null;
  if (START) {
    if (!allowedUrl(toUrl(START))) return fail(`${START} is not local (list it in "allow_hosts" and pass --allow-remote, only if it is the user's own site)`);
    const ses = session.fromPartition(`pitch-rec-${process.pid}`); // no "persist:" prefix: in memory only
    // Offscreen rendering into CPU bitmaps: a window of VW*DPR device pixels at page zoom DPR lays out a VWxVH viewport
    // with devicePixelRatio DPR (exactly a 2x display) and paints up to 60 times a second, with no GPU readback per frame.
    win = new BrowserWindow({ width: PW, height: PH, useContentSize: true, show: false,
      webPreferences: { offscreen: true, zoomFactor: DPR, backgroundThrottling: false, session: ses, nodeIntegration: false, contextIsolation: true, sandbox: true } });
    win.webContents.setFrameRate(60);
    win.webContents.on("paint", (e, dirty, image) => { painted = image; });
    const guard = (e, to) => { if (!allowedUrl(to)) { e.preventDefault(); console.log(`blocked a navigation to ${to.split("?")[0]}`); } };
    win.webContents.on("will-navigate", guard);
    win.webContents.on("will-redirect", guard);
    await win.loadURL("about:blank"); // CDP commands hang on a window that has no page yet
    cdp = await local(win);
  } else cdp = await remote(CDP);
  const { send } = cdp;
  const ev = async (expr) => {
    const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text);
    return r.result.value;
  };
  if (!START) await send("Emulation.setDeviceMetricsOverride", { width: VW, height: VH, deviceScaleFactor: DPR, mobile: false });
  const settle = async () => {
    if (START) win.webContents.setZoomFactor(DPR);
    for (let i = 0; i < 300 && (await ev("document.readyState")) !== "complete"; i++) await sleep(50);
    await ev("document.fonts.ready.then(() => true)");
    if (BAKE) await ev(cursorSource);
  };
  const goto = async (u) => {
    const url = toUrl(u);
    if (!allowedUrl(url)) throw new Error(`${url.split("?")[0]} is not local`);
    await send("Page.navigate", { url });
    await sleep(100);
    await settle();
    const now = await ev("location.href");
    if (!allowedUrl(now)) throw new Error(`the page went on to ${now.split("?")[0]}, which is not local`);
  };
  if (START) await goto(START);
  else await settle();

  // Frames: one capture per 1/FPS slot, stamped with its real time. A slow capture skips slots rather than drifting.
  // The raw pixels go to an ffmpeg process that encodes while the next frame is captured. Raw bitmaps hold the page's
  // true sRGB values: CDP's screenshots are in the display's profile with an ICC tag ffmpeg ignores, and Electron's
  // toJPEG() converts too (#ff0000 came out #ea3323 on a P3 Mac), so a CDP PNG is decoded by Electron, ICC applied.
  fs.mkdirSync(out, { recursive: true });
  for (const f of fs.readdirSync(out)) if (/^f\d{5}\.(jpg|png)$|^manifest\.js(on)?$/.test(f)) fs.rmSync(path.join(out, f));
  const enc = spawn("ffmpeg", ["-loglevel", "error", "-y",
    "-f", "rawvideo", "-pix_fmt", "bgra", "-s", `${PW}x${PH}`, "-framerate", String(FPS), "-i", "-",
    ...(FORMAT === "png" ? [] : ["-pix_fmt", "yuvj444p", "-q:v", "2"]), "-fps_mode", "passthrough", path.join(out, `f%05d.${FORMAT}`)],
    { stdio: ["pipe", "inherit", "pipe"] });
  // ffmpeg probes a pipe that is still filling and says "Truncating packet"; the frames are whole, so only that line goes
  enc.stderr.on("data", (d) => { const s = String(d).replace(/^Truncating packet.*\n?/gm, ""); if (s.trim()) process.stderr.write(s); });
  const encoded = new Promise((ok, no) => enc.on("close", (c) => (c === 0 ? ok() : no(new Error(`ffmpeg exited with ${c} while encoding frames`)))));
  const grab = async () => {
    if (START) while (!painted) await sleep(10);
    let img = START ? painted : nativeImage.createFromBuffer(Buffer.from((await send("Page.captureScreenshot", { format: "png", optimizeForSpeed: true })).data, "base64"));
    const { width, height } = img.getSize();
    if (width !== PW || height !== PH) img = img.resize({ width: PW, height: PH, quality: "best" });
    return img.toBitmap();
  };
  const DEPTH = START ? 1 : 3; // screenshots in flight (attach mode); stamped when asked for, written in order
  const frames = [], events = [];
  const T0 = performance.now(), now = () => (performance.now() - T0) / 1000;
  let recording = true;
  const shoot = (async () => {
    const pending = [];
    const write = async ({ t, px }) => {
      if (!enc.stdin.write(await px)) await once(enc.stdin, "drain");
      frames.push({ file: `f${String(frames.length + 1).padStart(5, "0")}.${FORMAT}`, t: Math.round(t * 1000) / 1000 });
    };
    for (let k = 0; recording; ) {
      await sleep((k / FPS - now()) * 1000);
      if (!recording) break;
      pending.push({ t: now(), px: grab() });
      if (pending.length >= DEPTH) await write(pending.shift());
      k = Math.max(k + 1, Math.ceil(now() * FPS));
    }
    for (const p of pending) await write(p);
    enc.stdin.end();
    await encoded;
  })();

  let cur = null; // the cursor, in CSS px
  const mouse = (type, x, y, extra = {}) => send("Input.dispatchMouseEvent", { type, x, y, button: "none", ...extra });
  const place = async (x, y) => { cur = [x, y]; await mouse("mouseMoved", x, y); if (BAKE) await ev(`(() => { const c = document.getElementById("__pitch_cursor"); if (c) c.style.transform = "translate(${x - 2}px, ${y - 2}px)"; })()`); };
  const log = (type, a, extra = {}) => events.push({ type, t: Math.round(now() * 1000) / 1000, x: r5(cur[0] / VW), y: r5(cur[1] / VH), selector: a.selector ?? null, label: a.label ?? null, ...extra });
  const point = async (target, timeout = 5000) => {
    if (Array.isArray(target)) return [target[0] * VW, target[1] * VH];
    for (const end = Date.now() + timeout; ; await sleep(100)) {
      const p = await ev(`(() => { const el = document.querySelector(${JSON.stringify(target)}); if (!el) return null; el.scrollIntoView({ block: "nearest", inline: "nearest" });
        const r = el.getBoundingClientRect(); return r.width && r.height ? [r.left + r.width / 2, r.top + r.height / 2] : null; })()`);
      if (p) return p;
      if (Date.now() > end) throw new Error(`nothing visible matches "${target}"`);
    }
  };
  const glide = async (to, ms) => {
    if (!cur) { await place(VW / 2, VH / 2); log("move", {}); }
    const [x0, y0] = cur, n = Math.max(1, Math.round(ms / 16)), t0 = performance.now();
    for (let i = 1; i <= n; i++) {
      const p = ease(i / n);
      await place(x0 + (to[0] - x0) * p, y0 + (to[1] - y0) * p);
      await sleep(t0 + (ms * i) / n - performance.now());
    }
  };

  try {
    for (const a of steps) {
      const target = a.selector ?? a.to;
      switch (a.do) {
        case "goto": await goto(a.url); break;
        case "wait": await sleep(a.ms ?? 500); break;
        case "waitForSelector": await point(a.selector, a.timeout ?? 10000); break;
        case "move": case "hover":
          await glide(await point(target, a.timeout), a.ms ?? 600);
          log(a.do, a);
          await sleep(a.dwell ?? (a.do === "hover" ? 400 : 0));
          break;
        case "click": {
          if (target != null) await glide(await point(target, a.timeout), a.ms ?? 600);
          else if (!cur) await glide([VW / 2, VH / 2], 0);
          await sleep(a.pre ?? 250);
          log("click", a);
          await mouse("mousePressed", cur[0], cur[1], { button: "left", clickCount: 1 });
          await sleep(70);
          await mouse("mouseReleased", cur[0], cur[1], { button: "left", clickCount: 1 });
          await sleep(a.post ?? 350);
          break;
        }
        case "type": {
          if (a.selector) await ev(`document.querySelector(${JSON.stringify(a.selector)})?.focus()`);
          if (!cur) await place(VW / 2, VH / 2);
          log("type", a, { text: a.text });
          for (const ch of String(a.text ?? "")) {
            await send("Input.dispatchKeyEvent", { type: "keyDown", key: ch, text: ch, unmodifiedText: ch });
            await send("Input.dispatchKeyEvent", { type: "keyUp", key: ch });
            await sleep(a.delay ?? 70);
          }
          break;
        }
        case "key": {
          const parts = String(a.key).split("+"), name = parts.pop();
          const modifiers = parts.reduce((m, p) => m | (MODS[p] ?? 0), 0);
          const [code, text] = KEYS[name] ?? [name.toUpperCase().charCodeAt(0), name];
          const typed = modifiers & 6 ? "" : text; // Control / Meta shortcuts type nothing
          if (!cur) await place(VW / 2, VH / 2);
          log("key", a, { key: a.key });
          await send("Input.dispatchKeyEvent", { type: typed ? "keyDown" : "rawKeyDown", key: name, code: name.length === 1 ? "Key" + name.toUpperCase() : name, windowsVirtualKeyCode: code, modifiers, text: typed, unmodifiedText: typed });
          await send("Input.dispatchKeyEvent", { type: "keyUp", key: name, code: name.length === 1 ? "Key" + name.toUpperCase() : name, windowsVirtualKeyCode: code, modifiers });
          await sleep(a.post ?? 150);
          break;
        }
        case "scroll": {
          if (target != null) await glide(await point(target, a.timeout), a.ms ?? 400);
          else if (!cur) await place(VW / 2, VH / 2);
          const dy = a.dy ?? 400, ms = a.ms ?? 800, n = Math.max(1, Math.round(ms / 16)), t0 = performance.now();
          log("scroll", a, { dy });
          let sent = 0;
          for (let i = 1; i <= n; i++) {
            const step = Math.round(dy * ease(i / n)) - sent;
            sent += step;
            if (step) await mouse("mouseWheel", cur[0], cur[1], { deltaX: 0, deltaY: step * (START ? DPR : 1) }); // page zoom divides wheel deltas
            await sleep(t0 + (ms * i) / n - performance.now());
          }
          await sleep(a.post ?? 200);
          break;
        }
        default: throw new Error(`unknown action "${a.do}" (goto, wait, waitForSelector, move, hover, click, type, key, scroll)`);
      }
      const found = (await ev(scanSource)).filter((n) => !(spec.allow ?? []).includes(n));
      if (found.length) {
        recording = false;
        await shoot;
        for (const f of frames) fs.rmSync(path.join(out, f.file), { force: true });
        throw new Error(`the page shows something that looks like ${found.join(", ")}: recording deleted. Use demo data, or add "allow": [${found.map((f) => `"${f}"`).join(", ")}] once the user confirms it is fake.`);
      }
    }
  } finally {
    recording = false;
    await shoot;
    if (!START) {
      await send("Emulation.clearDeviceMetricsOverride").catch(() => {});
      if (BAKE) await ev(`document.getElementById("__pitch_cursor")?.remove()`).catch(() => {});
    }
    cdp.close();
  }
  const manifest = { source: "cdp", width: VW, height: VH, dpr: DPR, fps: Math.round(FPS * 1000) / 1000, duration: Math.round(now() * 1000) / 1000,
    audio: null, frames, events };
  fs.writeFileSync(path.join(out, "manifest.json"), JSON.stringify(manifest, null, 1));
  fs.writeFileSync(path.join(out, "manifest.js"), `(window.PITCH_FOOTAGE = window.PITCH_FOOTAGE || {})[${JSON.stringify(path.basename(out))}] = ${JSON.stringify(manifest)};\n`);
  console.log(`recorded ${frames.length} frames over ${manifest.duration.toFixed(2)} s (${(frames.length / manifest.duration).toFixed(1)} fps captured, ${VW * DPR}x${VH * DPR}), ${events.length} events: ${path.join(OUT, "manifest.json")}`);
  if (win) win.destroy();
  app.quit();
}).catch((e) => fail(e.message));
