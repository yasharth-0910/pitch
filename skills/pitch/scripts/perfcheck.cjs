// Page-side check run by render.cjs every second of video: effects that make headless Chromium crawl and look mushy.
// A CSS blur (filter or backdrop-filter) on a layer covering half the frame or more is re-rasterized every frame, and
// SVG feTurbulence noise is recomputed every frame. Use clip-path, opacity and transform moves, and a small
// pre-baked grain image (or the canvas grain in blocks/) instead. Returns one line per problem.
module.exports = `(() => {
  const W = innerWidth, H = innerHeight, out = [];
  if (document.querySelector("feTurbulence")) out.push("SVG feTurbulence noise is recomputed every frame: use a pre-baked grain image or the canvas grain in blocks/");
  for (const el of document.querySelectorAll("body *")) {
    const s = getComputedStyle(el), m = (s.filter + " " + (s.backdropFilter || "")).match(/blur\\(([\\d.]+)px\\)/);
    if (!m || Number(m[1]) < 2 || s.visibility === "hidden" || Number(s.opacity) < 0.05) continue;
    const r = el.getBoundingClientRect();
    if (r.width * r.height >= W * H * 0.5) out.push("full-frame blur(" + m[1] + "px) on " + el.tagName.toLowerCase() + (el.id ? "#" + el.id : el.classList.length ? "." + el.classList[0] : "") + ": use a clip-path, opacity or transform move");
  }
  return out;
})()`;
