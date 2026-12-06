// Screenshots of the user's running app (local dev server or a local HTML file), at 2x.
// Usage: electron capture.cjs <shots.json> [--allow-remote]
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

const spec = path.resolve(process.argv.slice(2).find((a) => a.endsWith(".json")));
const cfg = JSON.parse(fs.readFileSync(spec, "utf8"));
const dir = path.dirname(spec);
const PATTERNS = JSON.parse(fs.readFileSync(path.join(__dirname, "scan.json"), "utf8")).patterns;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

const ALLOW_REMOTE = process.argv.includes("--allow-remote");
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
    if (s.full) {
      const h = await js("document.documentElement.scrollHeight");
      win.setContentSize(s.width ?? cfg.width ?? 1440, Math.min(h, 8000));
      await wait(500);
    }
    fs.mkdirSync(path.dirname(out), { recursive: true });
    fs.writeFileSync(out, (await win.webContents.capturePage()).toPNG());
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
