// Screenshots of the user's running app (local dev server or a local HTML file), at 2x.
// Usage: electron capture.cjs <shots.json> [--allow-remote] [--selector CSS [--pad PX]]
//        [--highlight CSS] [--strike CSS] [--underline CSS] [--accent #hex]
// shots.json: { "width": 1440, "height": 900, "shots": [
//   { "url": "http://localhost:3000/", "out": "shots/home.png", "wait": 1500 },
//   { "url": "http://localhost:3000/", "out": "shots/after-search.png",
//     "steps": ["document.querySelector('input').value = 'demo'", "document.querySelector('form button').click()"],
//     "wait": 2000, "full": false, "allow": [], "read": {"score": "document.querySelector('.score').textContent"} } ] }
// Each step is JavaScript run in the page in order (300 ms apart); "wait" is ms before the capture (default 1500,
// raise it for pages that fade things in). "read" saves values from the page (after the steps) into
// captures.json next to shots.json, so facts shown in the video can be checked against the real page.
// Every shot runs in a fresh in-memory browser session: no cookies or localStorage carry over between shots,
// and nothing is left on disk afterwards (use steps to set up any state a shot needs).
// "full": true captures the whole scrolled page. Paths are relative to shots.json.
// Component shots: "selector": "#pricing .card" scrolls that element into view and captures exactly its box plus
// "pad" px (default 24) on every side, growing the window when it is taller or wider, so a card or heading is never
// cut in half or left floating in empty page. A selector that matches nothing skips the shot.
// Marks on the live page, drawn before the capture (instead of lines placed over a flat PNG later):
// "highlight", "strike", "underline": a selector (or a list of them) for a marker highlight, a strikethrough or an
// underline in "accent" (default #ff5a1f). A mark that matches nothing skips the shot.
// The command line flags of the same names apply to every shot that doesn't set its own; repeat a mark flag or use a
// selector list ("a, b") for several elements.
// Privacy:
// - Only localhost and local files. A remote http(s) host is captured only when shots.json lists it in "allow_hosts"
//   (the user's own staging site) AND the command line has --allow-remote.
// - file:// pages must be inside the current folder (the project) or the shots.json folder.
// - Everything written (shots, captures.json) must stay inside the shots.json folder, symlinks and .. included.
// - Before each capture the page text and form values are scanned with scan.json (keys, tokens, emails, phones).
//   A match skips that shot and names the pattern (never the value). "allow": ["email"] lets a checked demo value through.
require("./help.cjs")(__filename);
const { app, BrowserWindow, session } = require("electron");
const fs = require("node:fs");
const path = require("node:path");
const { fileURLToPath, pathToFileURL } = require("node:url");
const srgbPNG = require("./srgb.cjs");

const spec = path.resolve(process.argv.slice(2).find((a) => a.endsWith(".json")));
const cfg = JSON.parse(fs.readFileSync(spec, "utf8"));
const dir = path.dirname(spec);
const PATTERNS = JSON.parse(fs.readFileSync(path.join(__dirname, "scan.json"), "utf8")).patterns;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

const ALLOW_REMOTE = process.argv.includes("--allow-remote");
// Command line defaults for every shot. A repeated mark flag adds to the list.
const flag = (name) => process.argv.flatMap((a, i) => (a === name && i + 1 < process.argv.length ? [process.argv[i + 1]] : []));
const DEFAULTS = Object.fromEntries([["selector", flag("--selector")[0]], ["pad", flag("--pad")[0]], ["accent", flag("--accent")[0]],
  ...["highlight", "strike", "underline"].map((k) => [k, flag("--" + k)])].filter(([, v]) => v != null && v.length !== 0));
const list = (v) => (v == null ? [] : [].concat(v).filter(Boolean));
// Runs in the page: draws the marks on real elements. Returns the selectors that matched nothing.
const markSource = (marks, accent) => `(() => {
  const st = document.createElement("style");
  st.textContent = \`
    .pitch-mark-highlight { background-color: ${accent}59 !important; box-shadow: 0 0 0 .14em ${accent}59 !important; border-radius: .12em;
      -webkit-box-decoration-break: clone; box-decoration-break: clone; }
    .pitch-mark-strike { text-decoration: line-through ${accent} .12em !important; }
    .pitch-mark-underline { text-decoration: underline ${accent} .12em !important; text-underline-offset: .18em !important; }\`;
  document.head.append(st);
  const missing = [];
  for (const [kind, sels] of Object.entries(${JSON.stringify(marks)})) for (const sel of sels) {
    const els = document.querySelectorAll(sel);
    if (!els.length) missing.push("--" + kind + " " + sel);
    els.forEach((el) => el.classList.add("pitch-mark-" + kind));
  }
  return missing;
})()`;
const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]", "::1"]);

// Real path of p, or of its nearest existing parent plus the missing rest. A symlink that points nowhere is refused.
function realish(p) {
  const rest = [];
  for (let cur = path.resolve(p); ; cur = path.dirname(cur)) {
    try { return path.join(fs.realpathSync(cur), ...rest); } catch (e) {
      if (fs.lstatSync(cur, { throwIfNoEntry: false })?.isSymbolicLink()) throw new Error(`${cur} is a dangling symlink`);
      if (path.dirname(cur) === cur) throw e;
      rest.unshift(path.basename(cur));
    }
  }
}
function inside(root, p) {
  const rel = path.relative(realish(root), realish(p));
  return rel === "" || (!rel.startsWith("..") && !path.isAbsolute(rel));
}

function allowedUrl(u) {
  const url = new URL(u);
  if (url.protocol === "file:") return inside(process.cwd(), fileURLToPath(url)) || inside(dir, fileURLToPath(url));
  if (url.protocol !== "http:" && url.protocol !== "https:") return false;
  if (LOCAL_HOSTS.has(url.hostname)) return true;
  return ALLOW_REMOTE && (cfg.allow_hosts ?? []).includes(url.hostname);
}

// Runs in the page: returns the names of patterns found in visible text and form values.
const scanSource = `(() => {
  const P = ${JSON.stringify(PATTERNS)};
  const text = document.body.innerText + "\\n" + [...document.querySelectorAll("input, textarea")].map((e) => e.value).join("\\n");
  return Object.entries(P).filter(([, p]) => {
    const ci = p.startsWith("(?i)");
    return new RegExp(ci ? p.slice(4) : p, ci ? "i" : "").test(text);
  }).map(([name]) => name);
})()`;

app.commandLine.appendSwitch("force-device-scale-factor", "2");
app.commandLine.appendSwitch("force-color-profile", "srgb"); // pixels match the page's hex colors, whatever the display's profile
app.on("window-all-closed", () => {});
app.whenReady().then(async () => {
  let blocked = 0;
  const results = {};
  for (const [i, s] of cfg.shots.entries()) {
    const url = /^https?:|^file:/.test(s.url) ? s.url : pathToFileURL(path.resolve(dir, s.url)).href;
    if (!allowedUrl(url)) { console.log(`skipped ${s.out}: ${url.startsWith("file:") ? "that file is outside the project" : new URL(url).hostname + " is not local (list it in \"allow_hosts\" and pass --allow-remote, only if it is the user's own site)"}`); blocked++; continue; }
    const out = path.resolve(dir, s.out);
    if (!inside(dir, out)) { console.log(`skipped ${s.out}: the output path is outside ${path.basename(dir)}/`); blocked++; continue; }
    const ses = session.fromPartition(`pitch-${process.pid}-${i}`); // no "persist:" prefix: in memory only
    const win = new BrowserWindow({ width: s.width ?? cfg.width ?? 1440, height: s.height ?? cfg.height ?? 900, useContentSize: true, show: false, paintWhenInitiallyHidden: true, webPreferences: { backgroundThrottling: false, session: ses, nodeIntegration: false, contextIsolation: true, sandbox: true } });
    // A page may not send the window anywhere the URL rules above would have refused (redirects included).
    const guard = (e, to) => { if (!allowedUrl(to)) { e.preventDefault(); console.log(`blocked a navigation to ${to.split("?")[0]}`); } };
    win.webContents.on("will-navigate", guard);
    win.webContents.on("will-redirect", guard);
    await win.loadURL(url);
    const js = (code) => win.webContents.executeJavaScript(code);
    await js("document.fonts.ready.then(() => true)");
    for (const step of s.steps ?? []) { await js(step); await wait(300); }
    await wait(s.wait ?? 1500);
    if (s.read) {
      results[s.out] = {};
      for (const [name, expr] of Object.entries(s.read)) results[s.out][name] = await js(`(() => { try { return String(${expr}); } catch (e) { return "error: " + e.message; } })()`);
    }
    const found = (await js(scanSource)).filter((name) => !(s.allow ?? []).includes(name));
    if (found.length) {
      console.log(`skipped ${s.out}: the page shows something that looks like ${found.join(", ")}. Use demo data, or add "allow": [${found.map((f) => `"${f}"`).join(", ")}] once the user confirms it is fake.`);
      blocked++;
      win.destroy();
      continue;
    }
    const marks = Object.fromEntries(["highlight", "strike", "underline"].map((k) => [k, list(s[k] ?? DEFAULTS[k])]));
    if (Object.values(marks).some((m) => m.length)) {
      const accent = s.accent ?? DEFAULTS.accent ?? "#ff5a1f";
      if (!/^#[0-9a-f]{6}$/i.test(accent)) { console.log(`skipped ${s.out}: accent must be a #rrggbb color, not ${accent}`); blocked++; win.destroy(); continue; }
      const missing = await js(markSource(marks, accent));
      if (missing.length) { console.log(`skipped ${s.out}: nothing matches ${missing.join(", ")}`); blocked++; win.destroy(); continue; }
    }
    let clip;
    const selector = s.selector ?? DEFAULTS.selector;
    if (selector) {
      const pad = Math.max(0, Number(s.pad ?? DEFAULTS.pad ?? 24));
      const box = () => js(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return null;
        const r = el.getBoundingClientRect(); return { x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height, vw: innerWidth, vh: innerHeight }; })()`);
      let b = await box();
      if (!b || !b.w || !b.h) { console.log(`skipped ${s.out}: nothing visible matches "${selector}"`); blocked++; win.destroy(); continue; }
      if (b.w + 2 * pad > b.vw || b.h + 2 * pad > b.vh) { // grow the window so the whole component fits
        win.setContentSize(Math.min(Math.max(b.vw, Math.ceil(b.w + 2 * pad)), 8000), Math.min(Math.max(b.vh, Math.ceil(b.h + 2 * pad)), 8000));
        await wait(500);
        b = await box();
      }
      await js(`scrollTo(${b.x - pad}, ${b.y - pad})`);
      await wait(300);
      const v = await js(`(() => { const r = document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom, innerWidth, innerHeight]; })()`);
      const x = Math.max(0, Math.floor(v[0] - pad)), y = Math.max(0, Math.floor(v[1] - pad));
      clip = { x, y, width: Math.min(v[4], Math.ceil(v[2] + pad)) - x, height: Math.min(v[5], Math.ceil(v[3] + pad)) - y };
    }
    if (s.full && !clip) {
      const h = await js("document.documentElement.scrollHeight");
      win.setContentSize(s.width ?? cfg.width ?? 1440, Math.min(h, 8000));
      await wait(500);
    }
    fs.mkdirSync(path.dirname(out), { recursive: true });
    fs.writeFileSync(out, srgbPNG(await (clip ? win.webContents.capturePage(clip) : win.webContents.capturePage())));
    console.log("captured " + path.relative(dir, out));
    win.destroy();
  }
  if (blocked) console.log(`${blocked} shot(s) skipped`);
  if (Object.keys(results).length) {
    const file = path.join(dir, "captures.json");
    if (inside(dir, file)) { fs.writeFileSync(file, JSON.stringify(results, null, 1)); console.log("values read: captures.json"); }
    else console.log("captures.json is a link that leaves the folder: not written");
  }
  app.quit();
}).catch((e) => { console.error("capture failed: " + e.message); app.exit(1); });
