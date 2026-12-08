"""SRT subtitles from a voice script. Python standard library only.

Usage: python3 subtitles.py <work/type.json> [out.srt] [--video final.mp4 | --duration S]
Cue times: each line's start "t", ending when its voice clip ends (<script stem>-vo/NN.wav) or, with
no clip, after len(words) / 2.5 seconds, never past the next line. Long lines are split into cues of at
most 2 rows of 42 characters, with the time shared by length. Default output: <type>.srt next to the
work/ folder. Cues always show a line's exact "text", never its "spoken" respelling.
Checked before writing (exit 1 on failure): every cue ends after it starts, cues are in order without overlapping,
and none runs past the video (--video or --duration, else the script's "end").
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import textwrap
import wave
from pathlib import Path

ROW, ROWS = 42, 2


def clip_len(p: Path) -> float | None:
    if not p.exists():
        return None
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def stamp(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def cues(script: Path) -> list[tuple[float, float, str]]:
    sc = json.loads(script.read_text())
    vo = script.with_name(script.stem + "-vo")
    lines, out = sc["lines"], []
    for i, ln in enumerate(lines):
        start = ln["t"]
        nxt = lines[i + 1]["t"] if i + 1 < len(lines) else sc.get("end", start + 10)
        dur = clip_len(vo / f"{i:02d}.wav") or len(ln["text"].split()) / 2.5
        end = min(start + dur + 0.15, nxt - 0.05)
        # Balanced rows: the fewest rows that fit ROW characters, filled evenly (no single word left alone).
        n = len(textwrap.wrap(ln["text"], ROW))
        width = ROW
        while width > 10 and len(textwrap.wrap(ln["text"], width - 1)) == n:
            width -= 1
        rows = textwrap.wrap(ln["text"], width)
        parts = [rows[k : k + ROWS] for k in range(0, len(rows), ROWS)]
        total = sum(len(" ".join(p)) for p in parts)
        t = start
        for p in parts:
            share = (end - start) * len(" ".join(p)) / total
            out.append((t, t + share, "\n".join(p)))
            t += share
    return out


TIMES = re.compile(r"(\d+):(\d\d):(\d\d),(\d{3}) --> (\d+):(\d\d):(\d\d),(\d{3})$")


def srt_problems(text: str, duration: float | None = None) -> list[str]:
    """Problems in an SRT file: unreadable timing lines, empty or overlapping cues, cues past the video."""
    out, last, n = [], 0.0, 0
    for line in text.splitlines():
        if "-->" not in line:
            continue
        n += 1
        m = TIMES.match(line.strip())
        if not m:
            out.append(f"cue {n}: unreadable timing line")
            continue
        g = [int(x) for x in m.groups()]
        a, b = (g[k] * 3600 + g[k + 1] * 60 + g[k + 2] + g[k + 3] / 1000 for k in (0, 4))
        if b <= a:
            out.append(f"cue {n}: ends at {b:.3f} s, not after its start {a:.3f} s")
        if a < last - 0.0005:
            out.append(f"cue {n}: starts at {a:.3f} s before the previous cue ends ({last:.3f} s)")
        if duration is not None and b > duration + 0.05:
            out.append(f"cue {n}: ends at {b:.3f} s, past the video ({duration:.3f} s)")
        last = max(last, b)
    return out if n else ["no cues found"]


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    args, duration = sys.argv[1:], None
    for flag in ("--video", "--duration"):
        if flag in args:
            i = args.index(flag)
            value = args[i + 1]
            del args[i : i + 2]
            if flag == "--video":
                value = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", value],
                                       capture_output=True, text=True, check=True).stdout
            duration = float(value)
    script = Path(args[0])
    out = Path(args[1]) if len(args) > 1 else script.parent.parent / (script.stem + ".srt")
    body = "\n".join(f"{n}\n{stamp(a)} --> {stamp(b)}\n{text}\n" for n, (a, b, text) in enumerate(cues(script), 1))
    bad = srt_problems(body, duration if duration is not None else json.loads(script.read_text()).get("end"))
    if bad:
        sys.exit("SRT FAILED, nothing written:\n  " + "\n  ".join(bad))
    out.write_text(body)
    print(f"wrote {out} ({body.count(' --> ')} cues)")


if __name__ == "__main__":
    main()
