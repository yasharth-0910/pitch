// Run inside a scene page by render.cjs and stills.cjs: is the stage scaled to the window?
// They open the page in a window half the size of window.__render (at 2x pixel density), so a page needs the
// template's fit wrapper (#fit / #stage and fit() in scene.js). A page laid out at full size without it (a
// hand-made thumbnail or social card) renders zoomed in on its top-left corner. Returns null when fitted, else a
// short description of the unscaled box. Boxes inside data-pitch-bleed="true" are skipped (wide pans, marquees).
module.exports = `(() => {
  const R = window.__render || {}, W = innerWidth, H = innerHeight;
  if (!R.width || !R.height || Math.abs(W - R.width) < 2) return null; // the window is already full size
  const near = (a, b) => Math.abs(a - b) <= b * 0.05;
  const fitted = []; // inside a stage-sized box that is already scaled to the window, a bigger box is a camera push, not a lost #fit
  for (const el of [document.body, ...document.body.querySelectorAll("*")]) {
    if (!(el instanceof HTMLElement) || el.closest('[data-pitch-bleed="true"]') || fitted.some((f) => f.contains(el))) continue;
    if (!near(el.offsetWidth, R.width) || !near(el.offsetHeight, R.height)) continue; // not stage-sized
    const r = el.getBoundingClientRect();
    if (r.width > W * 1.1 || r.height > H * 1.1)
      return el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") + " is " + R.width + "x" + R.height + " but the window is " + W + "x" + H +
        ": keep the template's #fit wrapper and fit() from scene.js";
    fitted.push(el);
  }
  return null;
})()`;
