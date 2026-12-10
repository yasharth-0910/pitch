// Temporal motion check for stills.cjs --audit. Every still can pass while the video feels like a frozen slide deck,
// so small frames are also sampled 0.5 s apart across each beat's whole span (from its scene start, or the audited
// time before it, to the next one). A stretch over 1.2 s where almost no pixel changes is a DEAD HOLD; over 2.5 s it
// blocks (a sleepy opening, a frozen stamp or stat). No Electron here, so tests can load it with plain node.
const STEP = 0.5, LIMIT = 1.2, FROZEN = 2.5;
const MOVED = 0.002; // share of pixels that must change between samples to count as motion (a blinking caret doesn't)
const r3 = (v) => Math.round(v * 1000) / 1000;

// Sample times across a beat [from, to): every STEP, plus the audited time `at`, before the end of the video.
function times(from, to, duration, at = from) {
  const stop = Math.min(to, duration) - 0.05, out = new Set([r3(at)]);
  for (let k = 0; from + k * STEP <= stop + 1e-9; k++) out.add(r3(from + k * STEP));
  return [...out].sort((a, b) => a - b);
}

// Share of pixels that changed by more than 3 levels per channel on average, between two same-size BGRA bitmaps.
function changed(a, b) {
  let n = 0;
  for (let i = 0; i < a.length; i += 4) if (Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) > 9) n++;
  return n / (a.length / 4);
}

// [from, to] of the longest stretch with no motion between consecutive samples [{ t, px }].
function stillSpan(samples) {
  let best = [0, 0], from = null;
  for (let i = 1; i < samples.length; i++) {
    if (changed(samples[i - 1].px, samples[i].px) >= MOVED) { from = null; continue; }
    from ??= samples[i - 1].t;
    if (samples[i].t - from > best[1] - best[0]) best = [from, samples[i].t];
  }
  return best;
}
const stillFor = (samples) => { const [a, b] = stillSpan(samples); return b - a; };

// The same shot with nothing new: frames can drift every half second (slow paper, a creeping push) and still show
// the viewer nothing new for long. A shot runs from a sample until a later one differs from it in over NEW of its
// pixels (gray, by more than 9 levels); over SHOT seconds is SAME SHOT. Measured on a 7 s drifting intro (Shiori):
// 0.22 to 0.27 of pixels changed in any 2.5 s, against 0.5 and up across real cuts and reveals.
const NEW = 0.4, SHOT = 5;
function differs(a, b) {
  let n = 0;
  for (let i = 0; i < a.length; i += 4) if (Math.abs((a[i + 2] - b[i + 2]) * 0.299 + (a[i + 1] - b[i + 1]) * 0.587 + (a[i] - b[i]) * 0.114) > 9) n++;
  return n / (a.length / 4);
}
// [from, to] of every shot over SHOT seconds in time-ordered samples [{ t, px }]; the last one runs to its last sample.
function sameShots(samples) {
  const out = [];
  for (let a = 0, i = 1; i <= samples.length; i++) {
    if (i < samples.length && differs(samples[a].px, samples[i].px) <= NEW) continue;
    const to = i < samples.length ? samples[i].t : samples[i - 1].t;
    if (to - samples[a].t > SHOT) out.push([samples[a].t, to]);
    a = i;
  }
  return out;
}

module.exports = { STEP, LIMIT, FROZEN, NEW, SHOT, times, changed, stillSpan, stillFor, differs, sameShots };
