// render.cjs --preview: a fast draft to watch motion, pacing and transitions before the full render.
// Two thirds of the stage (1280x720 for 1080p, 720x1280 for a vertical Short), 15 fps, ultrafast H.264.
// No Electron here, so tests can load it with plain node.
const even = (n) => Math.max(2, Math.round(n / 2) * 2);
const SHRINK = 2 / 3;

module.exports = {
  // The capture's device scale factor: the window is half the stage in CSS pixels, so 2 is full size.
  scale: 2 * SHRINK,
  plan: (cfg) => ({
    fps: Math.min(15, cfg.fps || 30),
    width: even(cfg.width * SHRINK),
    height: even(cfg.height * SHRINK),
    out: cfg.out.replace(/\.mp4$/, "") + "-preview.mp4",
    x264: ["-preset", "ultrafast", "-crf", "28"],
  }),
};
