"""Voice-over for pitch videos. Python standard library only.

Providers (pick with --provider, or setup.py --voice NAME; "auto" tries them in order; "none" turns voice off):
  voicestudio  local VoiceStudio app (ElevenLabs-compatible API, default http://127.0.0.1:3900/elevenlabs).
               Free, fully local, exact character timings. Its default OmniVoice model is
               non-commercial (CC-BY-NC): pick a commercial engine in its Model Manager for commercial videos.
  gemini       Gemini 3.8 TTS (gemini-3.8-flash-tts, then gemini-3.8-flash-lite-tts), free tier: 3 requests/min and
               10/day per model, reset at midnight Pacific. Only the narration text (and --style) is sent. Ledger,
               pacing and model fallback keep it inside the budget. 30 prebuilt voices (--list-voices); any other
               id (Extended Voice Library, custom voice_... / voicekey_...) is sent as voiceConfig.voice.
  os           the system voice (macOS `say`, Windows SAPI, Linux espeak-ng). Free, local, basic.
  elevenlabs   ElevenLabs (paid, per character; ELEVENLABS_API_KEY). Only the narration text is sent. Never chosen
               by "auto"; prints the character count and sends nothing without --yes.

Commands:
  status                        providers available, Gemini budget left today; sends nothing
  --probe                       one JSON line: every voice option (voicestudio, gemini, elevenlabs, os_tts, user_audio, none)
                                with ready / needs-setup, the env_file path, where each key came from (env, global_env,
                                project_env, skill_env) and commented_keys (booleans and names, never a key)
  --init-env                    create the user-global keys file (below) with empty KEY= lines if it is missing,
                                never overwrite it, and print only its path
  --set-key gemini|elevenlabs   save a key into that file (0600). Asks without echoing in a terminal (or reads one
                                line from piped stdin), keeps every other line, prints only a confirmation
  voices | --list-voices [--provider P]
                                the voices a provider offers: Gemini's 30 and ElevenLabs' curated archetypes
                                with style tags and roles (offline); VoiceStudio, OS and the ElevenLabs account
                                list are asked locally / with one list request
  try "<text>" [--provider P] [--voice V] [--style S] [--model M] [--yes]
                                voice one sample line into the project's scratch folder (setup.py --work-dir) to compare voices
                                (Gemini: 1 request from the daily budget; ElevenLabs: paid, needs --yes). Samples are
                                cached in the state folder: the same provider, voice, style, model and text again sends nothing
  speak <script.json>           voice every line that changed (whole script in as few requests as possible)
  redo <script.json> <n>        voice line n again
  split <script.json> <take> [--speed S]
                                offline: cut an existing whole-script take into lines (Whisper's word times, else the pauses)
  note <model> <n>              record Gemini requests made elsewhere today
  models                        one Gemini models.list request; drops model ids this key doesn't offer

--speed S (speak, redo, split): retime every clip by S (0.75 to 1.35, default 1.0) without changing pitch (ffmpeg rubberband when
  it has it, else atempo). meta.json records speed and its word times are already scaled by 1/S, so captions and mix.py stay exact.
  A different --speed than the earlier lines re-voices every line; redo and a plain speak keep the recorded pace.
Options for speak/redo/try: --voice V, --style "<delivery direction>", --model M (override the script's
"voice", "style", "model").
  --style  Gemini only: sent as speech_metadata.style, so the direction is never read aloud.
  --model  Gemini: one of the config models, tried first. ElevenLabs: eleven_multilingual_v2 (default, steady)
           or eleven_v4 (expressive launch cuts), or any model id the account has.

script.json: {"voice": "Kore", "style": "calm, warm, unhurried", "end": 21.96, "lines": [{"t": 0.3, "text": "..."}, ...]}
  A line may also carry "spoken": what the voice reads instead of "text" (a respelling like "Prag-ya" or
  "cube control"); "text" stays exact for subtitles, captions and teaser.txt.
  "voice" is a voice name for the chosen provider (empty = the provider's default). ElevenLabs takes an archetype
  name from --list-voices or any raw voice id.
Clips land next to it in <script stem>-vo/: NN.wav per line, meta.json. When the provider returns timing
(VoiceStudio, ElevenLabs) or local Whisper is installed, meta.json also holds each word's start and end inside its
clip, for synced captions (captions.py; without them captions estimate word times).
Local Whisper (faster-whisper, or the openai-whisper `whisper` command; found automatically, PITCH_WHISPER=off turns it
off): a whole-script take (Gemini, or a provider whose timing doesn't match) is transcribed with word times on this
machine and cut in the silence between the last word of a line and the first word of the next, so a phrase or a
one-word opener ("On", "Shiori.") never lands in the wrong clip. Model: PITCH_WHISPER_MODEL, else the smallest one
already downloaded, else base (downloaded once). Without Whisper the pause splitter is used.
Model uniformity: meta.json records the model of every line. When lines end up on different models (a Gemini
fallback after the daily cap, a redo on another model) it warns loudly; `speak <script> --model M` then re-voices
every line on M in one take, so the timbre matches. gate.py fails a voiced video with mixed models.
Keys (GEMINI_API_KEY, ELEVENLABS_API_KEY, VOICESTUDIO_API_KEY) come from, in order: the process environment, the
user-global file $XDG_CONFIG_HOME/pitch/.env (else ~/.config/pitch/.env, or %APPDATA%\\pitch\\.env on Windows), then
./.env in the current folder (read only, never written), then the skill's own .env. Plain KEY=VALUE lines, parsed here
and never run as shell; symlinked files are refused; an empty value counts as unset.
Keys are never printed; only --set-key writes one, only to the user-global file. The ledger keeps a hash.
"""

from __future__ import annotations

import base64
import collections
import datetime as dt
import difflib
import getpass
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
from setup import work_dir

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

# Gemini's 30 prebuilt voices: Google's style tag, and the kind of video each suits.
GEMINI_VOICES = {
    "Zephyr": ("bright", "upbeat launches, consumer apps"),
    "Puck": ("upbeat", "playful Shorts, fun tools"),
    "Charon": ("informative", "technical demo walkthroughs"),
    "Kore": ("firm", "confident launches, dev tools"),
    "Fenrir": ("excitable", "wild and insane hype cuts"),
    "Leda": ("youthful", "friendly consumer apps, social"),
    "Orus": ("firm", "infra, security, serious tools"),
    "Aoede": ("breezy", "casual walkthroughs, lifestyle"),
    "Callirrhoe": ("easy-going", "calm tutorials"),
    "Autonoe": ("bright", "friendly explainers"),
    "Enceladus": ("breathy", "soft ambient teasers"),
    "Iapetus": ("clear", "CLIs, docs-style demos"),
    "Umbriel": ("easy-going", "chill founder walkthroughs"),
    "Algieba": ("smooth", "premium, hardware-clean products"),
    "Despina": ("smooth", "polished product tours"),
    "Erinome": ("clear", "crisp explainers, data tools"),
    "Algenib": ("gravelly", "trailers, dark terminal looks"),
    "Rasalgethi": ("informative", "long demos, education"),
    "Laomedeia": ("upbeat", "bright social Shorts"),
    "Achernar": ("soft", "gentle apps, writing tools"),
    "Alnilam": ("firm", "authoritative, enterprise"),
    "Schedar": ("even", "neutral narrator for long demos"),
    "Gacrux": ("mature", "research, finance, serious claims"),
    "Pulcherrima": ("forward", "bold kinetic launches"),
    "Achird": ("friendly", "onboarding, consumer tours"),
    "Zubenelgenubi": ("casual", "indie makers, devlogs"),
    "Vindemiatrix": ("gentle", "calm, under music"),
    "Sadachbia": ("lively", "energetic, games"),
    "Sadaltager": ("knowledgeable", "technical deep dives"),
    "Sulafat": ("warm", "warm storytelling, personal projects"),
}

# ElevenLabs: distinct archetypes from its default voice library (any raw voice id still works).
ELEVEN_VOICES = {  # ElevenLabs' Infinity library (the old Default voices retire Dec 31, 2026)
    "warm-storyteller": ("gOupLcAkjEnguROwi4oS", "Darian", "warm, grounded", "story-led demos, personal projects"),
    "pro-narrator": ("WQP7cQUF5aAS6Axh5yaa", "Elara", "crisp, professional", "long demo walkthroughs"),
    "calm-aussie": ("jSuBIjxMKhqIfb0wCK1F", "Baxter", "dry, calm, Australian", "chill founder walkthroughs"),
    "british-baritone": ("6WwXjDDEMyNmFG95zycZ", "Eldrin", "crisp British baritone", "launch teasers, premium products"),
    "upbeat-narrator": ("dvbL7qkNGZY1IqPGZAjM", "Elowen", "upbeat, modern", "Shorts, consumer apps"),
    "bright-explainer": ("ktkP7Nsj67dw2zcplQYt", "Lawrence", "bright, informative", "dev tools, explainers"),
    "global-anchor": ("BFd5oBc2DDna33pSi4Gf", "Alicia", "polished anchor", "enterprise, announcements"),
    "friendly-casual": ("QtY3JBOUKEB5xzrRfOKc", "Maisie", "friendly, casual", "onboarding, tutorials"),
    "upbeat-natural": ("g7LVvkPWALzPxOQbF6OE", "Jade", "upbeat, natural", "playful products, social"),
    "helpful-natural": ("l7kNoIfnJKPg7779LI2t", "Eddie", "natural, helpful", "calm explainers, under music"),
}


def gemini_voice_config(name: str) -> dict:
    """VoiceConfig for a voice: the 30 prebuilt ones by name (exact spelling); anything else (Extended Voice
    Library ids, custom voice_... / voicekey_... ids) goes in "voice" as-is."""
    hit = next((v for v in GEMINI_VOICES if v.lower() == name.lower()), None)
    if hit:
        return {"prebuiltVoiceConfig": {"voiceName": hit}}
    print(f"  voice {name!r} is not one of the 30 prebuilt Gemini voices: sent as a voice id "
          "(Extended Voice Library or a custom voice_ / voicekey_ id)")
    return {"voice": name}


def eleven_voice(name: str) -> str:
    """An archetype or library voice name from ELEVEN_VOICES -> its id; anything else is a raw voice id."""
    for key, (vid, label, _, _) in ELEVEN_VOICES.items():
        if name.lower() in (key, label.lower()):
            return vid
    return name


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


ENV_KEYS = ("GEMINI_API_KEY", "ELEVENLABS_API_KEY", "VOICESTUDIO_API_KEY")


def env_file() -> Path:
    """The user-global keys file: $XDG_CONFIG_HOME/pitch/.env, else ~/.config/pitch/.env (%APPDATA%\\pitch\\.env on Windows)."""
    if os.environ.get("XDG_CONFIG_HOME"):
        base = Path(os.environ["XDG_CONFIG_HOME"])
    elif platform.system() == "Windows":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path.home() / ".config"
    return base / "pitch" / ".env"


def read_text_nofollow(path: Path) -> str:
    """The file's text, or "" when it is missing, unreadable, or it (or its folder) is a symlink."""
    if path.is_symlink() or path.parent.is_symlink():
        return ""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def unquote(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    return v.strip()


def read_env(path: Path) -> dict[str, str]:
    """The known keys from a KEY=VALUE file. Pure parsing: comments and blanks skipped, matching quotes stripped,
    nothing executed. A symlink (the file or its folder) or a missing file gives {}."""
    found = {}
    for line in read_text_nofollow(path).splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        k, _, v = line.removeprefix("export ").partition("=")
        k, v = k.strip().upper(), unquote(v)
        if k in ENV_KEYS and v:
            found[k] = v
    return found


COMMENTED = re.compile(r"^\s*#+\s*(?:export\s+)?(%s)\s*=(.*)$" % "|".join(ENV_KEYS), re.IGNORECASE)


def key_files() -> list[tuple[str, Path]]:
    """Key files in the order they are searched, after the process environment."""
    return [("global_env", env_file()), ("project_env", Path.cwd() / ".env"), ("skill_env", SKILL / ".env")]


def commented_keys() -> list[dict]:
    """Lines like "# GEMINI_API_KEY=abc": a pasted key that is still commented out. Names only, never the value."""
    found = []
    for source, path in key_files():
        for line in read_text_nofollow(path).splitlines():
            m = COMMENTED.match(line)
            if m and unquote(m.group(2)):
                hit = {"key": m.group(1).upper(), "source": source}
                if hit not in found:
                    found.append(hit)
    return found


def env_file_status() -> str:
    p = env_file()
    if p.is_symlink() or p.parent.is_symlink():
        return "refused (symlink)"
    return "present" if p.is_file() else "missing"


def init_env() -> Path:
    """Create the keys file (folder 0o700, file 0o600) with commented placeholders. Never overwrites, never follows a symlink."""
    p = env_file()
    if p.is_symlink() or p.parent.is_symlink():
        sys.exit(f"refused: {p} or its folder is a symlink")
    p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "posix":
        p.parent.chmod(0o700)
    try:
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return p
    with os.fdopen(fd, "w") as f:
        f.write("# pitch voice keys, read only by pitch's voice.py. Paste a key after its = and save.\n"
                "# Never put these keys in a project or share this file.\n"
                "GEMINI_API_KEY=\nELEVENLABS_API_KEY=\n")
    return p


def set_key(provider: str) -> None:
    """Put one key into the user-global file, keeping every other line. The value is never printed."""
    name = {"gemini": "GEMINI_API_KEY", "elevenlabs": "ELEVENLABS_API_KEY"}.get(provider)
    if not name:
        sys.exit("usage: voice.py --set-key gemini|elevenlabs")
    p = init_env()  # creates folder and file, refuses symlinks
    value = (getpass.getpass(f"{name} (not shown): ") if sys.stdin.isatty() else sys.stdin.readline()).strip()
    if not value or any(c.isspace() or c in "\"'" for c in value):
        sys.exit("nothing saved: the key is empty or has spaces or quotes in it")
    active = re.compile(rf"^\s*(?:export\s+)?{name}\s*=", re.IGNORECASE)
    lines = p.read_text(encoding="utf-8").splitlines()
    hits = [i for i, line in enumerate(lines) if active.match(line)]
    for i in hits:  # every active line for this key: the last one wins when read
        lines[i] = f"{name}={value}"
    if not hits:
        lines.append(f"{name}={value}")
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".env-")  # 0600, swapped in whole
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, p)
    print(f"saved {name} to {p}")


def find_key(name: str) -> tuple[str | None, str | None]:
    """(value, source): process environment, user-global file, ./.env (read only), the skill's own .env."""
    if v := os.environ.get(name, "").strip():
        return v, "env"
    for source, path in key_files():
        if v := read_env(path).get(name):
            return v, source
    return None, None


def env_key(name: str) -> str | None:
    return find_key(name)[0]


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


def cut(src: Path, a: float, b: float, dst: Path, lead: float = 0.03, fade_in: float = 0.02) -> None:
    """Clip [a, b] of src into dst with tiny fades, starting `lead` s before a. atrim + asetpts so the fades use the clip's own clock."""
    a, b = max(0.0, a - lead), b + 0.03
    d = b - a
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-af",
         f"atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d={fade_in:g},afade=t=out:st={max(d - 0.05, 0):.3f}:d=0.05",
         "-ac", "1", "-ar", "24000", str(dst)],
        check=True,
    )


def trim_edges(src: Path, dst: Path) -> None:
    sil = silences(src)
    total = wav_len(src)
    a = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
    b = sil[-1][0] if sil and sil[-1][1] > total - 0.05 else total
    cut(src, a, b, dst)


def pauses(path: Path, noise: str = "-32dB", dur: float = 0.07) -> list[tuple[float, float]]:
    """Short pauses too (a fast voice like Gemini barely stops between lines), with fragments under 0.1 s apart merged."""
    out: list[tuple[float, float]] = []
    for a, b in silences(path, noise, dur):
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


DRIFT = 0.3  # |log(clip's share of the take / line's share of the syllables)|: past 0.74x or 1.35x a phrase crossed a cut
SPLIT_TRIES = [("-32dB", 0.07, 0.2), ("-32dB", 0.07, 0.0), ("-28dB", 0.05, 0.0), ("-24dB", 0.04, 0.0)]  # finer pauses next


def drift(bounds: list[float], syl: list[int]) -> list[float]:
    """Per line, log of (its clip's share of the spoken time) / (its share of the syllables). 0 is a perfect fit."""
    d = [max(bounds[2 * i + 1] - bounds[2 * i], 0.01) for i in range(len(syl))]
    return [math.log(x / sum(d) / (s / sum(syl))) for x, s in zip(d, syl)]


def split_by_pauses(take: Path, texts: list[str], out: Path, first: int = 0) -> list[str]:
    """Cut a take of len(texts) lines at the pauses that fit the script into out/NN.wav (NN from `first`).
    Each cut is checked against the script: a clip much longer or shorter than its share of the syllables means a phrase
    went to the wrong line ("then reranked." opening the next clip). Then finer pause detection is tried, the best fit
    is kept, and any line still off is named with the redo command."""
    total, n = wav_len(take), len(texts)
    syl = [max(1, sum(syllables(w) for w in t.split())) for t in texts]
    best, found = None, None
    for noise, dur, bonus in SPLIT_TRIES if n > 1 else SPLIT_TRIES[:1]:
        sil = pauses(take, noise, dur)
        lead = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
        tail = sil[-1][0] if sil and sil[-1][1] > total - 0.05 else total
        inner = [g for g in sil if g[0] > lead + 0.05 and g[1] < tail - 0.05]
        found = len(inner) if found is None else found
        if len(inner) < n - 1:
            continue
        gaps = pick_cuts(inner, lead, tail, syl, bonus) if n > 1 else []
        bounds = [lead] + [x for g in gaps for x in g] + [tail]
        dr = drift(bounds, syl)
        if best is None or max(map(abs, dr)) < max(map(abs, best[1])):
            best = (bounds, dr)
        if max(map(abs, dr)) <= DRIFT:
            break
    if best is None:
        return [f"found {found} pauses, need {n - 1}: voice these lines one by one (redo)"]
    bounds, dr = best
    warns = [w for i, t in enumerate(texts) if (w := _cut_check(take, bounds[2 * i], bounds[2 * i + 1], t, out / f"{first + i:02d}.wav"))]
    return warns + [f"{first + i:02d}: SPLIT DRIFT, clip is {math.exp(x):.2f}x its share of the words, a phrase likely crossed "
                    f"a cut: listen, then `redo <script> {first + i}`" for i, x in enumerate(dr) if abs(x) > DRIFT]


LEAD_PAD = 0.07  # Whisper anchors a word on its vowel, 50 to 80 ms after a quiet "Sh", "S", "F", "Th": cut this much earlier
WORDS: dict[int, list] = {}  # line index -> [[word, start, end], ...] in seconds from the clip's start
WHISPER_SIZES = ("tiny", "base", "small", "medium", "large")


def whisper_backend() -> str | None:
    """'faster-whisper' or 'whisper' (the openai-whisper command) when installed, else None. PITCH_WHISPER=off: None."""
    if os.environ.get("PITCH_WHISPER", "").lower() in ("0", "off", "no", "false"):
        return None
    try:
        import faster_whisper  # noqa: F401
        return "faster-whisper"
    except ImportError:
        return "whisper" if shutil.which("whisper") else None


def whisper_model(backend: str) -> str:
    """PITCH_WHISPER_MODEL, else the smallest model already downloaded (no network), else base."""
    if m := os.environ.get("PITCH_WHISPER_MODEL"):
        return m
    cache = Path.home() / ".cache"
    have = sorted(p.stem for p in (cache / "whisper").glob("*.pt")) if backend == "whisper" else \
        sorted(p.name.split("faster-whisper-")[-1] for p in (cache / "huggingface" / "hub").glob("models--*faster-whisper-*"))
    return next((h for m in WHISPER_SIZES for h in have if h == m or h.startswith((m + ".", m + "-"))), "base")


def parse_whisper_json(j: dict) -> list[tuple[str, float, float]]:
    """Word times from openai-whisper's --output_format json with --word_timestamps True."""
    return [(w["word"].strip(), float(w["start"]), float(w["end"]))
            for seg in j.get("segments", []) for w in seg.get("words", []) if w.get("word", "").strip()]


def whisper_words(take: Path, prompt: str = "") -> list[tuple[str, float, float]] | None:
    """[(word, start, end)] in seconds of the take, transcribed on this machine; None without Whisper or on failure."""
    backend = whisper_backend()
    if not backend:
        return None
    model = whisper_model(backend)
    print(f"  aligning the take with local Whisper ({backend}, {model}); nothing leaves this machine", flush=True)
    hint = prompt[:800] or None  # the script's own spelling helps it with names and jargon
    try:
        if backend == "faster-whisper":
            from faster_whisper import WhisperModel
            segs, _ = WhisperModel(model, device="cpu", compute_type="int8").transcribe(str(take), word_timestamps=True, initial_prompt=hint)
            return [(w.word.strip(), float(w.start), float(w.end)) for seg in segs for w in (seg.words or []) if w.word.strip()]
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["whisper", str(take), "--model", model, "--word_timestamps", "True", "--output_format", "json",
                            "--output_dir", tmp, "--fp16", "False", "--verbose", "False", *(["--initial_prompt", hint] if hint else [])],
                           capture_output=True, check=True, timeout=1800)
            return parse_whisper_json(json.loads((Path(tmp) / f"{take.stem}.json").read_text()))
    except Exception as e:  # an optional stage: any failure hands over to the pause splitter
        print(f"  Whisper failed ({type(e).__name__}: {str(e)[:120]}); cutting at the pauses instead")
        return None


def _norm(w: str) -> str:
    return re.sub(r"[^\w]", "", w.lower())


def align_words(words: list[tuple[str, float, float]], texts: list[str]) -> list[tuple[int, int]] | None:
    """Each line's (first, last) index into Whisper's words, or None when the transcript doesn't match the script
    (under 60% of the script's words heard, a line with no word heard, or lines out of order). Words Whisper heard
    between two lines that match neither go to the side of the longest silence between them."""
    script = [(i, _norm(w)) for i, t in enumerate(texts) for w in t.split()]
    sm = difflib.SequenceMatcher(None, [w for _, w in script], [_norm(w) for w, _, _ in words], autojunk=False)
    line_of = {b + k: script[a + k][0] for a, b, size in sm.get_matching_blocks() for k in range(size)}
    if len(line_of) < 0.6 * len(script) or set(line_of.values()) != set(range(len(texts))):
        return None
    bounds = [[min(j for j, ln in line_of.items() if ln == i), max(j for j, ln in line_of.items() if ln == i)] for i in range(len(texts))]
    if any(bounds[i][0] <= bounds[i - 1][1] for i in range(1, len(bounds))):
        return None
    gap = lambda k: words[k + 1][1] - words[k][2]  # silence after word k
    for i in range(len(bounds) - 1):
        k = max(range(bounds[i][1], bounds[i + 1][0]), key=gap)
        bounds[i][1], bounds[i + 1][0] = k, k + 1
    while bounds[0][0] > 0 and gap(bounds[0][0] - 1) < 0.6:  # a misheard first word still belongs to the first line
        bounds[0][0] -= 1
    while bounds[-1][1] < len(words) - 1 and gap(bounds[-1][1]) < 0.6:
        bounds[-1][1] += 1
    return [tuple(b) for b in bounds]


def split_by_words(take: Path, texts: list[str], words: list[tuple[str, float, float]], out: Path, first: int = 0) -> list[str] | None:
    """Cut at Whisper's word boundaries (each line from LEAD_PAD before its first word to its last word's end, padded, never
    past the middle of the silence to the previous or next line) and keep each script word's time in WORDS. None if they don't align."""
    bounds = align_words(words, texts)
    if bounds is None:
        return None
    total, warns = wav_len(take), []
    mids = [(words[bounds[i][1]][2] + words[bounds[i + 1][0]][1]) / 2 for i in range(len(bounds) - 1)]
    for i, (t, (f, l)) in enumerate(zip(texts, bounds)):
        a = max(words[f][1] - LEAD_PAD, mids[i - 1] if i else 0.0)  # the clip opens exactly at a: no extra pre-roll, never into the last line's tail
        b = min(words[l][2] + 0.1, mids[i] if i < len(mids) else total)
        if w := _cut_check(take, a, b, t, out / f"{first + i:02d}.wav", lead=0.0, fade_in=0.01):
            warns.append(w)
        # Script words (what captions show) timed by the heard words they match; the rest share the time around them.
        toks, heard = t.split(), [_norm(w) for w, _, _ in words[f:l + 1]]
        times: list = [None] * len(toks)
        for x, y, size in difflib.SequenceMatcher(None, [_norm(w) for w in toks], heard, autojunk=False).get_matching_blocks():
            for k in range(size):
                times[x + k] = words[f + y + k][1:]
        k = 0
        while k < len(toks):
            if times[k] is not None:
                k += 1
                continue
            j = next((j for j in range(k, len(toks)) if times[j] is not None), len(toks))
            lo, hi = times[k - 1][1] if k else max(a, words[f][1]), times[j][0] if j < len(toks) else min(b, words[l][2])
            step = max(hi - lo, 0.0) / (j - k)
            for m in range(k, j):
                times[m] = (lo + step * (m - k), lo + step * (m - k + 1))
            k = j
        WORDS[first + i] = [[w, round(s - a, 3), round(e - a, 3)] for w, (s, e) in zip(toks, times)]  # the clip starts at a
    return warns


def split_take(take: Path, texts: list[str], out: Path, first: int = 0) -> list[str]:
    """Cut a whole take into lines: at Whisper's word boundaries when local Whisper is installed, else at the pauses."""
    words = whisper_words(take, " ".join(texts))
    if words:
        warns = split_by_words(take, texts, words, out, first)
        if warns is not None:
            return warns
        print("  Whisper's transcript doesn't match the script closely enough; cutting at the pauses instead")
    if len(texts) == 1:
        trim_edges(take, out / f"{first:02d}.wav")
        return []
    return split_by_pauses(take, texts, out, first)


def split_by_alignment(take: Path, texts: list[str], joined: str, al: dict, out: Path, first: int = 0) -> list[str]:
    """Cut using per-character times (ElevenLabs-style alignment), and keep each word's time in WORDS.
    Falls back to pauses (no word times) if the alignment doesn't match the text."""
    chars, st, en = al.get("characters", []), al.get("character_start_times_seconds", []), al.get("character_end_times_seconds", [])
    if "".join(chars) != joined or len(st) != len(chars):
        return split_take(take, texts, out, first)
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


def _cut_check(take: Path, a: float, b: float, text: str, dst: Path, **fades) -> str:
    cut(take, a, b, dst, **fades)
    words = len(text.split())
    wps = words / max(b - a, 0.01)
    return "" if 1.0 <= wps <= 4.5 else f"{dst.stem}: {b - a:.2f} s for {words} words, listen to it"


SPEED_RANGE = (0.75, 1.35)


def parse_speed(v: str | None) -> float | None:
    if v is None:
        return None
    try:
        s = float(v)
    except ValueError:
        s = math.nan
    if not SPEED_RANGE[0] <= s <= SPEED_RANGE[1]:
        sys.exit(f"--speed must be a number from {SPEED_RANGE[0]} to {SPEED_RANGE[1]} (1.0 is the voice's own pace), got {v!r}")
    return s


def apply_speed(out: Path, idx: list[int], speed: float) -> None:
    """Retime clips NN.wav (NN in idx) without changing pitch, and scale their word times in WORDS by 1/speed,
    so captions, mix.py and Whisper cuts stay exact. rubberband when this ffmpeg has it, else atempo."""
    if speed == 1.0:
        return
    have = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    filters = ([f"rubberband=tempo={speed:.6f}"] if re.search(r"^\s*\S+\s+rubberband\s", have, re.M) else []) + [f"atempo={speed:.6f}"]
    for i in idx:
        f = out / f"{i:02d}.wav"
        tmp = f.with_name(f"{f.stem}-tempo.wav")
        for flt in filters:  # a failed rubberband falls back to atempo
            r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(f), "-af", flt, str(tmp)], capture_output=True)
            if r.returncode == 0:
                break
        else:
            sys.exit(f"ffmpeg could not retime {f.name}: {r.stderr.decode()[-300:]}")
        tmp.replace(f)
        if i in WORDS:
            WORDS[i] = [[w, round(a / speed, 3), round(b / speed, 3)] for w, a, b in WORDS[i]]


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
        return split_by_alignment(take, texts, joined, res.get("alignment") or {}, out, first), getattr(self, "model", self.name)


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
        return None if self.headers else "no ELEVENLABS_API_KEY (environment or the pitch env file; voice.py --init-env)"

    def body(self, text: str) -> dict:
        return {"text": text, "model_id": self.model}

    def voice_id(self, voice: str) -> str:
        if voice or CONFIG["voice"]["elevenlabs"]["voice"]:
            return eleven_voice(voice or CONFIG["voice"]["elevenlabs"]["voice"])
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
        self.style = ""

    def available(self) -> str | None:
        if not self.key:
            return "no GEMINI_API_KEY (environment or the pitch env file; voice.py --init-env)"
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
        vcfg = gemini_voice_config(voice or CONFIG["voice"]["gemini"]["voice"])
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
            # The text is read verbatim (a "Say calmly:" prefix would be spoken): delivery goes in speech_metadata.
            part = {"text": text, **({"speech_metadata": {"style": self.style}} if self.style else {})}
            body = {
                "contents": [{"parts": [part]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": vcfg},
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
            part = res["candidates"][0]["content"]["parts"][0]
            data, mime = base64.b64decode(part["inlineData"]["data"]), part["inlineData"].get("mimeType", "")
            if data[:4] != b"RIFF":  # 3.8 returns a whole WAV by default; older replies were raw PCM (audio/L16;rate=24000)
                rate = re.search(r"rate=(\d+)", mime)
                data = pcm_to_wav(data, int(rate.group(1)) if rate else 24000)
            _, k = self._ledger()
            print(f"  1 Gemini request on {model} ({rpd - k['used'][model]} left today on it)")
            return data, model
        raise Unavailable(f"no Gemini budget left today (resets in {until_reset()})")

    def voice_take(self, texts: list[str], voice: str, out: Path, first: int) -> tuple[list[str], str]:
        # One paragraph per line, each closed with a full stop, so the voice makes a real pause at every line boundary
        # (a line without one runs straight into the next and the splitter has no gap to find).
        data, model = self._request("\n\n".join(t.rstrip() + "." if t.rstrip()[-1:].isalnum() else t for t in texts), voice)
        self.prefer = model  # keep one model per video so the voice stays the same
        take = out / f"take-{first:02d}.wav"
        take.write_bytes(data)
        return split_take(take, texts, out, first), model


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

    def binary(self) -> str | None:
        sysname = platform.system()
        if sysname == "Darwin" and shutil.which("say"):
            return "say"
        if sysname == "Windows" and shutil.which("powershell"):
            return "powershell (SAPI)"
        return next((b for b in ("espeak-ng", "espeak") if shutil.which(b)), None)

    def available(self) -> str | None:
        return None if self.binary() else "no system voice found (macOS say, Windows SAPI, or espeak-ng)"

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


def probe() -> dict:
    """Every voice option and whether it is ready, as booleans and words. Never a key, never a request off this machine."""
    vs, gm, el, osv = VoiceStudio(), Gemini(), ElevenLabs(), OSVoice()
    ready = {"voicestudio": vs.available() is None, "gemini": gm.available() is None, "os": osv.available() is None}
    ef = str(env_file())
    commented = commented_keys()
    hint = {"warning": "a key is still commented out: remove the leading \"# \" from that line "
                       f"({', '.join(sorted({c['key'] + ' in ' + c['source'] for c in commented}))})"} if commented else {}
    return {
        "commented_keys": commented,
        **hint,
        "setting": settings().get("voice_provider", "auto"),
        "auto": next((n for n in CONFIG["voice"]["auto_order"] if ready.get(n)), "none"),
        "env_file": ef,
        "env_file_status": env_file_status(),
        "voicestudio": {"ready": ready["voicestudio"], "status": "ready" if ready["voicestudio"] else "needs setup",
                        "url": vs.base if is_local_url(vs.base) else "not local", "setup": "start the VoiceStudio app (free, local)"},
        "gemini": {"key": bool(gm.key), "key_source": find_key("GEMINI_API_KEY")[1], "ready": ready["gemini"], "status": "ready" if ready["gemini"] else "needs setup",
                   "requests_left_today": gm.left() if gm.key else 0, "models": [m for m, _, _ in GEMINI_MODELS],
                   "setup": f"GEMINI_API_KEY in {ef} (voice.py --init-env creates it)"},
        "elevenlabs": {"key": bool(el.headers), "key_source": find_key("ELEVENLABS_API_KEY")[1], "ready": bool(el.headers), "status": "ready (paid, asks first)" if el.headers else "needs setup",
                       "paid": True, "auto": False, "needs": "the user's OK in chat, then --yes",
                       "setup": f"ELEVENLABS_API_KEY in {ef} (voice.py --init-env creates it)"},
        "os_tts": {"ready": ready["os"], "status": "ready" if ready["os"] else "needs setup", "binary": osv.binary(),
                   "setup": "macOS say, Windows SAPI or espeak-ng"},
        "user_audio": {"ready": True, "status": "needs a file from the user", "setup": "a local .m4a, .wav or .mp3 recording"},
        "none": {"ready": True, "status": "ready", "setup": "music only, captions carry the message"},
    }


def load_script(p: Path) -> tuple[dict, Path]:
    sc = json.loads(p.read_text())
    out = p.with_name(p.stem + "-vo")
    out.mkdir(exist_ok=True)
    return sc, out


def spoken(sc: dict) -> list[str]:
    """What the voice reads: a line's "spoken" (a phonetic respelling, "Prag-ya") if set, else its "text".
    Subtitles, captions and teaser.txt always use "text"."""
    return [ln.get("spoken") or ln["text"] for ln in sc["lines"]]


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


def configure(p, style: str, model: str | None) -> None:
    """Hand --style and --model to the provider that understands them."""
    if style and not isinstance(p, Gemini):
        print(f"  note: --style is a Gemini option; {p.name} ignores it")
    if isinstance(p, Gemini):
        p.style = style
        if model:
            if model not in [m for m, _, _ in GEMINI_MODELS]:
                sys.exit(f"unknown Gemini model {model}; config.json lists: {', '.join(m for m, _, _ in GEMINI_MODELS)}")
            p.prefer = model
    elif isinstance(p, ElevenLabs) and model:
        p.model = model


def speak(path: Path, provider: str | None, only: int | None, yes: bool = False,
          voice: str | None = None, style: str | None = None, model: str | None = None, speed: float | None = None) -> None:
    sc, out = load_script(path)
    texts = spoken(sc)
    voice = sc.get("voice", "") if voice is None else voice
    style = sc.get("style", "") if style is None else style
    model = model or sc.get("model")
    p = pick(provider or sc.get("provider"))
    meta_p = out / "meta.json"
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {"lines": []}
    # The model of every line (older meta.json files have one model for the whole script).
    models = meta.get("models") or ({str(i): meta["model"] for i in range(len(meta["lines"]))} if meta.get("model") else {})
    if speed is None:  # a redo (or a plain speak) keeps the pace the earlier lines were made at
        speed = meta.get("speed", 1.0)
    elif only is not None and speed != meta.get("speed", 1.0):
        sys.exit(f"the other lines are at --speed {meta.get('speed', 1.0):g}: redo keeps that pace, or run speak --speed {speed:g} to re-voice every line")
    same = meta.get("voice") == voice and meta.get("provider") == p.name and meta.get("style", "") == style and meta.get("speed", 1.0) == speed
    cached = {i for i, t in enumerate(texts)
              if same and i < len(meta["lines"]) and meta["lines"][i] == t and (out / f"{i:02d}.wav").exists()}
    if model and only is None and any(models.get(str(i)) != model for i in cached):
        cached = set()  # a uniform re-voice: every line on this model, in as few takes as the limit allows
        print(f"re-voicing every line on {model}, so the whole video has one timbre")
    todo = [only] if only is not None else [i for i in range(len(texts)) if i not in cached]
    if not todo:
        print("all lines cached, nothing sent")
        report(sc, out)
        return
    if isinstance(p, Gemini):  # stay on the model most lines already use
        kept = [m for k, m in models.items() if int(k) < len(texts) and int(k) not in todo]
        p.prefer = collections.Counter(kept).most_common(1)[0][0] if kept else meta.get("model")
    configure(p, style, model)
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
        models.update({str(i): model for i in g})
        for w in warns:
            print("  WARNING " + w)
    apply_speed(out, todo, speed)
    words.update(WORDS)
    models = {k: m for k, m in models.items() if int(k) < len(texts)}
    meta.update(voice=voice, style=style, provider=p.name, speed=speed, model=model, models=dict(sorted(models.items(), key=lambda kv: int(kv[0]))),
                lines=texts, words={str(k): v for k, v in sorted(words.items())})
    meta_p.write_text(json.dumps(meta, indent=1))
    report(sc, out)
    if warn := mixed_models(models, model):
        print(warn.replace("<script>", str(path)))


def mixed_models(models: dict[str, str], latest: str | None = None) -> str:
    """A loud warning when the lines of one video were voiced on different models (the timbre changes), else "".
    The fix it offers is the model used last (after a fallback, the one that still has budget)."""
    by = collections.defaultdict(list)
    for k, m in sorted(models.items(), key=lambda kv: int(kv[0])):
        by[m].append(k)
    if len(by) < 2:
        return ""
    last = latest if latest in by else models[max(models, key=int)]
    return ("WARNING MIXED VOICE MODELS: " + "; ".join(f"lines {', '.join(ks)} on {m}" for m, ks in by.items()) +
            ". The voice will sound different between them. Re-voice every line on one model (one take, about 1 request):\n"
            f"  python3 voice.py speak <script> --model {last}")


def take_opt(args: list[str], name: str) -> str | None:
    if name not in args:
        return None
    i = args.index(name)
    if i + 1 >= len(args):
        sys.exit(f"{name} needs a value")
    val = args[i + 1]
    del args[i : i + 2]
    return val


def list_voices(p) -> None:
    if p.name == "gemini":
        print("Gemini 3.8 TTS prebuilt voices (--voice NAME; add --style \"<delivery direction>\"):")
        heard = {f.name.split("-")[1] for f in (STATE / "voice-samples").glob("gemini-*.wav")}
        for name, (tag, role) in GEMINI_VOICES.items():
            print(f"  {name:14s} {tag:14s} {role}" + ("  (sample cached: try replays it free)" if name in heard else ""))
        print("Any other id (Extended Voice Library, custom voice_... / voicekey_...) is sent as voiceConfig.voice.")
        return
    if p.name == "elevenlabs":
        print("ElevenLabs archetypes (--voice ARCHETYPE or any raw voice id; paid, needs the user's OK and --yes):")
        for key, (vid, label, tag, role) in ELEVEN_VOICES.items():
            print(f"  {key:20s} {label:9s} {tag:18s} {role}  ({vid})")
        print(f"Models (--model): {', '.join(CONFIG['voice']['elevenlabs']['models'])}; default {CONFIG['voice']['elevenlabs']['model']}")
        if not p.headers:
            print("No ELEVENLABS_API_KEY: the account's own voices are not listed.")
            return
        print("This account's voices:")
    why = p.available()
    if why:
        sys.exit(f"{p.name}: {why}")
    for vid, name in p.voices():
        print(f"  {vid:28s} {name}")


def main() -> None:
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    args = sys.argv[1:]
    provider = take_opt(args, "--provider")
    voice = take_opt(args, "--voice")
    style = take_opt(args, "--style")
    model = take_opt(args, "--model")
    speed = parse_speed(take_opt(args, "--speed"))
    yes = "--yes" in args
    args = [a for a in args if a != "--yes"]
    if "--set-key" in args:
        rest = args[args.index("--set-key") + 1:]
        set_key(rest[0] if rest else "")
        return
    if "--init-env" in args:
        print(init_env())
        return
    if "--probe" in args or args[:1] == ["probe"]:
        print(json.dumps(probe()))
        return
    if "--list-voices" in args:
        args = ["voices"]
    cmd = args[0] if args else "status"
    if cmd == "voices":
        list_voices(PROVIDERS[provider]() if provider else pick(None))
        return
    if cmd == "try":
        p = PROVIDERS[provider]() if provider in PROVIDERS else pick(provider)  # a named one: its cache works without budget
        text = args[1] if len(args) > 1 else "This is how this voice sounds in your demo video."
        v = voice if voice is not None else CONFIG["voice"].get(p.name, {}).get("voice", "")
        configure(p, style or "", model)
        out = work_dir(Path.cwd()) / "voice-tries"
        out.mkdir(exist_ok=True)
        dst = out / f"{p.name}-{re.sub(r'[^A-Za-z0-9_.-]', '_', v or 'default')}.wav"
        key = hashlib.sha256(json.dumps([p.name, v, style or "", model or "", text]).encode()).hexdigest()[:12]
        sample = STATE / "voice-samples" / f"{dst.stem}-{key}.wav"
        if sample.exists():  # picked before: replay it, no request
            shutil.copy(sample, dst)
            print(f"wrote {dst} ({wav_len(dst):.1f} s) from the cached sample, nothing sent")
            return
        if why := p.available():
            sys.exit(f"{p.name}: {why}")
        if p.budgeted and p.left() < 1:
            sys.exit(f"no Gemini budget left today; resets in {until_reset()}")
        paid_gate(p, [text], yes)
        os.environ["PITCH_WHISPER"] = "off"  # a sample needs no word times
        with tempfile.TemporaryDirectory() as tmp:
            p.voice_take([text], v, Path(tmp), 0)
            shutil.copy(Path(tmp) / "00.wav", dst)
        sample.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(dst, sample)
        print(f"wrote {dst} ({wav_len(dst):.1f} s); cached, so trying it again sends nothing")
        return
    if cmd == "status":
        guide = {
            "voicestudio": ("free, runs on your computer, good quality",
                            "install and open the VoiceStudio app (github.com/debpalash/VoiceStudio); "
                            "its default model is for non-commercial use only"),
            "gemini": ("free tier (about 10 voice-overs a day), sends only the narration text to Google",
                       "get a key at aistudio.google.com/apikey, run voice.py --init-env, then put GEMINI_API_KEY=... "
                       "in the file it prints (or your shell environment)"),
            "os": ("free, built into your computer, sounds basic", "nothing to do"),
            "elevenlabs": ("paid per character, sends only the narration text to ElevenLabs; asks before spending",
                           "run voice.py --init-env, then put ELEVENLABS_API_KEY=... in the file it prints (or your shell environment)"),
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
        speak(Path(args[1]), provider, None, yes, voice, style, model, speed)
    elif cmd == "redo":
        speak(Path(args[1]), provider, int(args[2]), yes, voice, style, model, speed)
    elif cmd == "split":
        sc, out = load_script(Path(args[1]))
        warns = split_take(Path(args[2]), spoken(sc), out)
        apply_speed(out, list(range(len(sc["lines"]))), speed or 1.0)
        if WORDS or speed:  # keep Whisper's word times (and the pace) for captions
            meta_p = out / "meta.json"
            meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
            meta.update(lines=spoken(sc), speed=speed or 1.0, words={str(k): v for k, v in sorted(WORDS.items())})
            meta_p.write_text(json.dumps(meta, indent=1))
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
