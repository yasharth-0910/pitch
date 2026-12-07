"""pitch setup and health check. Python standard library only.

  python3 setup.py                 check everything, change nothing
  python3 setup.py --install       also install the render runtime (Electron + GSAP via npm, ~100 MB download)
  python3 setup.py --clean         delete stale runtime-* folders in the shared cache, keep the active one
  python3 setup.py --clean-work    delete every cached scratch folder
  python3 setup.py --clean --all   both of the above
  python3 setup.py --work-dir DIR  create (0700) and print the scratch folder for the project in DIR:
                                   <cache>/pitch/work/<name>-<hash>, where intermediate files go
  python3 setup.py --gsap          print only the gsap.min.js path (for scripts)
  python3 setup.py --history       print the history file path (migrates the old skill/state one once)
  python3 setup.py --voice NAME    remember the voice provider: auto, voicestudio, gemini, os, elevenlabs, none
  python3 setup.py --test          render a 2 second test video into a temp folder
  python3 setup.py --electron      print only the Electron path (for scripts)

The runtime is shared by every project and skill copy: <cache>/pitch/runtime-<hash>, where the hash covers the pinned
Electron and GSAP versions, the OS and the CPU (cache = $XDG_CACHE_HOME, else ~/Library/Caches, ~/.cache or
%LOCALAPPDATA%). Lookup: $PITCH_RUNTIME_DIR, then the shared cache, then this skill's old runtime/ folder (read only).
Nothing is installed into the user's project, and its node_modules is never used.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
LEGACY_RUNTIME = SKILL / "runtime"  # v0.3.0 installs: still found, never written to
STATE = SKILL / "state"
CONFIG = json.loads((SKILL / "config.json").read_text())


def runtime_hash() -> str:
    """12 hex chars over the pinned versions, OS and CPU."""
    pins = dict(p.rpartition("@")[::2] for p in CONFIG["runtime"]["packages"])
    arch = platform.machine().lower()
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64"}.get(arch, arch)
    plat = "win32" if sys.platform.startswith("win") else "linux" if sys.platform.startswith("linux") else sys.platform
    key = f"electron@{pins['electron']}|gsap@{pins['gsap']}|{plat}|{arch}"
    return hashlib.sha256(key.encode()).hexdigest()[:12]


def user_dir(xdg: str, mac: str, linux: str) -> Path:
    """<root>/pitch for a per-user folder: the XDG variable if set, else the OS default."""
    if os.environ.get(xdg):
        return Path(os.environ[xdg]) / "pitch"
    if sys.platform == "darwin":
        return Path.home() / mac / "pitch"
    if sys.platform.startswith("win"):
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "pitch"
    return Path.home() / linux / "pitch"


def cache_base() -> Path:
    return user_dir("XDG_CACHE_HOME", "Library/Caches", ".cache")


def shared_runtime() -> Path:
    return cache_base() / f"runtime-{runtime_hash()}"


def private_dir(p: Path) -> Path:
    """Create p (0o700 on POSIX); refuse a symlink, which could point the install or the history anywhere."""
    if p.is_symlink():
        sys.exit(f"refused: {p} is a symlink")
    p.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "posix":
        p.chmod(0o700)
    return p


def work_path(project: Path) -> Path:
    """The project's scratch folder (not created): same project path, same folder."""
    project = project.resolve()
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", project.name).strip("-.")[:40] or "project"
    return cache_base() / "work" / f"{slug}-{hashlib.sha256(str(project).encode()).hexdigest()[:10]}"


def work_dir(project: Path) -> Path:
    p = work_path(project)
    for d in (p.parent.parent, p.parent, p):
        private_dir(d)
    return p


def clean_work() -> None:
    root = cache_base() / "work"
    if cache_base().is_symlink() or root.is_symlink():
        sys.exit(f"refused: {root} is reached through a symlink")
    if not root.is_dir():
        return print("no scratch folders to clean")
    for d in sorted(root.iterdir()):
        d.unlink() if d.is_symlink() or not d.is_dir() else shutil.rmtree(d)  # a link is removed, never followed
        print(f"removed {d}")


def runtime_dir() -> Path | None:
    """First of $PITCH_RUNTIME_DIR, the shared cache, the legacy folder that holds Electron and GSAP."""
    shared = shared_runtime()
    found = [Path(os.environ["PITCH_RUNTIME_DIR"])] if os.environ.get("PITCH_RUNTIME_DIR") else []
    found += [] if shared.is_symlink() or shared.parent.is_symlink() else [shared]  # a symlinked cache is never trusted
    for d in found + [LEGACY_RUNTIME]:
        if (d / "node_modules" / "gsap" / "dist" / "gsap.min.js").exists() and any((d / "node_modules" / ".bin" / n).exists() for n in ("electron", "electron.cmd")):
            return d
    return None


def electron_path() -> Path | None:
    d = runtime_dir()
    name = "electron.cmd" if platform.system() == "Windows" else "electron"
    return d / "node_modules" / ".bin" / name if d else None


def gsap_path() -> Path | None:
    d = runtime_dir()
    return d / "node_modules" / "gsap" / "dist" / "gsap.min.js" if d else None


def history_path() -> Path:
    """Where pitch keeps its history (state dir, not the skill folder). The old skill/state/history.md is copied over once."""
    p = user_dir("XDG_STATE_HOME", "Library/Caches", ".local/state") / "history.md"
    private_dir(p.parent)
    if not p.exists() and (STATE / "history.md").is_file():
        shutil.copyfile(STATE / "history.md", p)
    return p


def clean() -> None:
    base, keep = cache_base(), shared_runtime().name
    if base.is_symlink() or not base.is_dir():
        return print("nothing to clean")
    gone = [d for d in sorted(base.glob("runtime-*")) if d.name != keep]
    for d in gone:
        d.unlink() if d.is_symlink() else shutil.rmtree(d)
        print(f"removed {d}")
    print(f"kept {keep}" if (base / keep).exists() else "no active runtime in the shared cache")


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
    print(f"  runtime   {'ready: ' + str(e) if e and g else 'not installed (run: python3 setup.py --install; goes to ' + str(shared_runtime()) + ')'}")
    ok &= bool(e and g)
    print("  voice", flush=True)
    subprocess.run([sys.executable, str(SKILL / "scripts" / "voice.py"), "status"])
    print("ready" if ok else "not ready: fix the MISSING items above")
    return ok


def install() -> None:
    if (d := runtime_dir()):
        return print(f"runtime already installed: {d}")
    if not shutil.which("npm"):
        sys.exit("npm not found: install Node.js 20+ first")
    if os.environ.get("PITCH_RUNTIME_DIR"):
        dest = Path(os.environ["PITCH_RUNTIME_DIR"])
        dest.mkdir(parents=True, exist_ok=True)
    else:
        dest = private_dir(private_dir(cache_base()) / shared_runtime().name)
    pkg = dest / "package.json"
    if not pkg.exists():
        pkg.write_text(json.dumps({"name": "pitch-runtime", "private": True}, indent=1))
    print(f"installing {' '.join(CONFIG['runtime']['packages'])} into {dest} (about 100 MB download)")
    subprocess.run(["npm", "install", "--prefix", str(dest), "--no-audit", "--no-fund", "--save-exact", *CONFIG["runtime"]["packages"]], check=True)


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
    if {"-h", "--help"} & set(a):
        print(__doc__)
        sys.exit(0)
    if "--gsap" in a:
        g = gsap_path()
        print(g or "")
        sys.exit(0 if g else 1)
    if "--history" in a:
        print(history_path())
        return
    if "--work-dir" in a:
        rest = a[a.index("--work-dir") + 1:]
        if not rest or not Path(rest[0]).is_dir():
            sys.exit("--work-dir needs the project folder")
        print(work_dir(Path(rest[0])))
        return
    if "--clean" in a or "--clean-work" in a:
        if "--clean" in a:
            clean()
        if "--clean-work" in a or "--all" in a:
            clean_work()
        return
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
