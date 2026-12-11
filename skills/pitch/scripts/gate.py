"""The last check before a video is reported done. Python standard library, ffmpeg and ffprobe. Writes nothing.

Usage: python3 gate.py <final.mp4> --audit <audit.json> (--type short|teaser|demo | --size WxH --fps N)
                       [--script script.json] [--scenes scenes.json] [--srt file.srt] [--repo DIR [--baseline FILE]]
       python3 gate.py --snapshot-repo DIR --out $WORK/repo-baseline.json     (once, at the start of the run)
Exit 0 only when everything passes:
  video   exists, not empty, ffprobe reads a video stream with the expected size and fps, duration above 0
  audio   when there is an audio stream: -16 to -12 LUFS, true peak at or under -1.0 dBTP
  sync    with --script (a voiced video): every VO clip inside its scene, no overlaps, no unmarked dead air, and every
          line voiced on the same model (meta.json; a mix of models changes the timbre mid-video)
  stills  the audit.json written by `stills.cjs ... --audit` has no blocking problem and is newer than the scene
  srt     --srt, else <video name without -vo>.srt when it exists: ordered cues, none past the video
  deliverables  when the video sits in demo-output/: only deliverables there (<type>.mp4, -vo.mp4, .jpg, .srt, .txt,
          -thumb*.jpg, social-card.png, their -small.png previews). Fails on drafts and scratch (teaser-v2.mp4,
          -preview.mp4, -part.mp4), leftovers of a video that is gone, and thumbnails or a social card older than the
          last full render (its poster) they belong to: move them to $WORK/old/<YYYYMMDD-HHMMSS>/
  repo    with --repo, when DIR is in a git repo: no modified tracked files. With --baseline (the snapshot taken at the
          start), files the user had already modified are fine as long as the run left them exactly as they were;
          a new modification, or a change to one of those files, still fails
It also prints the command to ignore demo-output/ when git does not ignore it yet (a note, never a failure).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mix  # noqa: E402
from subtitles import srt_problems  # noqa: E402

FORMATS = json.loads((Path(__file__).resolve().parents[1] / "config.json").read_text())["formats"]


def video_info(video: Path) -> dict | None:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
                        "-of", "json", str(video)], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout)
        v = next(s for s in j["streams"] if s["codec_type"] == "video")
        num, den = v["r_frame_rate"].split("/")
        return {"width": v["width"], "height": v["height"], "fps": int(num) / int(den), "duration": float(j["format"]["duration"]),
                "audio": any(s["codec_type"] == "audio" for s in j["streams"])}
    except (ValueError, KeyError, StopIteration, ZeroDivisionError):
        return None


def audit_problems(report: Path) -> list[str]:
    try:
        data = json.loads(report.read_text())
        frames, ok = data["frames"], data["ok"]
    except (OSError, ValueError, KeyError, TypeError):
        return [f"cannot read {report}: run stills.cjs ... --audit"]
    out = [f"t={f['t']} {i['code']} {i.get('detail', '')}".rstrip() for f in frames for i in f["issues"] if i["blocking"]]
    if not ok and not out:
        out = ["the report says it failed"]
    page = Path(data.get("page", ""))
    if page.is_file():
        newer = [f.name for f in page.parent.rglob("*") if f.suffix in (".html", ".js", ".css") and f.stat().st_mtime > report.stat().st_mtime]
        if newer:
            out.append(f"stale: {', '.join(sorted(newer)[:3])} changed after the audit, run it again")
    return out


KEEP = re.compile(rf"^(?:({'|'.join(FORMATS)})(?:\.(?:mp4|jpg|srt|txt)|-vo\.mp4|-thumb(?:-\w+)?\.jpg)|social-card\.png)$")


def out_problems(out: Path) -> list[str]:
    """Drafts, leftovers and stale images in demo-output/: iterating leaves teaser-v2.mp4 or an old social card behind."""
    files = {f.name: f for f in out.iterdir() if f.is_file() and not f.name.startswith(".")}
    made = {n: f.stat().st_mtime for n, f in files.items()}
    last = {k: made.get(f"{k}.jpg", made.get(f"{k}.mp4")) for k in FORMATS if f"{k}.mp4" in files}  # the poster: full renders only
    bad = []
    for name in sorted(files):
        if name.endswith("-small.png"):  # render.cjs --still's 168 px check, kept next to its image
            stem = name.removesuffix("-small.png")
            if f"{stem}.png" not in files and f"{stem}.jpg" not in files:
                bad.append(f"{name}: preview of an image that is gone")
            continue
        m = KEEP.match(name)
        kind = m and m.group(1)
        if not m:
            bad.append(f"{name}: not a deliverable (a draft, preview or scratch file)")
        elif kind and kind not in last:
            bad.append(f"{name}: left from a {kind} video that is no longer here")
        elif kind and "-thumb" in name and made[name] < last[kind]:
            bad.append(f"{name}: made before the last {kind} render, render it again from the current page")
        elif name == "social-card.png" and last and made[name] < min(last.values()):
            bad.append(f"{name}: made before every video here was rendered, render it again from the current page")
    return bad + ["move these to $WORK/old/<YYYYMMDD-HHMMSS>/ (or render the stale ones again); demo-output/ holds only the current deliverables"] if bad else []


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def dirty(repo: Path) -> dict[str, str | None]:
    """Modified tracked files: path relative to the repo root -> sha256 of its current content (None if deleted)."""
    top = Path(git(repo, "rev-parse", "--show-toplevel").stdout.strip())
    out = git(repo, "status", "--porcelain", "-z", "--untracked-files=no").stdout.split("\0")
    files, skip = {}, False
    for entry in out:
        if skip or len(entry) < 4:
            skip = False
            continue
        skip = entry[0] in "RC"  # a rename or copy is followed by its old path
        f = top / entry[3:]
        files[entry[3:]] = hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None
    return files


def repo_problems(repo: Path, baseline: Path | None) -> list[str]:
    now = dirty(repo)
    if baseline is None:
        bad = sorted(now)
        hint = "never revert the user's own edits: if these were there before the run, take a snapshot at the start " \
               "(gate.py --snapshot-repo) and pass it with --baseline"
    else:
        try:
            before = json.loads(baseline.read_text())["files"]
        except (OSError, ValueError, KeyError, TypeError):
            return [f"cannot read {baseline}: take it at the start with gate.py --snapshot-repo DIR --out FILE"]
        bad = sorted(f for f in now.keys() | before.keys() if now.get(f, "clean") != before.get(f, "clean"))
        hint = "these changed during the run (files modified before it are fine if left as they were); never revert the user's own edits"
    return bad and [f"{f}" + (" (was modified before the run, changed again)" if baseline and f in before and f in now
                              else " (restored or committed during the run)" if baseline and f in before else "") for f in bad[:10]] + [hint]


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    if "--snapshot-repo" in sys.argv:
        sp = argparse.ArgumentParser()
        sp.add_argument("--snapshot-repo", type=Path, required=True)
        sp.add_argument("--out", type=Path, required=True)
        so = sp.parse_args()
        if git(so.snapshot_repo, "rev-parse", "--is-inside-work-tree").returncode != 0:
            so.out.write_text(json.dumps({"files": {}, "git": False}))
            print(f"{so.snapshot_repo} is not in a git repo: nothing to snapshot")
            return
        files = dirty(so.snapshot_repo)
        so.out.write_text(json.dumps({"files": files, "git": True}, indent=1))
        print(f"wrote {so.out}: {len(files)} tracked file(s) already modified" + "".join(f"\n     {f}" for f in sorted(files)[:10]))
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--audit", type=Path, required=True)
    ap.add_argument("--type", choices=sorted(FORMATS))
    ap.add_argument("--size")
    ap.add_argument("--fps", type=float)
    ap.add_argument("--script", type=Path)
    ap.add_argument("--scenes", type=Path)
    ap.add_argument("--srt", type=Path)
    ap.add_argument("--repo", type=Path)
    ap.add_argument("--baseline", type=Path)
    o = ap.parse_args()
    want = dict(FORMATS[o.type]) if o.type else {}
    if o.size:
        want["width"], want["height"] = (int(n) for n in o.size.lower().split("x"))
    if o.fps:
        want["fps"] = o.fps
    if not {"width", "height", "fps"} <= want.keys():
        ap.error("give --type, or both --size and --fps")

    failed = []

    def check(name: str, problems: list[str]) -> None:
        print(f"{'FAIL' if problems else 'PASS'} {name}" + "".join(f"\n     {p}" for p in problems))
        if problems:
            failed.append(name)

    info = video_info(o.video) if o.video.is_file() and o.video.stat().st_size else None
    if info is None:
        check("video", [f"{o.video} is missing, empty or not a readable video"])
    else:
        bad = [f"{k} is {info[k]:g}, expected {want[k]:g}" for k in ("width", "height", "fps") if abs(info[k] - want[k]) > 0.01]
        check("video", bad + ([] if info["duration"] > 0 else ["duration is 0"]))
        if info["audio"]:
            check("audio", mix.level_problems(*mix.levels(o.video)))
    if o.script and info:
        sc = json.loads(o.script.read_text())
        clips = [o.script.with_name(o.script.stem + "-vo") / f"{i:02d}.wav" for i in range(len(sc["lines"]))]
        bad = [f"missing voice clip {c.name}" for c in clips if not c.exists()]
        if not info["audio"]:
            bad.append("a voice script was given but the video has no audio")
        if not bad:
            bad = mix.sync_problems(sc["lines"], [mix.clip_len(c) for c in clips], info["duration"], *mix.load_scenes(sc, o.scenes))
        meta = clips[0].parent / "meta.json" if clips else None
        used = {m for k, m in json.loads(meta.read_text()).get("models", {}).items() if int(k) < len(clips)} if meta and meta.exists() else set()
        if len(used) > 1:
            bad.append(f"lines were voiced on different models ({', '.join(sorted(used))}), so the voice changes mid-video: "
                       f"voice.py speak {o.script} --model <one of them> re-voices them all in one take")
        check("sync", bad)
    check("stills", audit_problems(o.audit))
    srt = o.srt or o.video.with_name(o.video.stem.removesuffix("-vo") + ".srt")
    if info and (o.srt or srt.exists()):
        check("srt", srt_problems(srt.read_text(), info["duration"]) if srt.is_file() else [f"{srt} is missing"])
    if o.video.parent.name == "demo-output" and o.video.parent.is_dir():
        check("deliverables", out_problems(o.video.parent))
    if o.repo and git(o.repo, "rev-parse", "--is-inside-work-tree").returncode == 0:
        check("repo", repo_problems(o.repo, o.baseline))
        if git(o.repo, "check-ignore", "-q", "demo-output/").returncode != 0:
            print('NOTE demo-output/ is not ignored by git. To ignore it: echo "demo-output/" >> .gitignore')
    print(f"gate: {'FAILED (' + ', '.join(failed) + ')' if failed else 'passed'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
