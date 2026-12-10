"""Ingest a pre-recorded video as frames that blocks/footage.js plays frame-exact: a game (Unreal, Unity), a native
iOS/Android or desktop app, a Cmd+Shift+5 or OBS recording: anything pitch can't drive itself.

Usage: python3 clips.py probe <file>
       python3 clips.py ingest <file.mp4|.mov|.mkv|.webm> --out <dir> [--start S] [--end S] [--fps 30]
                        [--width 1920] [--speed 1.0] [--format jpg|png] [--audio keep|mute]
probe prints one JSON object: width and height (as displayed, rotation applied), fps, vfr (variable frame rate),
duration, codec, pix_fmt, color_space, color_primaries, color_transfer, color_range, hdr, rotation, has_audio.
ingest writes into --out:
  f00001.jpg ...    every frame of [start, end] at a constant --fps (phone and screen recordings are often variable
                    frame rate: ffmpeg's fps filter turns them into exact 1/fps steps, so timestamps never drift),
                    --speed applied (2.0 plays twice as fast, 0.5 is slow motion), --width wide at most (never
                    upscaled, aspect kept, even sizes), in sRGB: a BT.709, Display P3, BT.601 or BT.2020 source is
                    converted with its own matrix and primaries instead of ffmpeg's BT.601 default, so colors don't
                    shift or wash out. HDR (HLG, PQ) is tone-mapped when ffmpeg has zscale; otherwise it warns.
                    jpg (default, quality 2, 4:4:4) is fast; png is lossless.
  clip-audio.wav    with --audio keep and a source with sound: the same span at the same speed, 48 kHz stereo, to
                    layer under the music and voice (mix.py --clip-audio, or sfx("<path>", t) in scene.js).
  manifest.json     the same schema as record.cjs: { source: "clip", width, height, dpr: 1, fps, duration,
                    audio: "clip-audio.wav" | null, frames: [{ file, t }], events: [] }, plus manifest.js for pages.
Only pixels, timing and color tags are read: never titles or other text metadata. Python standard library + ffmpeg.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

# ffprobe's color names -> the colorspace filter's
SPACE = {"bt709": "bt709", "smpte170m": "smpte170m", "bt470bg": "bt470bg", "bt2020nc": "bt2020ncl", "bt2020c": "bt2020ncl",
         "smpte240m": "smpte240m", "fcc": "fcc"}
PRIMARIES = {"bt709": "bt709", "smpte432": "smpte432", "smpte431": "smpte431", "bt2020": "bt2020", "smpte170m": "smpte170m",
             "bt470bg": "bt470bg", "bt470m": "bt470m", "smpte240m": "smpte240m", "film": "film", "jedec-p22": "jedec-p22"}
TRC = {"bt709": "bt709", "iec61966-2-1": "srgb", "smpte170m": "smpte170m", "gamma22": "bt470m", "gamma28": "bt470bg",
       "bt2020-10": "bt2020-10", "bt2020-12": "bt2020-12", "smpte240m": "smpte240m", "linear": "linear"}
HDR = {"smpte2084", "arib-std-b67"}
OWN = re.compile(r"^f\d{5}\.(jpg|png)$|^manifest\.js(on)?$|^clip-audio\.wav$")


def probe(src: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries",
                        "format=duration:stream=codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate,nb_read_packets,pix_fmt,"
                        "color_space,color_primaries,color_transfer,color_range:stream_side_data=rotation",
                        "-of", "json", str(src)], capture_output=True, text=True)
    d = json.loads(r.stdout or "{}")
    vs = [s for s in d.get("streams", []) if s.get("codec_type") == "video"]
    if not vs:
        raise SystemExit(f"{src}: no video stream ({r.stderr.strip() or 'not a video'})")
    v = vs[0]
    rate = lambda k: Fraction(v.get(k) or "0/1") if v.get(k, "0/0") != "0/0" else Fraction(0)  # noqa: E731
    rot = next((int(s["rotation"]) for s in v.get("side_data_list", []) if "rotation" in s), 0)
    w, h = (v["height"], v["width"]) if abs(rot) % 180 == 90 else (v["width"], v["height"])  # ffmpeg rotates on decode
    dur = float(d.get("format", {}).get("duration") or 0)
    avg, real = rate("avg_frame_rate"), rate("r_frame_rate")
    if not avg and dur and v.get("nb_read_packets"):  # some containers (mkv) leave the average out: count the frames
        avg = Fraction(int(v["nb_read_packets"])) / Fraction(dur).limit_denominator(1000)
    trc = v.get("color_transfer", "unknown")
    return {"width": w, "height": h, "fps": round(float(avg or real), 3), "vfr": bool(avg and real and abs(avg - real) > Fraction(1, 100)),
            "duration": round(dur, 3), "codec": v.get("codec_name"),
            "pix_fmt": v.get("pix_fmt"), "color_space": v.get("color_space", "unknown"),
            "color_primaries": v.get("color_primaries", "unknown"), "color_transfer": trc,
            "color_range": v.get("color_range", "unknown"), "hdr": trc in HDR, "rotation": rot,
            "has_audio": any(s.get("codec_type") == "audio" for s in d.get("streams", []))}


def has_filter(name: str) -> bool:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    return re.search(rf"^\s*\S+\s+{name}\s", out, re.M) is not None


def color_chain(p: dict) -> tuple[list[str], str, str, list[str]]:
    """Filters that bring the source to BT.709 primaries, plus the matrix and range its YUV must be read with."""
    notes = []
    space = SPACE.get(p["color_space"])
    prim, trc = PRIMARIES.get(p["color_primaries"]), p["color_transfer"]
    rng = "full" if p["color_range"] in ("pc", "jpeg") else "tv"
    if space is None:  # untagged: HD and up is BT.709 by convention, SD is BT.601
        space = "bt709" if p["height"] >= 720 or p["width"] >= 1280 else "smpte170m"
    if p["hdr"]:
        if has_filter("zscale"):
            return ([f"zscale=t=linear:npl=100:rin={'full' if rng == 'full' else 'limited'}", "format=gbrpf32le",
                     "zscale=p=bt709", "tonemap=hable:desat=0", "zscale=t=bt709:m=bt709:r=tv", "format=yuv420p"],
                    "bt709", "tv", ["HDR source tone-mapped to SDR BT.709"])
        notes.append(f"WARNING HDR: the source is HDR ({trc}) and this ffmpeg has no zscale filter, so it can't be tone-mapped: "
                     "colors will look flat. Export an SDR copy (iPhone: share as 'Most Compatible', or Settings > Camera > "
                     "Formats > Most Compatible) or install an ffmpeg built with zimg, then ingest again.")
        prim, trc = prim or "bt2020", "bt2020-10"
    if prim and prim != "bt709":
        itrc = TRC.get(trc, "bt709")
        out_trc = "srgb" if itrc == "srgb" else "bt709"  # keep the curve: only primaries and matrix change
        notes.append(f"converted {p['color_primaries']} primaries to BT.709 / sRGB")
        return ([f"colorspace=space=bt709:primaries=bt709:trc={out_trc}:range=tv:ispace={space}:iprimaries={prim}"
                 f":itrc={itrc}:irange={'pc' if rng == 'full' else 'tv'}:fast=0"], "bt709", "tv", notes)
    return [], space, rng, notes


def atempo(speed: float) -> str:
    """atempo takes 0.5 to 2.0 per stage in older ffmpeg: chain stages for anything outside."""
    parts = []
    while speed > 2.0:
        parts.append("atempo=2.0")
        speed /= 2.0
    while speed < 0.5:
        parts.append("atempo=0.5")
        speed /= 0.5
    return ",".join(parts + [f"atempo={speed:.6f}"])


def ingest(src: Path, out: Path, start: float, end: float | None, fps: float, width: int, speed: float, fmt: str, audio: str) -> dict:
    p = probe(src)
    end = p["duration"] if end is None else end
    if not (fps > 0 and fps <= 120 and speed > 0 and width >= 16):
        raise SystemExit("--fps (up to 120), --speed and --width must be positive")
    if not 0 <= start < end or (p["duration"] and start >= p["duration"]):
        raise SystemExit(f"--start {start} and --end {end} don't make a span inside the clip (0 to {p['duration']} s)")
    end = min(end, p["duration"] or end)
    out.mkdir(parents=True, exist_ok=True)
    for f in out.iterdir():  # only what an earlier ingest or recording wrote
        if OWN.match(f.name):
            f.unlink()
    w = min(width, p["width"]) // 2 * 2
    pre, matrix, rng, notes = color_chain(p)
    vf = [f"setpts=(PTS-STARTPTS)/{speed:.6f}", f"fps={fps:g}", *pre,
          f"scale={w}:-2:flags=lanczos:in_color_matrix={matrix}:in_range={rng}:out_range=full", "format=rgb24"]
    enc = ["-pix_fmt", "yuvj444p", "-q:v", "2"] if fmt == "jpg" else []
    span = ["-ss", f"{start:.4f}", "-t", f"{end - start:.4f}", "-i", str(src)]
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", *span, "-map", "0:v:0", "-an",
                        "-vf", ",".join(vf), *enc, "-fps_mode", "passthrough", str(out / f"f%05d.{fmt}")], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"ffmpeg failed: {r.stderr.strip()[-600:]}")
    files = sorted(f.name for f in out.iterdir() if re.match(rf"^f\d{{5}}\.{fmt}$", f.name))
    if not files:
        raise SystemExit("ffmpeg wrote no frames: check --start and --end")
    wav = None
    if audio == "keep":
        if p["has_audio"]:
            r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y", *span, "-map", "0:a:0", "-vn",
                                "-af", f"{atempo(speed)},aresample=48000", "-ac", "2", "-c:a", "pcm_s16le", str(out / "clip-audio.wav")],
                               capture_output=True, text=True)
            if r.returncode:
                raise SystemExit(f"ffmpeg failed on the audio: {r.stderr.strip()[-600:]}")
            wav = "clip-audio.wav"
        else:
            notes.append("--audio keep: the source has no sound, so no clip-audio.wav")
    size = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(out / files[0])],
                          capture_output=True, text=True).stdout.strip().split(",")
    manifest = {"source": "clip", "width": int(size[0]), "height": int(size[1]), "dpr": 1, "fps": fps,
                "duration": round(len(files) / fps, 3), "audio": wav,
                "frames": [{"file": f, "t": round(i / fps, 4)} for i, f in enumerate(files)], "events": []}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    (out / "manifest.js").write_text(f"(window.PITCH_FOOTAGE = window.PITCH_FOOTAGE || {{}})[{json.dumps(out.name)}] = {json.dumps(manifest)};\n")
    for n in notes:
        print(n)
    print(f"ingested {len(files)} frames ({manifest['width']}x{manifest['height']}, {fps:g} fps constant, {manifest['duration']:.2f} s"
          f"{f' at {speed:g}x' if speed != 1 else ''}){' + clip-audio.wav' if wav else ''}: {out / 'manifest.json'}")
    return manifest


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    ap = argparse.ArgumentParser(prog="clips.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("probe").add_argument("file", type=Path)
    i = sub.add_parser("ingest")
    i.add_argument("file", type=Path)
    i.add_argument("--out", type=Path, required=True)
    i.add_argument("--start", type=float, default=0.0)
    i.add_argument("--end", type=float)
    i.add_argument("--fps", type=float, default=30.0)
    i.add_argument("--width", type=int, default=1920)
    i.add_argument("--speed", type=float, default=1.0)
    i.add_argument("--format", choices=["jpg", "png"], default="jpg")
    i.add_argument("--audio", choices=["keep", "mute"], default="mute")
    a = ap.parse_args()
    if not a.file.is_file():
        sys.exit(f"no such file: {a.file}")
    if a.cmd == "probe":
        print(json.dumps(probe(a.file)))
    else:
        ingest(a.file, a.out, a.start, a.end, a.fps, a.width, a.speed, a.format, a.audio)


if __name__ == "__main__":
    main()
