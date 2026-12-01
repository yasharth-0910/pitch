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
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import wave
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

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

    def test_split_prefers_pauses_that_fit_the_script(self):
        # A fast voice (Gemini) pauses longer at a comma inside a line than between lines. The old rule (the n-1
        # longest pauses) cut at the commas; the cut must follow the script's syllables instead.
        texts = ["Click any value, and the page opens.", "It says Not found, then you search.", "Free and open source."]
        sys.path.insert(0, str(SCRIPTS))
        from captions import syllables
        per = 0.19  # seconds per syllable
        pcm, want = silence(0.3), []
        for i, text in enumerate(texts):
            parts = text.split(", ")
            for k, part in enumerate(parts):
                pcm += tone(per * sum(syllables(w) for w in part.split()))
                if k < len(parts) - 1:
                    pcm += silence(0.55)  # comma pause, the longest in the take
            want.append(per * sum(syllables(w) for w in text.split()) + 0.55 * (len(parts) - 1))
            pcm += silence(0.3)  # between lines (and the tail): shorter than the commas
        take = self.tmp / "take.wav"
        take.write_bytes(to_wav(pcm.tobytes()))
        s = self.script()
        s.write_text(json.dumps({"voice": "", "end": 20, "lines": [{"t": 5 * i, "text": t} for i, t in enumerate(texts)]}))
        r = self.run_voice("split", str(s), str(take))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for i, w in enumerate(want):
            self.assertAlmostEqual(wav_len(s.with_name("short-vo") / f"{i:02d}.wav"), w, delta=0.12, msg=f"line {i}")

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

    def test_captions_from_voice_word_times(self):
        s = self.script()
        self.run_voice("speak", str(s), "--provider", "voicestudio")
        meta = json.loads((s.with_name("short-vo") / "meta.json").read_text())
        self.assertEqual([w[0] for w in meta["words"]["1"]], LINES[1].split())
        r = subprocess.run([sys.executable, str(SCRIPTS / "captions.py"), str(s)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads(s.with_name("short-words.json").read_text())
        self.assertEqual({ln["mode"] for ln in d["lines"]}, {"voice"})
        line = d["lines"][2]
        self.assertAlmostEqual(line["t0"], 10.3, delta=0.15)  # the line starts at t=10.3 in the script
        ts = [w["t0"] for w in line["words"]]
        self.assertEqual(ts, sorted(ts))
        self.assertTrue((s.with_name("short-words.js")).read_text().startswith("window.WORDS = "))

    def test_captions_fallbacks_without_voice(self):
        s = self.script()  # no clips at all
        r = subprocess.run([sys.executable, str(SCRIPTS / "captions.py"), str(s)], capture_output=True, text=True)
        d = json.loads(s.with_name("short-words.json").read_text())
        self.assertEqual({ln["mode"] for ln in d["lines"]}, {"even"}, r.stdout)
        for ln, src in zip(d["lines"], json.loads(s.read_text())["lines"]):
            self.assertAlmostEqual(ln["t0"], src["t"], delta=0.01)
        subprocess.run([sys.executable, str(SCRIPTS / "captions.py"), str(s), "--bpm", "120", "--per", "half"], capture_output=True, text=True)
        d = json.loads(s.with_name("short-words.json").read_text())
        self.assertEqual({ln["mode"] for ln in d["lines"]}, {"beat"})
        starts = [w["t0"] for w in d["lines"][0]["words"]]
        self.assertTrue(all(abs((b - a) - 0.25) < 1e-6 for a, b in zip(starts, starts[1:])))  # half beats at 120 BPM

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

    def test_sfx_set_is_small_and_indexed(self):
        d = SK / "assets" / "sfx"
        idx = json.loads((d / "index.json").read_text())
        files = sorted(p.stem for p in d.glob("*.ogg"))
        self.assertEqual(sorted(idx), files)
        self.assertLess(sum(p.stat().st_size for p in d.iterdir()), 1_500_000)
        self.assertTrue(all("CC0" in v["source"] for v in idx.values()))

    def test_captions_block_renders_by_time(self):
        js = (SK / "blocks" / "captions.js").read_text()
        words = {"lines": [{"t0": 1.0, "t1": 2.2, "words": [{"w": "Ship", "t0": 1.0, "t1": 1.3}, {"w": "it", "t0": 1.4, "t1": 1.6}, {"w": "today.", "t0": 1.7, "t1": 2.2}]}]}
        code = (
            "const vm=require('vm');const ctx={window:{}};vm.createContext(ctx);"
            f"vm.runInContext({json.dumps(js)},ctx);"
            "const el={style:{},dataset:{},innerHTML:'',prepend(){},querySelector(){return null}};"
            f"const c=ctx.window.Captions.mount(el,{json.dumps(words)},{{style:'karaoke'}});"
            "const out=[];for(const t of [0.2,1.45,3.5]){c.render(t);out.push(el.innerHTML);}console.log(JSON.stringify(out));"
        )
        r = subprocess.run(["node", "-e", code], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        before, during, after = json.loads(r.stdout)
        self.assertEqual(before, "")                       # nothing before the line
        self.assertIn('class="cw on"', during)              # "it" is the spoken word at 1.45 s
        self.assertIn(">it<", during.split('class="cw on"')[1][:60])
        self.assertIn('class="cw past"', during)            # "Ship" already spoken
        self.assertEqual(after, "")                         # gone after the line

    @unittest.skipUnless(shutil.which("uv"), "uv not installed")
    def test_compose_genres(self):
        out = Path(tempfile.mkdtemp(prefix="pitch-test-"))
        for genre in ("house", "calm"):
            r = subprocess.run(["uv", "run", "--no-project", "--with", "numpy", "python", str(SCRIPTS / "compose.py"), "--genre", genre,
                                "--seconds", "8", "--drop-at", "3", "--seed", "5", "--out", str(out / f"{genre}.wav")],
                               capture_output=True, text=True, timeout=300)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            cues = json.loads((out / f"{genre}.cues.json").read_text())
            self.assertGreaterEqual(cues["drop"], 3.0)
            self.assertAlmostEqual(cues["drop"] / cues["bar"], round(cues["drop"] / cues["bar"]), places=3)  # on a bar line
            self.assertAlmostEqual(wav_len(out / f"{genre}.wav"), 8.0, delta=0.01)
            err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out / f"{genre}.wav"), "-af", "volumedetect", "-f", "null", "-"],
                                 capture_output=True, text=True).stderr
            self.assertLess(float(re.search(r"max_volume: (-?[\d.]+)", err).group(1)), -0.5)
            self.assertGreater(float(re.search(r"mean_volume: (-?[\d.]+)", err).group(1)), -30)
        a = (out / "house.wav").read_bytes()
        subprocess.run(["uv", "run", "--no-project", "--with", "numpy", "python", str(SCRIPTS / "compose.py"), "--genre", "house",
                        "--seconds", "8", "--drop-at", "3", "--seed", "5", "--out", str(out / "again.wav")], capture_output=True, timeout=300)
        self.assertEqual(a, (out / "again.wav").read_bytes())  # same seed, same piece

    @unittest.skipUnless(shutil.which("uv"), "uv not installed")
    def test_compose_hype_warm_lead_and_second_half(self):
        # The hype lead is low-passed (no piercing bell), and the main section's second half is a real variation:
        # bars two apart in the same half have nearly the same low-mid rhythm, bars across the halves do not.
        probe = f"""
import sys; sys.path.insert(0, {str(SCRIPTS)!r})
import numpy as np, compose as c
rng = np.random.default_rng(1)
def hi(x):
    s = np.abs(np.fft.rfft(x)) ** 2; f = np.fft.rfftfreq(len(x), 1 / c.SR); return s[f > 3000].sum() / s.sum()
assert hi(c.warm(rng, c.hz(57), 0.5)) < hi(c.bell(rng, c.hz(57), 0.5)) / 100
audio, cues = c.compose("hype", 18, 3.43, None, "A", None, 8)
bar, sx = cues["bar"], int(cues["bar"] / 16 * c.SR)
band = c.fir(c.fir(audio.mean(axis=1), 1500), 150, high=True)
def env(b):
    seg = band[int(b * bar * c.SR): int(b * bar * c.SR) + 16 * sx]; return np.sqrt((seg.reshape(16, sx) ** 2).mean(1))
r = lambda a, b: float(np.corrcoef(env(a), env(b))[0, 1])
same, cross = [r(2, 4), r(3, 5)], [r(2, 6), r(3, 7), r(4, 8)]  # drop on bar 2, second half from bar 6
assert min(same) > 0.7 and max(cross) < 0.6, (same, cross)
print("ok")
"""
        p = subprocess.run(["uv", "run", "--no-project", "--with", "numpy", "python", "-c", probe], capture_output=True, text=True, timeout=300)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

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


class HardeningTests(Base):
    """Findings from the skills.sh security audit: lookalike hosts, PowerShell injection, env secrets, path escapes."""

    def voice_mod(self):
        sys.path.insert(0, str(SCRIPTS))
        import voice
        return voice

    def test_voicestudio_rejects_lookalike_hosts(self):
        v = self.voice_mod()
        for bad in ("http://localhost.evil.com", "http://127.0.0.1.evil.com:3900", "http://localhost@evil.com", "http://127.0.0.1:x@evil.com",
                    "http://evil.com#@localhost", "ftp://localhost", "http://[::2]/", "localhost:3900"):
            self.assertFalse(v.is_local_url(bad), bad)
        for good in ("http://localhost:3900/elevenlabs", "https://127.0.0.1", "http://[::1]:3900"):
            self.assertTrue(v.is_local_url(good), good)
        with mock.patch.dict(os.environ, {"VOICESTUDIO_URL": "http://localhost.evil.com", "VOICESTUDIO_API_KEY": "k-not-real"}), \
                mock.patch.object(v, "http") as sent:
            vs = v.VoiceStudio()
            self.assertEqual(vs.headers, {})  # the key is never attached to a lookalike host
            self.assertIn("not local", vs.available())
            sent.assert_not_called()  # and nothing is even requested from it
        with mock.patch.dict(os.environ, {"VOICESTUDIO_URL": "http://127.0.0.1:3900", "VOICESTUDIO_API_KEY": "k-not-real"}):
            self.assertEqual(v.VoiceStudio().headers, {"xi-api-key": "k-not-real"})

    def test_powershell_gets_voice_and_path_only_through_env(self):
        v = self.voice_mod()
        evil_voice, evil_text = "Zira'); Remove-Item -Recurse C:\\x; ('", "hi $(calc) `\"; calc"
        dst = Path(tempfile.mkdtemp(prefix="pitch-test-")) / "it's $(calc).aiff"
        seen = {}

        def fake_run(argv, **kw):
            seen.update(argv=argv, **kw)
            dst.with_suffix(".wav").write_bytes(b"")  # _say renames it afterwards
            return subprocess.CompletedProcess(argv, 0)

        with mock.patch.object(v.platform, "system", return_value="Windows"), mock.patch.object(v.subprocess, "run", fake_run):
            v.OSVoice()._say(evil_text, evil_voice, dst)
        self.assertIsInstance(seen["argv"], list)
        self.assertFalse(seen.get("shell"))
        script = seen["argv"][-1]
        for secret in (evil_voice, evil_text, str(dst), dst.name, "Remove-Item"):
            self.assertNotIn(secret, script)  # never interpolated into the command
        self.assertEqual(seen["input"], evil_text)
        self.assertEqual(seen["env"]["PITCH_VOICE"], evil_voice)
        self.assertEqual(seen["env"]["PITCH_OUT"], str(dst.with_suffix(".wav")))

    def run_term(self, spec: dict, **env) -> subprocess.CompletedProcess:
        p = self.tmp / "session.json"
        p.write_text(json.dumps(spec))
        return subprocess.run([sys.executable, str(SCRIPTS / "term.py"), str(p)], check=False, capture_output=True, text=True, env={**os.environ, **env})

    def test_term_strips_secrets_from_recorded_env(self):
        sys.path.insert(0, str(SCRIPTS))
        import term
        env = {"PATH": "/bin", "HOME": "/h", "TERM": "xterm", "LANG": "C", "VIRTUAL_ENV": "/v", "PYTHONPATH": "/p", "MY_API_KEY": "1", "GH_TOKEN": "2",
               "DB_PASSWORD": "3", "SSH_AUTH_SOCK": "4", "AWS_REGION": "5", "GITHUB_ACTOR": "6", "GEMINI_MODEL": "7", "ELEVENLABS_X": "8",
               "openai_org": "9", "ANTHROPIC_BASE_URL": "10", "aws_profile": "11", "CLIENT_SECRET": "12", "TLS_CREDENTIALS": "13"}
        self.assertEqual(set(term.safe_env(env)), {"PATH", "HOME", "TERM", "LANG", "VIRTUAL_ENV", "PYTHONPATH"})
        r = self.run_term({"steps": [{"cmd": "printf '<%s|%s|%s>' \"$PITCH_PLAIN\" \"$OPENAI_API_KEY\" \"$MY_SECRET_THING\""}], "out": "rec/e.rec.json"},
                          PITCH_PLAIN="kept", OPENAI_API_KEY="not-a-real-key", MY_SECRET_THING="nope")
        out = "".join(t for _, t in json.loads((self.tmp / "rec" / "e.rec.json").read_text())["steps"][0]["events"])
        self.assertIn("<kept||>", out, r.stdout + r.stderr)

    def test_term_refuses_paths_that_escape(self):
        step = [{"cmd": "echo hi"}]
        outside = Path(tempfile.mkdtemp(prefix="pitch-outside-"))
        (self.tmp / "link").symlink_to(outside)
        (self.tmp / "etc-link").symlink_to("/etc")  # temp folders are allowed as a cwd, so this one has to leave them
        for name, spec in {"dotdot cwd": {"cwd": "../../../..", "steps": step}, "absolute cwd": {"cwd": "/etc", "steps": step},
                           "symlinked cwd": {"cwd": "etc-link", "steps": step},
                           "dotdot out": {"steps": step, "out": "../../../../escaped.rec.json"},
                           "symlinked out": {"steps": step, "out": "link/escaped.rec.json"},
                           "dotdot path": {"path": ["../../../../usr/bin"], "steps": step}}.items():
            r = self.run_term(spec)
            self.assertNotEqual(r.returncode, 0, name)
            self.assertIn("refused", r.stdout + r.stderr, name)
        self.assertEqual(list(outside.iterdir()), [])
        self.assertFalse((self.tmp / "session.rec.json").exists())
        self.assertEqual(self.run_term({"steps": step, "out": "ok/s.rec.json"}).returncode, 0)  # inside the session folder still works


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

    def test_render_mixes_sound_effects(self):
        gsap = SK / "runtime" / "node_modules" / "gsap" / "dist" / "gsap.min.js"
        (self.tmp / "gsap.min.js").write_bytes(gsap.read_bytes())
        (self.tmp / "p.html").write_text("""<!doctype html><html><body style="margin:0;background:#000"><script src="gsap.min.js"></script><script>
const tl = gsap.timeline({ paused: true }).set({}, {}, 3);
window.__render = { width: 160, height: 90, fps: 10, out: "o.mp4", sfx: [{ name: "hit-heavy", t: 1.5, gain: 1 }, { name: "missing-sound", t: 2 }] };
window.__duration = tl.duration(); window.__ready = Promise.resolve(true);
window.__seek = (t) => { tl.seek(t, false); return new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(true)))); };
</script></body></html>""")
        r = subprocess.run([self.e, str(SCRIPTS / "render.cjs"), str(self.tmp / "p.html")], capture_output=True, text=True, timeout=120)
        self.assertIn("sound effect not found: missing-sound", r.stdout, r.stdout + r.stderr)

        def peak(a: float) -> float:
            err = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(a), "-t", "0.4", "-i", str(self.tmp / "o.mp4"), "-vn", "-af", "volumedetect", "-f", "null", "-"],
                                 capture_output=True, text=True).stderr
            return float(re.search(r"max_volume: (-?[\d.]+)", err).group(1))

        self.assertLess(peak(0.5), -60)    # silence before the hit
        self.assertGreater(peak(1.5), -12)  # the hit at 1.5 s

    def test_render_music_only_never_clips(self):
        # Full-scale square wave: AAC overshoots it well above the limiter's ceiling.
        gsap = SK / "runtime" / "node_modules" / "gsap" / "dist" / "gsap.min.js"
        (self.tmp / "gsap.min.js").write_bytes(gsap.read_bytes())
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "aevalsrc=if(gt(sin(2*PI*997*t)\\,0)\\,1\\,-1):d=3:s=48000",
                        str(self.tmp / "m.wav")], check=True)
        (self.tmp / "p.html").write_text("""<!doctype html><html><body style="margin:0;background:#000"><script src="gsap.min.js"></script><script>
const tl = gsap.timeline({ paused: true }).set({}, {}, 3);
window.__render = { width: 160, height: 90, fps: 10, out: "o.mp4", music: "m.wav" };
window.__duration = tl.duration(); window.__ready = Promise.resolve(true);
window.__seek = (t) => { tl.seek(t, false); return new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(true)))); };
</script></body></html>""")
        r = subprocess.run([self.e, str(SCRIPTS / "render.cjs"), str(self.tmp / "p.html")], capture_output=True, text=True, timeout=120)
        self.assertIn("wrote", r.stdout, r.stdout + r.stderr)
        err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(self.tmp / "o.mp4"), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                             capture_output=True, text=True).stderr
        self.assertLessEqual(float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)[-1]), -1.0, r.stdout)
        frames = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0",
                                 str(self.tmp / "o.mp4")], capture_output=True, text=True).stdout
        self.assertEqual(frames.strip().strip(","), "30")  # the picture survives the audio re-encode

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
