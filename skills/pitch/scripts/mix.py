"""Lay the voice-over on a rendered video: each line at its time, music dipped under it.

Usage: python3 mix.py <video.mp4> <script.json> <out.mp4> [--scenes scenes.json] [--target youtube|social] [--levels]
                     [--track music.wav [--track-from S]] [--clip-audio clip-audio.wav:START:GAIN_DB ...]
- Sync check first (exit 1, nothing written, one line per problem): a VO clip starts more than 0.10 s before its scene
  or ends more than 0.25 s after it; two clips overlap; more than 3.5 s of dead air between lines that is not a
  marked hold; a clip runs past the end of the video.
- Scenes come from --scenes, else "scenes" in the script: [{"id": "hook", "start": 0, "end": 4.0, "hold": false}, ...].
  A line names its scene with "scene": <id or index>; without it, the scene it starts in. One line over several quick
  cuts (J-cut, L-cut): "scene_span": [first, last] (or "scenes": [a, b, c]) checks it against the first scene's start
  and the last one's end. Intentional quiet (a visual hold, a music break): "holds" or "visual_holds": [[from, to], ...]
  (script or scenes file), or "hold": true / "visual_hold": true on a scene.
- Clips come from <script stem>-vo/NN.wav (made by voice.py).
- The picture is copied untouched (frame 0 poster included). The video's own audio is the music bed;
  with no audio stream the output has the voice alone. --track uses that file as the bed instead (a compose.py
  --track cut, or any track from --track-from S seconds), trimmed or padded to the video.
- --clip-audio WAV:START:GAIN_DB (repeatable): a recording's own sound (clips.py --audio keep: game or app effects)
  placed at START seconds, GAIN_DB louder or quieter, mixed into the bed after its loudness step, so it dips under the
  voice with the music. With no music it is the bed on its own.
- How it mixes (config.json "audio"):
  1. voice and music are each brought to the same loudness (voice_lufs, music_lufs), so any voice
     provider or synth sits the same way;
  2. the music dips by duck_db while each line plays, with smooth ramps at the line's known times
     (a fixed dip, not a compressor), then each line's voice is trimmed toward the middle of gap_ok_db;
  3. the mix is normalized to the platform target (youtube -14 LUFS, social -16) and limited. The encoded file is
     measured and re-encoded until it is within -16 to -12 LUFS with true peak at or under -1 dB; else exit 1.
- After writing (or with --levels, which writes nothing) it measures every line and prints the voice-over-music
  gap with a verdict, plus the file's loudness.
No network. Needs ffmpeg and ffprobe.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

A = json.loads((Path(__file__).resolve().parents[1] / "config.json").read_text())["audio"]


def probe(video: Path) -> tuple[float, bool]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", str(video)],
        capture_output=True, text=True, check=True,
    ).stdout
    j = json.loads(out)
    return float(j["format"]["duration"]), any(s["codec_type"] == "audio" for s in j["streams"])


def clip_len(f: Path) -> float:
    with wave.open(str(f)) as w:
        return w.getnframes() / w.getframerate()


EARLY, SPILL, DEAD_AIR = 0.10, 0.25, 3.5
LUFS_RANGE, PEAK_MAX = (-16.0, -12.0), -1.0


def load_scenes(script: dict, scenes_file: Path | None = None) -> tuple[list[dict], list]:
    """(scenes, holds) from the --scenes file (a list, or {"scenes", "holds"}) and the script."""
    extra = json.loads(scenes_file.read_text()) if scenes_file else {}
    if isinstance(extra, list):
        extra = {"scenes": extra}
    scenes = extra.get("scenes") or script.get("scenes") or []
    holds = [h for src in (script, extra) for k in ("holds", "visual_holds") for h in src.get(k, [])]
    holds += [[s["start"], s["end"]] for s in scenes if s.get("hold") or s.get("visual_hold")]
    return scenes, holds


def sync_problems(lines: list[dict], lengths: list[float], duration: float, scenes: list[dict], holds: list) -> list[str]:
    out = []
    for i, (ln, d) in enumerate(zip(lines, lengths)):
        t, end, ref = ln["t"], ln["t"] + d, ln.get("scene")
        if end > duration + SPILL:
            out.append(f"line {i}: ends at {end:.2f} s, past the end of the video ({duration:.2f} s)")
        if not scenes:
            continue
        span = ln.get("scene_span") or ln.get("scenes")  # one line over several cuts: first and last scene
        refs = [span[0], span[-1]] if span else [ref, ref]
        if refs[0] is None:
            found = [next((s for s in reversed(scenes) if s["start"] <= t + EARLY), None)] * 2
        else:
            found = [(scenes[r] if 0 <= r < len(scenes) else None) if isinstance(r, int)
                     else next((s for s in scenes if s.get("id") == r), None) for r in refs]
        if None in found:
            out.append(f"line {i}: no scene {refs[found.index(None)]!r} for a line at {t:.2f} s")
            continue
        first, last = found
        if last["end"] < first["start"]:
            out.append(f"line {i}: scene_span {span!r} runs backwards")
            continue
        head, tail = (f"{s.get('id', scenes.index(s))}" + ("" if first is last else f" ({k} of the span)")
                      for s, k in ((first, "first"), (last, "last")))
        if t < first["start"] - EARLY:
            out.append(f"line {i}: starts at {t:.2f} s, {first['start'] - t:.2f} s before scene {head} ({first['start']:.2f} s)")
        if end > last["end"] + SPILL:
            out.append(f"line {i}: ends at {end:.2f} s, {end - last['end']:.2f} s past scene {tail} (ends {last['end']:.2f} s)")
    order = sorted(range(len(lengths)), key=lambda i: lines[i]["t"])
    last_end, last = None, 0
    for i in order:
        t = lines[i]["t"]
        if last_end is not None:
            if t < last_end - 0.001:
                out.append(f"line {i}: starts at {t:.2f} s while line {last} is still playing (until {last_end:.2f} s)")
            quiet, covered = t - last_end, last_end
            for a, b in sorted(holds):  # take away the part of the gap that is a marked hold
                a, b = max(a, covered), min(b, t)
                if b > a:
                    quiet, covered = quiet - (b - a), b
            if quiet > DEAD_AIR:
                out.append(f"line {i}: {quiet:.2f} s of dead air after line {last} ({last_end:.2f} to {t:.2f} s); "
                           'tighten it, or mark it in "holds" if the music break is intended')
        if last_end is None or t + lengths[i] > last_end:
            last_end, last = t + lengths[i], i
    return out


def duck_expr(spans: list[tuple[float, float]]) -> str:
    """Gain expression for ffmpeg's volume filter: 1 outside lines, duck_db inside, ramped."""
    depth = 1 - 10 ** (A["duck_db"] / 20)
    ri, ro = A["ramp_in"], A["ramp_out"]
    parts = [f"clip((t-{a - ri:.3f})/{ri},0,1)*clip(({b + ro:.3f}-t)/{ro},0,1)" for a, b in spans]
    return f"1-{depth:.4f}*min(1,{'+'.join(parts) or '0'})"


def mean_db(wav: Path, a: float, b: float) -> float | None:
    err = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(wav), "-af", f"atrim={a:.3f}:{b:.3f},volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    m = re.search(r"mean_volume: (-?[\d.]+) dB", err)
    return float(m.group(1)) if m else None


def levels(path: Path) -> tuple[float | None, float | None]:
    """(integrated LUFS, true peak dBFS) of the file's audio; None when it cannot be measured."""
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "ebur128=peak=true:framelog=verbose",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    p = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", err)
    return float(i[-1]) if i else None, float(p[-1]) if p else None


def level_problems(i: float | None, peak: float | None) -> list[str]:
    out = []
    if i is None or not LUFS_RANGE[0] <= i <= LUFS_RANGE[1]:
        out.append(f"loudness {i} LUFS is outside {LUFS_RANGE[0]} to {LUFS_RANGE[1]}")
    if peak is None or peak > PEAK_MAX:
        out.append(f"true peak {peak} dBTP is over {PEAK_MAX}")
    return out


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("script", type=Path)
    ap.add_argument("out", type=Path, nargs="?")
    ap.add_argument("--scenes", type=Path)
    ap.add_argument("--target", choices=sorted(A["target_lufs"]), default="youtube")
    ap.add_argument("--levels", action="store_true")
    ap.add_argument("--track", type=Path, help="a music file to use as the bed instead of the video's own audio")
    ap.add_argument("--track-from", type=float, default=0.0, help="seconds into --track at video time 0")
    ap.add_argument("--clip-audio", action="append", default=[], metavar="WAV:START:GAIN_DB",
                    help="a clip's own sound at START s and GAIN_DB (repeatable)")
    opt = ap.parse_args()
    extra = []
    for spec in opt.clip_audio:
        try:
            f, at, g = spec.rsplit(":", 2)  # from the right: the path may hold a colon
            extra.append((Path(f), float(at), float(g)))
        except ValueError:
            ap.error(f"--clip-audio {spec!r}: expected WAV:START:GAIN_DB, such as clip-audio.wav:4.5:-6")
        if not extra[-1][0].is_file():
            sys.exit(f"missing {extra[-1][0]}")
        if extra[-1][1] < 0:
            ap.error(f"--clip-audio {spec!r}: START can't be negative")
    video, script, out, target = opt.video, opt.script, opt.out, opt.target
    if out is None and not opt.levels:
        ap.error("an output path is needed unless --levels")
    sc = json.loads(script.read_text())
    vo = script.with_name(script.stem + "-vo")
    dur, has_music = probe(video)
    if opt.track:
        if not opt.track.is_file():
            sys.exit(f"missing {opt.track}")
        has_music = True
    clips = [(vo / f"{i:02d}.wav", ln["t"]) for i, ln in enumerate(sc["lines"])]
    spans = []
    for i, (f, t) in enumerate(clips):
        if not f.exists():
            sys.exit(f"missing {f}: run voice.py speak first")
        spans.append((t, t + clip_len(f)))
        print(f"line {i}: {t:6.2f} to {spans[-1][1]:6.2f} s")
    scenes, holds = load_scenes(sc, opt.scenes)
    bad = sync_problems(sc["lines"], [b - a for a, b in spans], dur, scenes, holds)
    if bad:
        sys.exit("SYNC FAILED, nothing written:\n  " + "\n  ".join(bad))
    print("sync: ok" if scenes else "sync: no scenes given, only overlaps, dead air and the video's end were checked")

    inputs = ["-i", str(video)] + [x for f, _ in clips for x in ("-i", str(f))]
    bed = "[0:a]"
    if opt.track:
        inputs += ["-ss", f"{opt.track_from:.4f}", "-i", str(opt.track)]
        bed = f"[{len(clips) + 1}:a]"
    first = len(clips) + 1 + (1 if opt.track else 0)
    inputs += [x for f, _, _ in extra for x in ("-i", str(f))]
    voice = ";".join(
        f"[{n + 1}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={int(t * 1000)}:all=1[v{n}]"
        for n, (_, t) in enumerate(clips)
    )
    mix = "".join(f"[v{n}]" for n in range(len(clips)))
    graph = (
        f"{voice};{mix}amix=inputs={len(clips)}:normalize=0,apad=whole_dur={dur:.3f},atrim=0:{dur:.3f},"
        f"loudnorm=I={A['voice_lufs']}:TP=-2:LRA=7,aresample=48000[vo]"
    )
    beds = []
    if has_music:
        graph += (
            f";{bed}aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur={dur:.3f},atrim=0:{dur:.3f},"
            f"loudnorm=I={A['music_lufs']}:TP=-2:LRA=11,aresample=48000[bed]"
        )
        beds.append("[bed]")
    for j, (_, at, g) in enumerate(extra):
        ms = int(at * 1000)
        graph += (f";[{first + j}:a]aresample=48000,aformat=channel_layouts=stereo,volume={g:.2f}dB,adelay={ms}:all=1,"
                  f"apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}[ca{j}]")
        beds.append(f"[ca{j}]")
    if beds:
        has_music = True
        graph += (f";{''.join(beds)}{f'amix=inputs={len(beds)}:normalize=0,' if len(beds) > 1 else ''}"
                  f"volume='{duck_expr(spans)}':eval=frame[music]")
    tgt = A["target_lufs"][target]

    with tempfile.TemporaryDirectory() as tmp:
        stems = {"vo": Path(tmp) / "vo.wav", "music": Path(tmp) / "music.wav"}
        maps = [x for k in (["vo", "music"] if has_music else ["vo"]) for x in ("-map", f"[{k}]", str(stems[k]))]
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex", graph, *maps], check=True)
        def gap(i: int) -> tuple[float, float] | None:
            v = mean_db(stems["vo"], *spans[i])
            m = mean_db(stems["music"], *spans[i]) if has_music else None
            return (v, m) if v is not None and m is not None and m > -60 else None  # a silent bed has no balance

        # Trim lines that sit away from the middle of the target gap, so none ends up on or past an edge.
        lo, hi = A["gap_ok_db"]
        fix = []
        for i, (a, b) in enumerate(spans):
            if (g := gap(i)) and abs(off := (lo + hi) / 2 - (g[0] - g[1])) > 1.5:
                fix.append(f"+({10 ** (max(-6.0, min(6.0, off)) / 20) - 1:.4f})*between(t,{max(0, a - 0.02):.3f},{b + 0.02:.3f})")
        if fix:
            trimmed = Path(tmp) / "vo-trim.wav"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(stems["vo"]), "-af",
                            f"volume='1{''.join(fix)}':eval=frame", str(trimmed)], check=True)
            stems["vo"] = trimmed
        gaps = []
        for i in range(len(spans)):
            if g := gap(i):
                v, m = g
                gaps.append(v - m)
                verdict = "ok" if lo <= v - m <= hi else ("music too loud" if v - m < lo else "music too quiet")
                print(f"  line {i}: voice {v:6.1f} dB, music {m:6.1f} dB, gap {v - m:5.1f} dB  {verdict}")
        if gaps:
            print(f"voice over music: {min(gaps):.1f} to {max(gaps):.1f} dB (aim {lo} to {hi})")
        if opt.levels:
            return
        # Mix, normalize and limit to a float WAV first; then encode.
        fin = Path(tmp) / "final.wav"
        ins = ["-i", str(stems["vo"])] + (["-i", str(stems["music"])] if has_music else [])
        pre = "[0:a][1:a]amix=inputs=2:normalize=0," if has_music else "[0:a]"
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex",
             f"{pre}loudnorm=I={tgt}:TP=-1.5:LRA=11,aresample=48000[a]",
             "-map", "[a]", "-c:a", "pcm_f32le", str(fin)],
            check=True,
        )

        # Encode, measure the encoded file (AAC can overshoot a limited signal), adjust gain and ceiling, repeat.
        want = min(max(tgt, LUFS_RANGE[0] + 0.5), LUFS_RANGE[1] - 0.5)
        gain, limit = 0.0, 0.84
        for _ in range(5):
            subprocess.run(
                ["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-i", str(fin), "-map", "0:v", "-map", "1:a",
                 "-af", f"volume={gain:.2f}dB,alimiter=limit={limit:.4f}:level=0:attack=1:release=50,aresample=48000",
                 "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)],
                check=True,
            )
            lufs, peak = levels(out)
            bad = level_problems(lufs, peak)
            if not bad:
                break
            if peak is not None and peak > PEAK_MAX:
                limit = max(0.0625, limit * 10 ** (-(peak + 1.2) / 20))
            if lufs is not None and not LUFS_RANGE[0] <= lufs <= LUFS_RANGE[1]:
                gain += want - lufs
    print(f"wrote {out}: {lufs} LUFS, true peak {peak} dBFS (target {tgt} LUFS for {target})")
    if bad:
        sys.exit("LEVELS FAILED: " + "; ".join(bad))


if __name__ == "__main__":
    main()
