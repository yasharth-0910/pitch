// Run inside the page by stills.cjs --audit after a seek: real bounding boxes, in CSS pixels of the viewport.
// Returns { minimal, shot, hero, layout, captions, found, advice }. found: blocking [{ code, detail }] for EDGE CLIPPED, TEXT
// OVERFLOW, OVERLAP and FLOATING OVERLAY. advice: DEBUG CHROME and LEGAL TEXT (stills.cjs reports them as advisory).
// shot: a screenshot (<img>) is on screen, for the pixel DEAD BAND check. hero: { share, centered, solid } of the content's
// bounding box, for UNDERSIZED HERO (stills.cjs decides, since a centered hero on dark space is a composition).
// layout: a signature of the painted boxes on a coarse grid, for REPEATED LAYOUT across scenes.
module.exports = `(() => {
  const W = innerWidth, H = innerHeight, TOL = 2, found = [], advice = [], union = [];
  const SH = (window.__render && window.__render.height) || H; // font sizes stay in stage pixels inside the #fit scale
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
    // Debug breadcrumbs left in the frame ("real app · localhost:5173", "fields · 12") and fine-print legal text.
    const own = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join("").replace(/\\s+/g, " ").trim();
    const px = parseFloat(s.fontSize);
    if (own && px < SH * 0.04 && /^[a-z][\\w.-]*( [\\w.-]+){0,2} · \\S/.test(own)) advice.push({ code: "DEBUG CHROME", detail: label(el) + ": a debug breadcrumb, take it out of the frame" });
    if (own && px < SH * 0.035 && new Set(textRects(el).map((r) => Math.round(r.top))).size >= 2 &&
        /not affiliated|trademark|all rights reserved|disclaimer|for illustration|results may vary|no warranty|terms of (use|service)|©/i.test(own))
      advice.push({ code: "LEGAL TEXT", detail: label(el) + ": multi-line fine print in a hero beat; move it to the description or the end card" });
    if (!bleed && el !== document.body && clips(s) && el.clientWidth && (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 2)) {
      const cut = [el, ...el.querySelectorAll("*")].some((c) => shown(c) && !c.closest('[data-pitch-bleed="true"]') && textRects(c).some((r) =>
        r.left < box.left - TOL || r.top < box.top - TOL || r.right > box.right + TOL || r.bottom > box.bottom + TOL));
      if (cut) found.push({ code: "TEXT OVERFLOW", detail: label(el) });
    }
  }
  // OVERLAP: two distinct foreground things (text, a picture, a painted card or bar) covering each other, like a
  // counter printed over a card or a bottom bar over the UI. A thing never conflicts with its own ancestors or
  // descendants. Opt out with data-pitch-overlap="ok" (meant to sit on top) or data-pitch-layer="bg" (a backdrop).
  const area = (r) => Math.max(0, r.right - r.left) * Math.max(0, r.bottom - r.top);
  const meet = (a, b) => ({ left: Math.max(a.left, b.left), top: Math.max(a.top, b.top), right: Math.min(a.right, b.right), bottom: Math.min(a.bottom, b.bottom) });
  const onFrame = (r) => meet(r, { left: 0, top: 0, right: W, bottom: H });
  const optedOut = (el) => el.closest('[data-pitch-overlap="ok"], [data-pitch-layer="bg"]');
  const MEDIA = "img, video, canvas, svg";
  const hasContent = (el) => el.querySelector(MEDIA) || [el, ...el.querySelectorAll("*")].some((c) => textRects(c).length);
  const items = [];
  for (const el of all) {
    if (el === document.body || el === document.documentElement || optedOut(el)) continue;
    const s = getComputedStyle(el), tag = el.tagName.toUpperCase();
    const own = textRects(el).map((r) => { const h = (r.bottom - r.top) * 0.15; // glyph ink, not the line box: tight leading is fine
      return onFrame(visiblePart(el, { left: r.left, top: r.top + h, right: r.right, bottom: r.bottom - h })); }).filter((r) => area(r) > 0);
    let kind = null, r = null;
    if (own.length) {
      kind = "text";
      r = { left: Math.min(...own.map((x) => x.left)), top: Math.min(...own.map((x) => x.top)), right: Math.max(...own.map((x) => x.right)), bottom: Math.max(...own.map((x) => x.bottom)) };
    } else {
      const box = el.getBoundingClientRect();
      if (covers(box)) continue; // full-frame backgrounds and effect layers
      const painted = /^(IMG|VIDEO|CANVAS|SVG)$/.test(tag) || s.backgroundImage !== "none" || !/^(transparent|rgba\\(.*, 0\\))$/.test(s.backgroundColor) ||
        ["Top", "Right", "Bottom", "Left"].some((k) => parseFloat(s["border" + k + "Width"]) > 0 && s["border" + k + "Style"] !== "none") ||
        (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== "none";
      if (!painted) continue;
      kind = /^(IMG|VIDEO|CANVAS)$/.test(tag) ? "media" : tag === "SVG" && el.querySelector("text") ? "text" : !hasContent(el) ? "mark" : "box";
      r = onFrame(visiblePart(el.parentElement, box));
    }
    if (area(r) > W * H * 0.0004 || (kind === "mark" && area(r) > 0)) items.push({ el, kind, r }); // a thin underline still counts
  }
  const pairs = new Set();
  for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
    const a = items[i], b = items[j], kinds = a.kind + "+" + b.kind;
    if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
    if (/^(box|mark)\\+(box|mark)$/.test(kinds)) continue;   // two shapes: their content is what gets compared
    if (/mark\\+media|media\\+mark/.test(kinds)) continue;    // an annotation on a picture: FLOATING OVERLAY below
    const hit = area(meet(a.r, b.r));
    if (hit < W * H * 0.002 || hit < 0.2 * Math.min(area(a.r), area(b.r))) continue;
    const key = label(a.el) + " over " + label(b.el);
    if (!pairs.has(key)) { pairs.add(key); found.push({ code: "OVERLAP", detail: label(a.el) + " and " + label(b.el) + " (" + Math.round(100 * hit / Math.min(area(a.r), area(b.r))) + "%)" }); }
  }
  // FLOATING OVERLAY: a hand-placed line, ring or translucent box over a screenshot. It drifts off the pixels it
  // means to mark; mark the live page instead (capture.cjs --highlight / --strike / --underline) or rebuild the
  // table in HTML. data-pitch-overlay="ok" keeps one on purpose.
  const pics = items.filter((x) => x.kind === "media" && x.el.tagName === "IMG");
  for (const m of items.filter((x) => x.kind === "mark" && !x.el.closest('[data-pitch-overlay="ok"]'))) {
    const s = getComputedStyle(m.el), w = m.r.right - m.r.left, h = m.r.bottom - m.r.top;
    const bg = (s.backgroundColor.match(/[\\d.]+/g) || []).map(Number);
    const hollow = bg.length < 4 ? false : bg[3] < 0.05;
    const translucent = bg.length === 4 && bg[3] >= 0.05 && bg[3] < 0.6;
    const strokes = m.el.tagName.toUpperCase() === "SVG" && ![...m.el.querySelectorAll("*")].some((c) => { const f = getComputedStyle(c).fill; return f !== "none" && c.tagName !== "g"; });
    const thin = Math.min(w, h) <= Math.min(W, H) * 0.025;
    if (!(thin || hollow || translucent || strokes)) continue;
    const under = pics.find((p) => area(meet(p.r, m.r)) >= 0.5 * area(m.r));
    if (under) found.push({ code: "FLOATING OVERLAY", detail: label(m.el) + " drawn over " + label(under.el) });
  }
  // A screenshot on screen (for the DEAD BAND check in stills.cjs, which looks at the pixels around it).
  const shot = pics.some((p) => area(p.r) >= W * H * 0.05);
  const minimal = all.some((el) => el.closest('[data-pitch-minimal="true"]'));
  const hero = { share: 0, centered: false, solid: false };
  if (union.length) {
    const l = Math.max(0, Math.min(...union.map((r) => r.left))), r = Math.min(W, Math.max(...union.map((r) => r.right)));
    const t = Math.max(0, Math.min(...union.map((r) => r.top))), b = Math.min(H, Math.max(...union.map((r) => r.bottom)));
    hero.share = Math.max(0, r - l) * Math.max(0, b - t) / (W * H);
    hero.centered = Math.abs((l + r) / 2 - W / 2) < W * 0.06 && Math.abs((t + b) / 2 - H / 2) < H * 0.06;
    hero.solid = r - l >= W * 0.2 && b - t >= H * 0.2; // a card or screen with mass, not a lone strip
  }
  // The same arrangement of cards, crops and arrows, whatever they hold: 3 or more painted boxes on a 12x12 grid.
  const q = (v, size) => Math.round((v / size) * 12);
  const boxes = all.filter((el) => {
    if (el === document.body || optedOut(el)) return false;
    const s = getComputedStyle(el), r = el.getBoundingClientRect();
    return !covers(r) && area(onFrame(r)) > W * H * 0.0004 &&
      (/^(IMG|VIDEO|CANVAS|SVG)$/i.test(el.tagName) || s.backgroundImage !== "none" || !/^(transparent|rgba\\(.*, 0\\))$/.test(s.backgroundColor));
  }).map((el) => { const r = onFrame(el.getBoundingClientRect()); return [q(r.left, W), q(r.top, H), q(r.right, W), q(r.bottom, H)].join(","); }).sort();
  const layout = boxes.length >= 3 ? boxes.join(" ") : "";
  // Caption words (.cw, from captions.js, an older copy of it included): where each one is and the color it is drawn
  // in, opacity included, so stills.cjs can measure its contrast against the real pixels behind it.
  const captions = [...document.querySelectorAll('.cw')].filter(shown).map((el) => {
    const r = el.getBoundingClientRect(), c = (getComputedStyle(el).color.match(/[\\d.]+/g) || []).map(Number);
    let op = 1;
    for (let e = el; e; e = e.parentElement) op *= Number(getComputedStyle(e).opacity);
    return { word: el.textContent, on: el.classList.contains("on"), rect: [r.left, r.top, r.right, r.bottom], color: [c[0], c[1], c[2], (c[3] ?? 1) * op] };
  }).filter((c) => c.rect[2] - c.rect[0] > 1 && c.rect[2] > 0 && c.rect[0] < W && c.rect[3] > 0 && c.rect[1] < H);
  return { minimal, shot, hero, layout, captions, found, advice };
})()`;
