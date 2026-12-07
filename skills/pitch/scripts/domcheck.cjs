// Run inside the page by stills.cjs --audit after a seek: real bounding boxes, in CSS pixels of the viewport.
// Returns [{ code, detail }] for EDGE CLIPPED, TEXT OVERFLOW and UNDERSIZED HERO.
module.exports = `(() => {
  const W = innerWidth, H = innerHeight, TOL = 2, found = [], union = [];
  const shown = (el) => {
    if (getComputedStyle(el).visibility === "hidden") return false;
    for (let e = el; e; e = e.parentElement) { const s = getComputedStyle(e); if (s.display === "none" || Number(s.opacity) < 0.05) return false; }
    return true;
  };
  const covers = (r) => r.left <= TOL && r.top <= TOL && r.right >= W - TOL && r.bottom >= H - TOL;
  const clips = (s) => /hidden|clip|scroll|auto/.test(s.overflowX + s.overflowY);
  const textRects = (el) => [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim()).flatMap((n) => {
    const range = document.createRange(); range.selectNodeContents(n); return [...range.getClientRects()];
  });
  const label = (el) => el.tagName.toLowerCase() + (el.id ? "#" + el.id : el.classList.length ? "." + el.classList[0] : "") +
    (el.textContent.trim() ? ' "' + el.textContent.trim().replace(/\\s+/g, " ").slice(0, 30) + '"' : "");
  // What a viewer sees of r: cut by every clipping ancestor smaller than the frame (a crop window, a card).
  const visiblePart = (from, r) => {
    let { left, top, right, bottom } = r;
    for (let a = from; a && a !== document.body; a = a.parentElement) {
      if (!clips(getComputedStyle(a))) continue;
      const b = a.getBoundingClientRect();
      if (covers(b)) continue;
      left = Math.max(left, b.left); top = Math.max(top, b.top); right = Math.min(right, b.right); bottom = Math.min(bottom, b.bottom);
    }
    return { left, top, right, bottom };
  };
  const all = [...document.body.querySelectorAll("*")].filter((el) => !el.ownerSVGElement && !/^(SCRIPT|STYLE|TEMPLATE)$/.test(el.tagName) && shown(el));
  for (const el of all) {
    const s = getComputedStyle(el), box = el.getBoundingClientRect(), tag = el.tagName.toUpperCase();
    const bleed = !!el.closest('[data-pitch-bleed="true"]');
    const media = /^(IMG|VIDEO|CANVAS|SVG|IFRAME)$/.test(tag);
    const painted = media || s.backgroundImage !== "none" || !/^(transparent|rgba\\(.*, 0\\))$/.test(s.backgroundColor) ||
      ["Top", "Right", "Bottom", "Left"].some((k) => parseFloat(s["border" + k + "Width"]) > 0 && s["border" + k + "Style"] !== "none");
    const rects = textRects(el).map((r) => [el, r]); // an element clips its own text, not its own box
    if (painted && !covers(box)) rects.push([el.parentElement, box]);
    // A full-frame picture is content; a full-frame color or a click-through overlay (grain) is backdrop.
    else if (media && covers(box) && s.pointerEvents !== "none") union.push(box);
    for (const [from, r] of rects) {
      const v = visiblePart(from, r);
      if (v.right - v.left <= 0 || v.bottom - v.top <= 0 || v.right <= 0 || v.bottom <= 0 || v.left >= W || v.top >= H) continue;
      union.push(v);
      if (!bleed && (v.left < -TOL || v.top < -TOL || v.right > W + TOL || v.bottom > H + TOL)) { found.push({ code: "EDGE CLIPPED", detail: label(el) }); break; }
    }
    if (!bleed && el !== document.body && clips(s) && el.clientWidth && (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 2)) {
      const cut = [el, ...el.querySelectorAll("*")].some((c) => shown(c) && !c.closest('[data-pitch-bleed="true"]') && textRects(c).some((r) =>
        r.left < box.left - TOL || r.top < box.top - TOL || r.right > box.right + TOL || r.bottom > box.bottom + TOL));
      if (cut) found.push({ code: "TEXT OVERFLOW", detail: label(el) });
    }
  }
  const minimal = all.some((el) => el.closest('[data-pitch-minimal="true"]'));
  let share = 0;
  if (union.length) {
    const w = Math.min(W, Math.max(...union.map((r) => r.right))) - Math.max(0, Math.min(...union.map((r) => r.left)));
    const h = Math.min(H, Math.max(...union.map((r) => r.bottom))) - Math.max(0, Math.min(...union.map((r) => r.top)));
    share = Math.max(0, w) * Math.max(0, h) / (W * H);
  }
  if (!minimal && share < 0.18) found.push({ code: "UNDERSIZED HERO", detail: "content covers " + Math.round(share * 100) + "% of the frame (18% or more, or mark it data-pitch-minimal)" });
  return { minimal, found };
})()`;
