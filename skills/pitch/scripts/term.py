"""Record real terminal sessions of a CLI for terminal scenes (blocks/terminal.js plays them back).

Usage: python3 term.py <session.json> [--no-redact]
session.json:
  { "cwd": ".", "cols": 96, "rows": 26, "env": {"NO_COLOR": ""}, "path": ["bin"],
    "steps": [ {"cmd": "mytool --help", "timeout": 20},
               {"cmd": "mytool convert sample.txt", "allow": ["email"]} ],
    "out": "rec/session.rec.json" }
Each step runs in a pseudo-terminal (so colors and progress bars look real), with its output timed.
Paths are relative to session.json. Python standard library only. No network of its own.

Safety:
- Steps run with the cwd given (use a temp copy or a samples folder, not the user's real data).
- Commands that look destructive or outward-facing (rm -rf, sudo, git push, deploy, publish, apply,
  DROP TABLE, curl | sh ...) are refused unless the step says "checked": true after the user agreed.
- The recorded commands get a cleaned copy of the environment: anything that looks like a key, token, secret,
  password or credential (and AWS_, GITHUB_, GEMINI_, ELEVENLABS_, OPENAI_, ANTHROPIC_ variables) is left out.
  Values the session lists under "env" are passed as written.
- "cwd", "path" and "out" must resolve (symlinks and .. included) inside the project (the folder term.py is run
  from) or the session.json folder; "cwd" may also be inside the system temp folder (a sandbox copy).
- Before anything is saved, your home folder (and virtualenv paths naming you) becomes ~, and common key and token
  shapes become <REDACTED>. --no-redact keeps the raw text (the scan below still applies).
- Output is scanned with scan.json; a match drops that step from the recording and names the pattern
  (never the value). "allow": [...] lets a checked fake value through.
"""

from __future__ import annotations

import getpass
import json
import os
import re
import select
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATTERNS = json.loads((HERE / "scan.json").read_text())["patterns"]
RISKY = re.compile(
    r"(\brm\s+-[a-z]*[rf]|\bsudo\b|\bgit\s+(push|reset|clean|checkout\s+--)|\b(deploy|publish|release)\b|"
    r"\b(terraform|tofu|pulumi|kubectl)\s+(apply|destroy|delete)|\bdrop\s+(table|database)\b|"
    r"\b(curl|wget)\b[^|]*\|\s*(sh|bash)|\bmkfs|\bdd\s+if=|\bchmod\s+-R|\bnpm\s+publish|\bpip\s+install|\bshutdown|\breboot)",
    re.IGNORECASE,
)


SECRET_NAME = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL|AUTH|^(AWS|GITHUB|GEMINI|ELEVENLABS|OPENAI|ANTHROPIC)_", re.IGNORECASE)


def safe_env(environ: dict) -> dict:
    """A copy of the environment without anything that looks like a secret (PATH, HOME, TERM, LANG ... stay)."""
    return {k: v for k, v in environ.items() if not SECRET_NAME.search(k)}


def inside(p: Path, roots: list[Path]) -> bool:
    """True when p, with symlinks and .. resolved, is one of the roots or below one."""
    p = p.resolve()
    return any(p == r or r in p.parents for r in roots)


def scan(text: str, allow: list[str]) -> list[str]:
    hits = []
    for name, p in PATTERNS.items():
        if name not in allow and re.search(p, text):
            hits.append(name)
    return hits


TOKENS = re.compile(
    r"\bAIza[0-9A-Za-z_-]{20,}|\bAQ\.[0-9A-Za-z._-]{20,}|\bsk-[A-Za-z0-9_-]{20,}|\bgh[pousr]_[A-Za-z0-9]{20,}|"
    r"(?<=Bearer )[A-Za-z0-9._-]{20,}"
)


def redactions(text: str, user: str, home: str) -> list[tuple[int, int, str]]:
    """(start, end, replacement) for home paths, virtualenv paths naming the user, and key shapes; no overlaps."""
    found = [(m.start(), m.end(), "<REDACTED>") for m in TOKENS.finditer(text)]
    homes = [re.escape(h) for h in {home, os.path.realpath(home)} if len(h) > 3]
    if user:
        u = re.escape(user)
        homes.append(rf"(?:/Users/|/home/|[A-Za-z]:[\\/]Users[\\/]){u}")
        for m in re.finditer(r"""(?:[A-Za-z]:)?[\\/][^\s'"():]+""", text):  # a venv outside home, named after the user
            seg = re.search(rf"^.*?{u}[^\\/]*(?=[\\/])", m.group(), re.IGNORECASE)
            if seg and re.search(r"venv|virtualenv|site-packages|conda", m.group(), re.IGNORECASE):
                found.append((m.start(), m.start() + seg.end(), "~"))
    if homes:
        found += [(m.start(), m.end(), "~") for m in re.finditer(rf"(?:{'|'.join(homes)})(?![\w-]|\.\w)", text)]
    out, last = [], 0
    for a, b, new in sorted(found, key=lambda f: (f[0], -f[1])):
        if a >= last:
            out.append((a, b, new))
            last = b
    return out


def redact(chunks: list[str], user: str, home: str) -> list[str]:
    """Redact across chunk borders: a path or key split between two reads is still caught.
    ponytail: a color code in the middle of a key or path would hide it; scan.json still looks afterwards."""
    spans = redactions("".join(chunks), user, home)
    out, pos = [], 0
    for chunk in chunks:
        end, cur, piece = pos + len(chunk), pos, ""
        for a, b, new in spans:
            if b <= pos or a >= end:
                continue
            piece += chunk[cur - pos : max(a, pos) - pos] + (new if a >= pos else "")
            cur = min(b, end)
        out.append(piece + chunk[cur - pos :])
        pos = end
    return out


def run_pty(cmd: str, cwd: Path, env: dict, cols: int, rows: int, timeout: float) -> tuple[list[list], int]:
    import pty
    import struct
    import fcntl
    import termios

    pid, fd = pty.fork()
    if pid == 0:  # child
        os.chdir(cwd)
        os.execvpe("/bin/sh", ["/bin/sh", "-c", cmd], env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    events, start, buf = [], time.monotonic(), b""
    while True:
        if time.monotonic() - start > timeout:
            os.kill(pid, 9)
            events.append([round(time.monotonic() - start, 3), "\r\n[stopped after timeout]\r\n"])
            break
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                chunk = os.read(fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
            try:
                text = buf.decode()
            except UnicodeDecodeError:
                continue  # wait for the rest of a multi-byte character
            cut = re.search(r"\x1b(\[[0-9;?]*)?$|\x1b\][^\x07]*$", text)  # a color code cut in half: wait for the rest
            buf = text[cut.start():].encode() if cut else b""
            if cut:
                text = text[: cut.start()]
            if text:
                events.append([round(time.monotonic() - start, 3), text])
    if buf:
        events.append([round(time.monotonic() - start, 3), buf.decode(errors="replace")])
    _, status = os.waitpid(pid, 0)
    return events, os.waitstatus_to_exitcode(status)


def run_plain(cmd: str, cwd: Path, env: dict, timeout: float) -> tuple[list[list], int]:
    """No pty (Windows): one chunk, timing approximate."""
    start = time.monotonic()
    p = subprocess.run(cmd, shell=True, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    return [[round(time.monotonic() - start, 3), (p.stdout + p.stderr).replace("\n", "\r\n")]], p.returncode


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    raw = "--no-redact" in sys.argv
    spec_path = Path(next(a for a in sys.argv[1:] if not a.startswith("--"))).resolve()
    try:
        user = getpass.getuser()
    except (KeyError, OSError):
        user = ""
    spec = json.loads(spec_path.read_text())
    base = spec_path.parent
    cwd = (base / spec.get("cwd", ".")).resolve()
    project = [Path.cwd().resolve(), base.resolve()]
    if not inside(cwd, project + [Path(tempfile.gettempdir()).resolve()]):
        sys.exit(f"refused: cwd {cwd} is outside the project and the session folder. Use a folder inside the project or a sandbox copy.")
    cols, rows = spec.get("cols", 96), spec.get("rows", 26)
    env = {**safe_env(os.environ), "TERM": "xterm-256color", "COLUMNS": str(cols), "LINES": str(rows), "FORCE_COLOR": "1", **spec.get("env", {})}
    if spec.get("path"):  # folders to put first on PATH, relative to session.json (e.g. a sandbox bin/ with shims)
        for d in spec["path"]:
            if not inside(base / d, project):
                sys.exit(f"refused: path entry {d!r} is outside the project and the session folder.")
        env["PATH"] = os.pathsep.join([str((base / d).resolve()) for d in spec["path"]] + [env.get("PATH", "")])
    rec = {"cols": cols, "rows": rows, "steps": []}
    for step in spec["steps"]:
        cmd = step["cmd"]
        if RISKY.search(cmd) and not step.get("checked"):
            print(f"refused: `{cmd if raw else redact([cmd], user, str(Path.home()))[0]}` looks destructive or outward-facing. Ask the user; if they agree, add \"checked\": true.")
            continue
        try:
            if os.name == "posix":
                events, code = run_pty(cmd, cwd, env, cols, rows, step.get("timeout", 30))
            else:
                events, code = run_plain(cmd, cwd, env, step.get("timeout", 30))
        except FileNotFoundError as e:
            print(f"failed: `{cmd if raw else redact([cmd], user, str(Path.home()))[0]}`: {e}")
            continue
        if not raw:
            home = str(Path.home())
            cmd = redact([cmd], user, home)[0]
            events = [[t, c] for (t, _), c in zip(events, redact([c for _, c in events], user, home))]
        hits = scan((cmd + "\n" + "".join(t for _, t in events)).replace("<REDACTED>", ""), step.get("allow", []))
        if hits:
            print(f"dropped: `{shlex.split(cmd)[0]} ...` printed something that looks like {', '.join(hits)}. Use sample data, or add \"allow\" once the user confirms it is fake.")
            continue
        rec["steps"].append({"cmd": cmd, "exit": code, "events": events, "duration": events[-1][0] if events else 0})
        print(f"recorded `{cmd}`: exit {code}, {len(events)} chunks, {rec['steps'][-1]['duration']:.2f} s")
    out = (base / spec.get("out", spec_path.stem + ".rec.json")).resolve()
    if not inside(out, project):
        sys.exit(f"refused: out {out} is outside the project and the session folder. Nothing written.")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rec, ensure_ascii=False))
    # Same data as a script, since pages opened over file:// cannot fetch JSON: window.REC["<name>"].
    name = out.name.split(".")[0]
    out.with_name(name + ".rec.js").write_text(f"(window.REC = window.REC || {{}})[{json.dumps(name)}] = {json.dumps(rec, ensure_ascii=False)};\n")
    print(f"wrote {os.path.relpath(out, base)} and {name}.rec.js ({len(rec['steps'])} of {len(spec['steps'])} steps)")


if __name__ == "__main__":
    main()
