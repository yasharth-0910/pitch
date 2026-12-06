"""SRT subtitles from a voice script. Python standard library only.

Usage: python3 subtitles.py <work/type.json> [out.srt]
Cue times: each line's start "t", ending when its voice clip ends (<script stem>-vo/NN.wav) or, with
no clip, after len(words) / 2.5 seconds, never past the next line. Long lines are split into cues of at
most 2 rows of 42 characters, with the time shared by length. Default output: <type>.srt next to the
work/ folder (demo-output/<type>.srt).
"""

from __future__ import annotations

import json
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


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    script = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else script.parent.parent / (script.stem + ".srt")
    body = "\n".join(f"{n}\n{stamp(a)} --> {stamp(b)}\n{text}\n" for n, (a, b, text) in enumerate(cues(script), 1))
    out.write_text(body)
    print(f"wrote {out} ({body.count(' --> ')} cues)")


if __name__ == "__main__":
    main()
