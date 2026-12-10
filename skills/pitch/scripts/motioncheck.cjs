// Temporal motion check for stills.cjs --audit. Every still can pass while the video feels like a frozen slide deck,
// so small frames are also sampled about 0.5 s apart inside each settled beat. A stretch over 1.2 s where almost no
// pixel changes is a DEAD HOLD. No Electron here, so tests can load it with plain node.
const STEP = 0.5, LIMIT = 1.2, SPAN = 2.0;
const MOVED = 0.002; // share of pixels that must change between samples to count as motion (a blinking caret doesn't)

// Sample times inside a beat: from t, every STEP, before the next audited time and the end, at most SPAN in.
function times(t, next, duration) {
  const stop = Math.min(t + SPAN, (next ?? Infinity) - 0.05, duration - 0.05), out = [];
  for (let k = 0; t + k * STEP <= stop + 1e-9; k++) out.push(Math.round((t + k * STEP) * 1000) / 1000);
  return out;
}

// Share of pixels that changed by more than 3 levels per channel on average, between two same-size BGRA bitmaps.
function changed(a, b) {
  let n = 0;
  for (let i = 0; i < a.length; i += 4) if (Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) > 9) n++;
  return n / (a.length / 4);
}

// Longest stretch in seconds with no motion between consecutive samples [{ t, px }].
function stillFor(samples) {
  let best = 0, run = 0;
  for (let i = 1; i < samples.length; i++) {
    run = changed(samples[i - 1].px, samples[i].px) < MOVED ? run + samples[i].t - samples[i - 1].t : 0;
    best = Math.max(best, run);
  }
  return best;
}

module.exports = { STEP, LIMIT, times, changed, stillFor };
