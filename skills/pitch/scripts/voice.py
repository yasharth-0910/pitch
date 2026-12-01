"""Voice-over for pitch videos. Python standard library only.

Providers (pick with --provider, or setup.py --voice NAME; "auto" tries them in order; "none" turns voice off):
  voicestudio  local VoiceStudio app (ElevenLabs-compatible API, default http://127.0.0.1:3900/elevenlabs).
               Free, fully local, exact character timings. Its default OmniVoice model is
               non-commercial (CC-BY-NC): pick a commercial engine in its Model Manager for commercial videos.
  gemini       Gemini TTS, free tier: 3 requests/min and 10/day per model, reset at midnight Pacific.
               Only the narration text is sent. Ledger, pacing and model fallback keep it inside the budget.
  os           the system voice (macOS `say`, Windows SAPI, Linux espeak-ng). Free, local, basic.
  elevenlabs   ElevenLabs (paid, per character; ELEVENLABS_API_KEY). Only the narration text is sent. Never chosen
               by "auto"; prints the character count and sends nothing without --yes.

Commands:
  status                        providers available, Gemini budget left today; sends nothing
  voices [--provider P]         list the voices a provider offers (VoiceStudio, ElevenLabs: one list request)
  try "<text>" [--provider P] [--voice V] [--yes]
                                voice one sample line into demo-output/voice-tries/ to compare voices
                                (Gemini: 1 request from the daily budget; ElevenLabs: paid, needs --yes)
  speak <script.json>           voice every line that changed (whole script in as few requests as possible)
  redo <script.json> <n>        voice line n again
  split <script.json> <take>    offline: cut an existing whole-script take into lines at the pauses
  note <model> <n>              record Gemini requests made elsewhere today
  models                        one Gemini models.list request; drops model ids this key doesn't offer

script.json: {"voice": "Fola", "end": 21.96, "lines": [{"t": 0.3, "text": "..."}, ...]}
  "voice" is a voice name for the chosen provider (empty = the provider's default).
Clips land next to it in <script stem>-vo/: NN.wav per line, meta.json. When the provider returns timing
(VoiceStudio, ElevenLabs), meta.json also holds each word's start and end inside its clip, for synced captions
(captions.py; providers without timing get estimated word times there).
Keys (GEMINI_API_KEY, ELEVENLABS_API_KEY, VOICESTUDIO_API_KEY) come from the environment or the skill's .env.
They are never printed or written anywhere; the ledger keeps a hash.
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import io
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from captions import syllables  # same folder, standard library only

SKILL = Path(__file__).resolve().parents[1]
CONFIG = json.loads((SKILL / "config.json").read_text())
STATE = Path(os.environ.get("PITCH_STATE", SKILL / "state"))
PACIFIC = ZoneInfo("America/Los_Angeles")
GEMINI_API = "https://generativelanguage.googleapis.com/v1beta"
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def is_local_url(url: str) -> bool:
    """True only for http(s) on the loopback host itself. Parsed, never a string prefix check:
    "http://localhost.evil.com" and "http://127.0.0.1:x@evil.com" both start like a local URL and are not."""
    try:
        u = urllib.parse.urlparse(url)
        return u.scheme in ("http", "https") and u.hostname in LOCAL_HOSTS
    except ValueError:
        return False


# Tests only: a fake local Gemini. Accepted only on the loopback host, so it can never send a key elsewhere.
_test_api = os.environ.get("PITCH_TEST_GEMINI_API", "")
if is_local_url(_test_api):
    GEMINI_API = _test_api
GEMINI_MODELS = [(m["id"], m["rpm"], m["rpd"]) for m in CONFIG["voice"]["gemini"]["models"]]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the API key header to whatever host it points at: never follow one."""

    def redirect_request(self, *args, **kwargs):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


class Unavailable(Exception):
    """The provider can't be used right now (not running, no key, no budget)."""


# ---------- settings, keys ----------


def settings() -> dict:
    p = STATE / "settings.json"
    return json.loads(p.read_text()) if p.exists() else {}


def env_key(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    env = SKILL / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            k, _, v = line.strip().removeprefix("export ").partition("=")
            if k.strip().upper() == name and v.strip():
                return v.strip().strip("\"'")
    return None


def http(method: str, url: str, headers: dict, body: dict | None = None, timeout: int = 180):
    """Returns (status, parsed JSON or raw bytes). Never raises on HTTP errors; never echoes bodies of errors."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **headers})
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            raw = r.read()
            ctype = r.headers.get("Content-Type", "")
            return r.status, (json.loads(raw) if "json" in ctype else raw)
    except urllib.error.HTTPError as e:
        return e.code, None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        return 0, str(getattr(e, "reason", e))


# ---------- audio helpers ----------


def wav_len(path: Path) -> float:
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def pcm_to_wav(pcm: bytes, rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def to_wav(src: Path, dst: Path) -> None:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-ac", "1", "-ar", "24000", str(dst)], check=True)


def silences(path: Path, noise: str = "-38dB", dur: float = 0.18) -> list[tuple[float, float]]:
    err = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af", f"silencedetect=n={noise}:d={dur}", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    return list(zip(starts, ends + [wav_len(path)] * (len(starts) - len(ends))))


def cut(src: Path, a: float, b: float, dst: Path) -> None:
    """Clip [a, b] of src into dst with tiny fades. atrim + asetpts so the fades use the clip's own clock."""
    a, b = max(0.0, a - 0.03), b + 0.03
    d = b - a
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-af",
         f"atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.02,afade=t=out:st={max(d - 0.05, 0):.3f}:d=0.05",
         "-ac", "1", "-ar", "24000", str(dst)],
        check=True,
    )


def trim_edges(src: Path, dst: Path) -> None:
    sil = silences(src)
    total = wav_len(src)
    a = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
    b = sil[-1][0] if sil and sil[-1][1] > total - 0.05 else total
    cut(src, a, b, dst)


def pauses(path: Path) -> list[tuple[float, float]]:
    """Short pauses too (a fast voice like Gemini barely stops between lines), with fragments under 0.1 s apart merged."""
    out: list[tuple[float, float]] = []
    for a, b in silences(path, "-32dB", 0.07):
        if out and a - out[-1][1] < 0.1:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


def pick_cuts(gaps: list[tuple[float, float]], lead: float, tail: float, syl: list[int], bonus: float = 0.2) -> list[tuple[float, float]]:
    """Choose len(syl)-1 of the gaps, in order, so every line is spoken at close to the take's average rate
    (seconds per syllable), with a small bonus for longer pauses. Picking the longest pauses alone fails when the
    voice pauses as long at a comma inside a line as between lines; a running estimate drifts on numbers.
    Dynamic programming over (line, gap): about lines x gaps^2 steps, instant for a script."""
    n, r0 = len(syl), (tail - lead) / sum(syl)

    def cost(a: float, b: float, i: int) -> float:
        return math.log(max(b - a, 0.05) / (syl[i] * r0)) ** 2

    def gain(g: tuple[float, float]) -> float:
        return bonus * min(g[1] - g[0], 0.8)

    best = [{j: (cost(lead, g[0], 0) - gain(g), -1) for j, g in enumerate(gaps)}]  # line k ends at gap j: (cost, previous gap)
    for k in range(1, n - 1):
        row = {}
        for j, g in enumerate(gaps):
            opts = [(c + cost(gaps[p][1], g[0], k) - gain(g), p) for p, (c, _) in best[-1].items() if gaps[p][1] < g[0]]
            if opts:
                row[j] = min(opts)
        best.append(row)
    j = min(best[-1], key=lambda j: best[-1][j][0] + cost(gaps[j][1], tail, n - 1))
    picks = []
    for k in range(n - 2, -1, -1):
        picks.append(gaps[j])
        j = best[k][j][1]
    return picks[::-1]


def split_by_pauses(take: Path, texts: list[str], out: Path, first: int = 0) -> list[str]:
    """Cut a take of len(texts) lines at the pauses that fit the script into out/NN.wav (NN from `first`)."""
    total, n = wav_len(take), len(texts)
    sil = pauses(take)
    lead = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
    tail = sil[-1][0] if sil and sil[-1][1] > total - 0.05 else total
    inner = [g for g in sil if g[0] > lead + 0.05 and g[1] < tail - 0.05]
    if len(inner) < n - 1:
        return [f"found {len(inner)} pauses, need {n - 1}: voice these lines one by one (redo)"]
    syl = [max(1, sum(syllables(w) for w in t.split())) for t in texts]
    gaps = pick_cuts(inner, lead, tail, syl) if n > 1 else []
    bounds = [lead] + [x for g in gaps for x in g] + [tail]
    return [w for i, t in enumerate(texts) if (w := _cut_check(take, bounds[2 * i], bounds[2 * i + 1], t, out / f"{first + i:02d}.wav"))]


WORDS: dict[int, list] = {}  # line index -> [[word, start, end], ...] in seconds from the clip's start


def split_by_alignment(take: Path, texts: list[str], joined: str, al: dict, out: Path, first: int = 0) -> list[str]:
    """Cut using per-character times (ElevenLabs-style alignment), and keep each word's time in WORDS.
    Falls back to pauses (no word times) if the alignment doesn't match the text."""
    chars, st, en = al.get("characters", []), al.get("character_start_times_seconds", []), al.get("character_end_times_seconds", [])
    if "".join(chars) != joined or len(st) != len(chars):
        return split_by_pauses(take, texts, out, first)
    warns, pos = [], 0
    for i, t in enumerate(texts):
        s = joined.index(t, pos)
        e = s + len(t) - 1
        pos = e + 1
        if w := _cut_check(take, st[s], en[e], t, out / f"{first + i:02d}.wav"):
            warns.append(w)
        zero = max(0.0, st[s] - 0.03)  # cut() starts each clip 30 ms before the line
        WORDS[first + i] = [[m.group(0), round(st[s + m.start()] - zero, 3), round(en[s + m.end() - 1] - zero, 3)]
                            for m in re.finditer(r"\S+", t)]
    return warns


def _cut_check(take: Path, a: float, b: float, text: str, dst: Path) -> str:
    cut(take, a, b, dst)
    words = len(text.split())
    wps = words / max(b - a, 0.01)
    return "" if 1.0 <= wps <= 4.5 else f"{dst.stem}: {b - a:.2f} s for {words} words, listen to it"


def chunks(texts: list[str], limit: int) -> list[list[int]]:
    """Group line indexes so each group's joined text stays under `limit` characters."""
    groups, cur, size = [], [], 0
    for i, t in enumerate(texts):
        if cur and size + len(t) + 2 > limit:
            groups.append(cur)
            cur, size = [], 0
        cur.append(i)
        size += len(t) + 2
    return groups + ([cur] if cur else [])


# ---------- provider: VoiceStudio (local) ----------


class VoiceStudio:
    name = "voicestudio"
    budgeted = False
    paid = False

    def __init__(self) -> None:
        self.base = os.environ.get("VOICESTUDIO_URL", CONFIG["voice"]["voicestudio"]["url"]).rstrip("/")
        key = env_key("VOICESTUDIO_API_KEY")
        # The key is only ever attached to a loopback URL.
        self.headers = {"xi-api-key": key} if key and is_local_url(self.base) else {}
        self.limit = CONFIG["voice"]["voicestudio"]["max_chars"]

    def available(self) -> str | None:
        if not is_local_url(self.base):
            return "not local (VoiceStudio must be on localhost, 127.0.0.1 or ::1)"
        status, _ = http("GET", f"{self.base}/v1/models", self.headers, timeout=3)
        return None if status == 200 else "not running (start the VoiceStudio app)"

    def requests_needed(self, texts: list[str]) -> int:
        return len(chunks(texts, self.limit))

    def body(self, text: str) -> dict:
        return {"text": text}

    def voice_id(self, voice: str) -> str:
        return voice or CONFIG["voice"]["voicestudio"]["voice"]

    def voices(self) -> list[tuple[str, str]]:
        status, res = http("GET", f"{self.base}/v1/voices", self.headers, timeout=30)
        if status != 200 or not isinstance(res, dict):
            raise Unavailable(f"{self.name} voice list failed (HTTP {status})")
        return [(v.get("voice_id", ""), v.get("name", "")) for v in res.get("voices", [])]

    def voice_take(self, texts: list[str], voice: str, out: Path, first: int) -> tuple[list[str], str]:
        joined = "\n\n".join(texts)
        status, res = http(
            "POST", f"{self.base}/v1/text-to-speech/{urllib.parse.quote(self.voice_id(voice), safe='')}/with-timestamps?output_format=pcm_24000",
            self.headers, self.body(joined),
        )
        if status != 200 or not isinstance(res, dict):
            raise Unavailable(f"{self.name} request failed (HTTP {status})")
        take = out / f"take-{first:02d}.wav"
        take.write_bytes(pcm_to_wav(base64.b64decode(res["audio_base64"]), 24000))
        return split_by_alignment(take, texts, joined, res.get("alignment") or {}, out, first), self.name


# ---------- provider: ElevenLabs (cloud, paid) ----------


class ElevenLabs(VoiceStudio):
    """Same API shape as VoiceStudio (which copies it), at ElevenLabs, with a key and per-character billing."""

    name = "elevenlabs"
    paid = True

    def __init__(self) -> None:
        c = CONFIG["voice"]["elevenlabs"]
        self.base = c["url"].rstrip("/")
        test = os.environ.get("PITCH_TEST_ELEVENLABS_URL", "")  # tests only, accepted only on the loopback host
        if is_local_url(test):
            self.base = test.rstrip("/")
        key = env_key("ELEVENLABS_API_KEY")
        self.headers = {"xi-api-key": key} if key else {}
        self.limit = c["max_chars"]
        self.model = c["model"]
        self._default = ""

    def available(self) -> str | None:
        return None if self.headers else "no ELEVENLABS_API_KEY (environment or the skill's .env)"

    def body(self, text: str) -> dict:
        return {"text": text, "model_id": self.model}

    def voice_id(self, voice: str) -> str:
        if voice or CONFIG["voice"]["elevenlabs"]["voice"]:
            return voice or CONFIG["voice"]["elevenlabs"]["voice"]
        if not self._default:  # no voice chosen: the first voice on the account
            vs = self.voices()
            if not vs:
                raise Unavailable("no ElevenLabs voices on this account")
            self._default = vs[0][0]
            print(f"  no voice set, using {vs[0][1]} ({vs[0][0]}); list others with: voice.py voices --provider elevenlabs")
        return self._default


# ---------- provider: Gemini (cloud, free tier) ----------


class Gemini:
    name = "gemini"
    budgeted = True
    paid = False

    def __init__(self) -> None:
        self.key = env_key("GEMINI_API_KEY")
        self.limit = CONFIG["voice"]["gemini"]["max_chars"]
        self.prefer: str | None = None

    def available(self) -> str | None:
        if not self.key:
            return "no GEMINI_API_KEY (environment or the skill's .env)"
        return None if self.left() > 0 else f"no budget left today (resets in {until_reset()})"

    # ledger, per key hash, per Pacific day
    def _ledger(self) -> tuple[dict, dict]:
        p = STATE / "usage.json"
        s = json.loads(p.read_text()) if p.exists() else {}
        k = s.setdefault(hashlib.sha256((self.key or "").encode()).hexdigest()[:10], {})
        today = dt.datetime.now(PACIFIC).date().isoformat()
        if k.get("date") != today:
            k.update(date=today, used={}, last={})
        k.setdefault("missing", [])
        return s, k

    def _save(self, s: dict) -> None:
        STATE.mkdir(exist_ok=True)
        (STATE / "usage.json").write_text(json.dumps(s, indent=1))

    def left(self) -> int:
        _, k = self._ledger()
        return sum(d - k["used"].get(m, 0) for m, _, d in GEMINI_MODELS if m not in k["missing"])

    def requests_needed(self, texts: list[str]) -> int:
        return len(chunks(texts, self.limit))

    def note(self, model: str, n: int) -> None:
        s, k = self._ledger()
        k["used"][model] = k["used"].get(model, 0) + n
        self._save(s)

    def models(self) -> None:
        status, res = http("GET", f"{GEMINI_API}/models?pageSize=200", {"x-goog-api-key": self.key or ""}, timeout=60)
        if status != 200 or not isinstance(res, dict):
            sys.exit(f"models.list failed (HTTP {status})")
        ids = {m["name"].removeprefix("models/") for m in res.get("models", [])}
        print("TTS models offered:", sorted(i for i in ids if "tts" in i))
        s, k = self._ledger()
        k["missing"] = [m for m, _, _ in GEMINI_MODELS if m not in ids]
        self._save(s)

    def status(self) -> None:
        if not self.key:
            print("  gemini: no key")
            return
        _, k = self._ledger()
        print(f"  gemini: Pacific date {k['date']}, resets in {until_reset()}")
        for m, rpm, rpd in GEMINI_MODELS:
            note = "not offered for this key" if m in k["missing"] else f"{k['used'].get(m, 0)}/{rpd} today, {rpm}/min"
            print(f"    {m:32s} {note}")
        print(f"    requests left today: {self.left()}")

    def _request(self, text: str, voice: str) -> tuple[bytes, str]:
        s, k = self._ledger()
        order = [m for m in GEMINI_MODELS if m[0] not in k["missing"]]
        if self.prefer:
            order.sort(key=lambda m: m[0] != self.prefer)
        for model, rpm, rpd in order:
            s, k = self._ledger()
            if rpd - k["used"].get(model, 0) <= 0:
                continue
            wait = k["last"].get(model, 0) + 60 / rpm + 2 - time.time()
            if wait > 0:
                print(f"  waiting {wait:.0f} s (per-minute limit on {model})")
                time.sleep(wait)
            k["used"][model] = k["used"].get(model, 0) + 1  # counted before sending
            k["last"][model] = time.time()
            self._save(s)
            body = {
                # Plain text only: these models read a style prefix ("Say calmly: ...") aloud.
                "contents": [{"parts": [{"text": text}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice or CONFIG["voice"]["gemini"]["voice"]}}},
                },
            }
            status, res = http("POST", f"{GEMINI_API}/models/{model}:generateContent", {"x-goog-api-key": self.key or ""}, body)
            if status == 404:  # id not offered: not a spent request
                s, k = self._ledger()
                k["used"][model] -= 1
                k["missing"].append(model)
                self._save(s)
                continue
            if status == 429:  # paced per minute, so this is the daily cap
                print(f"  {model}: daily limit reached, trying the next model")
                s, k = self._ledger()
                k["used"][model] = rpd
                self._save(s)
                continue
            if status != 200 or not isinstance(res, dict):
                raise Unavailable(f"Gemini request failed on {model} (HTTP {status})")
            part = res["candidates"][0]["content"]["parts"][0]["inlineData"]
            data, mime = base64.b64decode(part["data"]), part["mimeType"]
            if mime != "audio/wav":  # raw PCM, e.g. audio/L16;codec=pcm;rate=24000
                data = pcm_to_wav(data, int(re.search(r"rate=(\d+)", mime).group(1)))
            _, k = self._ledger()
            print(f"  1 Gemini request on {model} ({rpd - k['used'][model]} left today on it)")
            return data, model
        raise Unavailable(f"no Gemini budget left today (resets in {until_reset()})")

    def voice_take(self, texts: list[str], voice: str, out: Path, first: int) -> tuple[list[str], str]:
        data, model = self._request("\n\n".join(texts), voice)
        self.prefer = model  # keep one model per video so the voice stays the same
        take = out / f"take-{first:02d}.wav"
        take.write_bytes(data)
        if len(texts) == 1:
            trim_edges(take, out / f"{first:02d}.wav")
            return [], model
        return split_by_pauses(take, texts, out, first), model


def until_reset() -> str:
    now = dt.datetime.now(PACIFIC)
    nxt = dt.datetime.combine(now.date() + dt.timedelta(days=1), dt.time(), PACIFIC)
    h, m = divmod(int((nxt - now).total_seconds()) // 60, 60)
    return f"{h} h {m} min"


# ---------- provider: OS voice (local, basic) ----------


class OSVoice:
    name = "os"
    budgeted = False
    paid = False

    def voices(self) -> list[tuple[str, str]]:
        sysname = platform.system()
        if sysname == "Darwin":
            out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout
            return [(m.group(1).strip(), m.group(2)) for m in re.finditer(r"^(.+?)\s{2,}(\w{2}[_-]\w+)", out, re.M)]
        if sysname == "Windows":
            ps = "Add-Type -AssemblyName System.Speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices() | % { $_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture }"
            out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout
            return [tuple(x.split("|", 1)) for x in out.splitlines() if "|" in x]
        exe = shutil.which("espeak-ng") or shutil.which("espeak")
        out = subprocess.run([exe, "--voices"], capture_output=True, text=True).stdout if exe else ""
        return [(r.split()[4], r.split()[1]) for r in out.splitlines()[1:] if len(r.split()) > 4]

    def available(self) -> str | None:
        sysname = platform.system()
        if sysname == "Darwin" and shutil.which("say"):
            return None
        if sysname == "Windows" and shutil.which("powershell"):
            return None
        if shutil.which("espeak-ng") or shutil.which("espeak"):
            return None
        return "no system voice found (macOS say, Windows SAPI, or espeak-ng)"

    def requests_needed(self, texts: list[str]) -> int:
        return 0

    def voice_take(self, texts: list[str], voice: str, out: Path, first: int) -> tuple[list[str], str]:
        for i, text in enumerate(texts):  # local and free: one line at a time, no splitting needed
            print(f"  voicing line {first + i} ({i + 1} of {len(texts)})", flush=True)  # the first call can be slow while the OS loads a voice
            with tempfile.TemporaryDirectory() as tmp:
                raw = Path(tmp) / "line.aiff"
                self._say(text, voice, raw)
                wav = Path(tmp) / "line.wav"
                to_wav(raw, wav)
                trim_edges(wav, out / f"{first + i:02d}.wav")
        return [], "os"

    def _say(self, text: str, voice: str, dst: Path) -> None:
        sysname = platform.system()
        if sysname == "Darwin":
            subprocess.run(["say", *(["-v", voice] if voice else []), "-o", str(dst), text], check=True)
        elif sysname == "Windows":
            # Static script: the voice and output path travel in the environment and the text on stdin, never in the command.
            ps = (
                "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "if ($env:PITCH_VOICE) { $s.SelectVoice($env:PITCH_VOICE) }; "
                "$s.SetOutputToWaveFile($env:PITCH_OUT); $s.Speak([Console]::In.ReadToEnd()); $s.Dispose()"
            )
            env = {**os.environ, "PITCH_VOICE": voice, "PITCH_OUT": str(dst.with_suffix(".wav"))}
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], input=text, text=True, check=True, env=env)
            dst.with_suffix(".wav").rename(dst)
        else:
            exe = shutil.which("espeak-ng") or "espeak"
            subprocess.run([exe, *(["-v", voice] if voice else []), "-w", str(dst), text], check=True)


PROVIDERS = {"voicestudio": VoiceStudio, "gemini": Gemini, "os": OSVoice, "elevenlabs": ElevenLabs}


def pick(name: str | None) -> object:
    name = name or settings().get("voice_provider") or "auto"
    if name == "none":
        print("voice provider is 'none': no voice-over (captions carry the message)")
        sys.exit(0)
    order = CONFIG["voice"]["auto_order"] if name == "auto" else [name]
    reasons = []
    for n in order:
        p = PROVIDERS[n]()
        why = p.available()
        if why is None:
            return p
        reasons.append(f"{n}: {why}")
    sys.exit("No voice provider available:\n  " + "\n  ".join(reasons))


# ---------- commands ----------


def load_script(p: Path) -> tuple[dict, Path]:
    sc = json.loads(p.read_text())
    out = p.with_name(p.stem + "-vo")
    out.mkdir(exist_ok=True)
    return sc, out


def report(sc: dict, out: Path) -> None:
    lines, end = sc["lines"], sc.get("end")
    for i, ln in enumerate(lines):
        f = out / f"{i:02d}.wav"
        if not f.exists():
            print(f"line {i}: missing")
            continue
        a, b = ln["t"], ln["t"] + wav_len(f)
        nxt = lines[i + 1]["t"] if i + 1 < len(lines) else end
        what = "RUNS INTO THE NEXT LINE" if i + 1 < len(lines) else "RUNS PAST THE END OF THE VIDEO"
        flag = f"  {what}" if nxt is not None and b > nxt else ""
        print(f"line {i}: {a:7.2f} to {b:7.2f} s  {ln['text']}{flag}")


def paid_gate(p, texts: list[str], yes: bool) -> None:
    if getattr(p, "paid", False) and not yes:
        n = sum(len(t) for t in texts)
        sys.exit(f"{p.name} is paid per character: this would send {n} characters. Nothing sent. "
                 "Ask the user, then run again with --yes.")


def speak(path: Path, provider: str | None, only: int | None, yes: bool = False) -> None:
    sc, out = load_script(path)
    texts = [ln["text"] for ln in sc["lines"]]
    voice = sc.get("voice", "")
    p = pick(provider or sc.get("provider"))
    meta_p = out / "meta.json"
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {"lines": []}
    same = meta.get("voice") == voice and meta.get("provider") == p.name
    cached = {i for i, t in enumerate(texts)
              if same and i < len(meta["lines"]) and meta["lines"][i] == t and (out / f"{i:02d}.wav").exists()}
    todo = [only] if only is not None else [i for i in range(len(texts)) if i not in cached]
    if not todo:
        print("all lines cached, nothing sent")
        report(sc, out)
        return
    if isinstance(p, Gemini):
        p.prefer = meta.get("model")
    # Consecutive runs of lines to voice; each run goes as few requests as its provider's size limit allows.
    runs, cur = [], []
    for i in todo:
        if cur and i != cur[-1] + 1:
            runs.append(cur)
            cur = []
        cur.append(i)
    runs.append(cur)
    groups = [[run[j] for j in g] for run in runs for g in chunks([texts[i] for i in run], getattr(p, "limit", 10**9))]
    need = len(groups) if p.requests_needed([texts[i] for i in todo]) else 0
    print(f"provider {p.name}: {len(todo)} line(s), {need} request(s)")
    if p.budgeted and need > p.left():
        sys.exit(f"needs {need} Gemini requests, {p.left()} left today; resets in {until_reset()}")
    paid_gate(p, [texts[i] for i in todo], yes)
    if p.name == "voicestudio":
        print("  note: VoiceStudio's default OmniVoice model is non-commercial (CC-BY-NC); use a commercial engine for commercial videos")
    model = meta.get("model")
    words = {int(k): v for k, v in meta.get("words", {}).items()}
    for i in todo:  # these lines are voiced again: old word times no longer apply
        words.pop(i, None)
    for g in groups:
        warns, model = p.voice_take([texts[i] for i in g], voice, out, g[0])
        for w in warns:
            print("  WARNING " + w)
    words.update(WORDS)
    meta.update(voice=voice, provider=p.name, model=model, lines=texts, words={str(k): v for k, v in sorted(words.items())})
    meta_p.write_text(json.dumps(meta, indent=1))
    report(sc, out)


def main() -> None:
    args = sys.argv[1:]
    provider = None
    if "--provider" in args:
        i = args.index("--provider")
        provider = args[i + 1]
        del args[i : i + 2]
    voice = None
    if "--voice" in args:
        i = args.index("--voice")
        voice = args[i + 1]
        del args[i : i + 2]
    yes = "--yes" in args
    args = [a for a in args if a != "--yes"]
    cmd = args[0] if args else "status"
    if cmd == "voices":
        p = PROVIDERS[provider]() if provider else pick(None)
        if p.name == "gemini":
            print("Gemini TTS voices are named prebuilt voices (for example Fola); the list is on the speech-generation "
                  "page of the Gemini API docs. Set one with \"voice\" in the script, or --voice.")
            return
        why = p.available()
        if why:
            sys.exit(f"{p.name}: {why}")
        for vid, name in p.voices():
            print(f"  {vid:28s} {name}")
        return
    if cmd == "try":
        p = pick(provider)
        text = args[1] if len(args) > 1 else "This is how this voice sounds in your demo video."
        v = voice if voice is not None else CONFIG["voice"].get(p.name, {}).get("voice", "")
        if p.budgeted and p.left() < 1:
            sys.exit(f"no Gemini budget left today; resets in {until_reset()}")
        paid_gate(p, [text], yes)
        out = Path.cwd() / "demo-output" / "voice-tries"
        out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            p.voice_take([text], v, Path(tmp), 0)
            dst = out / f"{p.name}-{re.sub(r'[^A-Za-z0-9_.-]', '_', v or 'default')}.wav"
            shutil.copy(Path(tmp) / "00.wav", dst)
        print(f"wrote {dst} ({wav_len(dst):.1f} s)")
        return
    if cmd == "status":
        guide = {
            "voicestudio": ("free, runs on your computer, good quality",
                            "install and open the VoiceStudio app (github.com/debpalash/VoiceStudio); "
                            "its default model is for non-commercial use only"),
            "gemini": ("free tier (about 10 voice-overs a day), sends only the narration text to Google",
                       "get a key at aistudio.google.com/apikey, then put GEMINI_API_KEY=... in the skill's .env "
                       "(copy .env.example) or your shell environment"),
            "os": ("free, built into your computer, sounds basic", "nothing to do"),
            "elevenlabs": ("paid per character, sends only the narration text to ElevenLabs; asks before spending",
                           "put ELEVENLABS_API_KEY=... in the skill's .env or your shell environment"),
        }
        setting = settings().get("voice_provider", "auto")
        ready, off = [], []
        for n, cls in PROVIDERS.items():
            (ready if cls().available() is None else off).append(n)
        auto = next((n for n in CONFIG["voice"]["auto_order"] if n in ready), "none")
        print(f"Voice setting: {setting}" + (f" (right now that means: {auto})" if setting == "auto" else ""))
        print("\nReady to use:")
        for n in ready:
            print(f"  {n:12s} {guide[n][0]}")
        if off:
            print("\nAlso available, if you set them up:")
            for n in off:
                print(f"  {n:12s} {guide[n][0]}\n  {'':12s} how: {guide[n][1]}")
        print("\nPick one: python3 setup.py --voice <name>   (or tell your agent)")
        print("Hear one: python3 voice.py voices --provider <name>, then voice.py try \"a line\" --provider <name> --voice <voice>")
        print("Keys never go in your project or in a chat; never share them.")
        if "gemini" in ready:
            print()
            Gemini().status()
    elif cmd == "speak":
        speak(Path(args[1]), provider, None, yes)
    elif cmd == "redo":
        speak(Path(args[1]), provider, int(args[2]), yes)
    elif cmd == "split":
        sc, out = load_script(Path(args[1]))
        warns = split_by_pauses(Path(args[2]), [ln["text"] for ln in sc["lines"]], out)
        print("\n".join(warns) or "split ok")
        report(sc, out)
    elif cmd == "note":
        Gemini().note(args[1], int(args[2]))
        Gemini().status()
    elif cmd == "models":
        Gemini().models()
        Gemini().status()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
