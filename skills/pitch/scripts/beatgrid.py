"""Beat grid of a music track, so scene cuts can land on beats and a reveal on the drop.

Usage: uv run --no-project --with numpy python beatgrid.py <track.(mp3|m4a|wav)> [--drop-at S] [--envelope out.js [--fps 30]]
(To cut a track to the video and get music.cues.json like a composed one: compose.py --track <track>.)
Prints BPM, beat length, the first beat, a bar-by-bar energy chart and drop candidates
(the three biggest bar-to-bar rises in kick/bass energy; listen and pick one). With --drop-at S it prints the
audioFrom value that puts the drop at S seconds into the video (use it in __render).
With --envelope it also writes the track's energy per video frame (0..1, smoothed; low band and full band) as a
script setting window.ENV = {fps, values, bass}, for Motion.react() (audio-reactive visuals). Times are track
times: pass offset = audioFrom to Motion.react.
Writes nothing. No network. Needs ffmpeg.
"""

import subprocess
import sys

import numpy as np

SR, HOP, WIN = 22050, 256, 1024


def load(path: str) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32)


def analyze(x: np.ndarray, sr: int = SR) -> dict:
    """Beat grid and drops of mono audio x at sr: bpm, beat, bar, first (the first beat), bars (bar start times),
    energy (bass per bar), onsets (onset strength per bar), drops (up to 3 bar starts with the biggest rise in
    kick/bass energy, in time order) and drop (the strongest of them). Also flux, low and fps for --envelope."""
    if sr != SR:  # resample by interpolation: tempo and drops don't need more
        x = np.interp(np.arange(int(len(x) * SR / sr)) * sr / SR, np.arange(len(x)), x)
    n = (len(x) - WIN) // HOP
    fr = np.lib.stride_tricks.sliding_window_view(x, WIN)[::HOP][:n] * np.hanning(WIN)
    spec = np.abs(np.fft.rfft(fr, axis=1))
    freqs = np.fft.rfftfreq(WIN, 1 / SR)
    fps = SR / HOP
    flux = np.maximum(0, np.diff(np.log1p(spec), axis=0)).sum(1)
    low = spec[:, freqs < 150].sum(1)[1:]

    # Tempo: autocorrelation of onset strength over the body of the track.
    a, b = int(min(20, len(flux) / fps * 0.15) * fps), int(min(100, len(flux) / fps * 0.85) * fps)
    seg = flux[a:b] - flux[a:b].mean()
    ac = np.correlate(seg, seg, "full")[len(seg) - 1 :]
    lags = np.arange(1, len(ac)) / fps
    ok = (60 / lags > 70) & (60 / lags < 180)
    k = int(np.flatnonzero(ok)[np.argmax(ac[1:][ok])]) + 1  # lag in frames
    y0, y1, y2 = ac[k - 1], ac[k], ac[k + 1] if k + 1 < len(ac) else ac[k]
    beat = (k + 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2 + 1e-12)) / fps  # parabolic peak: sub-frame tempo
    # Phase: the offset whose grid collects the most onset strength.
    def score(off: float) -> float:
        idx = (np.arange(off, len(flux) / fps, beat) * fps).astype(int)
        return float(flux[idx[idx < len(flux)]].sum())
    first = max(np.arange(0, beat, 1 / fps), key=score)
    bar = 4 * beat
    t = np.arange(len(low)) / fps
    bars = np.arange(first, t[-1] - bar, bar)
    energy = np.array([low[(t >= s) & (t < s + bar)].mean() for s in bars])
    loud = np.array([flux[(t >= s) & (t < s + bar)].mean() for s in bars])
    rise = np.diff(energy)
    # Top three bass rises, in time order: tracks often have an early drop and a bigger later one.
    order = np.argsort(rise)[::-1][:3] if len(rise) else []
    drops = sorted(float(bars[1:][i]) for i in order) if len(rise) else [float(first)]
    # Flux frame i sees an onset about half a window plus half a hop before it happens: report real times.
    lag = (WIN / 2 + HOP / 2) / SR
    drop = float(bars[1:][order[0]]) if len(rise) else float(first)
    return {"bpm": float(60 / beat), "beat": float(beat), "bar": float(bar), "first": float((first + lag) % beat),
            "bars": [float(v + lag) for v in bars], "energy": energy, "onsets": loud, "drops": [d + lag for d in drops], "drop": drop + lag,
            "flux": flux, "low": low, "fps": fps}


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    path = sys.argv[1]
    drop_at = float(sys.argv[sys.argv.index("--drop-at") + 1]) if "--drop-at" in sys.argv else None
    x = load(path)
    g = analyze(x)
    beat, bar, first, bars, energy, loud, cands = g["beat"], g["bar"], g["first"], np.array(g["bars"]), g["energy"], g["onsets"], g["drops"]
    low, fps = g["low"], g["fps"]
    print(f"{path}: {60 / beat:.2f} BPM, beat {beat:.4f} s, bar {bar:.4f} s, first beat {first:.3f} s")
    top = max(energy.max(), 1e-9) if len(energy) else 1e-9
    for i, s in enumerate(bars[:48]):
        mark = "  <- drop candidate" if any(abs(s - c) < 1e-6 for c in cands) else ""
        print(f"bar {i:3d} {s:7.3f} s  bass {'#' * int(30 * energy[i] / top):30s} onsets {loud[i]:6.1f}{mark}")
    print("drop candidates (s): " + ", ".join(f"{c:.3f}" for c in cands) + f"; bar lines are first + k * {bar:.4f}")
    if "--envelope" in sys.argv:
        out = sys.argv[sys.argv.index("--envelope") + 1]
        efps = int(sys.argv[sys.argv.index("--fps") + 1]) if "--fps" in sys.argv else 30
        hop = SR / efps
        n_out = int(len(x) / hop)
        rms = np.array([np.sqrt(np.mean(x[int(i * hop): int((i + 1) * hop)] ** 2) + 1e-12) for i in range(n_out)])
        lt = np.arange(len(low)) / fps
        bass = np.interp(np.arange(n_out) / efps, lt, low)

        def norm(v: np.ndarray) -> list[float]:
            v = np.convolve(v, np.ones(3) / 3, mode="same")  # light smoothing so visuals don't flicker
            lo, hi = np.percentile(v, 5), np.percentile(v, 99)
            return [round(float(min(1, max(0, (e - lo) / (hi - lo + 1e-9)))), 3) for e in v]

        import json
        with open(out, "w") as f:
            f.write("window.ENV = " + json.dumps({"fps": efps, "values": norm(rms), "bass": norm(bass)}) + ";\n")
        print(f"wrote {out}: {n_out} frames of energy at {efps} fps")
    if drop_at is not None:
        for c in cands:
            if c >= drop_at:
                print(f"audioFrom = {c - drop_at:.3f} puts the drop at {c:.3f} s on video time {drop_at} s")


if __name__ == "__main__":
    main()
