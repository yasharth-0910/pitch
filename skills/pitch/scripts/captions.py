"""Word-by-word timing for synced captions (blocks/captions.js plays them). Python standard library only.

Usage: python3 captions.py <work/type.json> [--mode auto|even|beat] [--bpm N] [--per beat|half] [--offset S]

For every line of the voice script it decides each word's start and end on the video's clock:
  voice      the provider returned word times (VoiceStudio, ElevenLabs; saved by voice.py in <stem>-vo/meta.json)
  estimated  a voice clip exists but without times (Gemini, system voice): the clip's real length is shared out
             by syllables, and real pauses found in the clip are matched to commas and full stops
  even       no voice-over: words share the time from the line's start to the next line, by syllables
  beat       no voice-over, music-led: words land on beats (or half beats) of --bpm from the line's start
--mode auto (default) picks voice, then estimated, then even (or beat when --bpm is given).
--offset shifts every time (seconds), for a script whose times are on a different clock.
Writes <stem>-words.json and <stem>-words.js (window.WORDS = {...}) next to the script.
"""

from __future__ import annotations

import difflib
import json
import re
import subprocess
import sys
import wave
from pathlib import Path

PUNCT_PAUSE = {",": 1.2, ";": 1.6, ":": 1.6, ".": 2.2, "?": 2.2, "!": 2.2, "…": 2.2}  # extra weight in syllables


def syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 1 if any(c.isdigit() for c in word) else 1
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n) + (len(re.findall(r"\d", word)) // 2)


def weights(words: list[str]) -> tuple[list[float], list[float]]:
    """Speaking weight of each word, and the pause weight after it."""
    speak = [float(syllables(w)) for w in words]
    pause = [PUNCT_PAUSE.get(w[-1], 0.0) if i < len(words) - 1 else 0.0 for i, w in enumerate(words)]
    return speak, pause


def share(words: list[str], t0: float, t1: float) -> list[list]:
    """Split [t0, t1] over the words by syllables, leaving gaps after punctuation."""
    speak, pause = weights(words)
    unit = (t1 - t0) / max(sum(speak) + sum(pause), 1e-6)
    out, t = [], t0
    for w, s, p in zip(words, speak, pause):
        out.append([w, round(t, 3), round(t + s * unit, 3)])
        t += (s + p) * unit
    return out


def norm(w: str) -> str:
    return re.sub(r"\W", "", w.lower())


def group_spoken(words: list[str], heard: list) -> list[tuple[int, int]]:
    """Split the heard words (more of them than display words) into one run per display word, each run being the
    one whose letters read most like it: "14 LUFS" over "fourteen L U F S" gives [fourteen] and [L U F S]."""
    m, n = len(words), len(heard)
    best: dict[tuple[int, int], tuple[float, list]] = {(0, 0): (0.0, [])}
    for i in range(m):
        for j in range(i, n):
            if (i, j) not in best:
                continue
            sc, cuts = best[(i, j)]
            for k in range(j + 1, n - (m - i - 1) + 1):
                sim = difflib.SequenceMatcher(None, norm(words[i]), "".join(norm(h[0]) for h in heard[j:k])).ratio()
                if (i + 1, k) not in best or sc + sim - 1e-6 * (k - j) > best[(i + 1, k)][0]:
                    best[(i + 1, k)] = (sc + sim - 1e-6 * (k - j), [*cuts, (j, k)])
    return best[(m, n)][1]


def voice_times(words: list[str], heard: list, spoken: str | None) -> list[tuple[float, float]] | None:
    """(start, end) of each display word from the clip's timed words, or None when they can't be matched.
    Same count: one to one. A "spoken" respelling that changes the count (sRGB read as "ess R G B") is lined up
    with the display words around it: the respelled words' whole span [first start, last end] goes to the display word,
    or is shared over several display words by syllables. Whisper's own times are kept for every other word."""
    if len(heard) == len(words):
        return [(a, b) for _, a, b in heard]
    if not spoken or not heard:
        return None
    out: list[tuple[float, float]] = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [norm(w) for w in words], [norm(h[0]) for h in heard], autojunk=False).get_opcodes():
        m, n = i2 - i1, j2 - j1
        if not m or not n:  # a word with no counterpart: not a respelling
            return None
        if m == n:
            out += [(a, b) for _, a, b in heard[j1:j2]]
        else:
            a, b = heard[j1][1], heard[j2 - 1][2]
            if m == 1:
                out.append((a, b))
            elif n > m:
                out += [(heard[j1 + j][1], heard[j1 + k - 1][2]) for j, k in group_spoken(words[i1:i2], heard[j1:j2])]
            else:
                out += [(x, y) for _, x, y in share(words[i1:i2], a, b)]
    return out


def clip_len(f: Path) -> float:
    with wave.open(str(f)) as w:
        return w.getnframes() / w.getframerate()


def pauses(f: Path) -> list[tuple[float, float]]:
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(f), "-af", "silencedetect=n=-35dB:d=0.12", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    return list(zip(st, en))


def estimate(words: list[str], f: Path) -> list[list]:
    """Words over a real clip: snap punctuation to the clip's real pauses when the counts agree."""
    total = clip_len(f)
    inner = [p for p in pauses(f) if 0.05 < p[0] < total - 0.05]
    breaks = [i for i, w in enumerate(words[:-1]) if w[-1] in PUNCT_PAUSE]
    if inner and len(inner) >= len(breaks) > 0:
        inner = sorted(sorted(inner, key=lambda p: p[1] - p[0], reverse=True)[: len(breaks)])
        out, start, prev = [], 0.0, 0
        for b, (ps, pe) in zip(breaks, inner):
            out += share(words[prev: b + 1], start, ps)
            start, prev = pe, b + 1
        return out + share(words[prev:], start, total)
    return share(words, 0.0, total)


def beat_words(words: list[str], t0: float, t1: float, bpm: float, per: str) -> list[list]:
    step = 60 / bpm / (2 if per == "half" else 1)
    out, t = [], t0
    for w in words:
        out.append([w, round(t, 3), round(min(t + step * 0.95, t1), 3)])
        t += step
    return out


def build(script: Path, mode: str = "auto", bpm: float | None = None, per: str = "beat", offset: float = 0.0) -> dict:
    sc = json.loads(script.read_text())
    vo = script.with_name(script.stem + "-vo")
    meta = json.loads((vo / "meta.json").read_text()) if (vo / "meta.json").exists() else {}
    timed = meta.get("words", {}) if meta.get("lines") == [ln.get("spoken") or ln["text"] for ln in sc["lines"]] else {}
    lines, out = sc["lines"], []
    for i, ln in enumerate(lines):
        words = ln["text"].split()
        t0 = ln["t"] + offset
        nxt = (lines[i + 1]["t"] if i + 1 < len(lines) else sc.get("end", ln["t"] + 0.35 * len(words) + 1)) + offset
        clip = vo / f"{i:02d}.wav"
        how = mode
        vt = voice_times(words, timed.get(str(i), []), ln.get("spoken"))
        if mode == "auto":
            how = "voice" if vt else "estimated" if clip.exists() else ("beat" if bpm else "even")
        if how == "voice" and vt:  # voice times, shown as the exact "text" words
            ws = [[w, round(t0 + a, 3), round(t0 + b, 3)] for w, (a, b) in zip(words, vt)]
        elif how in ("voice", "estimated") and clip.exists():
            how = "estimated"
            ws = [[w, round(t0 + a, 3), round(t0 + b, 3)] for w, a, b in estimate(words, clip)]
        elif how == "beat":
            if not bpm:
                sys.exit("--mode beat needs --bpm")
            ws = beat_words(words, t0, nxt - 0.05, bpm, per)
        else:
            how = "even"
            end = min(nxt - 0.1, t0 + sum(weights(words)[0]) * 0.28 + 0.4)  # about 3.5 syllables a second
            ws = share(words, t0, max(end, t0 + 0.3 * len(words)))
        out.append({"text": ln["text"], "mode": how, "t0": ws[0][1], "t1": ws[-1][2],
                    "words": [{"w": w, "t0": a, "t1": b} for w, a, b in ws]})
    return {"lines": out}


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d  # noqa: E731
    script = Path(a[0])
    data = build(script, opt("--mode", "auto"), float(opt("--bpm")) if opt("--bpm") else None, opt("--per", "beat"), float(opt("--offset", 0)))
    base = script.with_name(script.stem + "-words")
    base.with_suffix(".json").write_text(json.dumps(data, indent=1))
    base.with_suffix(".js").write_text("window.WORDS = " + json.dumps(data) + ";\n")
    for ln in data["lines"]:
        print(f"{ln['t0']:7.2f} to {ln['t1']:7.2f} s  [{ln['mode']}]  {ln['text']}")
    print(f"wrote {base.name}.json and {base.name}.js")


if __name__ == "__main__":
    main()
