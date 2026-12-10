"""Build skills/pitch/assets/sfx/: a small, curated sound-effect set (38 files, under 1.5 MB).

Usage (maintainers only; users never need this):
  uv run --no-project --with numpy python tools/build_sfx.py --kenney-dir <folder>   rebuild everything
  uv run --no-project --with numpy python tools/build_sfx.py --synth-only            add synthesized sounds that
                                                                                      aren't there yet (no packs needed,
                                                                                      existing files untouched)

- 19 sounds are picked from Kenney's CC0 sound packs and renamed by role. Kenney (https://kenney.nl) releases
  them under CC0: free for any use, redistribution allowed, no credit required. To rebuild, download these
  packs from kenney.nl ("Interface Sounds", "UI Audio", "Impact Sounds", "Casino Audio"), and put their
  sound files in <folder> under one subfolder per pack: interface/, ui/, impact/, casino/
  (e.g. <folder>/impact/impactPunch_heavy_002.ogg).
- 19 sounds (whooshes, risers, a reverse swell, a sub drop, a downlifter, key and cursor clicks, a dither
  dissolve, a polarity snap, a UI pop, and the v0.4 foley: a paper slide, a tactile click, a lock thud, a scan sweep,
  a sub hit) are synthesized here from noise, impulses and sine sweeps. They are original to Pitch and released under CC0 like the rest.
Every file: mono, 48 kHz, Opus 64 kb/s, 5 ms fades, peak at -1 dBFS; recorded sounds have leading silence trimmed.
"""

import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "skills" / "pitch" / "assets" / "sfx"
SR = 48000

KENNEY = {  # role name: (source file, what it's for)
    "click-soft": ("interface/click_001.ogg", "soft UI click: buttons, selections"),
    "click-ui": ("ui/click1.ogg", "crisp UI click: the cursor clicking"),
    "tap": ("ui/rollover2.ogg", "tiny tap: small items appearing in a list"),
    "hover": ("ui/rollover1.ogg", "short airy swipe: hover, a card sliding a little"),
    "toggle": ("ui/switch22.ogg", "switch flip: settings, on/off, mode change"),
    "switch-deep": ("interface/switch_005.ogg", "low mechanical switch: a bigger state change"),
    "pop-high": ("interface/drop_001.ogg", "bright pop: a badge, a dot, a small reveal"),
    "pop": ("interface/drop_002.ogg", "round pop: cards and words appearing"),
    "pop-low": ("interface/drop_003.ogg", "low pop: heavier items landing"),
    "ding": ("interface/bong_001.ogg", "short notification: success, done"),
    "glitch": ("interface/glitch_002.ogg", "digital glitch burst: glitch moves, errors"),
    "error-buzz": ("interface/error_005.ogg", "error buzz: the problem scene, a failed command"),
    "sparkle": ("impact/impactGlass_light_001.ogg", "glass tick: a highlight landing, a small win"),
    "hit-heavy": ("impact/impactPunch_heavy_002.ogg", "deep punch: the drop, the big reveal"),
    "hit-medium": ("impact/impactPunch_medium_001.ogg", "medium punch: slams, scene hits"),
    "thud-soft": ("impact/impactSoft_heavy_001.ogg", "soft low thud: calm reveals, things settling"),
    "bell-hit": ("impact/impactBell_heavy_000.ogg", "resonant bell hit: the end card, a milestone"),
    "slam-plate": ("impact/impactPlate_heavy_001.ogg", "hard plate slam: stamps, wild moments"),
    "swish-short": ("casino/card-slide-1.ogg", "paper swish: cards, sheets, quick slides"),
}

SYNTH = {
    "whoosh-short": "fast whoosh (0.45 s): whip pans, quick cuts",
    "whoosh-long": "long whoosh (1.0 s): big camera moves, cube and flip transitions",
    "riser-2s": "2 s riser: into a drop or a reveal (end it on the hit)",
    "riser-4s": "4 s riser: a long build into the peak",
    "reverse-swell": "reverse swell (1.2 s): sucks into a cut",
    "sub-drop": "sub boom (1.6 s): under the drop or the logo",
    "downlifter": "downlifter (1.5 s): after the peak, into a calm scene",
    "key": "keyboard key click: typing (vary the timing and gain, reuse freely)",
    "key-mech": "mechanical key tap, down and up: typing in a URL bar or terminal close-ups",
    "cursor-click": "tiny crisp cursor click: a pointer clicking a CTA (pair with a ripple)",
    "dither-dissolve": "pixel/dither dissolve crackle (0.8 s): dissolve wipes, pixel transitions",
    "swoosh-crisp": "short bright swoosh (0.3 s): card flips, quick editorial slides",
    "polarity-snap": "hard snap with a low thump: polarity/color flips, hard cuts",
    "ui-pop": "round bubble pop: badges, counters, small UI items appearing",
    "paper-slide": "paper sliding on paper (0.5 s): sheets, layered cards fanning out, a highlighter pass",
    "tactile-click": "dry tactile click with a little body: split-flap ticks, counters landing, a cursor on a real key",
    "lock-thud": "a latch closing with a low thud (0.5 s): a barrier locking, a stamp landing",
    "scan-sweep": "a fast bright scan sweep (0.6 s): scanner wipes, a scan line running down a page",
    "sub-hit": "a short sub impact (0.9 s): a match cut, a reveal, the drop in a restrained cut",
}


def noise(n: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).standard_normal(n)


def sweep_filter(x: np.ndarray, f0: float, f1: float, q: float = 2.5) -> np.ndarray:
    """Band-pass with a center frequency gliding from f0 to f1 (state-variable filter, per sample)."""
    n = len(x)
    fc = f0 * (f1 / f0) ** (np.arange(n) / n)
    low = band = 0.0
    y = np.empty(n)
    for i in range(n):
        f = 2 * np.sin(np.pi * fc[i] / SR)
        high = x[i] - low - band / q
        band += f * high
        low += f * band
        y[i] = band
    return y


def synth(name: str) -> np.ndarray:
    if name in ("whoosh-short", "whoosh-long"):
        d = 0.45 if name == "whoosh-short" else 1.0
        n = int(d * SR)
        t = np.arange(n) / n
        env = np.sin(np.pi * t ** 0.7) ** 2
        return sweep_filter(noise(n, 1 if d < 1 else 2), 300, 3500 if d < 1 else 2500) * env
    if name in ("riser-2s", "riser-4s"):
        d = 2.0 if name == "riser-2s" else 4.0
        n = int(d * SR)
        t = np.arange(n) / SR
        p = t / d
        air = sweep_filter(noise(n, 3), 200, 6000, q=1.5) * p ** 2
        tone = np.sin(2 * np.pi * np.cumsum(110 * 2 ** (2.5 * p)) / SR) * p ** 3 * 0.35
        trem = 1 + 0.25 * np.sin(2 * np.pi * (2 + 10 * p) * t)
        return (air + tone) * trem
    if name == "reverse-swell":
        n = int(1.2 * SR)
        t = np.arange(n) / n
        hit = sweep_filter(noise(n, 4), 1800, 400, q=1.2) * np.exp(-t * 5) + np.sin(2 * np.pi * 70 * t * 1.2) * np.exp(-t * 4) * 0.6
        return hit[::-1]
    if name == "sub-drop":
        n = int(1.6 * SR)
        t = np.arange(n) / SR
        f = 35 + 55 * np.exp(-t * 3)
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
        click = sweep_filter(noise(n, 5), 2500, 300, q=1) * np.exp(-t * 40) * 0.5
        return np.tanh((body + click) * 1.5)
    if name == "key":
        n = int(0.12 * SR)
        t = np.arange(n) / SR
        click = sweep_filter(noise(n, 7), 4200, 2600, q=3) * np.exp(-t * 90)
        thock = np.sin(2 * np.pi * 180 * t) * np.exp(-t * 60) * 0.5
        return click + thock
    if name == "key-mech":
        n = int(0.16 * SR)
        t = np.arange(n) / SR
        down = sweep_filter(noise(n, 8), 3600, 2800, q=4) * np.exp(-t * 120) + np.sin(2 * np.pi * 150 * t) * np.exp(-t * 45) * 0.6
        up = np.zeros(n)
        k = int(0.07 * SR)
        up[k:] = sweep_filter(noise(n - k, 9), 5000, 4200, q=4) * np.exp(-t[: n - k] * 160) * 0.45
        return down + up
    if name == "cursor-click":
        n = int(0.05 * SR)
        t = np.arange(n) / SR
        return sweep_filter(noise(n, 10), 4200, 3800, q=4) * np.exp(-t * 150) + np.sin(2 * np.pi * 900 * t) * np.exp(-t * 120) * 0.6
    if name == "dither-dissolve":
        n = int(0.8 * SR)
        p = np.arange(n) / n
        rng = np.random.default_rng(11)
        grains = (rng.random(n) < 0.002 + 0.03 * np.sin(np.pi * p) ** 2).astype(float) * rng.choice([-1.0, 1.0], n)
        y = sweep_filter(grains, 4500, 1500, q=1.5)
        return np.round(y / (np.abs(y).max() + 1e-9) * 6) / 6 * np.sin(np.pi * p) ** 0.5  # 3-bit steps: the dither grit
    if name == "swoosh-crisp":
        n = int(0.3 * SR)
        p = np.arange(n) / n
        return sweep_filter(noise(n, 12), 1500, 7000, q=3) * np.sin(np.pi * p ** 0.5) ** 3
    if name == "polarity-snap":
        n = int(0.25 * SR)
        t = np.arange(n) / SR
        snap = sweep_filter(noise(n, 13), 3000, 2000, q=2) * np.exp(-t * 300)
        tone = np.sin(2 * np.pi * np.cumsum(300 + 900 * np.exp(-t * 60)) / SR) * np.exp(-t * 30) * 0.5
        thump = -np.sin(2 * np.pi * 60 * t) * np.exp(-t * 18) * 0.7  # flipped polarity under the snap
        return snap + tone + thump
    if name == "ui-pop":
        n = int(0.12 * SR)
        t = np.arange(n) / SR
        f = 900 - 500 * np.exp(-t * 90)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, t / 0.002) * np.exp(-t * 40)
    if name == "downlifter":
        n = int(1.5 * SR)
        t = np.arange(n) / n
        return sweep_filter(noise(n, 6), 5000, 150, q=1.8) * (1 - t) ** 1.5 * np.sin(np.pi * np.minimum(t * 8, 0.5))
    if name == "paper-slide":
        n = int(0.5 * SR)
        p = np.arange(n) / n
        rng = np.random.default_rng(14)
        grit = 1 + 0.6 * (rng.random(n) < 0.004)  # paper fibres catching
        return sweep_filter(noise(n, 14), 2200, 4200, q=0.9) * np.sin(np.pi * p ** 0.6) ** 2 * grit
    if name == "tactile-click":
        n = int(0.08 * SR)
        t = np.arange(n) / SR
        click = sweep_filter(noise(n, 15), 2600, 2200, q=5) * np.exp(-t * 140)
        body = np.sin(2 * np.pi * 420 * t) * np.exp(-t * 60) * 0.7 + np.sin(2 * np.pi * 130 * t) * np.exp(-t * 40) * 0.5
        return click + body
    if name == "lock-thud":
        n = int(0.5 * SR)
        t = np.arange(n) / SR
        latch = sweep_filter(noise(n, 16), 3000, 1800, q=4) * np.exp(-t * 160)
        late = np.zeros(n)
        k = int(0.035 * SR)  # the bolt seating a moment after the latch
        late[k:] = sweep_filter(noise(n - k, 17), 1500, 900, q=3)[: n - k] * np.exp(-t[: n - k] * 120) * 0.6
        thud = np.sin(2 * np.pi * np.cumsum(55 + 60 * np.exp(-t * 40)) / SR) * np.exp(-t * 9)
        return np.tanh((latch + late + thud) * 1.4)
    if name == "scan-sweep":
        n = int(0.6 * SR)
        p = np.arange(n) / n
        hiss = sweep_filter(noise(n, 18), 800, 6500, q=2.2) * np.sin(np.pi * p) ** 1.5
        hum = np.sin(2 * np.pi * np.cumsum(180 + 260 * p) / SR) * np.sin(np.pi * p) ** 2 * 0.25
        return hiss + hum
    if name == "sub-hit":
        n = int(0.9 * SR)
        t = np.arange(n) / SR
        body = np.sin(2 * np.pi * np.cumsum(42 + 40 * np.exp(-t * 18)) / SR) * np.exp(-t * 4.5)
        knock = sweep_filter(noise(n, 19), 600, 200, q=1.2) * np.exp(-t * 60) * 0.6
        return np.tanh((body + knock) * 1.6)
    raise ValueError(name)


def write_wav(x: np.ndarray, path: Path) -> None:
    x = x / (np.abs(x).max() + 1e-9) * 0.89
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def encode(src: Path, dst: Path, trim: bool = True) -> None:
    """Trim leading silence (recorded sounds only), 5 ms fades, peak to -1 dBFS, mono 48 kHz Opus 64 kb/s."""
    peak = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af", "volumedetect", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    mx = float(peak.split("max_volume:")[1].split("dB")[0])
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                               capture_output=True, text=True).stdout)
    af = (("silenceremove=start_periods=1:start_threshold=-50dB," if trim else "") + f"volume={-1 - mx:.2f}dB,"
          f"afade=t=in:d=0.005,afade=t=out:st={max(dur - 0.02, 0):.3f}:d=0.015")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-af", af, "-ac", "1", "-ar", str(SR),
                    "-c:a", "libopus", "-b:a", "64k", str(dst)], check=True)


def synth_only() -> None:
    """Add the synthesized sounds that aren't built yet; Kenney files and existing sounds stay as they are."""
    index = json.loads((OUT / "index.json").read_text())
    new = [n for n in SYNTH if not (OUT / f"{n}.ogg").exists()]
    with tempfile.TemporaryDirectory() as tmp:
        for name in new:
            wav = Path(tmp) / f"{name}.wav"
            write_wav(synth(name), wav)
            encode(wav, OUT / f"{name}.ogg", trim=False)
            index[name] = {"use": SYNTH[name], "source": "synthesized for Pitch (tools/build_sfx.py), CC0",
                           "seconds": round(float(subprocess.run(
                               ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(OUT / f"{name}.ogg")],
                               capture_output=True, text=True).stdout), 2)}
    (OUT / "index.json").write_text(json.dumps(index, indent=1) + "\n")
    print(f"added {len(new)} sounds ({', '.join(new) or 'none missing'}); {len(index)} in the index")


def main() -> None:
    if "--synth-only" in sys.argv:
        return synth_only()
    if "--kenney-dir" not in sys.argv:
        sys.exit("usage: build_sfx.py --kenney-dir <folder with interface/, ui/, impact/, casino/ from kenney.nl>")
    kenney = Path(sys.argv[sys.argv.index("--kenney-dir") + 1]).expanduser()
    missing = [src for src, _ in KENNEY.values() if not (kenney / src).exists()]
    if missing:
        sys.exit(f"missing in {kenney}: {', '.join(missing[:5])}{' ...' if len(missing) > 5 else ''}")
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.ogg"):
        old.unlink()
    index = {}
    for name, (src, use) in KENNEY.items():
        encode(kenney / src, OUT / f"{name}.ogg")
        pack = {"interface": "Interface Sounds", "ui": "UI Audio", "impact": "Impact Sounds", "casino": "Casino Audio"}[src.split("/")[0]]
        index[name] = {"use": use, "source": f"Kenney, {pack} (kenney.nl), CC0"}
    with tempfile.TemporaryDirectory() as tmp:
        for name, use in SYNTH.items():
            wav = Path(tmp) / f"{name}.wav"
            write_wav(synth(name), wav)
            encode(wav, OUT / f"{name}.ogg", trim=False)  # risers start near-silent on purpose
            index[name] = {"use": use, "source": "synthesized for Pitch (tools/build_sfx.py), CC0"}
    for name in index:
        f = OUT / f"{name}.ogg"
        index[name]["seconds"] = round(float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
            capture_output=True, text=True).stdout), 2)
    (OUT / "index.json").write_text(json.dumps(index, indent=1) + "\n")
    total = sum(f.stat().st_size for f in OUT.iterdir())
    print(f"wrote {len(index)} sounds to {OUT.relative_to(ROOT)} ({total / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
