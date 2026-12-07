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

  window.Captions = {
    mount(el, data, { style = "karaoke", chunk = 3, lead = 0.15, hold = 0.35, pop = 0.22 } = {}) {
      el.dataset.pitchOverlap = "ok"; // captions sit over the picture on purpose (stills.cjs --audit)
      const lines = data.lines.map((ln) => ({ ...ln, groups: phrases(ln, style === "one" ? 1 : chunk) }));
      let box = null;
      if (style === "highlight") {
        box = document.createElement("span");
        box.className = "cap-box";
        Object.assign(box.style, { position: "absolute", zIndex: "-1", left: 0, top: 0, width: 0, height: 0 });
        box.dataset.pitchLayer = "bg"; // sits behind the spoken word on purpose
        el.style.position = el.style.position || "relative";
      }
      const render = (t) => {
        const ln = lines.find((l) => t >= l.t0 - lead && t <= l.t1 + hold);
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
      };
      if (window.Motion) Motion.every(render);
      return { render };
    },
  };
})();
