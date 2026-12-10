// /demo scene engine. Edit CONFIG and the "scenes" section; keep the helpers and the contract at the bottom.
// The helpers are mechanics only. The look and the motion (how captions enter, how the camera moves, what marks
// a key element) come from the project's design pass, so no two projects' videos feel the same.
// Every frame is a pure function of time: the timeline is paused and render.cjs seeks it frame by frame.
// Preview in a browser: open scene.html (plays with music), or scene.html?t=12.5 for one frame.

const CONFIG = {
  width: 1080, height: 1920, fps: 30,          // Short: 1080x1920. YouTube: 1920x1080.
  out: "../../short.mp4",                       // pitch sets the absolute path in demo-output/ (steps/build.md)
  music: "music.m4a", audioFrom: 0,             // beatgrid.py --drop-at gives audioFrom; null music = silent
  bpm: 120,                                     // from beatgrid.py (or your synth); every cut sits on b(n)
  genre: null,                                  // the music's genre (compose.py); sparse beds soften foley sfx 5 dB
  poster: 9.5,                                  // a settled, strongest frame; becomes frame 0 and the .jpg
};
const BEAT = 60 / CONFIG.bpm;
// Sound effects: sfx("whoosh-short", b(8)) puts $SK/assets/sfx/whoosh-short.ogg at that time (see assets/sfx/index.json).
const SFX = [];
const sfx = (name, at, gain = 0.8) => SFX.push({ name, t: at, gain });
const b = (n) => n * BEAT;                      // beat n of the video
const $ = (s) => document.querySelector(s);

// Fit the stage into whatever window shows it. render.cjs and stills.cjs open pages at half size, so every page
// (thumbnails and social cards too) keeps this wrapper; without it they stop with NOT FITTED.
const fitBox = $("#fit"), stage = $("#stage");
Object.assign(fitBox.style, { width: CONFIG.width + "px", height: CONFIG.height + "px" });
Object.assign(stage.style, { width: CONFIG.width + "px", height: CONFIG.height + "px" });
const fit = () => fitBox.style.transform = `translate(-50%, -50%) scale(${Math.min(innerWidth / CONFIG.width, innerHeight / CONFIG.height)})`;
addEventListener("resize", fit); fit();

// Captions: split into words so they come in one by one. Keep a line on screen ~0.3 s per word once settled.
document.querySelectorAll(".cap").forEach((c) => {
  const small = c.querySelector("small"); small?.remove();
  c.innerHTML = c.textContent.trim().split(/\s+/).map((w) => `<span class="w">${w}</span>`).join(" ");
  if (small) c.append(small);
});
// Motion for word entrances and exits: set from the design pass (e.g. a typewriter for a CLI, a stamp for
// a legal tool, a slide for a dashboard). These defaults are deliberately plain.
const WORD_IN = { from: { opacity: 0, y: 24 }, to: { opacity: 1, y: 0, stagger: 0.05, duration: 0.6, ease: "power3.out" } };
const WORD_OUT = { opacity: 0, duration: 0.4, ease: "power2.in" };
const capIn = (sel, m = WORD_IN) => {
  const t = gsap.timeline().fromTo(`${sel} .w`, m.from, m.to);
  if ($(`${sel} small`)) t.fromTo(`${sel} small`, { opacity: 0 }, { opacity: 1, duration: 0.6 }, "-=0.2");
  return t;
};
const capOut = (sel, m = WORD_OUT) => gsap.to(sel, m);

// Camera: move a screenshot (natural size iw x ih) inside a pane (pw x ph) so region r = [x, y, w, h]
// (fractions of the image) fills it. extra < 1 leaves a margin. Use as gsap vars on the .shot element,
// which must be sized iw x ih: gsap.set(".shot", { width: iw, height: ih }).
function crop(pw, ph, iw, ih, r, extra = 0.95) {
  const [x, y, w, h] = r;
  const s = extra * Math.min(pw / (w * iw), ph / (h * ih));
  const cl = gsap.utils.clamp;
  const tx = iw * s > pw ? cl(pw - iw * s, 0, pw / 2 - (x + w / 2) * iw * s) : (pw - iw * s) / 2;
  const ty = ih * s > ph ? cl(ph - ih * s, 0, ph / 2 - (y + h / 2) * ih * s) : (ph - ih * s) / 2;
  return { x: tx, y: ty, scale: s };
}
const show = (shotSel, key) => gsap.timeline().set(`${shotSel} img`, { opacity: 0 }).set(`${shotSel} img[data-k="${key}"]`, { opacity: 1 });
// Box for a mark (outline, highlight, underline, glow: whatever the design pass picked) around a region of a
// screenshot, in image pixels. Put the mark inside the .shot so it moves with the camera. Prefer drawing the mark on
// the live page at capture (capture.cjs --highlight / --strike / --underline): the audit flags a painted line or ring
// over a screenshot as FLOATING OVERLAY unless it carries data-pitch-overlay="ok".
const ringAt = (r, iw, ih, pad = 8) => ({ left: r[0] * iw - pad, top: r[1] * ih - pad, width: r[2] * iw + 2 * pad, height: r[3] * ih + 2 * pad });
// Typing: reveal the text of el character by character from time `at`, `cps` characters a second.
function typeIn(tl, sel, at, cps = 28) {
  const el = $(sel), full = el.textContent, o = { n: 0 };
  tl.fromTo(o, { n: 0 }, { n: full.length, duration: full.length / cps, ease: "none",
    onUpdate: () => { el.textContent = full.slice(0, Math.round(o.n)); } }, at);
}

// ---------------- scenes (replace with the storyboard) ----------------
// Minimal example: hook, one screenshot with a camera move and a mark, end. Replace all of it.
const IW = 1920, IH = 1080;                     // natural size of the screenshots used below
const VW = 900, VH = 780;                       // size of #viewA, set in the design
gsap.set("#viewA", { width: VW, height: VH });
gsap.set("#shotA", { width: IW, height: IH });
gsap.set("#frameA", { left: (CONFIG.width - VW) / 2, top: (CONFIG.height - VH) / 2 });
gsap.set([".cap .w", "#frameA", "#end", "#mark"], { opacity: 0 });

const tl = gsap.timeline({ paused: true, defaults: { ease: "power3.out" } });
tl.add(capIn("#c1"), 0.05).add(capOut("#c1"), b(8) - 0.4);
tl.add(show("#shotA", "main"), b(8))
  .set("#shotA", crop(VW, VH, IW, IH, [0, 0, 1, 1], 1), b(8))
  .to("#frameA", { opacity: 1, duration: 0.6 }, b(8))
  .to("#shotA", { ...crop(VW, VH, IW, IH, [0.1, 0.1, 0.5, 0.4]), duration: 1.4, ease: "power2.inOut" }, b(10))
  .set("#mark", ringAt([0.12, 0.2, 0.3, 0.06], IW, IH), b(12))
  .to("#mark", { opacity: 1, duration: 0.3 }, b(12))
  .to("#frameA", { opacity: 0, duration: 0.4 }, b(16) - 0.4);
tl.to("#end", { opacity: 1, duration: 0.6 }, b(16))
  .set({}, {}, b(24));                          // total length, ends on a bar line
// ---------------- end of scenes ----------------

// Contract for render.cjs / stills.cjs. Waits for images (including CSS backgrounds) and fonts.
window.__render = { width: CONFIG.width, height: CONFIG.height, fps: CONFIG.fps, out: CONFIG.out,
  music: CONFIG.music, audioFrom: CONFIG.audioFrom, poster: CONFIG.poster, sfx: SFX, genre: CONFIG.genre };
window.__duration = tl.duration();
const bgs = [...document.querySelectorAll("[style*='background-image']")].map((d) =>
  Object.assign(new Image(), { src: getComputedStyle(d).backgroundImage.slice(5, -2) }));
window.__ready = Promise.all([...document.images, ...bgs].map((i) => i.decode().catch(() => {}))
  .concat([...document.fonts].map((f) => f.load().catch(() => {})), window.Clip ? Clip.ready() : true, window.Footage ? Footage.ready() : true)) // every @font-face, used yet or not
  .then(() => document.fonts.ready).then(() => true);
window.__seek = (t) => { tl.seek(t, false); if (window.Motion) Motion.tick(t); return new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(true)))); };
const at = new URLSearchParams(location.search).get("t");
if (at) window.__ready.then(() => window.__seek(Number(at)));
else if (!navigator.userAgent.includes("Electron")) window.__ready.then(() => {
  tl.play();
  if (CONFIG.music) { const m = new Audio(CONFIG.music); m.currentTime = CONFIG.audioFrom; m.play().catch(() => {}); }
});
