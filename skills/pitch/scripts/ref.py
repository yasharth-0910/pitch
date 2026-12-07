"""Analyse a reference the user likes (a video, screenshots, a website or a video link) for look and pacing.

Usage: python3 ref.py <file | folder | URL> [--allow-remote] [--out DIR] [--threshold 0.3]
Writes into DIR (default demo-output/work/ref/; pitch passes the project's scratch folder):
  ref-sheet.png   up to 16 keyframes on one contact sheet (look at it, don't copy it)
  ref-style.json  numbers only: duration, cut times, shot lengths, frame size, dominant palette and,
                  when the source has sound, the tempo and an energy curve (via beatgrid.py)
Sources:
  - a local video (.mp4 .mov .webm .mkv .m4v), one image, or a folder of screenshots. It must sit inside
    the project (symlinks and .. resolved); copy outside files into demo-output/ first.
  - a URL, only with --allow-remote (the user asked for it). Video sites (YouTube, X, Vimeo, Loom ...) and
    direct video links go through yt-dlp if it is already installed (never installed by Pitch), capped at
    the first 90 s and 50 MB, into a temp folder deleted afterwards. Other pages are captured as 3
    screenshots by capture.cjs (sandboxed, in-memory session, secret/PII scan).
Prompt-injection guard: nothing textual from the source is ever read or written. No titles, descriptions,
tweet or page text, captions or metadata tags: only pixels, timing and loudness become numbers.
Python standard library + ffmpeg/ffprobe; the tempo needs numpy (run through uv) and is skipped without it.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from setup import work_path  # noqa: E402
from term import inside, safe_env  # noqa: E402  same symlink-aware containment and secret-free env as term.py

VIDEO = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
VIDEO_HOSTS = ("youtube.com", "youtu.be", "x.com", "twitter.com", "vimeo.com", "loom.com", "tiktok.com",
               "instagram.com", "streamable.com")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
MAX_FRAMES, LOCAL_CAP, REMOTE_CAP, REMOTE_MB = 16, 300, 90, 50
BLOCKED = ("could not get that video (yt-dlp failed: the site may need a login, block downloads, or the link is "
           "private). Nothing was kept. Pass a local screen recording or 2 to 4 screenshots instead.")


def ff(*args: str, binary: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", *args], capture_output=True, text=not binary)


def probe(src: Path) -> dict:
    """Numbers only: no tags, so no title or description is ever read."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                          "-of", "json", str(src)], capture_output=True, text=True).stdout
    d = json.loads(out or "{}")
    vs = [s for s in d.get("streams", []) if s.get("codec_type") == "video"]
    return {"duration": float(d.get("format", {}).get("duration") or 0),
            "width": vs[0].get("width", 0) if vs else 0, "height": vs[0].get("height", 0) if vs else 0,
            "audio": any(s.get("codec_type") == "audio" for s in d.get("streams", []))}


def box(w: int, h: int) -> tuple[int, int]:
    return (180, 320) if h > w else (320, 180)


def still(src: Path, dst: Path, size: tuple[int, int], at: float | None = None) -> bool:
    """One frame, fitted into a fixed box so every tile on the sheet has the same size."""
    w, h = size
    vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x101010"
    seek = ["-ss", f"{at:.3f}"] if at is not None else []
    ff("-y", "-loglevel", "error", *seek, "-i", str(src), "-frames:v", "1", "-vf", vf, str(dst))
    return dst.exists()


def sheet(frames: list[Path], dst: Path) -> None:
    cols = min(4, len(frames))
    rows = math.ceil(len(frames) / cols)
    tmp = frames[0].parent
    for i, f in enumerate(frames):  # contiguous names for the image2 reader
        f.rename(tmp / f"s{i:02d}.png")
    ff("-y", "-loglevel", "error", "-framerate", "1", "-i", str(tmp / "s%02d.png"),
       "-vf", f"tile={cols}x{rows}:padding=6:margin=6:color=0x101010", "-frames:v", "1", str(dst))
    for i in range(len(frames)):
        (tmp / f"s{i:02d}.png").rename(frames[i])


def palette(frames: list[Path], k: int = 6) -> list[dict]:
    """Dominant colors: every frame shrunk to 48x27, pixels bucketed (3 bits a channel), the biggest buckets' means."""
    count, total = Counter(), {}
    for f in frames:
        raw = ff("-loglevel", "error", "-i", str(f), "-vf", "scale=48:27:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
                 binary=True).stdout
        for i in range(0, len(raw) - 2, 3):
            r, g, b = raw[i], raw[i + 1], raw[i + 2]
            key = (r >> 5, g >> 5, b >> 5)
            count[key] += 1
            s = total.setdefault(key, [0, 0, 0])
            s[0] += r
            s[1] += g
            s[2] += b
    n = sum(count.values()) or 1
    out = []
    for key, c in count.most_common(k):
        r, g, b = (round(v / c) for v in total[key])
        out.append({"hex": f"#{r:02x}{g:02x}{b:02x}", "share": round(c / n, 3)})
    return out


def cuts(src: Path, cap: float, threshold: float) -> list[float]:
    err = ff("-t", str(cap), "-i", str(src), "-an", "-vf", f"scale=320:-2,select='gt(scene,{threshold})',showinfo",
             "-f", "null", "-").stderr
    return sorted({round(float(t), 3) for t in re.findall(r"pts_time:([\d.]+)", err) if float(t) > 0.05})


def tempo(src: Path, cap: float, tmp: Path) -> dict | None:
    """BPM and an energy curve (2 values a second, 0..1) from beatgrid.py. None without numpy or on silence."""
    wav, env = tmp / "audio.wav", tmp / "env.js"
    ff("-y", "-loglevel", "error", "-t", str(cap), "-i", str(src), "-vn", "-ac", "1", "-ar", "22050", str(wav))
    if not wav.exists():
        return None
    beat = [str(HERE / "beatgrid.py"), str(wav), "--envelope", str(env), "--fps", "2"]
    if shutil.which("uv"):
        cmd = ["uv", "run", "--no-project", "--with", "numpy", "python", *beat]
    elif subprocess.run([sys.executable, "-c", "import numpy"], capture_output=True).returncode == 0:
        cmd = [sys.executable, *beat]
    else:
        print("  tempo skipped: needs numpy (install uv, or numpy for this python)")
        return None
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    m = re.search(r"([\d.]+) BPM", r.stdout)
    if r.returncode or not m or not env.exists():
        print("  tempo skipped: no clear beat")
        return None
    e = json.loads(env.read_text().removeprefix("window.ENV = ").rstrip().rstrip(";"))
    return {"bpm": round(float(m.group(1)), 1), "energy": {"fps": 2, "values": e["values"][:2 * int(cap)]}}


def frame_info(w: int, h: int) -> dict:
    g = math.gcd(w, h) or 1
    return {"width": w, "height": h, "aspect": f"{w // g}:{h // g}" if w else ""}


def analyse_video(src: Path, out: Path, cap: float, threshold: float, kind: str) -> dict:
    info = probe(src)
    if not info["width"]:
        sys.exit("no video stream found in that file")
    dur = min(info["duration"], cap)
    cs = [c for c in cuts(src, cap, threshold) if c < dur]
    bounds = [0.0, *cs, dur]
    shots = [round(b - a, 3) for a, b in zip(bounds, bounds[1:]) if b - a > 0.01]
    mids = [(a + b) / 2 for a, b in zip(bounds, bounds[1:]) if b - a > 0.01]
    if len(mids) > MAX_FRAMES:
        mids = [mids[round(i * (len(mids) - 1) / (MAX_FRAMES - 1))] for i in range(MAX_FRAMES)]
    if len(mids) < 4:
        mids = [dur * (i + 0.5) / 4 for i in range(4)]
    size = box(info["width"], info["height"])
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        frames = [p for i, at in enumerate(mids) if still(src, p := tmp / f"k{i:02d}.png", size, at)]
        if not frames:
            sys.exit("could not read frames from that video")
        sheet(frames, out / "ref-sheet.png")
        pal = palette(frames)
        audio = tempo(src, cap, tmp) if info["audio"] else None
    return {
        "kind": kind, "duration": round(info["duration"], 3), "analyzed_seconds": round(dur, 3),
        "frame": frame_info(info["width"], info["height"]),
        "cuts": cs,
        "shots": {"count": len(shots), "min": min(shots), "avg": round(sum(shots) / len(shots), 3), "max": max(shots),
                  "cuts_per_10s": round(10 * len(cs) / max(dur, 0.01), 2)},
        "keyframes": [round(m, 3) for m in mids],
        "palette": pal,
        "audio": audio,
    }


def analyse_images(files: list[Path], out: Path, kind: str) -> dict:
    files = files[:MAX_FRAMES]
    sizes = [probe(f) for f in files]
    w, h = sizes[0]["width"], sizes[0]["height"]
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        frames = [p for i, f in enumerate(files) if still(f, p := tmp / f"k{i:02d}.png", box(w, h))]
        if not frames:
            sys.exit("could not read those images")
        sheet(frames, out / "ref-sheet.png")
        pal = palette(frames)
    return {"kind": kind, "count": len(frames), "frame": frame_info(w, h),
            "frames": [frame_info(s["width"], s["height"]) for s in sizes], "palette": pal}


# ---------- remote ----------


def check_url(url: str) -> urllib.parse.ParseResult:
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        sys.exit("refused: only http(s) links")
    if u.username or u.password:
        sys.exit("refused: a link with a login in it")
    return u


def is_video_url(u: urllib.parse.ParseResult) -> bool:
    host = u.hostname or ""
    return any(host == h or host.endswith("." + h) for h in VIDEO_HOSTS) or Path(u.path).suffix.lower() in VIDEO


def fetch_video(url: str, tmp: Path) -> Path:
    exe = shutil.which("yt-dlp")
    if not exe:
        sys.exit("yt-dlp is not installed, so video links can't be read (Pitch never installs it). "
                 "Pass a local screen recording or 2 to 4 screenshots instead, or install yt-dlp yourself and rerun.")
    cmd = [exe, "--ignore-config", "--no-playlist", "--no-cache-dir", "--no-cookies", "--no-exec",
           "--max-filesize", f"{REMOTE_MB}M", "--download-sections", f"*0-{REMOTE_CAP}",
           "-f", "bv*[height<=720]+ba/b[height<=720]/b", "--merge-output-format", "mp4",
           "--no-write-info-json", "--no-write-description", "--no-write-thumbnail", "--no-write-subs",
           "--no-write-auto-subs", "--no-write-comments", "--no-embed-metadata", "--no-embed-chapters",
           "--no-embed-info-json", "--no-embed-subs", "--no-embed-thumbnail",
           "--socket-timeout", "20", "--quiet", "--no-warnings", "--no-progress",
           "-o", str(tmp / "ref.%(ext)s"), "--", url]
    try:  # output never echoed: it can carry the title or other text from the site
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=240, env=safe_env(dict(os.environ)), cwd=tmp)
    except subprocess.TimeoutExpired:
        sys.exit("refused: the download took too long. " + BLOCKED.split(". ", 1)[1])
    got = [p for p in tmp.iterdir() if p.suffix.lower() in VIDEO]
    if r.returncode or not got:
        sys.exit(BLOCKED)
    if got[0].stat().st_size > REMOTE_MB * 1024 * 1024:
        sys.exit(f"refused: the download is over {REMOTE_MB} MB. Pass a local screen recording instead.")
    return got[0]


def fetch_site(url: str, host: str, tmp: Path, remote: bool) -> list[Path]:
    e = subprocess.run([sys.executable, str(HERE / "setup.py"), "--electron"], capture_output=True, text=True)
    if e.returncode:
        sys.exit("website references need the render runtime: python3 setup.py --install (ask the user first)")
    bare = host.removeprefix("www.")
    scroll = ["window.scrollTo(0, innerHeight)", "window.scrollTo(0, 2 * innerHeight)"]
    spec = {"width": 1440, "height": 900, "allow_hosts": [bare, "www." + bare],
            "shots": [{"url": url, "out": f"w{i}.png", "wait": 2000, "steps": scroll[:i]} for i in range(3)]}
    (tmp / "shots.json").write_text(json.dumps(spec))
    r = subprocess.run([e.stdout.strip(), str(HERE / "capture.cjs"), str(tmp / "shots.json"), *(["--allow-remote"] if remote else [])],
                       capture_output=True, text=True, timeout=180)
    for line in r.stdout.splitlines():  # only our own status lines, never anything from the page
        if line.startswith(("captured ", "skipped w")):
            print("  " + line.split(":")[0] + (": " + line.split("looks like ")[1].split(".")[0] if "looks like" in line else ""))
    return sorted(p for p in tmp.glob("w*.png"))


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        sys.exit(__doc__)
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d  # noqa: E731
    src, remote = a[0], "--allow-remote" in a
    threshold = float(opt("--threshold", 0.3))
    project = [Path.cwd().resolve(), work_path(Path.cwd()).resolve()]  # the project and its scratch folder
    out = Path(opt("--out", "demo-output/work/ref"))
    if not inside(out, project):
        sys.exit(f"refused: --out {out} is outside the project (symlinks and .. included). Nothing written.")
    out.mkdir(parents=True, exist_ok=True)

    if re.match(r"^[a-z][a-z0-9+.-]*://", src, re.I):
        u = check_url(src)
        local = u.hostname in LOCAL_HOSTS
        if not local and not remote:
            sys.exit("refused: links are only read with --allow-remote, when the user asked for this reference. "
                     "Only frames and timing are kept, never text from the page.")
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            if is_video_url(u) and not local:
                print(f"downloading up to {REMOTE_CAP} s / {REMOTE_MB} MB from {u.hostname} with yt-dlp")
                style = analyse_video(fetch_video(src, tmp), out, REMOTE_CAP, threshold, "remote-video")
            else:
                shots = fetch_site(src, u.hostname, tmp, remote)
                if not shots:
                    sys.exit("no screenshots of that page (blocked, failed, or it showed something private). "
                             "Pass screenshots instead.")
                style = analyse_images(shots, out, "website")
        style["source"] = {"remote": not local, "host": u.hostname}
    else:
        p = Path(src)
        if not p.exists():
            sys.exit(f"not found: {src}")
        if not inside(p, project):
            sys.exit(f"refused: {src} is outside the project (symlinks and .. included). Copy it into demo-output/ first.")
        if p.is_dir():
            files = sorted(f for f in p.iterdir() if f.suffix.lower() in IMAGE and inside(f, project))
            if not files:
                sys.exit(f"no images in {src}")
            style = analyse_images(files, out, "images")
        elif p.suffix.lower() in VIDEO:
            style = analyse_video(p, out, LOCAL_CAP, threshold, "video")
        elif p.suffix.lower() in IMAGE:
            style = analyse_images([p], out, "images")
        else:
            sys.exit(f"unsupported file type {p.suffix}: use a video ({', '.join(sorted(VIDEO))}) or images")
        style["source"] = {"remote": False, "file": p.name}
    style["sheet"] = "ref-sheet.png"
    style["note"] = "visual and timing numbers only; no text from the source was read"
    (out / "ref-style.json").write_text(json.dumps(style, indent=1))
    pal = " ".join(c["hex"] for c in style["palette"])
    sh = style.get("shots")
    print(f"wrote {out / 'ref-sheet.png'} and ref-style.json: {style['kind']}"
          + (f", {sh['count']} shots, avg {sh['avg']} s (min {sh['min']}, max {sh['max']})" if sh else "")
          + (f", {style['audio']['bpm']} BPM" if style.get("audio") else "") + f"; palette {pal}")


if __name__ == "__main__":
    main()
