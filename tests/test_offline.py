"""Offline tests for pitch's scripts. No network: cloud voices are faked by a local server.

Run from the repo root:  python3 -m unittest discover -s tests -v
Needs ffmpeg. The render test also needs the runtime (setup.py --install); it is skipped without it.
"""

from __future__ import annotations

import array
import base64
import io
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import wave
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SK = ROOT / "skills" / "pitch"
SCRIPTS = SK / "scripts"
RATE = 24000
LINES = ["Ever wished your README could talk?", "This one does.", "Made locally, nothing uploaded at all."]


def tone(seconds: float, freq: float = 220.0) -> array.array:
    return array.array("h", (int(9000 * math.sin(2 * math.pi * freq * i / RATE)) for i in range(int(seconds * RATE))))


def silence(seconds: float) -> array.array:
    return array.array("h", bytes(2 * int(seconds * RATE)))


def fake_take(texts: list[str], lead=0.3, gap=0.6, tail=0.3):
    """PCM of one tone per line (0.35 s per word) with silent gaps, plus ElevenLabs-style character times."""
    pcm, chars, st, en, t = silence(lead), [], [], [], lead
    joined = "\n\n".join(texts)
    for i, text in enumerate(texts):
        d = 0.35 * len(text.split())
        pcm += tone(d)
        for k, ch in enumerate(text):
            chars.append(ch)
            st.append(t + d * k / len(text))
            en.append(t + d * (k + 1) / len(text))
        t += d
        if i < len(texts) - 1:
            pcm += silence(gap)
            for ch in "\n\n":
                chars.append(ch)
                st.append(t)
                en.append(t + gap)
            t += gap
    pcm += silence(tail)
    assert "".join(chars) == joined
    return pcm.tobytes(), {"characters": chars, "character_start_times_seconds": st, "character_end_times_seconds": en}


def to_wav(pcm: bytes) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    return buf.getvalue()


def wav_len(p: Path) -> float:
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


class Fake(BaseHTTPRequestHandler):
    calls: list[str] = []
    gemini_429 = {"gemini-3.8-flash-tts"}  # first model is "used up"

    def log_message(self, *a):
        pass

    def _send(self, code: int, body: dict | None = None):
        data = json.dumps(body or {}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        Fake.calls.append("GET " + self.path)
        if self.path.endswith("/v1/voices"):
            return self._send(200, {"voices": [{"voice_id": "fakevoice01", "name": "Test Voice"}]})
        self._send(200, {"models": []})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.calls.append("POST " + self.path)
        if "with-timestamps" in self.path:  # VoiceStudio
            texts = body["text"].split("\n\n")
            pcm, al = fake_take(texts)
            return self._send(200, {"audio_base64": base64.b64encode(pcm).decode(), "alignment": al})
        model = re.search(r"/models/([^:]+):", self.path).group(1)  # Gemini
        if model in Fake.gemini_429:
            return self._send(429)
        texts = body["contents"][0]["parts"][0]["text"].split("\n\n")
        pcm, _ = fake_take(texts)
        part = {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(to_wav(pcm)).decode()}}
        return self._send(200, {"candidates": [{"content": {"parts": [part]}}]})


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Fake)
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pitch-test-"))
        self.state = self.tmp / "state"
        Fake.calls = []

    def script(self) -> Path:
        p = self.tmp / "work" / "short.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"voice": "", "end": 20, "lines": [{"t": 0.3 + 5 * i, "text": t} for i, t in enumerate(LINES)]}))
        return p

    def run_voice(self, *args, **env) -> subprocess.CompletedProcess:
        e = {**os.environ, "PITCH_STATE": str(self.state), "VOICESTUDIO_URL": f"http://127.0.0.1:{self.port}/elevenlabs",
             "PITCH_TEST_GEMINI_API": f"http://127.0.0.1:{self.port}", "GEMINI_API_KEY": "test-key-not-real",
             "PITCH_TEST_ELEVENLABS_URL": f"http://127.0.0.1:{self.port}", "ELEVENLABS_API_KEY": "test-el-key-not-real", **env}
        return subprocess.run([sys.executable, str(SCRIPTS / "voice.py"), *args], capture_output=True, text=True, env=e)


class VoiceTests(Base):
    def check_clips(self, script: Path):
        vo = script.with_name("short-vo")
        for i, text in enumerate(LINES):
            got = wav_len(vo / f"{i:02d}.wav")
            want = 0.35 * len(text.split())
            self.assertAlmostEqual(got, want, delta=0.12, msg=f"line {i}")

    def test_voicestudio_one_request_split_by_timings(self):
        s = self.script()
        r = self.run_voice("speak", str(s), "--provider", "voicestudio")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sum("with-timestamps" in c for c in Fake.calls), 1)
        self.check_clips(s)
        self.assertIn("non-commercial", r.stdout)
        r2 = self.run_voice("speak", str(s), "--provider", "voicestudio")  # cached: nothing sent
        self.assertIn("nothing sent", r2.stdout)
        self.assertEqual(sum("with-timestamps" in c for c in Fake.calls), 1)

    def test_gemini_falls_back_on_429_and_keeps_ledger(self):
        s = self.script()
        r = self.run_voice("speak", str(s), "--provider", "gemini")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        posts = [c for c in Fake.calls if c.startswith("POST")]
        self.assertEqual(len(posts), 2)  # one 429 on the first model, one success on the next
        self.check_clips(s)
        ledger = next(iter(json.loads((self.state / "usage.json").read_text()).values()))
        self.assertEqual(ledger["used"]["gemini-3.8-flash-tts"], 10)  # marked used up for today
        self.assertEqual(ledger["used"]["gemini-3.8-flash-lite-tts"], 1)
        self.assertNotIn("test-key-not-real", (self.state / "usage.json").read_text())
        self.assertEqual(json.loads((s.with_name("short-vo") / "meta.json").read_text())["model"], "gemini-3.8-flash-lite-tts")

    def test_gemini_refuses_without_budget(self):
        s = self.script()
        self.run_voice("note", "gemini-3.8-flash-tts", "10")
        for m in ("gemini-3.8-flash-lite-tts", "gemini-3.1-flash-tts", "gemini-2.5-flash-preview-tts"):
            self.run_voice("note", m, "10")
        r = self.run_voice("speak", str(s), "--provider", "gemini")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no budget left", r.stdout + r.stderr)
        self.assertFalse([c for c in Fake.calls if c.startswith("POST")])

    def test_test_api_override_only_on_localhost(self):
        code = f"import sys; sys.path.insert(0, {str(SCRIPTS)!r}); import voice; print(voice.GEMINI_API)"
        for url, want in (("http://evil.example:80", "https://generativelanguage.googleapis.com/v1beta"),
                          (f"http://127.0.0.1:{self.port}", f"http://127.0.0.1:{self.port}")):
            r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                               env={**os.environ, "PITCH_TEST_GEMINI_API": url, "PITCH_STATE": str(self.state)})
            self.assertEqual(r.stdout.strip(), want)  # resolved only, nothing sent

    def test_elevenlabs_needs_yes_then_one_request(self):
        s = self.script()
        r = self.run_voice("speak", str(s), "--provider", "elevenlabs")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("paid per character", r.stdout + r.stderr)
        self.assertFalse([c for c in Fake.calls if c.startswith("POST")])  # nothing sent without --yes
        r = self.run_voice("speak", str(s), "--provider", "elevenlabs", "--yes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        posts = [c for c in Fake.calls if c.startswith("POST")]
        self.assertEqual(len(posts), 1)
        self.assertIn("/v1/text-to-speech/fakevoice01/with-timestamps", posts[0])  # first voice on the account
        self.check_clips(s)

    def test_voices_and_try(self):
        r = self.run_voice("voices", "--provider", "voicestudio")
        self.assertIn("fakevoice01", r.stdout)
        r = subprocess.run([sys.executable, str(SCRIPTS / "voice.py"), "try", "Hello there friend.", "--provider", "voicestudio", "--voice", "fakevoice01"],
                           capture_output=True, text=True, cwd=self.tmp,
                           env={**os.environ, "PITCH_STATE": str(self.state), "VOICESTUDIO_URL": f"http://127.0.0.1:{self.port}/elevenlabs"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.tmp / "demo-output" / "voice-tries" / "voicestudio-fakevoice01.wav").exists())

    def test_none_provider(self):
        r = self.run_voice("speak", str(self.script()), "--provider", "none")
        self.assertEqual(r.returncode, 0)
        self.assertIn("no voice-over", r.stdout)


class ToolTests(Base):
    def test_scan_patterns(self):
        pats = json.loads((SCRIPTS / "scan.json").read_text())["patterns"]
        hits = lambda text: {n for n, p in pats.items() if re.search(p, text)}  # noqa: E731
        fake_openai = "sk-proj-" + "a" * 30
        fake_github = "ghp_" + "b" * 36
        self.assertIn("openai_or_anthropic_key", hits(f"key: {fake_openai}"))
        self.assertIn("github_token", hits(f"token {fake_github}"))
        self.assertIn("private_key", hits("-----BEGIN RSA PRIVATE KEY-----"))
        self.assertIn("email", hits("write to jane@example.com"))
        self.assertIn("phone", hits("call +1 415 555 0134"))
        self.assertIn("password_assignment", hits('PASSWORD = "hunter2hunter2"'))
        self.assertEqual(hits("12 tasks done today, version 2.4.1, 2026-11-29"), set())

    def test_term_refuses_risky_and_drops_secrets(self):
        spec = self.tmp / "session.json"
        spec.write_text(json.dumps({"cols": 60, "rows": 10, "steps": [
            {"cmd": "printf '\\033[32mok\\033[0m\\n'"},
            {"cmd": "echo hi && rm -rf ./nothing"},
            {"cmd": "echo bob@example.org"},
        ], "out": "rec/s.rec.json"}))
        r = subprocess.run([sys.executable, str(SCRIPTS / "term.py"), str(spec)], capture_output=True, text=True)
        self.assertIn("refused", r.stdout)
        self.assertIn("dropped", r.stdout)
        self.assertNotIn("bob@example.org", r.stdout)
        rec = json.loads((self.tmp / "rec" / "s.rec.json").read_text())
        self.assertEqual(len(rec["steps"]), 1)
        self.assertIn("\x1b[32mok", "".join(t for _, t in rec["steps"][0]["events"]))
        self.assertTrue((self.tmp / "rec" / "s.rec.js").read_text().startswith("(window.REC"))

    def test_subtitles_and_mix(self):
        s = self.script()
        self.run_voice("speak", str(s), "--provider", "voicestudio")
        r = subprocess.run([sys.executable, str(SCRIPTS / "subtitles.py"), str(s)], capture_output=True, text=True)
        srt = (self.tmp / "short.srt").read_text()
        self.assertEqual(srt.count(" --> "), 3, r.stdout + r.stderr)
        self.assertIn("00:00:00,300 --> ", srt)
        video = self.tmp / "v.mp4"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x240:d=16:r=30",
                        "-f", "lavfi", "-i", "sine=f=440:d=16", "-shortest", "-c:v", "libx264", "-c:a", "aac", str(video)], check=True)
        out = self.tmp / "v-vo.mp4"
        r = subprocess.run([sys.executable, str(SCRIPTS / "mix.py"), str(video), str(s), str(out)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                                   capture_output=True, text=True).stdout)
        self.assertAlmostEqual(dur, 16, delta=0.1)
        # every line's voice-over-music gap is checked and in a sane range; the encoded file never clips
        gaps = [float(g) for g in re.findall(r"gap\s+(-?[\d.]+) dB", r.stdout)]
        self.assertEqual(len(gaps), 3, r.stdout)
        self.assertTrue(all(6 <= g <= 18 for g in gaps), r.stdout)
        peak = float(re.search(r"true peak (-?[\d.]+) dBFS", r.stdout).group(1))
        self.assertLessEqual(peak, -0.3, r.stdout)

    def test_subtitle_rows_balanced(self):
        sys.path.insert(0, str(SCRIPTS))
        import subtitles  # noqa: E402
        p = self.tmp / "work" / "x.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"end": 10, "lines": [{"t": 0, "text": "Every answer links to the exact sentence it came from, so check it."}]}))
        rows = [r for _, _, text in subtitles.cues(p) for r in text.split("\n")]
        self.assertGreater(min(len(r.split()) for r in rows), 1, rows)

    def test_terminal_split_escape_codes(self):
        js = (SK / "blocks" / "terminal.js").read_text()
        rec = {"cols": 40, "rows": 5, "steps": [{"cmd": "x", "events": [[0.1, "a \x1b[3"], [0.2, "1mred\x1b["], [0.3, "0m b"]]}]}
        code = (
            "const vm=require('vm');const ctx={window:{},gsap:{}};vm.createContext(ctx);"
            f"vm.runInContext({json.dumps(js)},ctx);"
            "const el={style:{},innerHTML:''};"
            f"const t=ctx.window.Terminal.mount(el,{json.dumps(rec)},{{instant:true}});t.render(99);console.log(el.innerHTML);"
        )
        r = subprocess.run(["node", "-e", code], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("red", r.stdout)
        self.assertNotIn("1m", r.stdout)
        self.assertNotIn("[0m", r.stdout)
        self.assertIn("color:", r.stdout)  # the split code still colored the text


def electron() -> str | None:
    e = subprocess.run([sys.executable, str(SCRIPTS / "setup.py"), "--electron"], capture_output=True, text=True)
    return e.stdout.strip() if e.returncode == 0 else None


class BrowserTests(unittest.TestCase):
    def setUp(self):
        self.e = electron()
        if not self.e:
            self.skipTest("runtime not installed (setup.py --install)")
        self.tmp = Path(tempfile.mkdtemp(prefix="pitch-test-"))

    def test_render_late_poster_and_frames(self):
        # A box fades in (0 to 0.5 s) and out (2.5 to 3 s); the poster is at 3 s, when it is gone.
        # Checks frame 0 is the poster and the other frames are untouched by it. (The 2048 test run hit a
        # wrong render after the old poster-first backward seek; its exact scene could not be rebuilt, so this
        # guards the behaviour, and render.cjs now only seeks forward and takes the poster from a fresh page.)
        gsap = SK / "runtime" / "node_modules" / "gsap" / "dist" / "gsap.min.js"
        (self.tmp / "gsap.min.js").write_bytes(gsap.read_bytes())
        (self.tmp / "p.html").write_text("""<!doctype html><html><body style="margin:0;background:#000">
<div id="box" style="position:absolute;left:30%;top:30%;width:40%;height:40%;background:#fff;opacity:0"></div>
<script src="gsap.min.js"></script><script>
const tl = gsap.timeline({ paused: true });
tl.fromTo("#box", { opacity: 0 }, { opacity: 1, duration: 0.5 }, 0).to("#box", { opacity: 0, duration: 0.5 }, 2.5).set({}, {}, 4);
window.__render = { width: 320, height: 180, fps: 10, out: "o.mp4", poster: 3.0 };
window.__duration = tl.duration(); window.__ready = Promise.resolve(true);
window.__seek = (t) => { tl.seek(t, false); return new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(true)))); };
</script></body></html>""")
        r = subprocess.run([self.e, str(SCRIPTS / "render.cjs"), str(self.tmp / "p.html")], capture_output=True, text=True, timeout=180)
        self.assertIn("wrote", r.stdout, r.stdout + r.stderr)

        def center(frame: int) -> int:
            raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(self.tmp / "o.mp4"), "-vf", f"select=eq(n\\,{frame}),crop=2:2",
                                  "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
            return raw[0] if raw else -1

        self.assertLess(center(0), 40)      # frame 0 is the poster (box gone)
        self.assertGreater(center(10), 200)  # at 1 s the box is fully visible
        self.assertLess(center(35), 40)      # at 3.5 s it is gone again

    def test_capture_fresh_session_and_read(self):
        (self.tmp / "s.html").write_text("""<h1 id="n"></h1><script>const k="v";localStorage.setItem(k,String(Number(localStorage.getItem(k)||0)+1));
document.getElementById("n").textContent="visit "+localStorage.getItem(k);</script>""")
        (self.tmp / "shots.json").write_text(json.dumps({"width": 400, "height": 200, "shots": [
            {"url": "s.html", "out": "a.png", "read": {"v": "document.getElementById('n').textContent"}},
            {"url": "s.html", "out": "b.png", "read": {"v": "document.getElementById('n').textContent"}}]}))
        subprocess.run([self.e, str(SCRIPTS / "capture.cjs"), str(self.tmp / "shots.json")], capture_output=True, text=True, timeout=120)
        got = json.loads((self.tmp / "captures.json").read_text())
        self.assertEqual(got["a.png"]["v"], "visit 1")
        self.assertEqual(got["b.png"]["v"], "visit 1")  # no storage carried over between shots


class RenderTest(unittest.TestCase):
    def test_render_two_seconds(self):
        e = subprocess.run([sys.executable, str(SCRIPTS / "setup.py"), "--electron"], capture_output=True, text=True)
        if e.returncode != 0:
            self.skipTest("runtime not installed (setup.py --install)")
        r = subprocess.run([sys.executable, str(SCRIPTS / "setup.py"), "--test"], capture_output=True, text=True, timeout=300)
        self.assertRegex(r.stdout, r"test render: .*\(60 frames, expected 60\)", r.stdout[-2000:] + r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
