// pitch block: frame-exact playback of real footage from record.cjs (a live app recording) or clips.py (an ingested
// game, mobile, desktop or OBS recording). Both write the same manifest.json. A pure function of scene time: the frames
// are preloaded images drawn on a canvas (no <video> decoding stutter), no randomness, no CSS animation.
// Copy the recording's folder next to the page and load its manifest.js (pages can't fetch files), then this block:
//   <script src="footage/login/manifest.js"></script><script src="footage.js"></script>   (after motion.js)
// In scene.js:
//   const login = Footage.mount($("#tile"), { src: "footage/login", from: b(4),
//     speed: [[b(4), 20], [b(5), 20], [b(5.5), 1]],      // [scene time, playback speed]: 20x through the load, eased to 1x
//     crop: [[b(4), [0, 0, 1]], [b(6), [0.4, 0.3, 0.5]]], // [scene time, [x, y, width]] of the source shown, eased (a focal pan)
//     align: ["submit", Footage.word("deploy")] });        // the recorded click labelled "submit" lands on the word "deploy"
//   speed: a number, or keys eased between (smoothstep), held before the first and after the last.
//   crop: [x, y, w] or [x, y, w, h] fractions of the source (h sets the shown aspect; without it, the source's), or keys.
//   offset: source seconds already played at `from` (default 0); before `from` the first frame holds, after the end the last.
//   login.alignEvent(label, t): shift playback so the event with that label (actions.json "label") lands at scene time t.
//   login.cursor: [x, y, t, click?] on scene time, fractions of the shown region (what UIStage's cursor takes);
//   login.clicks, login.events (manifest events on scene time), login.clipTime(t), login.sceneTime(sourceT), login.aspect.
//   Inside a lit 3D stage: UIStage.mount(el, { footage: { src: "footage/login", speed, crop, align }, ... }).
// Footage.word(text, n = 0): the start of the n-th spoken word matching text in window.WORDS (captions.py's -words.js).
// Footage.seek(t) seeks every player; with motion.js loaded they follow Motion.tick on their own.
// The template's __ready waits for Footage.ready(), so every frame is loaded before rendering starts.
(function () {
  const loads = [], players = [];
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const smooth = (p) => p * p * (3 - 2 * p);
  const keyed = (v, from, isValue) => (isValue(v) ? [[from, v]] : v.map((k) => [k[0], k[1]]).sort((a, b) => a[0] - b[0]));

  function plan(manifest, { from = 0, speed = 1, offset = 0, crop = null, align = null } = {}) {
    const M = manifest;
    if (!M || !Array.isArray(M.frames) || !M.frames.length) throw new Error("Footage: a manifest with frames is needed");
    const K = keyed(speed, from, (v) => typeof v === "number");
    if (!K.length || K.some((k) => !(k[1] > 0))) throw new Error("Footage: every speed must be above 0");
    // A(t): source seconds played from the first key to scene time t. Speed eases between keys with smoothstep,
    // whose integral over a segment is closed-form: d * (s0 p + (s1 - s0)(p^3 - p^4 / 2)).
    const acc = [0];
    for (let i = 0; i + 1 < K.length; i++) acc.push(acc[i] + (K[i + 1][0] - K[i][0]) * (K[i][1] + K[i + 1][1]) / 2);
    const A = (t) => {
      if (t <= K[0][0]) return K[0][1] * (t - K[0][0]);
      for (let i = 0; i + 1 < K.length; i++) {
        const [t0, s0] = K[i], [t1, s1] = K[i + 1], d = t1 - t0;
        if (t <= t1 && d > 0) { const p = (t - t0) / d; return acc[i] + d * (s0 * p + (s1 - s0) * (p * p * p - p * p * p * p / 2)); }
      }
      const [tl, sl] = K[K.length - 1];
      return acc[K.length - 1] + sl * (t - tl);
    };
    const F = (t) => A(Math.max(t, from)) - A(from);
    const times = M.frames.map((f) => f.t);
    const dur = M.duration ?? times[times.length - 1];
    let off = offset;
    const clipTime = (t) => clamp(off + F(t), 0, dur);
    const sceneTime = (c) => { // the first scene time that shows source time c, or null if playback never gets there
      const want = c - off;
      if (want < 0) return null;
      let lo = from, hi = from + 1;
      while (F(hi) < want) { hi = from + (hi - from) * 2; if (hi - from > 1e7) return null; }
      for (let i = 0; i < 64; i++) { const mid = (lo + hi) / 2; if (F(mid) < want) lo = mid; else hi = mid; }
      return Math.round(hi * 1e6) / 1e6;
    };
    const frameAt = (t) => { // the last frame captured at or before the source time
      const c = clipTime(t) + 1e-6;
      let lo = 0, hi = times.length - 1;
      while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (times[mid] <= c) lo = mid; else hi = mid - 1; }
      return lo;
    };
    // The shown region keeps one aspect (the first crop's), so the canvas never changes shape.
    const C = keyed(crop ?? [0, 0, 1], from, (v) => typeof v[0] === "number");
    const W = M.width, H = M.height, c0 = C[0][1];
    const aspect = (c0[2] * W) / ((c0[3] ?? c0[2]) * H);
    const fit = ([x, y, w]) => {
      let h = (w * W) / (aspect * H);
      if (h > 1) { w /= h; h = 1; }
      w = Math.min(w, 1);
      return [clamp(x, 0, 1 - w), clamp(y, 0, 1 - h), w, h];
    };
    const cropAt = (t) => {
      let i = C.findIndex((k) => k[0] > t);
      if (i === -1) return fit(C[C.length - 1][1]);
      if (i === 0) return fit(C[0][1]);
      const [t0, a] = C[i - 1], [t1, b] = C[i], p = smooth(clamp((t - t0) / Math.max(t1 - t0, 1e-6), 0, 1));
      return fit([0, 1, 2].map((k) => a[k] + (b[k] - a[k]) * p));
    };
    const POINTER = new Set(["move", "hover", "click"]);
    const p = {
      manifest: M, from, aspect, clipTime, sceneTime, frameAt, cropAt,
      get offset() { return off; },
      get events() { return (M.events || []).map((e) => ({ ...e, clip: e.t, t: sceneTime(e.t) })).filter((e) => e.t != null); },
      get cursor() {
        return p.events.filter((e) => POINTER.has(e.type)).map((e) => {
          const [cx, cy, cw, ch] = cropAt(e.t);
          return [(e.x - cx) / cw, (e.y - cy) / ch, e.t, e.type === "click"];
        });
      },
      get clicks() { return p.events.filter((e) => e.type === "click").map((e) => e.t); },
      alignEvent(label, target) {
        const e = (M.events || []).find((x) => x.label === label);
        if (!e) throw new Error(`Footage: no event labelled "${label}" (labels: ${(M.events || []).map((x) => x.label).filter(Boolean).join(", ") || "none"})`);
        if (!(target >= from)) throw new Error(`Footage: ${label} can't land at ${target}, before the footage starts (${from})`);
        off = e.t - F(target);
        return off;
      },
    };
    if (align) p.alignEvent(align[0], align[1]);
    return p;
  }

  window.Footage = {
    plan,
    ready() { return Promise.all(loads); },
    seek(t) { players.forEach((p) => p.seek(t)); },
    word(text, n = 0, words = window.WORDS) {
      const norm = (s) => String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
      const all = (words?.lines || []).flatMap((l) => l.words || []).filter((w) => norm(w.w) === norm(text));
      if (!all[n]) throw new Error(`Footage.word: "${text}" #${n} is not in the word timings (load <script>-words.js from captions.py first)`);
      return all[n].t0;
    },
    mount(el, { src, manifest, base, auto = true, ...opts } = {}) {
      const dir = src ? src.replace(/\/+$/, "") : "";
      const M = manifest ?? (window.PITCH_FOOTAGE || {})[dir.split("/").pop()];
      if (!M) throw new Error(`Footage: no manifest for "${src}": load ${dir}/manifest.js before scene.js`);
      const p = plan(M, opts);
      const root = base ?? (dir ? dir + "/" : "");
      const imgs = M.frames.map((f) => {
        const img = new Image();
        // load, not decode(): hundreds of 2880 px frames decoded at once would not fit in memory; drawImage decodes
        // the one it draws, synchronously, so the frame on screen is always the right one.
        loads.push(new Promise((r) => { img.onload = r; img.onerror = () => { console.warn(`Footage: missing ${img.src}`); r(); }; }));
        img.src = root + f.file;
        return img;
      });
      const [, , w0] = p.cropAt(p.from);
      const cv = document.createElement("canvas");
      cv.width = Math.min(3840, Math.round(M.width * (M.dpr || 1) * w0));
      cv.height = Math.round(cv.width / p.aspect);
      Object.assign(cv.style, { display: "block", width: "100%", height: "auto" });
      el.append(cv);
      const ctx = cv.getContext("2d");
      ctx.imageSmoothingQuality = "high";
      let drawn = "";
      p.canvas = cv;
      p.seek = (t) => {
        const i = p.frameAt(t), c = p.cropAt(t), img = imgs[i];
        if (!img.naturalWidth) return;
        const key = i + ":" + c.join(",");
        if (key === drawn) return;
        drawn = key;
        const iw = img.naturalWidth, ih = img.naturalHeight;
        ctx.drawImage(img, c[0] * iw, c[1] * ih, c[2] * iw, c[3] * ih, 0, 0, cv.width, cv.height);
      };
      players.push(p);
      if (auto && window.Motion) Motion.every(p.seek);
      return p;
    },
  };
})();
