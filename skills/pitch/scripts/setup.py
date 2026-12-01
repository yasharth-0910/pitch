"""pitch setup and health check. Python standard library only.

  python3 setup.py                 check everything, change nothing
  python3 setup.py --install       also install the render runtime (Electron + GSAP via npm, ~100 MB download)
  python3 setup.py --voice NAME    remember the voice provider: auto, voicestudio, gemini, os, elevenlabs, none
  python3 setup.py --test          render a 2 second test video into a temp folder
  python3 setup.py --electron      print only the Electron path (for scripts)

Installs go into this skill's runtime/ folder, never into the user's project.
"""

from __future__ import annotations

import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
RUNTIME = SKILL / "runtime"
STATE = SKILL / "state"
CONFIG = json.loads((SKILL / "config.json").read_text())


def electron_path() -> Path | None:
    name = "electron.cmd" if platform.system() == "Windows" else "electron"
    p = RUNTIME / "node_modules" / ".bin" / name
    return p if p.exists() else None


def gsap_path() -> Path | None:
    p = RUNTIME / "node_modules" / "gsap" / "dist" / "gsap.min.js"
    return p if p.exists() else None


def version(cmd: list[str]) -> str | None:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        return (out.stdout or out.stderr).strip().splitlines()[0]
    except (OSError, subprocess.TimeoutExpired, IndexError):
        return None


HINTS = {
    "Darwin": {"ffmpeg": "brew install ffmpeg", "node": "brew install node"},
    "Linux": {"ffmpeg": "sudo apt install ffmpeg  (or your distro's package)", "node": "https://nodejs.org or your package manager"},
    "Windows": {"ffmpeg": "winget install Gyan.FFmpeg", "node": "winget install OpenJS.NodeJS.LTS"},
}


def check() -> bool:
    ok = True
    hint = HINTS.get(platform.system(), HINTS["Linux"])
    print(f"pitch setup check ({platform.system()} {platform.machine()})")
    for tool in ("ffmpeg", "ffprobe"):
        v = version([tool, "-version"]) if shutil.which(tool) else None
        print(f"  {tool:9s} {v[:60] if v else 'MISSING, install: ' + hint['ffmpeg']}")
        ok &= bool(v)
    node = version(["node", "--version"]) if shutil.which("node") else None
    major = int(re.sub(r"\D.*", "", node.lstrip("v"))) if node else 0
    print(f"  node      {node if major >= 20 else 'MISSING or older than 20, install: ' + hint['node']}")
    ok &= major >= 20
    py = sys.version_info
    print(f"  python    {py.major}.{py.minor}" + ("" if py >= (3, 10) else "  (3.10+ needed)"))
    ok &= py >= (3, 10)
    e, g = electron_path(), gsap_path()
    print(f"  runtime   {'ready: ' + str(e) if e and g else 'not installed (run: python3 setup.py --install)'}")
    ok &= bool(e and g)
    print("  voice", flush=True)
    subprocess.run([sys.executable, str(SKILL / "scripts" / "voice.py"), "status"])
    print("ready" if ok else "not ready: fix the MISSING items above")
    return ok


def install() -> None:
    if not shutil.which("npm"):
        sys.exit("npm not found: install Node.js 20+ first")
    RUNTIME.mkdir(exist_ok=True)
    pkg = RUNTIME / "package.json"
    if not pkg.exists():
        pkg.write_text(json.dumps({"name": "pitch-runtime", "private": True}, indent=1))
    print(f"installing {' '.join(CONFIG['runtime']['packages'])} into {RUNTIME} (about 100 MB download)")
    subprocess.run(["npm", "install", "--prefix", str(RUNTIME), "--no-audit", "--no-fund", "--save-exact", *CONFIG["runtime"]["packages"]], check=True)


def set_voice(name: str) -> None:
    if name not in ("auto", "voicestudio", "gemini", "os", "elevenlabs", "none"):
        sys.exit("voice must be one of: auto, voicestudio, gemini, os, elevenlabs, none")
    STATE.mkdir(exist_ok=True)
    p = STATE / "settings.json"
    s = json.loads(p.read_text()) if p.exists() else {}
    s["voice_provider"] = name
    p.write_text(json.dumps(s, indent=1))
    print(f"voice provider set to {name}")


def test_render() -> None:
    e, g = electron_path(), gsap_path()
    if not (e and g):
        sys.exit("runtime not installed: python3 setup.py --install")
    tmp = Path(tempfile.mkdtemp(prefix="pitch-test-"))
    page = tmp / "work"
    shutil.copytree(SKILL / "template", page)
    shutil.copy(g, page / "gsap.min.js")
    (page / "shots").mkdir()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:d=1", "-frames:v", "1", str(page / "shots" / "main.png")], check=True)
    js = (page / "scene.js").read_text().replace('music: "music.m4a"', "music: null").replace('out: "../../short.mp4"', 'out: "../test.mp4"')
    (page / "scene.js").write_text(js)
    subprocess.run([str(e), str(SKILL / "scripts" / "render.cjs"), str(page / "scene.html"), "--from", "4", "--to", "6"], check=True)
    out = tmp / "test-part.mp4"
    frames = version(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(out)])
    print(f"test render: {out} ({(frames or '').strip(',')} frames, expected 60)")


def main() -> None:
    a = sys.argv[1:]
    if "--electron" in a:
        e = electron_path()
        print(e or "")
        sys.exit(0 if e else 1)
    if "--voice" in a:
        set_voice(a[a.index("--voice") + 1])
    if "--install" in a:
        install()
    if "--test" in a:
        test_render()
    check()


if __name__ == "__main__":
    main()
