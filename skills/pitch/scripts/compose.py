"""Compose an original soundtrack for one video: no samples, no license, nothing for Content ID to claim.

Usage: uv run --no-project --with numpy python compose.py --genre G --seconds S [--drop-at S] [--bpm N]
                                                         [--key A] [--minor|--major] [--seed N] [--out music.wav]
       ... compose.py --list
Genres: house, synthwave, lofi, cinematic, hype, chiptune, calm, bright (see --list for what each is for).
The piece is arranged for the video: an intro, a build with a riser, the drop on a bar line at (or just after)
--drop-at, the main section with a variation, and an ending that resolves on the last bar.
Writes <out> (48 kHz stereo WAV) and <out stem>.cues.json: bpm, beat length, bar times, the drop, sections.
The same --seed gives the same piece; change it for a different melody and groove. No network.
"""

from __future__ import annotations

import json
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000

GENRES = {
    "house":     dict(bpm=124, minor=True, use="four-on-the-floor, pumping, confident: launches, product reveals, Shorts"),
    "synthwave": dict(bpm=100, minor=True, use="neon retro, driving bass, big snare: dev tools, games, night-mode products"),
    "lofi":      dict(bpm=84, minor=False, use="warm, dusty, swung: personal projects, writing tools, calm demos"),
    "cinematic": dict(bpm=90, minor=True, use="drums and strings, epic swell: big claims, teasers, trailers"),
    "hype":      dict(bpm=140, minor=True, use="half-time 808s, hi-hat rolls, a warm synth lead, hard drop: wild and insane edits"),
    "chiptune":  dict(bpm=150, minor=False, use="8-bit squares and arps, playful: games, retro, fun tools"),
    "calm":      dict(bpm=80, minor=False, use="soft pads, gentle plucks, no hard drums: under a voice-over, tutorials"),
    "bright":    dict(bpm=116, minor=False, use="uplifting pop plucks and claps: consumer apps, friendly products"),
}
NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"])}
NOTE.update({"Db": 1, "Eb": 3, "Gb": 6, "Ab": 8, "Bb": 10})
MAJOR, MINOR = [0, 2, 4, 5, 7, 9, 11], [0, 2, 3, 5, 7, 8, 10]
PROGS = {True: [[0, 5, 2, 6], [0, 3, 4, 0], [0, 5, 6, 4]], False: [[0, 4, 5, 3], [0, 5, 3, 4], [3, 0, 4, 5]]}


def hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


# ---------- DSP ----------
def fir(x: np.ndarray, fc: float, high: bool = False, taps: int = 255) -> np.ndarray:
    n = np.arange(taps) - (taps - 1) / 2
    h = np.sinc(2 * fc / SR * n) * np.blackman(taps)
    h /= h.sum()
    lo = np.convolve(x, h, mode="same") if len(x) < 20000 else fftconv(x, h)
    return x - lo if high else lo


def fftconv(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    size = 1 << int(np.ceil(np.log2(len(x) + len(h))))
    y = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(h, size), size)
    off = (len(h) - 1) // 2
    return y[off: off + len(x)]


def env(n: int, a: float, d: float, s: float, r: float) -> np.ndarray:
    """ADSR over n samples: attack a s, decay d s to sustain level s, release r s at the end."""
    t = np.arange(n) / SR
    e = np.where(t < a, t / max(a, 1e-4), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    rel = int(r * SR)
    if rel and rel < n:
        e[-rel:] *= np.linspace(1, 0, rel)
    return e


def osc(f: float, n: int, shape: str, rng: np.random.Generator, detune: float = 0.0) -> np.ndarray:
    t = np.arange(n) / SR
    f = f * 2 ** (detune / 1200)
    ph = 2 * np.pi * f * t + rng.uniform(0, 2 * np.pi)
    if shape == "sine":
        return np.sin(ph)
    top = int(min(40, SR / 2 / f))
    y = np.zeros(n)
    for k in range(1, top + 1):
        if shape == "square" and k % 2 == 0:
            continue
        y += np.sin(k * ph) / k
    return y * (0.6 if shape == "saw" else 0.8)


class Mix:
    def __init__(self, seconds: float, rng: np.random.Generator):
        self.n = int(seconds * SR)
        self.dry = np.zeros((self.n, 2))
        self.wet = np.zeros((self.n, 2))  # sent to reverb
        self.duck = np.zeros((self.n, 2))  # sidechained to the kick
        self.kicks: list[float] = []
        self.rng = rng

    def add(self, t0: float, sig: np.ndarray, gain: float = 1.0, pan: float = 0.0, send: float = 0.0, duck: bool = False) -> None:
        i = int(round(t0 * SR))
        if i >= self.n or i + len(sig) <= 0:
            return
        if i < 0:
            sig, i = sig[-i:], 0
        sig = sig[: self.n - i] * gain
        lr = np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * 1.414
        target = self.duck if duck else self.dry
        target[i: i + len(sig)] += sig[:, None] * lr
        if send:
            self.wet[i: i + len(sig)] += sig[:, None] * lr * send

    def render(self, room: float, pump: float) -> np.ndarray:
        t = np.arange(self.n) / SR
        side = np.ones(self.n)
        for k in self.kicks:  # sidechain pump
            m = (t >= k) & (t < k + 0.35)
            side[m] = np.minimum(side[m], 1 - pump * np.exp(-(t[m] - k) / 0.09))
        ir_t = np.arange(int(room * SR)) / SR
        ir = self.rng.standard_normal((len(ir_t), 2)) * np.exp(-ir_t / (room / 4))[:, None]
        ir /= np.sqrt((ir ** 2).sum(axis=0))
        wet = np.stack([fir(fftconv(self.wet[:, c], ir[:, c]), 6000) for c in range(2)], axis=1)
        out = self.dry + self.duck * side[:, None] + wet * 0.5
        out = np.stack([fir(out[:, c], 28, high=True, taps=511) for c in range(2)], axis=1)
        out = np.tanh(out * 1.2) / 1.2
        rms = np.sqrt((out ** 2).mean()) + 1e-9
        out *= 10 ** (-17.5 / 20) / rms  # about -14 LUFS for most genres
        return out * min(1.0, 0.84 / (np.abs(out).max() + 1e-9))  # peaks near -1.5 dBFS, room for AAC


# ---------- instruments ----------
def kick(rng, punch=1.0):
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    f = 45 + 110 * punch * np.exp(-t / 0.03)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.16)
    click = fir(rng.standard_normal(n), 3000) * np.exp(-t / 0.004) * 0.4
    return np.tanh((body + click) * 1.6)


def snare(rng, tone=190, length=0.25):
    n = int(length * SR)
    t = np.arange(n) / SR
    noise = fir(fir(rng.standard_normal(n), 9000), 900, high=True) * np.exp(-t / (length / 3))
    return noise * 0.8 + np.sin(2 * np.pi * tone * t) * np.exp(-t / 0.05) * 0.6


def clap(rng):
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    burst = sum(((t > d) & (t < d + 0.008)) for d in (0, 0.011, 0.022)).astype(float)
    tail = np.exp(-(t - 0.03).clip(0) / 0.08) * (t > 0.03)
    return fir(fir(rng.standard_normal(n), 3500), 900, high=True) * (burst + tail * 0.6)


def hat(rng, open_=False):
    n = int((0.28 if open_ else 0.05) * SR)
    t = np.arange(n) / SR
    return fir(rng.standard_normal(n), 7000, high=True) * np.exp(-t / (0.09 if open_ else 0.012))


def bass(rng, f, dur, shape="saw", cut=500):
    n = int(dur * SR)
    return fir(osc(f, n, shape, rng) + osc(f / 2, n, "sine", rng) * 0.6, cut) * env(n, 0.005, 0.15, 0.7, 0.03)


def b808(rng, f, dur, glide_from=None):
    n = int(dur * SR)
    t = np.arange(n) / SR
    ff = f if glide_from is None else f + (glide_from - f) * np.exp(-t / 0.06)
    return np.tanh(np.sin(2 * np.pi * np.cumsum(np.full(n, ff) if np.isscalar(ff) else ff) / SR) * 2) * np.exp(-t / max(dur * 0.6, 0.2))


def pluck(rng, f, dur, bright=1.0, shape="saw"):
    n = int(dur * SR)
    t = np.arange(n) / SR
    top = int(min(24, SR / 2 / f))
    ph = 2 * np.pi * f * t
    y = sum(np.sin(k * ph) / k * np.exp(-t * (3 + 5 * k / bright)) for k in range(1, top + 1) if shape == "saw" or k % 2)
    return y * np.minimum(1, t / 0.002)


def keys(rng, f, dur):  # electric-piano-like FM
    n = int(dur * SR)
    t = np.arange(n) / SR
    mod = np.sin(2 * np.pi * f * t) * 1.8 * np.exp(-t * 3)
    return np.sin(2 * np.pi * f * t + mod) * np.exp(-t * 1.4) * np.minimum(1, t / 0.004)


def warm(rng, f, dur, cut=1300):
    """Warm lead: two detuned saws plus a sine an octave down, low-passed, soft attack. Sits under the mix."""
    n = int(dur * SR)
    y = osc(f, n, "saw", rng, -8) + osc(f, n, "saw", rng, 8) + osc(f / 2, n, "sine", rng) * 0.8
    return fir(y, cut) * env(n, 0.025, 0.25, 0.65, min(0.18, dur / 3)) * 0.5


def bell(rng, f, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t + 2.2 * np.exp(-t * 2.5) * np.sin(2 * np.pi * f * 3.5 * t)) * np.exp(-t * 2.2)


def pad(rng, freqs, dur, cut=2200, shape="saw"):
    n = int(dur * SR)
    y = sum(osc(f, n, shape, rng, d) for f in freqs for d in (-7, 7))
    return fir(y, cut) * env(n, min(0.6, dur / 3), 1.0, 1.0, min(0.6, dur / 3)) / len(freqs)


def taiko(rng):
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * (60 + 40 * np.exp(-t / 0.05)) * t) * np.exp(-t / 0.3) + fir(rng.standard_normal(n), 500) * np.exp(-t / 0.05) * 0.6


def riser(rng, dur):
    n = int(dur * SR)
    t = np.arange(n) / n
    y = fir(rng.standard_normal(n), 1500, high=True) * t ** 2.5
    return y + np.sin(2 * np.pi * np.cumsum(200 * 2 ** (3 * t)) / SR) * t ** 3 * 0.3


def crackle(rng, seconds):
    n = int(seconds * SR)
    y = np.zeros(n)
    idx = rng.integers(0, n, int(seconds * 25))
    y[idx] = rng.uniform(-1, 1, len(idx))
    return fir(y, 4000) * 0.5 + fir(rng.standard_normal(n), 5000, high=True) * 0.01


# ---------- composition ----------
def compose(genre: str, seconds: float, drop_at: float | None, bpm: float | None, key: str, minor: bool | None, seed: int):
    g = GENRES[genre]
    rng = np.random.default_rng(seed)
    bpm = bpm or g["bpm"]
    minor = g["minor"] if minor is None else minor
    beat = 60 / bpm
    bar = 4 * beat
    root = 24 + NOTE[key] + (12 if NOTE[key] < 7 else 0)  # bass root between G1 and F#2
    scale = MINOR if minor else MAJOR
    prog = PROGS[minor][rng.integers(len(PROGS[minor]))]
    nbars = int(np.ceil(seconds / bar))
    # the first bar line at or after drop_at, allowing ~3% of a bar of slack so 3.43 s at 140 BPM means bar 2, not bar 3
    drop_bar = max(1, min(nbars - 2, int(np.ceil((drop_at if drop_at is not None else seconds * 0.25) / bar - 0.03))))
    mix = Mix(nbars * bar + 2.0, rng)

    def deg(d: int, octave: int = 0) -> int:
        return root + 12 * octave + 12 * (d // 7) + scale[d % 7]

    def chord(d: int, octave: int = 2, n: int = 3) -> list[int]:
        return [deg(d + 2 * i, octave) for i in range(n)]

    def new_motif() -> list[int]:
        return [int(rng.integers(0, 5)) * 2 % 7 for _ in range(4)] + [int(rng.integers(0, 7)) for _ in range(4)]

    motif, motif2 = new_motif(), new_motif()
    rhythm = [0, 0.75, 1.5, 2, 2.5, 3, 3.5][: 5 + int(rng.integers(0, 3))]
    rhythm2 = [[0, 0.5, 1.5, 2.5, 3], [0, 1, 1.75, 2.5, 3.25], [0.5, 1, 2, 2.75, 3.5]][int(rng.integers(0, 3))]
    half = drop_bar + max(1, (nbars - 1 - drop_bar) // 2)  # first bar of the main section's second half
    swing = beat * 0.12 if genre == "lofi" else 0.0
    sections = []

    for b in range(nbars):
        t0 = b * bar
        d = prog[b % 4]
        part = "intro" if b < drop_bar - 1 else "build" if b == drop_bar - 1 else "end" if b == nbars - 1 else "main"
        if not sections or sections[-1]["name"] != part:
            sections.append({"name": part, "start": round(t0, 3)})
        full, last = part in ("main",), part == "end"
        second = full and b >= half
        chord_notes = chord(d, 2, 4 if genre in ("lofi", "calm", "synthwave") else 3)

        # harmony bed
        if genre in ("synthwave", "cinematic", "calm", "lofi", "house", "bright", "hype"):
            cut = {"synthwave": 1800, "cinematic": 1400, "calm": 1600, "lofi": 1200, "house": 900, "bright": 2600, "hype": 900}[genre]
            if part == "intro" and genre in ("house", "synthwave", "bright"):
                cut *= 0.6
            if genre == "lofi":
                for i, m in enumerate(chord_notes):
                    mix.add(t0 + i * 0.012, keys(rng, hz(m), bar * 0.95), 0.16, pan=(i - 1.5) * 0.3, send=0.3)
            else:
                mix.add(t0, pad(rng, [hz(m) for m in chord_notes], bar + 0.2, cut, "saw" if genre != "calm" else "sine"),
                        0.22 if genre in ("cinematic", "calm") else 0.13, send=0.5, duck=genre in ("house", "synthwave"))
        if genre == "chiptune":
            for i in range(16):  # fast arpeggio
                m = chord_notes[i % len(chord_notes)] + 12
                mix.add(t0 + i * beat / 4, pluck(rng, hz(m), beat / 4, 3, "square"), 0.08, pan=0.2 * ((i % 2) * 2 - 1))

        # drums
        def drums(kind: str):
            for i in range(4):
                t = t0 + i * beat
                if kind in ("four", "half") and (kind == "four" or i in (0,)):
                    mix.add(t, kick(rng), 0.55)
                    mix.kicks.append(t)
                if kind == "half" and i == 2:
                    mix.add(t, snare(rng, 200, 0.3), 0.4, send=0.25)
                if kind == "four" and i in (1, 3):
                    mix.add(t, clap(rng) if genre in ("house", "bright") else snare(rng), 0.35, send=0.2)
                if kind == "four":
                    mix.add(t + beat / 2, hat(rng, open_=genre == "house"), 0.12, pan=0.3)
        if genre in ("house", "bright", "chiptune") and full:
            drums("four")
        elif genre == "synthwave" and full:
            for i in range(4):
                if i in (0, 2):
                    mix.add(t0 + i * beat, kick(rng, 0.8), 0.5)
                    mix.kicks.append(t0 + i * beat)
                if i in (1, 3):
                    mix.add(t0 + i * beat, snare(rng, 180, 0.4), 0.38, send=0.6)  # big gated-style snare
                for h in range(2):
                    mix.add(t0 + i * beat + h * beat / 2, hat(rng), 0.07, pan=-0.2)
        elif genre == "lofi" and part != "intro":
            for i in range(4):
                if i in (0, 2) or (i == 3 and rng.random() < 0.4):
                    mix.add(t0 + i * beat + (beat / 2 if i == 3 else 0), kick(rng, 0.6), 0.35)
                if i in (1, 3):
                    mix.add(t0 + i * beat, snare(rng, 170, 0.18), 0.22, send=0.15)
                for h in range(2):
                    mix.add(t0 + i * beat + h * (beat / 2 + swing), hat(rng), 0.06, pan=0.25)
        elif genre == "hype" and part in ("intro", "build"):  # sparse ticking hats so the intro is never silent
            for i in range(8):
                mix.add(t0 + i * beat / 2, hat(rng), 0.05 if i % 2 else 0.035, pan=0.3)
        if genre == "hype" and full:
            mix.add(t0, kick(rng), 0.6)
            mix.kicks.append(t0)
            mix.add(t0 + 2 * beat, snare(rng, 210, 0.3), 0.45, send=0.2)
            if second:
                mix.add(t0 + 3.5 * beat, snare(rng, 230, 0.12), 0.12)  # ghost note
            rolls = (3, 11, 15) if second else (7, 14)
            for i in range(16):  # hats with rolls
                n = 3 if i in rolls else 1
                for r in range(n):
                    mix.add(t0 + i * beat / 4 + r * beat / 12, hat(rng), 0.06, pan=0.3)
        elif genre == "cinematic" and part in ("main", "build"):
            for i in range(4):
                if i in (0, 2) or part == "build":
                    mix.add(t0 + i * beat, taiko(rng), 0.45 if i == 0 else 0.3, send=0.4)
        elif genre == "calm" and full:
            for i in range(8):
                mix.add(t0 + i * beat / 2, hat(rng), 0.025, pan=0.4)

        # bass
        bm = deg(d, 0)
        if genre == "hype" and part != "intro":
            if second:  # a busier, syncopated 808 line
                mix.add(t0, b808(rng, hz(bm), beat * 1.4), 0.42)
                mix.add(t0 + 1.5 * beat, b808(rng, hz(bm), beat * 0.9), 0.34)
                mix.add(t0 + 2.75 * beat, b808(rng, hz(deg(d + 4, 0)), beat * 1.1, hz(bm)), 0.36)
            else:
                mix.add(t0, b808(rng, hz(bm), bar * 0.7, hz(bm + 7) if b % 2 else None), 0.42)
        elif genre in ("house", "bright") and part != "intro":
            for i in range(4):
                mix.add(t0 + i * beat + beat / 2, bass(rng, hz(bm), beat * 0.45, "saw", 700), 0.3, duck=True)
        elif genre == "synthwave" and part != "intro":
            for i in range(8):
                mix.add(t0 + i * beat / 2, bass(rng, hz(bm), beat * 0.45, "saw", 900), 0.26, duck=True)
        elif genre == "chiptune" and part != "intro":
            for i in range(8):
                mix.add(t0 + i * beat / 2, bass(rng, hz(bm + (12 if i % 2 else 0)), beat * 0.4, "square", 2500), 0.16)
        elif genre in ("lofi", "calm", "cinematic"):
            mix.add(t0, bass(rng, hz(bm), bar * 0.9, "sine" if genre != "cinematic" else "saw", 300), 0.32 if genre != "calm" else 0.22, send=0.1)

        # melody (main section; a variation every other bar; a resolving note on the end bar)
        if part == "main" or (last and genre != "calm"):
            base = motif2 if second else motif
            # two-bar phrases: a call, then an answer that moves the second half and lands on a chord tone
            notes = base if b % 2 == 0 else base[:4] + [m - 1 for m in base[4:6]] + [0, 2]
            inst = {"house": "pluck", "synthwave": "lead", "lofi": "keys", "cinematic": "bell", "hype": "warm",
                    "chiptune": "square", "calm": "pluck", "bright": "pluck"}[genre]
            steps = [0] if last else (rhythm2 if second else rhythm)
            for j, st in enumerate(steps):
                dg = d + (notes[j % len(notes)] if not last else 0)
                m = deg(dg, 2 if genre == "hype" else 3) + (12 if genre in ("chiptune", "bright") else 0)
                ln = beat * (1.8 if last else 0.9)
                sig = {"pluck": lambda: pluck(rng, hz(m), ln, 1.5), "keys": lambda: keys(rng, hz(m), ln),
                       "bell": lambda: bell(rng, hz(m), ln * 1.5), "square": lambda: pluck(rng, hz(m), ln, 2.5, "square"),
                       "warm": lambda: warm(rng, hz(m), ln * 1.2),
                       "lead": lambda: fir(osc(hz(m), int(ln * SR), "saw", rng), 2400) * env(int(ln * SR), 0.01, 0.2, 0.6, 0.1)}[inst]()
                mix.add(t0 + st * beat + (swing if genre == "lofi" and st % 1 else 0), sig, 0.2 if inst == "warm" else 0.16,
                        pan=0.15, send=0.25 if inst == "warm" else 0.35)

        # build: riser into the drop, snare roll in the last bar
        if part == "build" and genre not in ("calm", "lofi"):
            mix.add(t0, riser(rng, bar), 0.12)
            if genre in ("house", "bright", "hype", "synthwave", "chiptune"):
                for i in range(8):
                    mix.add(t0 + bar / 2 + i * beat / 4, snare(rng, 200, 0.12), 0.06 + 0.03 * i)
        if b == drop_bar and genre not in ("calm", "lofi"):
            mix.add(t0, kick(rng), 0.4)  # an extra hit on the drop
            if genre == "cinematic":
                mix.add(t0, taiko(rng), 0.6, send=0.6)

    if genre == "lofi":
        mix.add(0, crackle(rng, nbars * bar), 0.6, pan=0.1)
    room = {"cinematic": 3.0, "calm": 2.6, "synthwave": 2.2, "lofi": 1.2}.get(genre, 1.5)
    pump = {"house": 0.6, "synthwave": 0.45, "bright": 0.35}.get(genre, 0.0)
    out = mix.render(room, pump)
    total = int(seconds * SR)
    out = out[:total]
    fade = int(min(1.2, seconds / 6) * SR)
    out[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.5
    cues = {"genre": genre, "bpm": bpm, "beat": round(beat, 5), "bar": round(bar, 5), "first_beat": 0.0,
            "drop": round(drop_bar * bar, 3), "bars": [round(i * bar, 3) for i in range(nbars + 1) if i * bar <= seconds],
            "sections": [dict(s, end=round(min(seconds, sections[i + 1]["start"] if i + 1 < len(sections) else seconds), 3)) for i, s in enumerate(sections)],
            "key": key + (" minor" if minor else " major"), "seed": seed}
    return out, cues


def main() -> None:
    a = sys.argv[1:]
    if "--list" in a or not a:
        for name, g in GENRES.items():
            print(f"  {name:10s} {g['bpm']:3d} BPM  {g['use']}")
        return
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d  # noqa: E731
    genre = opt("--genre", "house")
    if genre not in GENRES:
        sys.exit(f"unknown genre {genre}; try --list")
    seconds = float(opt("--seconds", 20))
    out = Path(opt("--out", "music.wav"))
    minor = True if "--minor" in a else False if "--major" in a else None
    audio, cues = compose(genre, seconds, float(opt("--drop-at")) if opt("--drop-at") else None,
                          float(opt("--bpm")) if opt("--bpm") else None, opt("--key", "A"), minor, int(opt("--seed", 7)))
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((audio * 32767).astype("<i2").tobytes())
    out.with_name(out.stem + ".cues.json").write_text(json.dumps(cues, indent=1))
    parts = ", ".join(f"{sec['name']} {sec['start']}" for sec in cues["sections"])
    print(f"wrote {out} ({seconds:.1f} s, {genre}, {cues['bpm']} BPM, {cues['key']}); drop at {cues['drop']} s; sections: {parts}")


if __name__ == "__main__":
    main()
