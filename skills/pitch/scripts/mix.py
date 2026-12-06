"""Lay the voice-over on a rendered video: each line at its time, music dipped under it.

Usage: python3 mix.py <video.mp4> <script.json> <out.mp4> [--target youtube|social] [--levels]
- Clips come from <script stem>-vo/NN.wav (made by voice.py).
- The picture is copied untouched (frame 0 poster included). The video's own audio is the music bed;
  with no audio stream the output has the voice alone.
- How it mixes (config.json "audio"):
  1. voice and music are each brought to the same loudness (voice_lufs, music_lufs), so any voice
     provider or synth sits the same way;
  2. the music dips by duck_db while each line plays, with smooth ramps at the line's known times
     (a fixed dip, not a compressor: dense and sparse voices get the same gap);
  3. the mix is normalized to the platform target (youtube -14 LUFS, social -16) and limited. AAC encoding
     can still overshoot on sharp synthesized sounds, so the encoded file's true peak is measured and, if it
     is over -1 dB, the audio is encoded once more that much quieter (a little under the target, never clipped).
- After writing (or with --levels, which writes nothing) it measures every line and prints the voice-over-music
  gap with a verdict, plus the file's loudness.
No network. Needs ffmpeg and ffprobe.
"""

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


def true_peak(path: Path) -> float | None:
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    p = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)
    return float(p[-1]) if p else None


def loudness(path: Path) -> str:
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    p = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)
    return f"{i[-1]} LUFS, true peak {p[-1]} dBFS" if i and p else "unknown"


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    target = sys.argv[sys.argv.index("--target") + 1] if "--target" in sys.argv else "youtube"
    if target in args:
        args.remove(target)
    video, script, out = (Path(a) for a in args[:3])
    sc = json.loads(script.read_text())
    vo = script.with_name(script.stem + "-vo")
    dur, has_music = probe(video)
    clips = [(vo / f"{i:02d}.wav", ln["t"]) for i, ln in enumerate(sc["lines"])]
    spans = []
    for i, (f, t) in enumerate(clips):
        if not f.exists():
            sys.exit(f"missing {f}: run voice.py speak first")
        end = t + clip_len(f)
        nxt = clips[i + 1][1] if i + 1 < len(clips) else dur
        what = "RUNS INTO THE NEXT LINE" if i + 1 < len(clips) else "RUNS PAST THE END OF THE VIDEO"
        print(f"line {i}: {t:6.2f} to {end:6.2f} s" + (f"  {what}" if end > nxt else ""))
        spans.append((t, end))

    inputs = ["-i", str(video)] + [x for f, _ in clips for x in ("-i", str(f))]
    voice = ";".join(
        f"[{n + 1}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={int(t * 1000)}:all=1[v{n}]"
        for n, (_, t) in enumerate(clips)
    )
    mix = "".join(f"[v{n}]" for n in range(len(clips)))
    graph = (
        f"{voice};{mix}amix=inputs={len(clips)}:normalize=0,apad=whole_dur={dur:.3f},atrim=0:{dur:.3f},"
        f"loudnorm=I={A['voice_lufs']}:TP=-2:LRA=7,aresample=48000[vo]"
    )
    if has_music:
        graph += (
            f";[0:a]aresample=48000,aformat=channel_layouts=stereo,loudnorm=I={A['music_lufs']}:TP=-2:LRA=11,aresample=48000,"
            f"volume='{duck_expr(spans)}':eval=frame[music]"
        )
    tgt = A["target_lufs"][target]

    with tempfile.TemporaryDirectory() as tmp:
        stems = {"vo": Path(tmp) / "vo.wav", "music": Path(tmp) / "music.wav"}
        maps = [x for k in (["vo", "music"] if has_music else ["vo"]) for x in ("-map", f"[{k}]", str(stems[k]))]
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex", graph, *maps], check=True)
        gaps = []
        for i, (a, b) in enumerate(spans):
            v = mean_db(stems["vo"], a, b)
            m = mean_db(stems["music"], a, b) if has_music else None
            if v is not None and m is not None:
                gaps.append(v - m)
                lo, hi = A["gap_ok_db"]
                verdict = "ok" if lo <= v - m <= hi else ("music too loud" if v - m < lo else "music too quiet")
                print(f"  line {i}: voice {v:6.1f} dB, music {m:6.1f} dB, gap {v - m:5.1f} dB  {verdict}")
        if gaps:
            print(f"voice over music: {min(gaps):.1f} to {max(gaps):.1f} dB (aim {A['gap_ok_db'][0]} to {A['gap_ok_db'][1]})")
        if "--levels" in sys.argv:
            return
        # Mix, normalize and limit to a float WAV first; then encode.
        fin = Path(tmp) / "final.wav"
        ins = ["-i", str(stems["vo"])] + (["-i", str(stems["music"])] if has_music else [])
        pre = "[0:a][1:a]amix=inputs=2:normalize=0," if has_music else "[0:a]"
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", *ins, "-filter_complex",
             f"{pre}loudnorm=I={tgt}:TP=-1.5:LRA=11,aresample=48000,alimiter=limit=0.84:level=0:attack=1:release=50[a]",
             "-map", "[a]", "-c:a", "pcm_f32le", str(fin)],
            check=True,
        )

        def encode(gain_db: float) -> None:
            subprocess.run(
                ["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-i", str(fin), "-map", "0:v", "-map", "1:a",
                 "-af", f"volume={gain_db:.2f}dB", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)],
                check=True,
            )

        # AAC can overshoot a limited signal by several dB on sharp synthesized sounds, so measure the encoded
        # file and, if its true peak is above -1 dB, encode once more with exactly that much less gain.
        encode(0)
        peak = true_peak(out)
        if peak is not None and peak > -1.0:
            print(f"  encoded true peak {peak:.1f} dBFS, re-encoding {peak + 1.2:.1f} dB lower")
            encode(-(peak + 1.2))
    print(f"wrote {out}: {loudness(out)} (target {tgt} LUFS for {target})")


if __name__ == "__main__":
    main()
