// Screenshots of the user's running app (local dev server or a local HTML file), at 2x.
// Usage: electron capture.cjs <shots.json>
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
// - Only localhost and local files, unless shots.json lists a host in "allow_hosts" (the user's own staging site).
// - Before each capture the page text and form values are scanned with scan.json (keys, tokens, emails, phones).
//   A match skips that shot and names the pattern (never the value). "allow": ["email"] lets a checked demo value through.
const { app, BrowserWindow, session } = require("electron");
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");

const spec = path.resolve(process.argv.slice(2).find((a) => a.endsWith(".json")));
const cfg = JSON.parse(fs.readFileSync(spec, "utf8"));
const dir = path.dirname(spec);
const PATTERNS = JSON.parse(fs.readFileSync(path.join(__dirname, "scan.json"), "utf8")).patterns;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const LOCAL = new Set(["localhost", "127.0.0.1", "[::1]", "::1"]);

function allowedUrl(u) {
  const url = new URL(u);
  if (url.protocol === "file:") return true;
  return LOCAL.has(url.hostname) || url.hostname.endsWith(".localhost") || (cfg.allow_hosts ?? []).includes(url.hostname);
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
    if (!allowedUrl(url)) { console.log(`skipped ${s.out}: ${new URL(url).hostname} is not local (add it to "allow_hosts" only if it is the user's own site)`); blocked++; continue; }
    const ses = session.fromPartition(`pitch-${process.pid}-${i}`); // no "persist:" prefix: in memory only
    const win = new BrowserWindow({ width: s.width ?? cfg.width ?? 1440, height: s.height ?? cfg.height ?? 900, useContentSize: true, show: false, paintWhenInitiallyHidden: true, webPreferences: { backgroundThrottling: false, session: ses } });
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
    const out = path.resolve(dir, s.out);
    fs.mkdirSync(path.dirname(out), { recursive: true });
    fs.writeFileSync(out, (await win.webContents.capturePage()).toPNG());
    console.log("captured " + path.relative(dir, out));
    win.destroy();
  }
  if (blocked) console.log(`${blocked} shot(s) skipped`);
  if (Object.keys(results).length) {
    fs.writeFileSync(path.join(dir, "captures.json"), JSON.stringify(results, null, 1));
    console.log("values read: captures.json");
  }
  app.quit();
}).catch((e) => { console.error("capture failed: " + e.message); app.exit(1); });
