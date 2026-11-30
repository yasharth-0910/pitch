# Pitch

**Videos about your project, made from your project.**

An agent skill that reads your codebase, understands what it's for, captures the real product, and renders honest videos about it:
- a vertical **Short** for YouTube Shorts, Reels and TikTok;
- a **teaser** for your README, website or launch post;
- a voiced **demo** walkthrough for YouTube.

Every video gets its own look, designed from your project's brand and subject, so no two of your projects look alike.

It runs on your machine. Nothing about your project is uploaded anywhere. Only the narration text leaves your computer, and only if you choose a cloud voice.

> **Status: v0.1, early.** Tested end to end in Claude Code on a web app (2048), a CLI (pyfiglet) and a Python library (Rich). Codex and other agents read the same skill files, but haven't been tested yet.

---

## Contents

- [What you get](#what-you-get)
- [Requirements](#requirements)
- [Install](#install)
- [First-time setup](#first-time-setup)
- [Make a video](#make-a-video)
- [Commands and dials](#commands-and-dials)
- [Voices](#voices)
- [Music](#music)
- [What works today](#what-works-today)
- [Script reference](#script-reference)
- [Privacy](#privacy)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)
- [Development](#development)
- [Credits and license](#credits-and-license)

---

## What you get

| Video | Size | Length | Best for |
|---|---|---|---|
| Short | 1080x1920 | ~20 s (max 60) | YouTube Shorts, Reels, TikTok |
| Teaser | 1920x1080 | ~30 s (max 60) | README, website hero, launch posts |
| Demo | 1920x1080 | 1 to 5 min, voiced | YouTube, landing page, portfolio |

Everything lands in `demo-output/` in your project:

```
demo-output/
  short.mp4  short-vo.mp4  short.jpg  short.srt  short.txt
  demo.mp4   demo-vo.mp4   demo.jpg   demo.srt   demo.txt
  plan.md                  the vision, design and storyboards it worked from
  work/                    captures, scenes, scripts, music (safe to delete)
```

- `*-vo.mp4` is the voiced version, mixed to YouTube's loudness (-14 LUFS).
- `*.jpg` is the poster, which is also frame 0 (the thumbnail feeds show).
- `*.srt` is the subtitles.
- `*.txt` has the title, description, chapters and tags.

Add `demo-output/` to your `.gitignore` if you don't want it committed.

## Requirements

- **ffmpeg** (with ffprobe)
- **Node.js 20+**
- **Python 3.10+**
- **An AI coding agent** that reads Agent Skills: Claude Code, Codex, Cursor, Gemini CLI, Antigravity, opencode, Copilot...
- **Optional:** [uv](https://docs.astral.sh/uv/) (synthesized music and beat detection need numpy; uv fetches it without touching your project)

| OS | ffmpeg | Node |
|---|---|---|
| macOS | `brew install ffmpeg` | `brew install node` |
| Windows | `winget install Gyan.FFmpeg` | `winget install OpenJS.NodeJS.LTS` |
| Linux | `sudo apt install ffmpeg` | your package manager, or nodejs.org |

## Install

The repo has four skills: the main `pitch`, plus three shortcuts that use it. Install all four.

**Claude Code**
```
/plugin marketplace add yasharth-0910/pitch
/plugin install pitch@pitch
```

**Codex**
```bash
codex plugin marketplace add yasharth-0910/pitch
codex plugin add pitch@pitch
```

**Any agent that reads Agent Skills** (Cursor, Gemini CLI, Antigravity, opencode, Copilot...)
```bash
npx skills add https://github.com/yasharth-0910/pitch
```

**Or copy them by hand** into your agent's skills folder (Claude Code shown):
```bash
git clone https://github.com/yasharth-0910/pitch
cp -r pitch/skills/* ~/.claude/skills/
```

## First-time setup

From the installed `pitch` skill folder (for example `~/.claude/skills/pitch`):

```bash
python3 scripts/setup.py              # check your tools; changes nothing
python3 scripts/setup.py --install    # install the render runtime (Electron + GSAP, ~100 MB download) into the skill folder
python3 scripts/setup.py --test       # render a 2 second test video
```

Your agent will also offer to do this the first time you ask for a video.

## Make a video

Open your project in your agent and ask:

```
make a demo video of this project
```

Or be specific:

```
make a short and a 2 minute demo, focus on the new export feature, calm tone
make a teaser with music/track.mp3
make a demo with no voice
make a short using my VoiceStudio voice
```

What happens:
1. **It reads the project:** code, README, docs, roadmap, changelog, decisions and git history. It writes down what the project is, who it's for, where it stands today and where it's going.
2. **It captures the real thing:** runs your web app and screenshots each flow, or records your CLI in a real terminal. Every capture is scanned for keys, tokens, emails and phone numbers first.
3. **It plans the story,** the voice script and the music, and designs a look for your project.
4. **It checks contact sheets** of every scene before rendering, then renders frame by frame.
5. **It voices and mixes,** then writes subtitles, titles and descriptions.

A Short plus a 90 s demo takes roughly 30 to 60 minutes of agent time. Rendering itself is fast (a 90 s video in about 2 minutes on a recent laptop).

## Commands and dials

| Command | What you get |
|---|---|
| `/pitch` | whatever you ask for (default: a Short and a demo) |
| `/reel-short` | a Short, bold motion |
| `/reel-hype` | a Short and a teaser with **wild** motion: kinetic type slamming on the beat, whip pans, flips, zoom punches, flashes on the drop |
| `/reel-demo` | a calm, voiced walkthrough with chapters |

Plain requests ("make a demo video") work too, without a command.

Two dials work with any command, in plain words:

| Dial | Options | |
|---|---|---|
| **motion** | `calm` · `bold` (default) · `wild` | how much movement: from gentle push-ins to a hype reel |
| **effort** | `quick` · `standard` (default) · `max` | how much work: `quick` is one Short, fast; `max` makes all three videos, compares two design directions and adds extra review passes |

For example: `/reel-hype quick`, `/reel-demo bold`, `/pitch max with music/track.mp3`.

The dials change how much motion and how much work, never the look: that always comes from your project. Wild videos keep flashes to 3 a second or fewer, for viewers sensitive to flashing light.

## Voices

| Provider | Cost | Privacy | Setup |
|---|---|---|---|
| `voicestudio` | free | fully local | Run the [VoiceStudio](https://github.com/debpalash/VoiceStudio) app. Exact word timing, many languages. **Its default model is non-commercial (CC-BY-NC):** pick a commercial engine in its Model Manager for commercial videos. |
| `gemini` | free tier | narration text sent to Google | Set `GEMINI_API_KEY`. Free tier: about 3 requests a minute and 10 a day per TTS model. Pitch uses about 1 request per video and falls back across TTS models. |
| `elevenlabs` | paid, per character | narration text sent to ElevenLabs | Set `ELEVENLABS_API_KEY`. Never picked automatically; shows the character count and sends nothing until you say yes. |
| `os` | free | fully local | Built in: macOS `say`, Windows SAPI, Linux `espeak-ng`. Basic, always there. |
| `none` | | | No voice; the captions carry the message. |

### What happens if nothing is set up

On `auto` (the default), it uses the first available: **VoiceStudio** if it's running, then **Gemini** if a key is set, then the **system voice**. If only the system voice is available, the agent **asks you once** which you'd like (system voice now, VoiceStudio, a Gemini key or an ElevenLabs key) before voicing anything. It never asks you to paste a key into the chat.

### Where keys go

Put them in your shell environment, or in a `.env` file inside the skill folder (copy `.env.example`). Never put them in your project.

```bash
cd ~/.claude/skills/pitch
cp .env.example .env      # then edit .env and fill in the keys you want
```

### Pick and compare voices

Run these from the skill folder, inside your project:

```bash
python3 scripts/voice.py status                                   # which providers are ready, Gemini budget left today
python3 scripts/setup.py --voice voicestudio                      # remember a provider: auto, voicestudio, gemini, os, elevenlabs, none
python3 scripts/voice.py voices --provider os                     # list the voices a provider has
python3 scripts/voice.py try "Ship it today." --provider os --voice Daniel    # write one sample to demo-output/voice-tries/
```

Or just tell your agent: *"try three different voices for the demo and let me pick"*. Gemini spends 1 request per try, and ElevenLabs asks before each paid try.

Only clone a voice that's yours, or one you have permission to use. When a video uses an AI voice, the description it writes says so.

## Music

- **Your own track:** `make a teaser with music/track.mp3`. Pitch finds the tempo and the drop, so cuts land on the beat. You choose the track and are responsible for its license.
- **No track:** it writes and synthesizes a soundtrack for the video, in key, on the same beat grid as the cuts.
- **It never downloads music by itself.**

## What works today

| Project type | Support |
|---|---|
| Web apps, static sites, docs | full: runs it on localhost and captures each flow |
| CLIs and TUIs | full: records real commands in a real terminal, with colors and progress bars |
| Libraries and SDKs | full: runs small real examples and records them |
| Local APIs | full: real requests and responses |
| Web games driven by the page (DOM) | full: scripted, seeded play |
| Desktop, mobile, canvas games, Godot / Unity / Unreal, hardware | uses screenshots and videos already in your repo, or asks you for a recording with an exact shot list (live capture is planned) |

## Script reference

The scripts also work without an agent. Each one explains its options at the top of the file. `$SK` is the skill folder, and `$E` is the Electron path from `setup.py --electron`.

| Command | What it does |
|---|---|
| `python3 $SK/scripts/setup.py [--install] [--test] [--voice NAME] [--electron]` | check tools, install the runtime, test render, remember the voice |
| `$E $SK/scripts/capture.cjs shots.json` | screenshots of your local app, with click and type steps; secret scan; fresh browser session per shot |
| `python3 $SK/scripts/term.py session.json` | record real terminal commands (risky commands refused, output scanned) |
| `$E $SK/scripts/stills.cjs scene.html out/ 1.5 4 8` | contact sheet of frames at those times, with the Shorts safe zone drawn on it |
| `$E $SK/scripts/render.cjs scene.html [--from S --to S]` | render a scene page to mp4, frames streamed into ffmpeg |
| `python3 $SK/scripts/voice.py status \| voices \| try \| speak \| redo \| split \| note \| models` | voice-over (see [Voices](#voices)) |
| `python3 $SK/scripts/mix.py video.mp4 script.json out.mp4 [--target youtube\|social] [--levels]` | voice over music: fixed dip under each line, per-line level check, loudness target |
| `python3 $SK/scripts/subtitles.py work/short.json` | SRT subtitles from the voice script |
| `uv run --no-project --with numpy python $SK/scripts/beatgrid.py track.mp3 --drop-at 4` | tempo, beats and drop of a music track |

## Privacy

Pitch is built to make videos about private, unreleased work without exposing it.

**What leaves your machine:**

| What | When | Where |
|---|---|---|
| The narration text (the voice script) | only with the `gemini` voice | Google's Gemini API |
| The narration text (the voice script) | only with the `elevenlabs` voice, after you confirm the character count | ElevenLabs' API |
| npm packages (Electron, GSAP) | once, when you run `setup.py --install` | the npm registry |

That's all. **No telemetry, analytics or crash reports.** Your code, screenshots, terminal output, file names, data and videos are never sent anywhere. With `voicestudio` or `os`, nothing leaves your machine at all after setup.

**What it reads:**
- **Your project, to understand it.** It skips `.env*` files, keys, credentials, private data folders and build output.
- **Your project's own rules** (`CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING`), and it follows them.

**Keys:**
- read only from your environment or the skill's own `.env`;
- never printed, logged, written into your project, or asked for in chat;
- the free-tier counter keeps a short hash of the key, not the key.

**On screen:**
- screenshots come only from `localhost` or local files, and each runs in a fresh, in-memory browser session;
- every page and terminal recording is scanned first for keys, tokens, passwords, emails and phone numbers, and a match skips it without printing the value;
- anything about people is shown with demo data;
- recreated UI and AI voices are labeled.

**Running code:**
- only your project's own commands, in your project or a temp copy;
- it refuses commands that delete, deploy, publish, push, install or use `sudo` unless you agree;
- it never installs anything without asking;
- it never commits, pushes, uploads or posts anything.

**Voice services:**
- VoiceStudio runs locally; its analytics are off by default, and its default voice model is for non-commercial use only.
- On Gemini's free tier, Google may use submitted text to improve its products, so keep anything confidential out of a script you voice with Gemini.
- ElevenLabs is paid and only used after you confirm.

## Troubleshooting

| Problem | Fix |
|---|---|
| `runtime not installed` | `python3 scripts/setup.py --install` |
| A screenshot was "skipped" | The page showed something that looks like a key, token, email or phone number. Use demo data, or allow that pattern for the shot once you've confirmed it's fake. |
| "not local" when capturing | Only `localhost` and local files are captured. Add your own staging host to `"allow_hosts"` in `shots.json` if you really mean it. |
| The voice sounds robotic | That's the system voice. Start VoiceStudio or set a Gemini key, then `voice.py try` a few voices. |
| `no Gemini budget left today` | The free tier resets at midnight Pacific. Use VoiceStudio or the system voice meanwhile, or record AI Studio usage with `voice.py note`. |
| First music run is slow | uv is downloading numpy once. |
| Lines say "music too loud" / "too quiet" | Change `duck_db` in `config.json` and run `mix.py` again. |

## Roadmap

- **Next:** square social cuts, release-notes videos from your changelog, hero loops, README GIFs, local voices (Kokoro, Piper).
- **Then:** live recording of desktop apps, mobile simulators and games.
- **Later:** game engines (Godot, Unity, Unreal), tutorials and deep dives up to 10 minutes, Windows and Linux fully tested.

## Development

```bash
git clone https://github.com/yasharth-0910/pitch && cd pitch
python3 skills/pitch/scripts/setup.py --install
python3 -m unittest discover -s tests -v
```

The tests run offline: cloud voices are faked by a local server, and no keys or quota are used. The browser tests are skipped without the runtime.

Layout:
- `skills/pitch/`: the main skill: `SKILL.md`, scripts, scene template, blocks, recipes;
- `skills/reel-*`: the shortcut skills;

## Credits and license

Ideas partly adapted from [/brag](https://github.com/latent-spaces/brag) by latent-spaces (MIT). Animation by [GSAP](https://gsap.com), rendering with [Electron](https://www.electronjs.org) and [FFmpeg](https://ffmpeg.org). Optional voices: [VoiceStudio](https://github.com/debpalash/VoiceStudio), Gemini, ElevenLabs.

MIT. See [LICENSE](LICENSE).
