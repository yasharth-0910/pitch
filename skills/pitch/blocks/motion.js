// pitch block: high-energy motion moves for `bold` and `wild` videos. Mechanics only; colors, type and
// which moves to use come from the design pass. Every move is a GSAP tween on the paused timeline, so it is
// seekable frame by frame. Random-looking moves use a seeded generator, so a render is identical every time.
// Load after gsap and before scene.js:  <script src="motion.js"></script>
// Use in scene.js:  Motion.slam(tl, "#c1", b(0)); Motion.whip(tl, "#sceneA", "#sceneB", b(8)); ...
// Moves that bring something in use immediateRender: false, so nothing changes before its start time.
// Safety: flashes are limited to 3 per second (photosensitive viewers, WCAG 2.3.1); extra ones are skipped.
(function () {
  let seed = 7;
  const rand = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const flashes = [];

  function overlay(color) {
    let el = document.getElementById("motion-flash");
    if (!el) {
      el = document.createElement("div");
      el.id = "motion-flash";
      Object.assign(el.style, { position: "absolute", inset: "0", pointerEvents: "none", opacity: "0", zIndex: "50" });
      document.getElementById("stage").append(el);
    }
    el.style.background = color;
    return el;
  }

  window.Motion = {
    seed(n) { seed = n; },

    // Quick zoom punch on a beat, then settle back.
    punch(tl, sel, at, { scale = 1.08, dur = 0.3 } = {}) {
      tl.fromTo(sel, { scale }, { scale: 1, duration: dur, ease: "expo.out", immediateRender: false }, at);
    },

    // Camera shake: seeded jitter that decays.
    shake(tl, sel, at, { amp = 12, dur = 0.35, steps = 8 } = {}) {
      const t = gsap.timeline();
      for (let i = 0; i < steps; i++) {
        const k = 1 - i / steps;
        t.to(sel, { x: (rand() - 0.5) * 2 * amp * k, y: (rand() - 0.5) * 2 * amp * k, rotation: (rand() - 0.5) * 1.2 * k, duration: dur / steps, ease: "none" });
      }
      t.to(sel, { x: 0, y: 0, rotation: 0, duration: dur / steps, ease: "none" });
      tl.add(t, at);
    },

    // Full-frame flash on a hit (the drop, a stamp). Capped at 3 per second.
    flash(tl, at, { color = "#fff", dur = 0.14, peak = 0.85 } = {}) {
      if (flashes.filter((f) => Math.abs(f - at) < 1).length >= 3) { console.warn(`Motion.flash at ${at}s skipped: max 3 per second`); return; }
      flashes.push(at);
      const el = overlay(color);
      tl.fromTo(el, { opacity: peak }, { opacity: 0, duration: dur, ease: "power2.out", immediateRender: false }, at);
    },

    // Whip pan: the old scene flies out with motion blur, the new one arrives from the other side.
    whip(tl, outSel, inSel, at, { dir = "left", dist = 1400, dur = 0.32 } = {}) {
      const s = dir === "left" ? -1 : 1, axis = dir === "up" || dir === "down" ? "y" : "x", sv = dir === "up" ? -1 : s;
      tl.to(outSel, { [axis]: sv * dist, filter: "blur(24px)", duration: dur, ease: "power3.in" }, at - dur)
        .set(outSel, { opacity: 0, [axis]: 0, filter: "blur(0px)" }, at)
        .fromTo(inSel, { opacity: 1, [axis]: -sv * dist, filter: "blur(24px)" }, { [axis]: 0, filter: "blur(0px)", duration: dur * 1.3, ease: "power3.out", immediateRender: false }, at);
    },

    // Kinetic type: words of a .cap slam in from huge, one per beat (or per `every` seconds).
    slam(tl, sel, at, { every = 0.25, from = 3.2, dur = 0.22 } = {}) {
      document.querySelectorAll(`${sel} .w`).forEach((w, i) => {
        tl.fromTo(w, { opacity: 0, scale: from, filter: "blur(10px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: dur, ease: "power4.out" }, at + i * every);
      });
    },

    // Glitch: seeded RGB-split jitter on an element for `dur` seconds (works on text and images).
    glitch(tl, sel, at, { dur = 0.3, amp = 10, steps = 6, a = "rgba(255,0,80,.85)", b = "rgba(0,220,255,.85)" } = {}) {
      const t = gsap.timeline();
      for (let i = 0; i < steps; i++) {
        const dx = (rand() - 0.5) * 2 * amp, dy = (rand() - 0.5) * amp * 0.5;
        t.set(sel, { x: dx * 0.4, skewX: (rand() - 0.5) * 8, filter: `drop-shadow(${dx}px ${dy}px 0 ${a}) drop-shadow(${-dx}px ${-dy}px 0 ${b})` }, (i * dur) / steps);
      }
      t.set(sel, { x: 0, skewX: 0, filter: "none" }, dur);
      tl.add(t, at);
    },

    // 3D card flip from one scene to the next.
    flip(tl, outSel, inSel, at, { axis = "Y", dur = 0.6, perspective = 1600 } = {}) {
      const r = `rotation${axis}`;
      tl.to(outSel, { [r]: 90, duration: dur / 2, ease: "power2.in", transformPerspective: perspective }, at - dur / 2)
        .set(outSel, { opacity: 0, [r]: 0 }, at)
        .fromTo(inSel, { opacity: 1, [r]: -90, transformPerspective: perspective }, { [r]: 0, duration: dur / 2, ease: "power2.out", immediateRender: false }, at);
    },

    // Endless strip (repeated words or screenshots) moving across the frame between two times.
    marquee(tl, sel, from, to, { speed = 500, dir = -1 } = {}) {
      tl.fromTo(sel, { x: 0 }, { x: dir * speed * (to - from), duration: to - from, ease: "none" }, from);
    },

    // Zoom through: scale an element up past the camera to reveal what's behind it.
    through(tl, sel, at, { dur = 0.5, to = 6 } = {}) {
      tl.to(sel, { scale: to, opacity: 0, duration: dur, ease: "power3.in" }, at);
    },
  };
})();
