"""Render the README banner (assets/banner.png, 1280x640) from tools/banner.html with Pitch's own renderer.

Usage: python3 tools/build_banner.py     (needs the runtime: python3 skills/pitch/scripts/setup.py --install)
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "pitch" / "scripts"

e = subprocess.run([sys.executable, str(SCRIPTS / "setup.py"), "--electron"], capture_output=True, text=True).stdout.strip()
if not e:
    sys.exit("runtime not installed: python3 skills/pitch/scripts/setup.py --install")
with tempfile.TemporaryDirectory() as tmp:
    png = Path(tmp) / "banner.png"
    r = subprocess.run([e, str(SCRIPTS / "render.cjs"), str(ROOT / "tools" / "banner.html"), "--still", "0.6", "--out", str(png)],
                       capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode or not png.exists() or "FONT FALLBACK" in r.stdout:
        sys.exit("banner render failed" + (f": {r.stderr.strip()}" if r.stderr.strip() else ""))
    (ROOT / "assets").mkdir(exist_ok=True)
    shutil.copy(png, ROOT / "assets" / "banner.png")
print(f"wrote {ROOT / 'assets' / 'banner.png'}")
