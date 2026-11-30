"""Reference only: a complete synthesized soundtrack, written for one 20 s vertical demo of a document-reading app.
Adapt it per video: tempo, key, chords, which bars have drums, and the hits on scene cuts.
Original docstring follows."""

"""Soundtrack for a 20 s vertical demo video: 96 BPM, D minor pentatonic, 20.0 s, 48 kHz stereo.

Everything (drums, bass, pad, koto-like plucks and the effects) sits on one beat grid counted from t=0.
Run: uv run --no-project --with numpy python music.py  -> music.wav
"""

import wave

import numpy as np

SR = 48000
DUR = 20.0
BEAT = 60 / 96  # 0.625 s
BAR = 4 * BEAT
N = int(SR * DUR)
rng = np.random.default_rng(7)

dry = np.zeros((N, 2))  # goes to the reverb too
low = np.zeros((N, 2))  # bass and kick, kept dry


def hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def add(buf: np.ndarray, t0: float, sig: np.ndarray, gain: float = 1.0, pan: float = 0.0) -> None:
    i = int(round(t0 * SR))
    if i >= N:
        return
    sig = sig[: N - i]
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    buf[i : i + len(sig), 0] += sig * gain * l * 1.414
    buf[i : i + len(sig), 1] += sig * gain * r * 1.414


def lowpass(x: np.ndarray, cut: float) -> np.ndarray:
    a = np.exp(-2 * np.pi * cut / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):  # short buffers only
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def pluck(m: float, length: float = 1.8, bright: float = 1.0) -> np.ndarray:
    """Koto-like pluck: partials with faster decay up high, a slight pitch drop at the attack."""
    t = np.arange(int(length * SR)) / SR
    f = hz(m) * (1 + 0.006 * np.exp(-t / 0.03))
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.zeros_like(t)
    for n in range(1, 9):
        amp = abs(np.sin(n * np.pi * 0.23)) / n * (bright ** (n - 1))
        s += amp * np.sin(n * ph) * np.exp(-t * (2.2 + 1.6 * n))
    s += 0.15 * rng.standard_normal(len(t)) * np.exp(-t / 0.004)
    s *= np.minimum(1, t / 0.002)
    return s / 1.6


def pad_note(m: float, length: float) -> np.ndarray:
    t = np.arange(int(length * SR)) / SR
    s = np.zeros_like(t)
    for det in (-4, 4):
        f = hz(m) * 2 ** (det / 1200)
        for n in range(1, 6):
            s += np.sin(2 * np.pi * f * n * t + n * det) / n**1.6
    env = np.minimum(1, t / 0.5) * np.minimum(1, (length - t) / 0.45)
    return s * env * (1 + 0.08 * np.sin(2 * np.pi * 0.4 * t))


def thud(m: float, length: float = 0.35, body: float = 1.0) -> np.ndarray:
    t = np.arange(int(length * SR)) / SR
    f = hz(m) * (1 + 1.2 * np.exp(-t / 0.02))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (0.09 * body))
    return s


def kick() -> np.ndarray:
    t = np.arange(int(0.35 * SR)) / SR
    f = 46 + 90 * np.exp(-t / 0.035)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.13)


def noise_hit(length: float, decay: float, cut_lo: float, cut_hi: float) -> np.ndarray:
    n = rng.standard_normal(int(length * SR))
    band = lowpass(n, cut_hi) - lowpass(n, cut_lo)
    t = np.arange(len(n)) / SR
    return band * np.exp(-t / decay)


def swell(length: float, cut: float) -> np.ndarray:
    """Soft noise swell that peaks at its end (placed so it ends on a cut)."""
    n = lowpass(rng.standard_normal(int(length * SR)), cut)
    t = np.arange(len(n)) / SR
    return n * (t / length) ** 2.5


# Chords per bar (MIDI): Dm | Dm | Bb | C | Dm | Bb | C | F
CHORDS = [
    [50, 57, 62, 65, 69, 76],
    [50, 57, 62, 65, 69, 76],
    [46, 53, 58, 62, 65, 72],
    [48, 55, 60, 64, 67, 74],
    [50, 57, 62, 65, 69, 76],
    [46, 53, 58, 62, 65, 72],
    [48, 55, 60, 64, 67, 74],
    [41, 48, 53, 57, 60, 67],
]
ROOTS = [38, 38, 34, 36, 38, 34, 36, 29]

for b, chord in enumerate(CHORDS):
    length = BAR + 0.45 if b < 7 else DUR - 7 * BAR
    for k, m in enumerate(chord):
        add(dry, b * BAR, pad_note(m, length), 0.022, pan=(k / 5 - 0.5) * 0.8)

# Bass from the reveal on: root on beat 1 and the "and" of 3.
for b in range(1, 8):
    root = hz(ROOTS[b])
    hits = [(0, 1.5), (2.5, 1.5)] if b < 7 else [(0, 2.5)]
    for beat, ln in hits:
        t = np.arange(int(ln * SR)) / SR
        s = (np.sin(2 * np.pi * root * t) + 0.25 * np.sin(4 * np.pi * root * t)) * np.exp(-t / 0.6) * np.minimum(1, t / 0.01)
        add(low, b * BAR + beat * BEAT, s, 0.16)

# Melody: (bar, beat, midi, velocity). Motif D-F-A lands with each three-step reveal.
MEL = [
    (0, 0, 74, 0.9), (0, 0.75, 77, 0.6), (0, 1.5, 81, 0.7), (0, 2, 79, 0.6), (0, 3, 77, 0.6), (0, 3.5, 74, 0.5),
    (1, 0, 86, 0.8), (1, 0.5, 74, 0.7), (1, 1, 77, 0.7), (1, 1.5, 81, 0.8), (1, 2.5, 79, 0.5), (1, 3, 77, 0.5),
    (2, 1, 77, 0.6), (2, 1.5, 74, 0.5), (2, 2, 77, 0.6), (2, 2.5, 79, 0.6), (2, 3, 86, 0.5),
    (3, 0, 79, 1.0), (3, 0.5, 84, 0.5), (3, 2, 76, 0.5), (3, 3, 79, 0.5), (3, 3.5, 81, 0.5),
    (4, 0.5, 74, 0.8), (4, 1, 77, 0.8), (4, 1.5, 81, 0.9), (4, 3, 79, 0.5),
    (5, 0.5, 77, 0.7), (5, 1, 74, 0.7), (5, 2, 81, 0.6), (5, 2.5, 77, 0.6),
    (6, 0, 72, 0.9), (6, 0.5, 79, 0.5), (6, 2, 76, 0.5), (6, 3, 79, 0.5),
    (7, 0, 72, 0.8), (7, 0.5, 77, 0.8), (7, 1, 81, 0.9), (7, 2, 84, 0.7),
]
for i, (b, beat, m, v) in enumerate(MEL):
    add(dry, b * BAR + beat * BEAT, pluck(m, 2.2, 0.85), 0.20 * v, pan=0.25 * np.sin(i * 1.7))

# Drums from 2.5 s. Bar 6 (privacy) is kick only; bar 7 just one kick.
K, R = kick(), noise_hit(0.12, 0.035, 1200, 4500)
for b in range(1, 8):
    t0 = b * BAR
    for beat in (0, 2):
        if b == 7 and beat == 2:
            continue
        add(low, t0 + beat * BEAT, K, 0.34)
    if b in (6, 7):
        continue
    for beat in (1, 3):
        add(dry, t0 + beat * BEAT, R, 0.10, pan=0.1)
    for e in range(8):
        hat = noise_hit(0.05, 0.012 if e % 2 == 0 else 0.02, 6000, 14000)
        add(dry, t0 + e * BEAT / 2, hat, 0.035 if e % 2 == 0 else 0.05, pan=-0.3)

# Effects, all in D and on the grid.
for i in range(4):  # pages landing in the hook
    add(low, i * BEAT, thud(38, 0.3), 0.20)
    add(dry, i * BEAT, noise_hit(0.08, 0.02, 200, 2500), 0.12, pan=(-0.3, 0.3, -0.15, 0.15)[i])
add(dry, BAR - 0.9, swell(0.9, 3000), 0.05)  # riser into the reveal
for cut in (9 * BEAT, 16 * BEAT, 20 * BEAT, 28 * BEAT):
    add(dry, cut - 0.3, swell(0.3, 2500), 0.035)
add(dry, 11 * BEAT, pluck(98, 0.4, 0.5), 0.07)  # tap on the answer card (D7, tiny)
add(low, 12 * BEAT, thud(38, 0.4, 1.3), 0.20)  # red box lands
add(dry, 12 * BEAT, noise_hit(0.06, 0.015, 300, 3000), 0.10)
add(low, 24 * BEAT, thud(26, 0.7, 2.2), 0.26)  # seal stamp
add(dry, 24 * BEAT, noise_hit(0.1, 0.03, 150, 2000), 0.16)
add(low, 28 * BEAT, thud(29, 0.6, 2.0), 0.22)  # outro hit on F

# Reverb: stereo decaying-noise impulse response, FFT convolution.
ir_t = np.arange(int(1.8 * SR)) / SR
ir = rng.standard_normal((len(ir_t), 2)) * np.exp(-ir_t / 0.45)[:, None]
ir[:, 0] = lowpass(ir[:, 0], 5000)
ir[:, 1] = lowpass(ir[:, 1], 5000)
ir /= np.sqrt((ir**2).sum(axis=0))
size = 1 << int(np.ceil(np.log2(N + len(ir))))
wet = np.stack([np.fft.irfft(np.fft.rfft(dry[:, c], size) * np.fft.rfft(ir[:, c], size), size)[:N] for c in range(2)], axis=1)

mix = dry + 0.35 * wet + low
mix = np.tanh(mix * 1.4) / 1.4  # gentle soft clip
t = np.arange(N) / SR
mix *= np.minimum(1, t / 0.005)[:, None] * np.clip((DUR - t) / 0.6, 0, 1)[:, None]
mix *= 0.89 / np.abs(mix).max()

with wave.open("music.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())

rms = np.sqrt((mix**2).mean())
print(f"wrote music.wav {N / SR:.3f}s peak {np.abs(mix).max():.3f} rms {20 * np.log10(rms):.1f} dBFS")
