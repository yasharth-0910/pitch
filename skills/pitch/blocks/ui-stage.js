// pitch block: a staged 3D UI frame. A real capture (one image) or a frame sequence (captured frames of a real flow)
// sits in a lit 3D world: tilted on a perspective(1200px) camera that keeps drifting, a soft shadow under it, a
// vignette around it, a vector cursor that glides and clicks with a ripple, smooth eased scrolling, and a match-cut
// zoom with an element lift-off into the next scene. No browser chrome, no debug bars: crop captures to the product.
// A pure function of time (registers with Motion.every). Load after motion.js:  <script src="ui-stage.js"></script>
// In scene.html: <div id="ui" class="abs" style="inset: 0"></div>
// In scene.js:
//   const ui = UIStage.mount($("#ui"), { src: "shots/app.png", from: b(4), to: b(12), size: 0.72, aspect: 16 / 10,
//     tilt: [8, -14], tiltTo: [2, -4], push: 1.045,
//     cursor: [[0.2, 0.3, b(5)], [0.62, 0.41, b(6), true]],         // x, y (fractions of the screen), time, click?
//     scroll: [[b(7), 0], [b(8), 0.35]],                             // time, share of the extra image height scrolled
//     lift: { at: b(10), dur: 0.8, rect: [0.55, 0.36, 0.3, 0.12] },  // x, y, w, h of the element (fractions of the screen)
//     theme: { shadow: "rgba(0,0,0,.55)", vignette: "rgba(0,0,0,.55)", light: "rgba(255,255,255,.10)", cursor: "#fff", ripple: "#fff", radius: 14 } });
//   frames: ["f/001.png", ...] with fps instead of src plays a captured flow (frame i shows from from + i / fps).
//   footage: { src: "footage/login", speed, crop, align, offset } instead of src plays a record.cjs or clips.py recording
//   through blocks/footage.js (load footage.js and the recording's manifest.js first): frame-exact, with its speed ramps,
//   focal crop and alignEvent; leave aspect and cursor out to take the recording's own (its pointer path and clicks).
//   overscan: "auto" (default) | true | false. Inside a Motion.camera world a full-frame stage overscans its vignette 25% so the tilt
//   never shows its edge; a stage in a card or split pane stays clipped to its own box (true forces the overscan, false never).
//   ui.clicks: the click times, for sfx("tactile-click", t). ui.liftEnd: when the lifted element fills the frame: cut
//   there to the next scene that starts on the same element (the match cut).
(function () {
  const clamp01 = (v) => Math.max(0, Math.min(1, v));
  const ease = (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2);
  const smooth = (p) => p * p * (3 - 2 * p);
  const div = (style) => { const d = document.createElement("div"); Object.assign(d.style, { position: "absolute" }, style); return d; };
  const mark = (el) => { Object.assign(el.dataset, { pitchOverlap: "ok", pitchOverlay: "ok" }); return el; };

  window.UIStage = {
    mount(el, { src, frames, footage, fps = 30, from = 0, to = from + 6, size = 0.72, aspect, tilt = [8, -14], tiltTo = [2, -4], push = 1.045,
      perspective = 1200, cursor, scroll = [], lift = null, fill = 0.8, theme = {}, overscan = "auto" } = {}) {
      const th = { shadow: "rgba(0,0,0,.55)", vignette: "rgba(0,0,0,.55)", light: "rgba(255,255,255,.10)", cursor: "#fff", ripple: "#fff", radius: 14, ...theme };
      if (footage && !window.Footage) throw new Error("UIStage: load footage.js before ui-stage.js to stage footage");
      const shots = footage ? [] : frames && frames.length ? frames : [src];
      Object.assign(el.style, { overflow: "hidden", perspective: `${perspective}px` });
      const page = div({ left: "0", top: "0", width: "100%" });
      const film = footage ? Footage.mount(page, { from, ...footage, auto: false }) : null;
      aspect = aspect ?? (film ? film.aspect : 16 / 10);
      cursor = cursor ?? (film ? film.cursor : []);
      const W = el.offsetWidth * size, H = W / aspect;
      const rig = div({ left: "50%", top: "50%", width: `${W}px`, height: `${H}px`, transformStyle: "preserve-3d" });
      const screen = div({ inset: "0", overflow: "hidden", borderRadius: `${th.radius}px`, boxShadow: `0 ${H * 0.08}px ${H * 0.16}px -${H * 0.04}px ${th.shadow}`, background: "#000" });
      const imgs = shots.map((s, i) => {
        const img = new Image();
        img.src = s; img.alt = ""; img.decoding = "sync";
        Object.assign(img.style, { display: "block", width: "100%", position: i ? "absolute" : "relative", left: "0", top: "0" });
        page.append(img);
        return img;
      });
      const light = mark(div({ inset: "0", pointerEvents: "none" }));
      const dim = mark(div({ inset: "0", background: "#000", opacity: "0", pointerEvents: "none" }));
      const arrow = mark(div({ left: "0", top: "0", width: "22px", height: "28px", opacity: "0", zIndex: "5", transformOrigin: "2px 2px" }));
      arrow.innerHTML = `<svg width="22" height="28" viewBox="0 0 24 30" style="display:block;overflow:visible"><path d="M2 2 L2 24 L8 18.5 L12.5 28 L16.5 26.2 L12 17 L20 17 Z" fill="${th.cursor}" stroke="#111" stroke-width="2" stroke-linejoin="round"/></svg>`;
      const ripple = mark(div({ left: "0", top: "0", width: "0", height: "0", borderRadius: "50%", border: `3px solid ${th.ripple}`, boxShadow: "0 0 0 2px rgba(0,0,0,.45)", opacity: "0", zIndex: "4" }));
      screen.append(page, light, dim, ripple, arrow);
      const crop = lift ? mark(div({ borderRadius: `${th.radius * 0.6}px`, backgroundRepeat: "no-repeat", opacity: "0", boxShadow: `0 0 0 0 ${th.shadow}`, overflow: "hidden" })) : null;
      // footage lifts a copy of its own canvas: the same pixels as the screen under it, frame for frame
      const liftCv = crop && film ? document.createElement("canvas") : null;
      if (liftCv) {
        const k = film.canvas.width / W;
        Object.assign(liftCv, { width: Math.max(1, Math.round(lift.rect[2] * W * k)), height: Math.max(1, Math.round(lift.rect[3] * H * k)) });
        Object.assign(liftCv.style, { display: "block", width: "100%", height: "100%" });
        crop.append(liftCv);
      }
      rig.append(screen);
      if (crop) rig.append(crop);
      const vignette = div({ inset: "0", pointerEvents: "none", background: `radial-gradient(ellipse at 50% 45%, transparent 45%, ${th.vignette} 100%)` });
      Object.assign(vignette.dataset, { pitchLayer: "bg", pitchBleed: "true" });
      let decided = false;
      el.append(rig, vignette);

      const clicks = cursor.filter((p) => p[3]).map((p) => p[2]);
      const liftEnd = lift ? lift.at + (lift.dur ?? 0.8) : null;
      const scrollAt = (t) => {
        if (!scroll.length) return 0;
        if (t <= scroll[0][0]) return scroll[0][1];
        for (let i = 1; i < scroll.length; i++) {
          const [t0, y0] = scroll[i - 1], [t1, y1] = scroll[i];
          if (t <= t1) return y0 + (y1 - y0) * ease(clamp01((t - t0) / Math.max(t1 - t0, 1e-4)));
        }
        return scroll[scroll.length - 1][1];
      };
      const pointer = (t) => { // [x, y] in screen px, or null when hidden
        if (!cursor.length || t < cursor[0][2] - 0.15 || t > cursor[cursor.length - 1][2] + 0.6) return null;
        let i = cursor.findIndex((p) => p[2] > t);
        if (i === -1) i = cursor.length;
        if (i === 0) return [cursor[0][0] * W, cursor[0][1] * H];
        const a = cursor[i - 1], b = cursor[Math.min(i, cursor.length - 1)];
        const p = i >= cursor.length ? 1 : ease(clamp01((t - a[2]) / Math.max(b[2] - a[2] - 0.05, 0.1)));
        const arc = Math.sin(Math.PI * p) * Math.min(40, Math.hypot((b[0] - a[0]) * W, (b[1] - a[1]) * H) * 0.12);
        return [(a[0] + (b[0] - a[0]) * p) * W + arc, (a[1] + (b[1] - a[1]) * p) * H];
      };

      const render = (t) => {
        // Inside a Motion.camera world the tilt would show the vignette's edge: overscan it, same darkness at the frame edge.
        // Only when this stage fills the camera's world (or overscan: true): in a card or split pane it stays clipped to its own box.
        if (!decided) {
          let cam = null;
          for (let n = el; n && !cam; n = n.parentElement) if (n._camMain) cam = n;
          if (cam) {
            decided = true;
            const full = el.offsetWidth >= cam.offsetWidth * 0.98 && el.offsetHeight >= cam.offsetHeight * 0.98;
            if (overscan === true || (overscan !== false && full)) {
              el.style.overflow = "visible";
              Object.assign(vignette.style, { inset: "-25%", background: `radial-gradient(ellipse at 50% 46.67%, transparent 30%, ${th.vignette} 66.7%)` });
            }
          }
        }
        const fi = Math.max(0, Math.min(shots.length - 1, Math.floor((t - from) * fps + 1e-6)));
        if (film) film.seek(t);
        else imgs.forEach((img, i) => { img.style.visibility = i === fi ? "visible" : "hidden"; });
        const extra = Math.max(0, page.offsetHeight - H), sy = scrollAt(t) * extra;
        page.style.transform = `translateY(${(-sy).toFixed(2)}px)`;
        // the camera: a continuous push, the tilt easing toward tiltTo, the light following the tilt
        const p = smooth(clamp01((t - from) / Math.max(to - from, 1e-4)));
        let rx = tilt[0] + (tiltTo[0] - tilt[0]) * p, ry = tilt[1] + (tiltTo[1] - tilt[1]) * p, s = 1 + (push - 1) * p, x = 0, y = 0;
        light.style.background = `linear-gradient(${(135 + ry * 3).toFixed(1)}deg, ${th.light}, transparent 55%)`;
        // the lift: the element rises off the screen and the camera match-cuts onto it until it fills the frame
        if (lift) {
          const q = smooth(clamp01((t - lift.at) / Math.max(liftEnd - lift.at, 1e-4)));
          const [lx, ly, lw, lh] = lift.rect;
          const S = Math.min((fill * el.offsetWidth) / (lw * W), (fill * el.offsetHeight) / (lh * H));
          const cx = (lx + lw / 2 - 0.5) * W, cy = (ly + lh / 2 - 0.5) * H;
          rx *= 1 - q; ry *= 1 - q;
          s = s + (S - s) * q;
          x = -cx * s * q; y = -cy * s * q;
          Object.assign(crop.style, { left: `${lx * W}px`, top: `${ly * H}px`, width: `${lw * W}px`, height: `${lh * H}px`,
            backgroundImage: film ? "none" : `url("${shots[fi]}")`, backgroundSize: `${W}px auto`, backgroundPosition: `${-lx * W}px ${-(ly * H + sy)}px`,
            opacity: t >= lift.at ? "1" : "0", transform: `translateZ(${(60 * q).toFixed(2)}px)`,
            boxShadow: `0 ${(24 * q).toFixed(1)}px ${(48 * q).toFixed(1)}px -8px ${th.shadow}` });
          dim.style.opacity = (0.55 * q).toFixed(3);
          if (liftCv && t >= lift.at) {
            const k = film.canvas.width / W;
            liftCv.getContext("2d").drawImage(film.canvas, lx * W * k, (ly * H + sy) * k, lw * W * k, lh * H * k, 0, 0, liftCv.width, liftCv.height);
          }
        }
        rig.style.transform = `translate(-50%, -50%) translate(${x.toFixed(2)}px, ${y.toFixed(2)}px) scale(${s.toFixed(5)}) rotateX(${rx.toFixed(3)}deg) rotateY(${ry.toFixed(3)}deg)`;
        // the cursor and its click ripple
        const pt = pointer(t);
        arrow.style.opacity = pt ? "1" : "0";
        if (pt) {
          const press = clicks.some((c) => t >= c && t < c + 0.12) ? 0.85 : 1;
          arrow.style.transform = `translate(${(pt[0] - 2).toFixed(1)}px, ${(pt[1] - 2).toFixed(1)}px) scale(${press})`;
        }
        const last = [...clicks].reverse().find((c) => t >= c);
        const r = last == null ? 1 : clamp01((t - last) / 0.5);
        ripple.style.opacity = r < 1 ? (0.8 * (1 - r)).toFixed(3) : "0";
        if (r < 1) {
          const cp = cursor.find((c) => c[2] === last), R = 6 + 34 * (1 - Math.pow(1 - r, 3));
          Object.assign(ripple.style, { width: `${2 * R}px`, height: `${2 * R}px`, transform: `translate(${(cp[0] * W - R).toFixed(1)}px, ${(cp[1] * H - R).toFixed(1)}px)` });
        }
      };
      render(from);
      if (window.Motion) Motion.every(render);
      return { render, el: rig, screen, clicks, liftEnd, footage: film };
    },
  };
})();
