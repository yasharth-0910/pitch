// pitch block: pixel-dither canvas: full-screen dissolve wipes and a quiet ambient field (a low floor wave and
// dithered edge framing). SCOPE: only for the brutalist-pixel archetype, or when a --ref shows pixel dithering
// (steps/design.md, "Block scope"). Never as generic texture in other looks. Every frame is a pure function of time: per-cell noise is a stateless mulberry32 hash,
// never Math.random, so any frame can be drawn alone, in any order. Colors come from the design pass.
// Load after motion.js (each piece registers with Motion.every, so __seek draws it):  <script src="dither.js"></script>
// In scene.js:
//   Dither.wipe({ at: b(8) - 0.4, dur: 0.8, color: "#121417", cell: 24, seed: 3, mode: "through", from: "left" });
//     mode "through" covers the frame then uncovers it (cut the scenes underneath at at + dur / 2); "cover"; "reveal".
//     from: "random" (default), "left", "right", "top", "bottom" or "center": a ramp mixed under the dither pattern.
//   Dither.field({ color: "#ff5a1f", cell: 16, seed: 9, floor: 0.16, edge: 0.05, speed: 0.5, from: 0, to: 30, opacity: 0.8 });
//     floor: height of the low wave (fraction of the frame, 0 = none); edge: dithered frame edge width (0 = none);
//     from / to: when it shows. Use it as texture under a section, not everywhere.
//   Pair wipes with sfx("dither-dissolve", at). z: wipes 80, fields 5 (pass z to change).
(function () {
  const mul = (a) => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const noise = (seed, i) => mul(Math.imul(seed + 1, 0x9e3779b1) ^ Math.imul(i + 1, 0x85ebca6b));
  // 8x8 ordered-dither (Bayer) threshold in [0, 1).
  const bayer = (x, y) => { let v = 0; for (let i = 0; i < 3; i++) v = (v << 2) | ((((x >> i) ^ (y >> i)) & 1) << 1) | ((y >> i) & 1); return v / 64; };
  const clamp = (v) => Math.max(0, Math.min(1, v));
  const smooth = (p) => p * p * (3 - 2 * p);

  function canvas(z) {
    const s = document.getElementById("stage") || document.body;
    const c = document.createElement("canvas");
    c.dataset.pitchLayer = "bg"; // texture and wipes, not content
    c.width = s.offsetWidth || innerWidth;
    c.height = s.offsetHeight || innerHeight;
    Object.assign(c.style, { position: "absolute", left: "0", top: "0", width: c.width + "px", height: c.height + "px",
      pointerEvents: "none", zIndex: String(z), imageRendering: "pixelated" });
    s.append(c);
    return c;
  }
  function ramp(from, x, y, cols, rows) {
    const u = (x + 0.5) / cols, v = (y + 0.5) / rows;
    return { left: u, right: 1 - u, top: v, bottom: 1 - v, center: Math.min(1, Math.hypot(u - 0.5, v - 0.5) * 1.42) }[from] ?? 0.5;
  }
  const tick = (fn) => { if (window.Motion) Motion.every(fn); };

  window.Dither = {
    bayer,
    wipe({ at, dur = 0.8, color = "#000", cell = 24, seed = 1, mode = "through", from = "random", z = 80 } = {}) {
      const c = canvas(z), g = c.getContext("2d");
      const cols = Math.ceil(c.width / cell), rows = Math.ceil(c.height / cell);
      const th = new Float32Array(cols * rows); // each cell's threshold: when it switches on
      for (let y = 0, i = 0; y < rows; y++) for (let x = 0; x < cols; x++, i++) {
        const r = from === "random" ? noise(seed, i + 7777) : ramp(from, x, y, cols, rows);
        th[i] = Math.min(0.999, 0.5 * bayer(x & 7, y & 7) + 0.2 * noise(seed, i) + 0.3 * r);
      }
      const render = (t) => {
        const p = clamp((t - at) / dur);
        const k = mode === "cover" ? p : mode === "reveal" ? 1 - p : p < 0.5 ? p * 2 : (1 - p) * 2;
        const on = (t < at || t > at + dur) ? (mode === "cover" ? t > at + dur : mode === "reveal" ? t < at : false) : true;
        g.clearRect(0, 0, c.width, c.height);
        if (!on) return;
        const kk = smooth(k);
        g.fillStyle = color;
        for (let y = 0, i = 0; y < rows; y++) for (let x = 0; x < cols; x++, i++) if (th[i] < kk) g.fillRect(x * cell, y * cell, cell, cell);
      };
      render(-1e9);
      tick(render);
      return { render, cut: at + dur / 2 };
    },
    field({ color = "#fff", cell = 16, seed = 1, floor = 0.16, edge = 0.05, speed = 0.5, from = 0, to = 1e9, opacity = 0.8, z = 5 } = {}) {
      const c = canvas(z), g = c.getContext("2d");
      const cols = Math.ceil(c.width / cell), rows = Math.ceil(c.height / cell);
      const ph = [noise(seed, 1) * 6.28, noise(seed, 2) * 6.28];
      const render = (t) => {
        g.clearRect(0, 0, c.width, c.height);
        if (t < from || t > to) return;
        g.globalAlpha = opacity;
        g.fillStyle = color;
        const ew = edge * cols;
        for (let x = 0; x < cols; x++) {
          const u = x / cols;
          const h = floor * rows * (0.55 + 0.25 * Math.sin(u * 7.1 + ph[0] + t * speed * 6.28) + 0.2 * Math.sin(u * 13.3 + ph[1] - t * speed * 4.1));
          for (let y = 0; y < rows; y++) {
            const yb = rows - 1 - y; // cells from the bottom
            let d = h > 0 ? 1 - yb / h : 0;
            if (ew > 0) d = Math.max(d, 0.7 * (1 - Math.min(x, cols - 1 - x, y, rows - 1 - y) / ew));
            if (d > 0 && bayer(x & 7, y & 7) < d * 0.9) g.fillRect(x * cell, y * cell, cell, cell);
          }
        }
        g.globalAlpha = 1;
      };
      render(-1e9);
      tick(render);
      return { render };
    },
  };
})();
