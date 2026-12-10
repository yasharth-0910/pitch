// pitch block: motion moves for `bold`, `wild` and `insane` videos. Mechanics only: colors, type and which moves
// to use come from the design pass (see recipes/motion.md for the craft and the style vocabularies).
// Every move is a GSAP tween on the paused timeline, or a pure function of time registered with Motion.every(),
// so any frame can be rendered alone, in any order, identically. Random-looking moves use seeded generators.
// Load after gsap and before scene.js:  <script src="motion.js"></script>
// Use in scene.js:  Motion.slam(tl, "#c1", b(0)); Motion.whip(tl, "#sceneA", "#sceneB", b(8)); ...
// scene.js's __seek calls Motion.tick(t) each frame (needed by grain, bursts, react, cursor ripples).
// Moves that bring something in set their hidden starting state once at build time (gsap.set) and tween with
// immediateRender: false, so earlier frames are untouched and seeking any frame in any order gives the same picture.
// Safety: flashes are capped at 3 per second (photosensitive viewers, WCAG 2.3.1); extra ones are skipped.
(function () {
  const mulberry = (a) => () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  let rand = mulberry(7);
  const flashes = [];
  const ticks = [];
  const $$ = (sel) => (typeof sel === "string" ? [...document.querySelectorAll(sel)] : [].concat(sel));
  const stage = () => document.getElementById("stage");
  const rgb = (s) => (s.match(/[\d.]+/g) || [0, 0, 0]).slice(0, 3).map(Number);
  const luma = ([r, g, b]) => (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  // The first painted background behind the stage (the stage itself, then its parents).
  const backdrop = () => {
    for (let e = stage() || document.body; e; e = e.parentElement) {
      const c = getComputedStyle(e).backgroundColor;
      if (!/^(transparent|rgba\(.*, 0\))$/.test(c)) return rgb(c);
    }
    return [255, 255, 255];
  };

  function layer(id, z = 50) {
    let el = document.getElementById(id);
    if (!el) {
      el = document.createElement("div");
      el.id = id;
      el.dataset.pitchLayer = "bg"; // full-frame effect layer, not content (stills.cjs --audit)
      Object.assign(el.style, { position: "absolute", inset: "0", pointerEvents: "none", opacity: "0", zIndex: String(z) });
      stage().append(el);
    }
    return el;
  }
  function canvasLayer(id, z = 60) {
    let c = document.getElementById(id);
    if (!c) {
      c = document.createElement("canvas");
      c.id = id;
      c.dataset.pitchLayer = "bg";
      const s = stage();
      c.width = s.offsetWidth; c.height = s.offsetHeight;
      Object.assign(c.style, { position: "absolute", inset: "0", width: "100%", height: "100%", pointerEvents: "none", zIndex: String(z) });
      s.append(c);
    }
    return c;
  }
  // Split an element's text into .ch spans (per character), keeping words together. Returns the char spans.
  function chars(sel) {
    const out = [];
    $$(sel).forEach((el) => {
      if (el.dataset.chars) { out.push(...el.querySelectorAll(".ch")); return; }
      const walk = (node) => {
        [...node.childNodes].forEach((n) => {
          if (n.nodeType === 3) {
            const frag = document.createDocumentFragment();
            n.textContent.split(/(\s+)/).forEach((part) => {
              if (!part) return;
              if (/^\s+$/.test(part)) { frag.append(part); return; }
              const word = document.createElement("span");
              word.style.display = "inline-block";
              word.style.whiteSpace = "nowrap";
              [...part].forEach((c) => { const s = document.createElement("span"); s.className = "ch"; s.style.display = "inline-block"; s.textContent = c; word.append(s); });
              frag.append(word);
            });
            n.replaceWith(frag);
          } else if (n.nodeType === 1) walk(n);
        });
      };
      walk(el);
      el.dataset.chars = "1";
      out.push(...el.querySelectorAll(".ch"));
    });
    return out;
  }

  // Corners in order: top left, top right, bottom right, bottom left. Each start is the edge the wipe begins at.
  const MASK_FULL = "polygon(0% 0%, 100% 0%, 100% 100%, 0% 100%)";
  const MASKS = {
    left: "polygon(0% 0%, 0% 0%, 0% 100%, 0% 100%)",
    right: "polygon(100% 0%, 100% 0%, 100% 100%, 100% 100%)",
    up: "polygon(0% 100%, 100% 100%, 100% 100%, 0% 100%)",
    down: "polygon(0% 0%, 100% 0%, 100% 0%, 0% 0%)",
  };

  window.Motion = {
    seed(n) { rand = mulberry(n); },
    chars,
    // Register a pure function of time, run on every frame by Motion.tick(t) (called from scene.js __seek).
    every(fn) { ticks.push(fn); },
    tick(t) { ticks.forEach((fn) => fn(t)); },

    // ---------- energy ----------
    punch(tl, sel, at, { scale = 1.08, dur = 0.3 } = {}) {
      tl.fromTo(sel, { scale }, { scale: 1, duration: dur, ease: "expo.out", immediateRender: false }, at);
    },
    // Scale pulse on each listed beat time (a heartbeat locked to the music).
    pulse(tl, sel, times, { scale = 1.04, dur = 0.22 } = {}) {
      times.forEach((at) => tl.fromTo(sel, { scale }, { scale: 1, duration: dur, ease: "power2.out", immediateRender: false }, at));
    },
    shake(tl, sel, at, { amp = 12, dur = 0.35, steps = 8 } = {}) {
      const t = gsap.timeline();
      for (let i = 0; i < steps; i++) {
        const k = 1 - i / steps;
        t.to(sel, { x: (rand() - 0.5) * 2 * amp * k, y: (rand() - 0.5) * 2 * amp * k, rotation: (rand() - 0.5) * 1.2 * k, duration: dur / steps, ease: "none" });
      }
      t.to(sel, { x: 0, y: 0, rotation: 0, duration: dur / steps, ease: "none" });
      tl.add(t, at);
    },
    // A saturated color fading out over a dark surface passes through muddy browns and olives, so on dark surfaces
    // (detected from the stage background, or surface: "dark" | "light") a colored flash is screened on, held for
    // `dur` and cut. White, grey and black flashes, and any flash on a light surface, fade as before.
    flash(tl, at, { color = "#fff", dur = 0.14, peak = 0.85, surface } = {}) {
      if (flashes.filter((f) => Math.abs(f - at) < 1).length >= 3) { console.warn(`Motion.flash at ${at}s skipped: max 3 per second`); return; }
      flashes.push(at);
      const el = layer("motion-flash");
      el.style.background = color;
      const [r, g, b] = rgb(getComputedStyle(el).backgroundColor);
      const dark = surface ? surface === "dark" : luma(backdrop()) < 0.35;
      if (dark && Math.max(r, g, b) - Math.min(r, g, b) > 40) {
        el.style.mixBlendMode = "screen";
        tl.set(el, { opacity: peak }, at).set(el, { opacity: 0 }, at + dur);
        return;
      }
      el.style.mixBlendMode = "normal";
      tl.fromTo(el, { opacity: peak }, { opacity: 0, duration: dur, ease: "power2.out", immediateRender: false }, at);
    },
    glitch(tl, sel, at, { dur = 0.3, amp = 10, steps = 6, a = "rgba(255,0,80,.85)", b = "rgba(0,220,255,.85)" } = {}) {
      const t = gsap.timeline();
      for (let i = 0; i < steps; i++) {
        const dx = (rand() - 0.5) * 2 * amp, dy = (rand() - 0.5) * amp * 0.5;
        t.set(sel, { x: dx * 0.4, skewX: (rand() - 0.5) * 8, filter: `drop-shadow(${dx}px ${dy}px 0 ${a}) drop-shadow(${-dx}px ${-dy}px 0 ${b})` }, (i * dur) / steps);
      }
      t.set(sel, { x: 0, skewX: 0, filter: "none" }, dur);
      tl.add(t, at);
    },
    // A soft colored light sweeping across the frame (film light leak), between two times.
    lightLeak(tl, from, to, { color = "rgba(255,170,80,.55)", angle = 110 } = {}) {
      const el = layer("motion-leak", 45);
      el.style.background = `linear-gradient(${angle}deg, transparent 20%, ${color} 50%, transparent 80%)`;
      el.style.backgroundSize = "300% 100%";
      el.style.mixBlendMode = "screen";
      tl.fromTo(el, { opacity: 0, backgroundPosition: "100% 0" }, { opacity: 1, backgroundPosition: "0% 0", duration: (to - from) / 2, ease: "sine.in", immediateRender: false }, from)
        .to(el, { opacity: 0, duration: (to - from) / 2, ease: "sine.out" }, from + (to - from) / 2);
    },
    // Film grain over the whole frame (seeded per frame), optionally only between two times.
    grain({ opacity = 0.08, from = 0, to = Infinity, size = 2 } = {}) {
      const c = canvasLayer("motion-grain", 70);
      const ctx = c.getContext("2d");
      const w = Math.ceil(c.width / size), h = Math.ceil(c.height / size);
      const small = document.createElement("canvas"); small.width = w; small.height = h;
      const sctx = small.getContext("2d");
      const img = sctx.createImageData(w, h);
      Motion.every((t) => {
        if (t < from || t > to) { c.style.opacity = 0; return; }
        const r = mulberry(Math.round(t * 30) + 1);
        for (let i = 0; i < img.data.length; i += 4) { const v = r() * 255; img.data[i] = img.data[i + 1] = img.data[i + 2] = v; img.data[i + 3] = 255; }
        sctx.putImageData(img, 0, 0);
        ctx.imageSmoothingEnabled = false;
        ctx.drawImage(small, 0, 0, c.width, c.height);
        c.style.opacity = opacity;
        c.style.mixBlendMode = "overlay";
      });
    },

    // ---------- type ----------
    slam(tl, sel, at, { every = 0.25, from = 3.2, dur = 0.22 } = {}) {
      $$(`${sel} .w`).forEach((w, i) => {
        tl.fromTo(w, { opacity: 0, scale: from, filter: "blur(10px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: dur, ease: "power4.out" }, at + i * every);
      });
    },
    // Characters rise in one after another (or fall, with y negative).
    rise(tl, sel, at, { y = 60, stagger = 0.025, dur = 0.5, ease = "back.out(2)" } = {}) {
      tl.fromTo(chars(sel), { opacity: 0, y }, { opacity: 1, y: 0, duration: dur, stagger, ease }, at);
    },
    // Characters stretch from tall to normal.
    stretch(tl, sel, at, { from = 3, stagger = 0.02, dur = 0.45 } = {}) {
      tl.fromTo(chars(sel), { opacity: 0, scaleY: from, transformOrigin: "50% 100%" }, { opacity: 1, scaleY: 1, duration: dur, stagger, ease: "expo.out" }, at);
    },
    // A wave running through the characters between two times (already visible text).
    wave(tl, sel, from, to, { amp = 14, waves = 2, speed = 1.2 } = {}) {
      const cs = chars(sel), o = { p: 0 };
      tl.fromTo(o, { p: 0 }, { p: 1, duration: to - from, ease: "none", immediateRender: false,
        onUpdate: () => cs.forEach((c, i) => { c.style.transform = `translateY(${Math.sin((i / cs.length) * waves * Math.PI * 2 - o.p * (to - from) * speed * Math.PI * 2) * amp * Math.sin(o.p * Math.PI)}px)`; }) }, from);
    },
    // Decode: each character cycles through glyphs, then locks into place left to right (seeded).
    scramble(tl, sel, at, { dur = 0.9, glyphs = "!<>-_\\/[]{}=+*^?#ABCDEFGHJKLMNOPQRSTUVWXYZ0123456789" } = {}) {
      const cs = chars(sel), finals = cs.map((c) => c.textContent), o = { p: 0 };
      gsap.set(cs, { opacity: 0 }); // nothing shows before the decode starts
      tl.fromTo(o, { p: 0 }, { p: 1, duration: dur, ease: "none", immediateRender: false,
        onUpdate: () => cs.forEach((c, i) => {
          const lock = (i + 1) / cs.length;
          if (o.p >= lock || finals[i] === " ") { c.textContent = finals[i]; return; }
          c.textContent = glyphs[Math.floor(mulberry(i * 997 + Math.floor(o.p * dur * 30))() * glyphs.length)];
        }) }, at);
      tl.set(cs, { opacity: 1 }, at);
    },
    // Number ticker from `from` to `to` (formatting via fmt, e.g. n => n.toLocaleString()).
    countUp(tl, sel, at, { from = 0, to = 100, dur = 1.2, fmt = (n) => Math.round(n).toLocaleString(), ease = "power2.out" } = {}) {
      const el = $$(sel)[0], o = { n: from };
      tl.fromTo(o, { n: from }, { n: to, duration: dur, ease, immediateRender: false, onUpdate: () => { el.textContent = fmt(o.n); } }, at);
    },
    // Wipe an element in with a moving mask edge: dir "left" | "right" | "up" | "down" (the way the edge travels).
    // Four-corner polygons on both ends: Chromium shortens inset() values to fewer numbers than were written, so a
    // tween between two inset()s had nothing to match and showed nothing until the end.
    maskIn(tl, sel, at, { dir = "left", dur = 0.6, ease = "expo.inOut" } = {}) {
      const from = MASKS[dir];
      if (!from) throw new Error(`Motion.maskIn: dir must be left, right, up or down, not ${dir}`);
      gsap.set(sel, { clipPath: from }); // hidden before its start
      tl.fromTo(sel, { clipPath: from, opacity: 1 }, { clipPath: MASK_FULL, duration: dur, ease, immediateRender: false }, at);
    },
    marquee(tl, sel, from, to, { speed = 500, dir = -1 } = {}) {
      gsap.utils.toArray(sel).forEach((el) => (el.dataset.pitchBleed = "true")); // runs off the frame on purpose
      tl.fromTo(sel, { x: 0 }, { x: dir * speed * (to - from), duration: to - from, ease: "none" }, from);
    },

    // ---------- transitions (out scene, in scene, at = the cut) ----------
    // Crisp by default: a full-frame blur re-rasterizes every frame (slow headless renders, mushy smears).
    // blur: N opts back in for a small layer.
    whip(tl, outSel, inSel, at, { dir = "left", dist = 1400, dur = 0.32, blur = 0 } = {}) {
      const s = dir === "left" ? -1 : 1, axis = dir === "up" || dir === "down" ? "y" : "x", sv = dir === "up" ? -1 : s;
      const fx = (px) => (blur ? { filter: `blur(${px}px)` } : {});
      tl.to(outSel, { [axis]: sv * dist, ...fx(blur), duration: dur, ease: "power3.in" }, at - dur)
        .set(outSel, { opacity: 0, [axis]: 0, ...fx(0) }, at)
        .fromTo(inSel, { opacity: 1, [axis]: -sv * dist, ...fx(blur) }, { [axis]: 0, ...fx(0), duration: dur * 1.3, ease: "power3.out", immediateRender: false }, at);
    },
    push(tl, outSel, inSel, at, { dir = "left", dur = 0.6, ease = "expo.inOut" } = {}) {
      const W = stage().offsetWidth, H = stage().offsetHeight;
      const [ax, d] = { left: ["x", -W], right: ["x", W], up: ["y", -H], down: ["y", H] }[dir];
      tl.to(outSel, { [ax]: d, duration: dur, ease }, at - dur / 2)
        .set(outSel, { opacity: 0, [ax]: 0 }, at + dur / 2)
        .fromTo(inSel, { opacity: 1, [ax]: -d }, { [ax]: 0, duration: dur, ease, immediateRender: false }, at - dur / 2);
    },
    flip(tl, outSel, inSel, at, { axis = "Y", dur = 0.6, perspective = 1600 } = {}) {
      const r = `rotation${axis}`;
      tl.to(outSel, { [r]: 90, duration: dur / 2, ease: "power2.in", transformPerspective: perspective }, at - dur / 2)
        .set(outSel, { opacity: 0, [r]: 0 }, at)
        .fromTo(inSel, { opacity: 1, [r]: -90, transformPerspective: perspective }, { [r]: 0, duration: dur / 2, ease: "power2.out", immediateRender: false }, at);
    },
    // Two faces of a cube turning: both rotate about the cube's center (half a face-width behind the screen),
    // so they stay joined along the shared edge; backs are hidden and the cube pulls back slightly mid-turn.
    // dir "left": the cube turns to show its right face; "right": its left face.
    cube(tl, outSel, inSel, at, { dur = 0.8, perspective = 2400, dir = "left", pull = 0.22 } = {}) {
      const W = stage().offsetWidth, s = dir === "left" ? 1 : -1, t0 = at - dur / 2;
      const pivot = `50% 50% ${-W / 2}px`;
      tl.set([outSel, inSel], { transformOrigin: pivot, transformPerspective: perspective, backfaceVisibility: "hidden" }, t0)
        .set(inSel, { opacity: 1, rotationY: 90 * s }, t0)
        .to(outSel, { rotationY: -90 * s, duration: dur, ease: "power3.inOut" }, t0)
        .to(inSel, { rotationY: 0, duration: dur, ease: "power3.inOut" }, t0)
        // pull back by moving both faces away in depth together (scaling each face would split the shared edge)
        .to([outSel, inSel], { z: -W * pull, duration: dur / 2, ease: "power2.out" }, t0)
        .to([outSel, inSel], { z: 0, duration: dur / 2, ease: "power2.in" }, at)
        .set(outSel, { opacity: 0, rotationY: 0 }, at + dur / 2)
        .set([outSel, inSel], { transformOrigin: "50% 50% 0px" }, at + dur / 2);
    },
    // A circle opening from a point (fractions of the frame) to reveal the in scene.
    iris(tl, inSel, at, { x = 0.5, y = 0.5, dur = 0.7, ease = "power3.inOut" } = {}) {
      const p = `${x * 100}% ${y * 100}%`;
      tl.fromTo(inSel, { opacity: 1, clipPath: `circle(0% at ${p})` }, { clipPath: `circle(150% at ${p})`, duration: dur, ease, immediateRender: false }, at);
    },
    // Stripes slide away to reveal the in scene; stripes take `color` (use the design's accent).
    shutter(tl, inSel, at, { slices = 6, color = "#000", dur = 0.7, dir = "x" } = {}) {
      const box = layer("motion-shutter", 55);
      box.innerHTML = "";
      box.style.opacity = "1";
      const bars = [];
      for (let i = 0; i < slices; i++) {
        const b = document.createElement("div");
        Object.assign(b.style, dir === "x"
          ? { position: "absolute", left: 0, right: 0, top: `${(i / slices) * 100}%`, height: `${100 / slices + 0.2}%`, background: color, transformOrigin: i % 2 ? "100% 50%" : "0% 50%" }
          : { position: "absolute", top: 0, bottom: 0, left: `${(i / slices) * 100}%`, width: `${100 / slices + 0.2}%`, background: color, transformOrigin: i % 2 ? "50% 100%" : "50% 0%" });
        box.append(b); bars.push(b);
      }
      const prop = dir === "x" ? "scaleX" : "scaleY";
      gsap.set(bars, { [prop]: 0 }); // hidden until the cut: built closed, not covering earlier frames
      tl.fromTo(bars, { [prop]: 0 }, { [prop]: 1, duration: dur / 2, stagger: 0.03, ease: "power3.in", immediateRender: false }, at - dur / 2)
        .set(inSel, { opacity: 1 }, at)
        .to(bars, { [prop]: 0, duration: dur / 2, stagger: 0.03, ease: "power3.out", transformOrigin: (i) => (i % 2 ? (dir === "x" ? "0% 50%" : "50% 0%") : (dir === "x" ? "100% 50%" : "50% 100%")) }, at);
    },
    through(tl, sel, at, { dur = 0.5, to = 6 } = {}) {
      tl.to(sel, { scale: to, opacity: 0, duration: dur, ease: "power3.in" }, at);
    },

    // ---------- camera ----------
    // Tilt a device/screenshot in 3D and settle (or keep orbiting slowly with hold).
    tilt3d(tl, sel, at, { rx = 18, ry = -28, rz = 4, dur = 1.2, perspective = 1800, settle = true } = {}) {
      tl.set(sel, { transformPerspective: perspective }, at);
      if (settle) tl.fromTo(sel, { rotationX: rx, rotationY: ry, rotationZ: rz }, { rotationX: 0, rotationY: 0, rotationZ: 0, duration: dur, ease: "expo.out", immediateRender: false }, at);
      else tl.fromTo(sel, { rotationX: 0, rotationY: 0 }, { rotationX: rx, rotationY: ry, rotationZ: rz, duration: dur, ease: "sine.inOut", immediateRender: false }, at);
    },
    // Layers drifting at different speeds between two times (depth: 0 = far, 1 = near).
    parallax(tl, layers, from, to, { dist = 260, axis = "x" } = {}) {
      layers.forEach(([sel, depth]) => tl.fromTo(sel, { [axis]: dist * depth }, { [axis]: -dist * depth, duration: to - from, ease: "none", immediateRender: false }, from));
    },
    // Rack focus: blur out one layer while another comes sharp. Use it on a card or a screenshot, never on a
    // full-frame layer (render.cjs prints SLOW RENDER for that); for scene changes use push, maskIn or iris.
    focus(tl, outSel, inSel, at, { dur = 0.6, blur = 14 } = {}) {
      if (outSel) tl.to(outSel, { filter: `blur(${blur}px)`, opacity: 0.6, duration: dur, ease: "power2.inOut" }, at);
      if (inSel) tl.fromTo(inSel, { filter: `blur(${blur}px)` }, { filter: "blur(0px)", duration: dur, ease: "power2.inOut", immediateRender: false }, at);
    },
    // Slow push (dolly) on an element between two times.
    dolly(tl, sel, from, to, { scale = 1.12, ease = "sine.inOut" } = {}) {
      tl.fromTo(sel, { scale: 1 }, { scale, duration: to - from, ease, immediateRender: false }, from);
    },

    // ---------- shapes ----------
    // Draw an SVG path/line/circle stroke on (set stroke styles in the design).
    draw(tl, sel, at, { dur = 0.8, ease = "power2.inOut" } = {}) {
      $$(sel).forEach((p) => {
        const len = p.getTotalLength ? p.getTotalLength() : 1000;
        gsap.set(p, { strokeDasharray: len, strokeDashoffset: len, opacity: 0 }); // undrawn (and no round-cap dot) before its start
        tl.set(p, { opacity: 1 }, at).fromTo(p, { strokeDashoffset: len }, { strokeDashoffset: 0, duration: dur, ease, immediateRender: false }, at);
      });
    },
    // Particle burst from a point (fractions of the frame), seeded; colors from the design.
    // Defaults are sized for 1080p: big pieces, a wide spread and a soft glow so it reads as a celebration, not specks.
    // Use light, saturated colors from the design; dark colors disappear against dark backgrounds.
    burst(at, { x = 0.5, y = 0.5, count = 70, colors = ["#fff"], speed = 1500, life = 1.3, size = 22, gravity = 1200, seed = 3, glow = 14 } = {}) {
      const c = canvasLayer("motion-burst", 65), ctx = c.getContext("2d");
      const r = mulberry(seed), parts = [];
      for (let i = 0; i < count; i++) {
        const a = r() * Math.PI * 2, v = speed * (0.35 + r() * 0.65);
        parts.push({ vx: Math.cos(a) * v, vy: Math.sin(a) * v - speed * 0.3, s: size * (0.4 + r() * 0.8), col: colors[i % colors.length], rot: r() * 6 });
      }
      const bursts = (c._bursts = c._bursts || []);
      bursts.push({ at, x: x * c.width, y: y * c.height, parts, life, gravity, glow });
      if (!c._ticking) {
        c._ticking = true;
        Motion.every((t) => {
          ctx.clearRect(0, 0, c.width, c.height);
          bursts.forEach((b) => {
            const dt = t - b.at;
            if (dt < 0 || dt > b.life) return;
            const fade = Math.pow(1 - dt / b.life, 0.6);
            ctx.shadowBlur = b.glow;
            b.parts.forEach((p) => {
              ctx.globalAlpha = fade;
              ctx.fillStyle = p.col;
              ctx.shadowColor = p.col;
              const px = b.x + p.vx * dt, py = b.y + p.vy * dt + 0.5 * b.gravity * dt * dt;
              ctx.save(); ctx.translate(px, py); ctx.rotate(p.rot + dt * 6); ctx.fillRect(-p.s / 2, -p.s / 4, p.s, p.s / 2); ctx.restore();
            });
          });
          ctx.globalAlpha = 1;
          ctx.shadowBlur = 0;
        });
      }
    },

    // ---------- UI ----------
    // A cursor gliding through points [x, y, t, click?] (stage pixels); clicks leave a ripple; it hides at `until`
    // (default 0.6 s after the last point) so it never lingers into the next scene.
    // `sel` is an absolutely positioned element; if it's empty, a high-contrast arrow pointer is drawn in it
    // (white with a dark outline, readable on light and dark screens). Pass `fill`/`stroke` to match the design.
    cursor(tl, sel, points, { ripple = "rgba(255,255,255,.95)", ring = "rgba(0,0,0,.55)", dur = 0.45, until = null, fill = "#fff", stroke = "#111", size = 34 } = {}) {
      const el = $$(sel)[0];
      if (!el.innerHTML.trim()) {
        el.innerHTML = `<svg width="${size}" height="${size * 1.25}" viewBox="0 0 24 30" style="display:block;overflow:visible;filter:drop-shadow(0 2px 3px rgba(0,0,0,.45))"><path d="M2 2 L2 24 L8 18.5 L12.5 28 L16.5 26.2 L12 17 L20 17 Z" fill="${fill}" stroke="${stroke}" stroke-width="2" stroke-linejoin="round"/></svg>`;
        Object.assign(el.style, { width: "auto", height: "auto", background: "none", borderRadius: "0", border: "none" });
      }
      Object.assign(el.style, { pointerEvents: "none", zIndex: el.style.zIndex || "90" });
      Object.assign(el.dataset, { pitchOverlap: "ok", pitchOverlay: "ok" }); // meant to sit on top of the UI (stills.cjs --audit)
      gsap.set(el, { opacity: 0 });
      tl.set(el, { x: points[0][0], y: points[0][1], opacity: 1 }, points[0][2]);
      for (let i = 1; i < points.length; i++) {
        const [x, y, t, click] = points[i];
        const prev = points[i - 1][2];
        tl.to(el, { x, y, duration: Math.max(0.15, t - prev - 0.05), ease: "power2.inOut" }, prev);
        if (click) {
          tl.to(el, { scale: 0.85, duration: 0.08, yoyo: true, repeat: 1 }, t);
          const rp = document.createElement("div");  // two-tone ring: visible on light and dark screens
          Object.assign(rp.style, { position: "absolute", left: `${x - 34}px`, top: `${y - 34}px`, width: "68px", height: "68px", borderRadius: "50%",
            border: `4px solid ${ripple}`, boxShadow: `0 0 0 3px ${ring}, inset 0 0 0 3px ${ring}`, opacity: 0, pointerEvents: "none", zIndex: 89 });
          Object.assign(rp.dataset, { pitchOverlap: "ok", pitchOverlay: "ok" });
          stage().append(rp);
          tl.fromTo(rp, { opacity: 1, scale: 0.2 }, { opacity: 0, scale: 1.5, duration: dur, ease: "power2.out", immediateRender: false }, t);
        }
      }
      const end = until ?? points[points.length - 1][2] + 0.6;
      tl.to(el, { opacity: 0, duration: 0.15 }, end);
    },

    // ---------- audio-reactive ----------
    // Drive a CSS property from the music's energy (an envelope from beatgrid.py --envelope, loaded as window.ENV).
    // map(v) turns energy 0..1 into a style string, e.g. v => `scale(${1 + v * 0.3})` for "transform".
    // band "bass" follows the kick (clear pulses); "values" the whole mix (smoother). gamma > 1 sharpens the peaks,
    // so the pulse reads as a beat rather than a wobble.
    react(sel, prop, map, { env = window.ENV, from = 0, to = Infinity, offset = 0, band = "bass", gamma = 2 } = {}) {
      if (!env) { console.warn("Motion.react: no envelope (beatgrid.py --envelope)"); return; }
      const els = $$(sel);
      Motion.every((t) => {
        if (t < from || t > to) return;
        const vals = env[band] || env.values;
        const i = Math.min(vals.length - 1, Math.max(0, Math.round((t + offset) * env.fps)));
        const v = Math.pow(vals[i], gamma);
        els.forEach((el) => { el.style[prop] = map(v); });
      });
    },
  };
})();
