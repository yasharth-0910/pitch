// pitch block: polarity-flip cards and micro-metadata counters, in a strict 3-color system (ink, paper, accent).
// Flips are instant and crisp (no fades): a pure function of time. Load after motion.js:  <script src="polarity.js"></script>
// Polarity.mount(el, { colors: ["#121417", "#f2f0ea", "#ff5a1f"], flips: [b(8), b(12)], states: ["paper", "ink", "accent"] })
//   colors: [ink, paper, accent]. Before the first flip el shows states[0], after flip i states[i + 1] (cycling).
//   It sets --pol-bg, --pol-fg and --pol-hi on el (and its background and color): style children with them,
//   e.g. .tag { color: var(--pol-hi) }. paper = paper bg, ink text; ink = ink bg, paper text; accent = accent bg, ink text.
//   Pair each flip with sfx("polarity-snap", t).
// Polarity.counter(el, { at: [b(8), b(12), b(16)], total: 3, pad: 2, sep: " / ", labels: ["CLI", "0.8 s", "MIT"], roll: 0.14 })
//   "01 / 03" stepping at each time, the digits rolling up for `roll` s. labels[i]: a real tool, metric or license name
//   for step i (plain text), shown in a .pol-label span. Pair each step with sfx("ui-pop", t, 0.4).
(function () {
  const STATES = {
    paper: ([ink, paper, accent]) => [paper, ink, accent],
    ink: ([ink, paper, accent]) => [ink, paper, accent],
    accent: ([ink, paper, accent]) => [accent, ink, paper],
  };
  const tick = (fn) => { if (window.Motion) Motion.every(fn); };
  const count = (times, t) => times.filter((x) => x <= t).length;

  window.Polarity = {
    mount(el, { colors, flips = [], states = ["paper", "ink", "accent"] } = {}) {
      if (!colors || colors.length !== 3) throw new Error("Polarity.mount needs exactly 3 colors: [ink, paper, accent]");
      const render = (t) => {
        const [bg, fg, hi] = STATES[states[count(flips, t) % states.length]](colors);
        el.style.setProperty("--pol-bg", bg);
        el.style.setProperty("--pol-fg", fg);
        el.style.setProperty("--pol-hi", hi);
        el.style.background = bg;
        el.style.color = fg;
      };
      render(-1e9);
      tick(render);
      return { render };
    },
    counter(el, { at = [], total, pad = 2, sep = " / ", labels = [], roll = 0.14 } = {}) {
      total = total ?? at.length;
      const fmt = (n) => String(n).padStart(pad, "0");
      el.textContent = "";
      const mk = (cls, text = "") => { const s = document.createElement("span"); s.className = cls; s.textContent = text; return s; };
      const win = mk("pol-n"), stack = mk("pol-stack"), prev = mk("pol-prev"), cur = mk("pol-cur");
      for (const s of [prev, cur]) Object.assign(s.style, { display: "block", height: "1.15em" });
      Object.assign(win.style, { display: "inline-block", overflow: "hidden", height: "1.15em", verticalAlign: "bottom", lineHeight: "1.15em" });
      win.dataset.pitchBleed = "true"; // the hidden previous number is meant to be clipped
      Object.assign(stack.style, { display: "flex", flexDirection: "column" });
      stack.append(prev, cur);
      win.append(stack);
      const label = mk("pol-label");
      label.style.marginLeft = "0.8em";
      el.append(win, mk("pol-sep", sep), mk("pol-total", fmt(total)), label);
      el.style.fontVariantNumeric = "tabular-nums";
      const render = (t) => {
        const c = count(at, t), k = Math.max(1, c);
        const since = c ? t - at[c - 1] : 1e9;
        const p = Math.max(0, Math.min(1, since / roll));
        const e = 1 - Math.pow(1 - p, 3);
        prev.textContent = fmt(Math.max(1, k - 1));
        cur.textContent = fmt(k);
        stack.style.transform = `translateY(${(k > 1 && p < 1 ? -e * 50 : -50).toFixed(2)}%)`;
        label.textContent = labels[k - 1] ?? "";
        el.dataset.label = labels[k - 1] ?? "";
      };
      render(-1e9);
      tick(render);
      return { render };
    },
  };
})();
