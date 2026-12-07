// pitch block: browser chrome whose address bar types a URL, then a cursor travels to a CTA and clicks it (press +
// ripple). For outros and "go try it" beats. A pure function of time; typing jitter is seeded (mulberry32).
// Load after motion.js (it registers with Motion.every):  <script src="browser.js"></script>
// In scene.html: <div id="bw" class="abs"></div>   (size and place it in the design)
// In scene.js:
//   const bw = Browser.mount($("#bw"), { url: "pitch.yasharth.xyz", typeAt: b(24), cps: 16, seed: 5,
//     moveAt: b(27), clickAt: b(28), target: "#cta", from: [0.85, 0.95],
//     theme: { chrome: "#1b1e22", field: "#0f1113", ink: "#f2f0ea", muted: "#8a8f98", accent: "#ff5a1f" } });
//   bw.view is the page area: put a real screenshot or the real CTA markup in it (before mounting, or after).
//   target: a selector inside the view, or [x, y] fractions of the view. from: where the cursor starts ([x, y] of el).
//   bw.keys: each typed character's time, for sfx("key-mech", k, 0.35); bw.click: the click time, for sfx("cursor-click", bw.click).
//   The target gets the class "is-pressed" for 0.15 s after the click: style the press in the design.
(function () {
  const mul = (a) => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const clamp = (v) => Math.max(0, Math.min(1, v));
  const ease = (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
  const NS = "http://www.w3.org/2000/svg";
  const svg = (w, h, inner) => { const s = document.createElementNS(NS, "svg"); s.setAttribute("width", w); s.setAttribute("height", h); s.setAttribute("viewBox", `0 0 ${w} ${h}`); s.innerHTML = inner; return s; };
  const div = (style, cls) => { const d = document.createElement("div"); if (cls) d.className = cls; Object.assign(d.style, style); return d; };
  function offsetIn(node, root) { // layout position of node inside root (unaffected by transforms such as the stage fit)
    let x = 0, y = 0;
    for (let n = node; n && n !== root; n = n.offsetParent) { x += n.offsetLeft; y += n.offsetTop; }
    return [x, y];
  }

  window.Browser = {
    mount(el, { url = "", typeAt = 0, cps = 16, seed = 1, moveAt, clickAt, target, from = [0.85, 0.95], bar = 64, theme = {} } = {}) {
      const th = { chrome: "#1b1e22", field: "#0f1113", ink: "#f2f0ea", muted: "#8a8f98", accent: "#ff5a1f", ...theme };
      Object.assign(el.style, { overflow: "hidden", background: th.chrome, display: "flex", flexDirection: "column" });
      if (getComputedStyle(el).position === "static") el.style.position = "relative";
      const top = div({ height: bar + "px", flex: "none", display: "flex", alignItems: "center", gap: bar * 0.3 + "px", padding: `0 ${bar * 0.35}px` });
      const dots = div({ display: "flex", gap: bar * 0.14 + "px" });
      for (let i = 0; i < 3; i++) dots.append(div({ width: bar * 0.2 + "px", height: bar * 0.2 + "px", borderRadius: "50%", background: th.muted, opacity: "0.55" }));
      const field = div({ flex: "1", height: bar * 0.62 + "px", borderRadius: bar * 0.31 + "px", background: th.field, display: "flex", alignItems: "center",
        gap: bar * 0.14 + "px", padding: `0 ${bar * 0.3}px`, color: th.ink, fontSize: bar * 0.3 + "px", whiteSpace: "nowrap", overflow: "hidden" });
      const lock = svg(12, 14, `<rect x="1" y="6" width="10" height="8" rx="2" fill="${th.muted}"/><path d="M3.5 6V4a2.5 2.5 0 0 1 5 0v2" stroke="${th.muted}" stroke-width="1.6" fill="none"/>`);
      Object.assign(lock.style, { width: bar * 0.22 + "px", height: "auto", flex: "none" });
      const text = document.createElement("span");
      const caret = div({ width: "2px", height: bar * 0.34 + "px", background: th.accent, flex: "none" });
      field.append(lock, text, caret);
      top.append(dots, field);
      const view = div({ position: "relative", flex: "1", overflow: "hidden", background: th.field }, "bw-view");
      [...el.childNodes].forEach((n) => view.append(n)); // markup already inside el becomes the page
      el.append(top, view);
      const cursor = svg(28, 34, `<path d="M3 2 L3 27 L9.5 21 L14 31 L18.5 29 L14 19.5 L23 19.5 Z" fill="${th.ink}" stroke="${th.field}" stroke-width="2" stroke-linejoin="round"/>`);
      Object.assign(cursor.style, { position: "absolute", left: "0", top: "0", zIndex: "20", transformOrigin: "3px 2px", opacity: "0", pointerEvents: "none" });
      const ripple = div({ position: "absolute", left: "0", top: "0", width: "0", height: "0", borderRadius: "50%", border: `3px solid ${th.accent}`, zIndex: "19", opacity: "0", pointerEvents: "none" });
      [ripple, cursor].forEach((n) => Object.assign(n.dataset, { pitchOverlap: "ok", pitchOverlay: "ok" })); // on top of the page on purpose
      el.append(ripple, cursor);

      const keys = [];
      for (let i = 0, t = typeAt; i < url.length; i++) { t += (1 / cps) * (0.6 + 0.8 * mul(seed * 977 + i)); keys.push(t); }
      const point = () => {
        if (Array.isArray(target)) return [view.offsetLeft + target[0] * view.offsetWidth, view.offsetTop + target[1] * view.offsetHeight];
        const n = typeof target === "string" ? el.querySelector(target) : target;
        if (!n) return [el.offsetWidth / 2, el.offsetHeight / 2];
        const [x, y] = offsetIn(n, el);
        return [x + n.offsetWidth / 2, y + n.offsetHeight / 2];
      };
      const tgt = typeof target === "string" ? el.querySelector(target) : target && target.nodeType ? target : null;
      const render = (t) => {
        const n = keys.filter((k) => k <= t).length;
        text.textContent = url.slice(0, n);
        const typing = t >= typeAt && t <= (keys[keys.length - 1] ?? typeAt) + 0.05;
        caret.style.opacity = clickAt != null && t >= clickAt ? "0" : typing || Math.floor((t - typeAt) * 2.2) % 2 === 0 ? "1" : "0";
        if (moveAt == null || clickAt == null) return;
        const [x0, y0] = [from[0] * el.offsetWidth, from[1] * el.offsetHeight], [x1, y1] = point();
        const p = ease(clamp((t - moveAt) / Math.max(0.05, clickAt - moveAt - 0.06)));
        const arc = Math.sin(Math.PI * p) * Math.min(60, Math.hypot(x1 - x0, y1 - y0) * 0.12);
        const x = x0 + (x1 - x0) * p + arc, y = y0 + (y1 - y0) * p;
        const press = t >= clickAt && t < clickAt + 0.12 ? 0.82 : 1;
        cursor.style.opacity = String(clamp((t - moveAt + 0.15) / 0.15));
        cursor.style.transform = `translate(${(x - 3).toFixed(1)}px, ${(y - 2).toFixed(1)}px) scale(${press})`;
        const r = clamp((t - clickAt) / 0.55);
        const R = 10 + 80 * (1 - Math.pow(1 - r, 3));
        ripple.style.opacity = t >= clickAt && r < 1 ? String(0.7 * (1 - r)) : "0";
        Object.assign(ripple.style, { width: 2 * R + "px", height: 2 * R + "px", transform: `translate(${(x1 - R - 3).toFixed(1)}px, ${(y1 - R - 3).toFixed(1)}px)` });
        if (tgt) tgt.classList.toggle("is-pressed", t >= clickAt && t < clickAt + 0.15);
      };
      render(-1e9);
      if (window.Motion) Motion.every(render);
      return { render, view, keys, click: clickAt };
    },
  };
})();
