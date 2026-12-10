// pitch block: word-by-word captions synced to the voice (or to the beat when there's no voice).
// Timings come from scripts/captions.py (window.WORDS). Load after motion.js:
//   <script src="motion.js"></script> <script src="captions.js"></script> <script src="short-words.js"></script>
// In scene.js:  Captions.mount($("#subs"), WORDS, { style: "karaoke", chunk: 3 });
// Styles (mechanics only; colors, font, size, the highlight box's look come from the design's CSS):
//   karaoke    the phrase shows; the spoken word gets .on, earlier words .past
//   pop        words appear as they're spoken; the newest pops in (scale) and gets .on
//   highlight  the phrase shows; an element .cap-box slides behind the spoken word (style .cap-box in CSS)
//   one        one word at a time, the current one only (kinetic, big type)
// Phrases break after `chunk` words or at punctuation. Each frame is a pure function of time (Motion.every).
// Legibility, every frame: each word (the spoken one too) is measured against what is really under it (the caption's
// plate, then the page beneath) and, under `contrast` (WCAG, default 4.5:1), pushed in its own hue toward white on a
// dark surface or black on a light one until it reads. contrast: 0 turns that off.
// Each word is judged on its own background too, when the design paints one per word.
// plate: "auto" (default) turns an opaque caption box, or opaque per-word boxes (a black slab behind each word), into
// one frosted pill (soft tint, backdrop blur, round corners, padding, as wide as the words), so it never sits as a
// hard black slab across a split; "frost" always does; "keep" leaves the design's boxes alone.
(function () {
  const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");

  function phrases(line, chunk) {
    const out = [];
    let cur = [];
    line.words.forEach((w, i) => {
      cur.push(i);
      if (cur.length >= chunk || /[,.;:!?…]$/.test(w.w)) { out.push(cur); cur = []; }
    });
    if (cur.length) out.push(cur);
    return out;
  }

  // Colors as [r, g, b, a]; WCAG 2 relative luminance and contrast.
  const rgba = (c) => { const v = (String(c).match(/[\d.]+/g) || []).map(Number); return v.length < 3 ? null : [v[0], v[1], v[2], v.length > 3 ? v[3] : 1]; };
  const over = (top, under) => {
    const a = top[3] + under[3] * (1 - top[3]);
    return a ? [0, 1, 2].map((i) => (top[i] * top[3] + under[i] * under[3] * (1 - top[3])) / a).concat(a) : [0, 0, 0, 0];
  };
  const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  const lum = (c) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  // The same hue, mixed toward white (or black, whichever the background allows more of) until it reaches `min`.
  function legible(fg, bg, min = 4.5) {
    if (ratio(fg, bg) >= min) return fg.slice(0, 3);
    const to = ratio([255, 255, 255], bg) >= ratio([0, 0, 0], bg) ? 255 : 0;
    for (let k = 1; k <= 20; k++) {
      const c = fg.slice(0, 3).map((v) => Math.round(v + (to - v) * (k / 20)));
      if (ratio(c, bg) >= min) return c;
    }
    return [to, to, to];
  }
  // What is painted under the point (x, y), below the caption box el: composited down to the first opaque layer.
  // null when a picture is under it (a screenshot, a video): its pixels can't be read here.
  function under(el, x, y) {
    let acc = [0, 0, 0, 0];
    for (const e of document.elementsFromPoint(x, y)) {
      if (el.contains(e)) continue; // the caption itself: its plate goes on top in fix()
      const s = getComputedStyle(e);
      let op = 1; // a hidden scene stacked on top (opacity 0) still comes back from elementsFromPoint
      for (let p = e; p && op > 0; p = p.parentElement) op *= Number(getComputedStyle(p).opacity);
      if (!op) continue;
      if (/^(IMG|VIDEO|CANVAS|SVG|IFRAME)$/i.test(e.tagName) || s.backgroundImage !== "none") return acc[3] > 0.95 ? acc : null;
      const c = rgba(s.backgroundColor);
      if (c && c[3]) acc = over(acc, [c[0], c[1], c[2], c[3] * op]);
      if (acc[3] > 0.995) return acc;
    }
    return over(acc, [255, 255, 255, 1]); // the page's canvas
  }

  window.Captions = {
    legible, ratio,
    mount(el, data, { style = "karaoke", chunk = 3, lead = 0.15, hold = 0.35, pop = 0.22, contrast = 4.5, plate = "auto" } = {}) {
      el.dataset.pitchOverlap = "ok"; // captions sit over the picture on purpose (stills.cjs --audit)
      el.dataset.pitchCaptions = "true"; // stills.cjs --audit measures each word's contrast
      const dom = typeof document !== "undefined"; // the block also renders headless, in tests
      const own = dom ? rgba(getComputedStyle(el).backgroundColor) : null;
      const pill = { backgroundColor: "", backdropFilter: "", webkitBackdropFilter: "", borderRadius: "", width: "", maxWidth: "", marginInline: "", padding: "" };
      const frost = ([r, g, b]) => {
        el.style.padding = "";
        Object.assign(el.style, { backgroundColor: `rgba(${r}, ${g}, ${b}, 0.62)`, backdropFilter: "blur(14px) saturate(1.2)",
          webkitBackdropFilter: "blur(14px) saturate(1.2)", borderRadius: "0.6em", width: "fit-content", maxWidth: "88%", marginInline: "auto" });
        if (parseFloat(getComputedStyle(el).paddingLeft) < 4) el.style.padding = "0.2em 0.65em";
      };
      const frosted = plate === "frost" || (plate === "auto" && own && own[3] >= 0.85);
      if (frosted) frost(own && own[3] ? own : [14, 14, 16]);
      let wordPill = null; // the color of per-word boxes folded into one pill (they can come and go with the design's classes)
      const perWord = () => { // after each render: opaque boxes behind the words become one frosted pill
        const first = el.querySelector(".cw"), c = first && rgba(getComputedStyle(first).backgroundColor);
        const opaque = c && c[3] >= 0.85 ? c : null;
        if (opaque) for (const span of el.querySelectorAll(".cw")) Object.assign(span.style, { background: "transparent", boxShadow: "none" });
        if (String(opaque) !== String(wordPill)) { if (opaque) frost(opaque); else Object.assign(el.style, pill); }
        wordPill = opaque;
      };
      const lines = data.lines.map((ln) => ({ ...ln, groups: phrases(ln, style === "one" ? 1 : chunk) }));
      let box = null;
      if (style === "highlight") {
        box = document.createElement("span");
        box.className = "cap-box";
        Object.assign(box.style, { position: "absolute", zIndex: "-1", left: 0, top: 0, width: 0, height: 0 });
        box.dataset.pitchLayer = "bg"; // sits behind the spoken word on purpose
        el.style.position = el.style.position || "relative";
      }
      const fix = () => {
        const p = rgba(getComputedStyle(el).backgroundColor) || [0, 0, 0, 0];
        for (const span of el.querySelectorAll(".cw")) {
          const s = getComputedStyle(span), own = rgba(s.backgroundColor) || [0, 0, 0, 0];
          const r = span.getBoundingClientRect();
          if (!r.width) continue;
          let bg = under(el, r.left + r.width / 2, r.top + r.height / 2);
          if (!bg) { // over a picture: judge against the plate's worst case (a dark plate over white, a light one over black)
            if (p[3] < 0.5 && own[3] < 0.5) continue; // shortcut: no plate over a picture can't be judged here; stills.cjs --audit reads the pixels
            const w = lum(p) < 0.18 ? 255 : 0;
            bg = [w, w, w, 1];
          }
          bg = over(p, bg);
          if (box && span.classList.contains("on")) { const c = rgba(getComputedStyle(box).backgroundColor); if (c && c[3]) bg = over(c, bg); }
          if (own[3]) bg = over(own, bg); // the word's own box (plate: "keep")
          const fg = rgba(s.color), seen = over([fg[0], fg[1], fg[2], fg[3] * Number(s.opacity)], bg);
          if (ratio(seen, bg) >= contrast) continue;
          const c = legible(fg, bg, contrast);
          Object.assign(span.style, { color: `rgb(${c[0]}, ${c[1]}, ${c[2]})`, opacity: "1" });
        }
      };
      const render = (t) => {
        const ln = lines.find((l) => t >= l.t0 - lead && t <= l.t1 + hold);
        if (frosted || wordPill) el.style.visibility = ln ? "" : "hidden"; // no empty pill between lines
        if (!ln) { el.innerHTML = ""; el.dataset.word = ""; return; }
        let cur = -1;
        ln.words.forEach((w, i) => { if (w.t0 <= t) cur = i; });
        const g = ln.groups.find((grp) => grp.includes(Math.max(cur, 0))) || ln.groups[0];
        const parts = g.map((i) => {
          const w = ln.words[i];
          const on = i === cur && t <= w.t1 + hold;
          const past = i < cur || (i === cur && !on);
          if ((style === "pop" || style === "one") && i > cur) return "";
          const k = Math.max(0, t - w.t0);
          const scale = style === "pop" && on ? 1 + 0.25 * Math.exp(-k / (pop / 3)) : 1;
          const cls = ["cw", on ? "on" : "", past ? "past" : ""].filter(Boolean).join(" ");
          return `<span class="${cls}" data-i="${i}" style="display:inline-block${scale !== 1 ? `;transform:scale(${scale.toFixed(3)})` : ""}">${esc(w.w)}</span>`;
        });
        el.innerHTML = parts.filter(Boolean).join(" ");
        el.dataset.word = cur >= 0 ? ln.words[cur].w : "";
        if (box) {
          el.prepend(box);
          const span = el.querySelector(`.cw[data-i="${cur}"]`);
          if (span) Object.assign(box.style, { left: `${span.offsetLeft - 8}px`, top: `${span.offsetTop - 4}px`, width: `${span.offsetWidth + 16}px`, height: `${span.offsetHeight + 8}px`, opacity: 1 });
          else box.style.opacity = 0;
        }
        if (plate === "auto" && !frosted && dom) perWord();
        if (contrast && dom) fix();
      };
      if (window.Motion) Motion.every(render);
      return { render };
    },
  };
})();
