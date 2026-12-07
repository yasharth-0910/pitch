// pitch block: a 3D perspective wall of real screenshots in masonry columns, drifting in depth. Turns static
// capture.cjs shots into motion without faking anything. Pure function of time; column offsets and speeds are seeded.
// Load after motion.js (it registers with Motion.every):  <script src="wall.js"></script>
// In scene.html: <div id="wall" class="abs" style="inset: 0"></div>
// In scene.js:
//   const wall = Wall.mount($("#wall"), { shots: ["shots/home.png", "shots/result.png", "shots/settings.png"],
//     cols: 3, gap: 28, tiltX: 50, tiltZ: -22, depth: -200, drift: 55, from: b(8), seed: 4, repeat: 3 });
//   drift: px per second (columns alternate direction, each a seeded 70 to 130% of it); sway: degrees of slow camera
//   sway (default 1.2). Frame the shots from the design: style "#wall img" (radius, border, shadow). The block only
//   lays out and moves them. Use the wall as a backdrop or a transition beat, then cut to one shot, legible.
(function () {
  const mul = (a) => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

  window.Wall = {
    mount(el, { shots = [], cols = 3, gap = 28, tiltX = 50, tiltZ = -22, depth = -200, drift = 55, sway = 1.2, from = 0, seed = 1, repeat = 3, perspective = 1800 } = {}) {
      Object.assign(el.style, { perspective: perspective + "px", overflow: "hidden" });
      el.dataset.pitchBleed = "true"; // bleeds past the frame on purpose (stills.cjs --audit)
      el.dataset.pitchLayer = "bg"; // a backdrop: tiles overlap in perspective, and type may sit on top of it
      const plane = document.createElement("div");
      Object.assign(plane.style, { position: "absolute", left: "-30%", top: "-60%", width: "160%", height: "220%", display: "flex",
        gap: gap + "px", transformStyle: "preserve-3d", transformOrigin: "50% 50%" });
      el.append(plane);
      const columns = [];
      for (let c = 0; c < cols; c++) {
        const col = document.createElement("div");
        Object.assign(col.style, { flex: "1", display: "flex", flexDirection: "column", gap: gap + "px" });
        for (let r = 0; r < repeat; r++) shots.forEach((_, i) => {
          const img = new Image();
          img.src = shots[(i + c) % shots.length];
          img.alt = "";
          img.decoding = "sync"; // decoded before its first paint, so the first frame (the poster) is complete
          Object.assign(img.style, { width: "100%", display: "block" });
          col.append(img);
        });
        plane.append(col);
        const rnd = mul(seed * 101 + c);
        columns.push({ col, dir: c % 2 ? 1 : -1, speed: drift * (0.7 + 0.6 * rnd), offset: -400 * mul(seed * 31 + c * 7) });
      }
      const render = (t) => {
        const dt = Math.max(0, t - from);
        plane.style.transform = `translateZ(${depth}px) rotateX(${tiltX}deg) rotateZ(${tiltZ + sway * Math.sin(dt * 0.35 + seed)}deg)`;
        for (const k of columns) k.col.style.transform = `translateY(${(k.offset + k.dir * k.speed * dt).toFixed(2)}px)`;
      };
      render(0);
      if (window.Motion) Motion.every(render);
      return { render, el: plane };
    },
  };
})();
