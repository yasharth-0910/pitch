// Page-side check run by render.cjs and stills.cjs after document.fonts.ready: the first family of every font stack
// used by visible text, when it is not actually available (no @font-face loaded it and the system lacks it).
// Detection compares text widths against the generic families, since document.fonts.check() answers true for
// families it has never heard of. Returns the missing family names.
module.exports = `(() => {
  const g = document.createElement("canvas").getContext("2d"), probe = "mmmmmmmmmlli1WQ@#0wM";
  const width = (f) => { g.font = "72px " + f; return g.measureText(probe).width; };
  const generic = /^(serif|sans-serif|monospace|cursive|fantasy|system-ui|ui-[a-z-]+|-apple-system|blinkmacsystemfont|emoji|math|inherit|initial)$/i;
  const used = new Set();
  for (const el of document.querySelectorAll("body *")) {
    if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    const first = getComputedStyle(el).fontFamily.split(",")[0].trim().replace(/^["']|["']$/g, "");
    if (first && !generic.test(first)) used.add(first);
  }
  return [...used].filter((f) => ["monospace", "serif", "sans-serif"].every((b) => width('"' + f + '", ' + b) === width(b)));
})()`;
