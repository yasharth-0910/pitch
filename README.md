# pitch.

**Real builds. Honest launch videos.**

<!-- To make the teaser play inline on GitHub: open this file in GitHub's web editor, drag demo-output/teaser.mp4 into it,
     and replace the line below with the user-attachments URL it gives you. Until then, the poster links to the v0.2.0 release. -->
[![Pitch teaser: same tool, three projects](media/teaser.jpg)](https://github.com/yasharth-0910/pitch/releases/tag/v0.2.0)

Pitch is an agent skill that makes launch videos from your actual project. Your coding agent reads the repo, runs the thing, records what it really does, and turns that into a vertical Short, a landscape teaser or a voiced walkthrough. Each video gets a look designed from the project itself, and a soundtrack written for it.

The teaser above is Pitch's own three test runs (2048, pyfiglet and Rich), cut together with Pitch's scripts and motion blocks.

> **v0.2.** Tested end to end in Claude Code on a web game (2048), a CLI (pyfiglet) and a Python library (Rich). Codex and other agents read the same skill files but haven't been tested yet.

## What it makes

| Video | Size | Length | For |
|---|---|---|---|
| Short | 1080x1920 | about 20 s (60 max) | YouTube Shorts, Reels, TikTok |
| Teaser | 1920x1080 | about 30 s (60 max) | a README, a website hero, a launch post |
| Demo | 1920x1080 | 1 to 5 min, voiced | YouTube, a landing page, a portfolio |

Each one comes with a poster frame (frame 0, which feeds show first), subtitles, and a text file with a title, description, chapters and tags; the teaser and demo also get 1280x720 thumbnails. Everything goes into `demo-output/` in your project; add that folder to your `.gitignore` if you don't want it committed.

## Install

You need **ffmpeg**, **Node.js 20+** and **Python 3.10+**. [uv](https://docs.astral.sh/uv/) is optional but recommended: the composer and beat detection need numpy, and uv fetches it without touching your project.

| OS | ffmpeg | Node |
|---|---|---|
| macOS | `brew install ffmpeg` | `brew install node` |
| Windows | `winget install Gyan.FFmpeg` | `winget install OpenJS.NodeJS.LTS` |
| Linux | `sudo apt install ffmpeg` | your package manager, or nodejs.org |

Then add the skills. There are four: `pitch` itself and three shortcuts that call it.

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

**Other agents that read Agent Skills** (Cursor, Gemini CLI, Antigravity, opencode, Copilot)
```bash
npx skills add https://github.com/yasharth-0910/pitch
```

**By hand** (Claude Code's folder shown)
```bash
git clone https://github.com/yasharth-0910/pitch
cp -r pitch/skills/* ~/.claude/skills/
```

## Setup

Run these once, from the installed `pitch` folder (for example `~/.claude/skills/pitch`):

```bash
python3 scripts/setup.py              # checks your tools, changes nothing
python3 scripts/setup.py --install    # downloads the renderer (bundled headless browser via Electron + GSAP, ~100 MB) into the skill folder
python3 scripts/setup.py --test       # renders a 2 second test video
```

If you skip this, your agent offers to do it the first time you ask for a video.

## Make a video

Open your project in your agent and ask in plain words:

```
make a short of this project
make a teaser with music/track.mp3, no voice
make a 2 minute demo of the new export feature, calm
```

Or use a shortcut:

| Command | Makes |
|---|---|
| `/pitch` | whatever you describe (by default a Short and a demo) |
| `/reel-short` | a Short with bold motion |
| `/reel-hype` | a Short and a teaser with wild motion (say "insane" to go further) |
| `/reel-demo` | a calm, voiced walkthrough with chapters |

Two dials work with any of them, also in plain words:

- **motion:** `calm`, `bold` (default), `wild`, `insane`. How much things move, from slow push-ins to type slamming on every beat. Even at `insane` a video sticks to two or three kinds of move, so it reads as one piece.
- **effort:** `quick`, `standard` (default), `max`. How much work goes in, from one fast Short to all three videos with two design directions compared.

So `/reel-hype quick` or `/pitch max with music/track.mp3` both work. Neither dial changes the look; that always comes from your project. Flashes stay at 3 a second or fewer, for viewers sensitive to flashing light.

## How it works

Pitch works through nine steps, each a short file in `skills/pitch/steps/` that the agent reads when it gets there:

1. **read** the code, README, docs, roadmap and git history, and write down what the project is, who it's for and where it's going;
2. **capture** the running build: screenshots of each flow of a web app on localhost, real commands in a real terminal for a CLI, small real examples for a library;
3. **plan** the story, hooks and shot list;
4. **design** a look from the project's own brand and subject;
5. **build** the scenes as web pages driven by a GSAP timeline;
6. **check** contact sheets of every scene and transition before rendering;
7. **render** frame by frame, seeking the timeline and piping frames straight into ffmpeg;
8. **voice** and mix, if the video has a voice;
9. **deliver** the videos, thumbnails, subtitles and descriptions.

A Short plus a 90 second demo takes roughly 30 to 60 minutes of agent time.

## Sound and captions

**Music.** Bring your own track and Pitch finds its tempo and drop so cuts land on the beat (you're responsible for its license). Or let it compose one: `compose.py` writes and synthesizes an original piece in one of eight styles (house, synthwave, lofi, cinematic, hype, chiptune, calm, bright), cut to the video's exact length with the drop where the edit needs it. It never downloads music.

**Sound effects.** 27 short sounds ship with the skill (clicks, pops, whooshes, hits, risers), 19 from Kenney's CC0 packs and 8 synthesized, about 220 KB in all.

**Captions.** Words are timed from the voice when the provider returns word timings (VoiceStudio, ElevenLabs), spread over the clip's real length when it doesn't (Gemini, system voice), and put on the beat when there's no voice at all. Four styles: `karaoke`, `pop`, `highlight` and `one` word at a time.

**Voices.**

| Provider | Cost | Where the script goes | Setup |
|---|---|---|---|
| `voicestudio` | free | stays local | Run the [VoiceStudio](https://github.com/debpalash/VoiceStudio) app. Exact word timing. Its default model is non-commercial (CC-BY-NC), so pick a commercial engine in its Model Manager for commercial videos. |
| `gemini` | free tier | Google's Gemini API | Set `GEMINI_API_KEY`. About 1 request per video, paced for the free tier's limits, with fallback across TTS models. |
| `elevenlabs` | paid | ElevenLabs' API | Set `ELEVENLABS_API_KEY`. Never picked on its own; shows the character count and waits for your yes. |
| `os` | free | stays local | Built in: macOS `say`, Windows SAPI, Linux `espeak-ng`. |
| `none` | | | No voice; captions carry it. |

On `auto` (the default) it takes VoiceStudio if it's running, then Gemini if a key is set, then the system voice, and asks you once before settling for the system voice. Keys go in your shell environment or in the skill folder's `.env` (copy `.env.example`), never in your project, and it never asks you to paste one into chat.

```bash
python3 scripts/voice.py status                                   # what's ready, and Gemini requests left today
python3 scripts/voice.py voices --provider os                     # the voices a provider has
python3 scripts/voice.py try "Ship it today." --provider os --voice Daniel   # one sample in demo-output/voice-tries/
python3 scripts/setup.py --voice voicestudio                      # remember a provider
```

Only clone a voice that's yours or that you have permission to use. When a video uses an AI voice, its description says so.

## What works today

| Project | Support |
|---|---|
| Web apps, static sites, docs | full: runs it on localhost and captures each flow |
| CLIs and TUIs | full: records real commands, with colors and progress bars |
| Libraries and SDKs | full: runs small real examples |
| Local APIs | full: real requests and responses |
| Web games driven by the page | full: scripted, seeded play |
| Desktop, mobile, canvas games, game engines, hardware | uses screenshots and recordings already in your repo, or asks you for a recording with an exact shot list |

## What leaves your machine

| What | When | Where |
|---|---|---|
| the voice script | only with the `gemini` voice | Google's Gemini API |
| the voice script | only with `elevenlabs`, after you confirm | ElevenLabs' API |
| npm packages (Electron, GSAP) | once, during `setup.py --install` | the npm registry |

Nothing else. No telemetry, analytics or crash reports. Your code, screenshots, terminal output and videos stay on your machine, and with `voicestudio` or `os` nothing leaves it at all after setup.

A few more things it holds to:

- It reads your project's own rules (`CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING`) and follows them. It skips `.env*` files, credentials, private data and build output.
- Screenshots come only from localhost or local files, each in a fresh in-memory browser session. Every page and terminal recording is scanned for keys, tokens, passwords, emails and phone numbers first, and a match skips the capture without printing the value.
- It runs only your project's own commands, refuses anything that deletes, deploys, publishes, pushes, installs or uses `sudo` unless you agree, and never commits, uploads or posts anything.
- Keys are read from your environment or the skill's `.env` only, never printed, logged or written into your project. The free-tier counter stores a short hash of the key, not the key.
- On Gemini's free tier Google may use submitted text to improve its products, so keep confidential lines out of a script you voice with Gemini.

## Running the scripts yourself

Every script works without an agent and explains its options at the top of the file. `$SK` is the skill folder and `$E` is the Electron path from `setup.py --electron`.

| Command | Does |
|---|---|
| `python3 $SK/scripts/setup.py [--install] [--test] [--voice NAME] [--electron]` | check tools, install the renderer, test render, remember a voice |
| `$E $SK/scripts/capture.cjs shots.json` | screenshots of your local app, with click and type steps |
| `python3 $SK/scripts/term.py session.json` | record real terminal commands (risky ones refused, output scanned) |
| `$E $SK/scripts/stills.cjs scene.html out/ 1.5 4 8` | a contact sheet at those times, with the Shorts safe zone drawn on |
| `$E $SK/scripts/render.cjs scene.html [--from S --to S]` | render a scene page to mp4 |
| `$E $SK/scripts/render.cjs thumb.html --still 0 --out thumb.jpg` | one frame as an image, plus a 168 px preview |
| `uv run --no-project --with numpy python $SK/scripts/compose.py --genre hype --seconds 22 --drop-at 3.4` | compose a soundtrack (`--list` for the styles, `--seed` for another take) |
| `uv run --no-project --with numpy python $SK/scripts/beatgrid.py track.mp3 [--envelope env.js]` | tempo, beats and drop of a track, and its energy per frame |
| `python3 $SK/scripts/captions.py work/short.json [--bpm N]` | word timings for captions |
| `python3 $SK/scripts/voice.py status \| voices \| try \| speak \| redo \| split \| note \| models` | voice-over |
| `python3 $SK/scripts/mix.py video.mp4 script.json out.mp4 [--target youtube\|social]` | voice over music, mixed to the platform's loudness |
| `python3 $SK/scripts/subtitles.py work/short.json` | SRT subtitles from the voice script |

## Troubleshooting

| Problem | Fix |
|---|---|
| `runtime not installed` | `python3 scripts/setup.py --install` |
| a screenshot was "skipped" | the page showed something that looks like a key, token, email or phone number; use demo data, or allow the pattern for that shot once you've confirmed it's fake |
| "not local" when capturing | only localhost and local files are captured; add your own staging host to `"allow_hosts"` in `shots.json` if you mean it |
| the voice sounds robotic | that's the system voice; start VoiceStudio or set a Gemini key, then `voice.py try` a few voices |
| `no Gemini budget left today` | the free tier resets at midnight Pacific; use VoiceStudio or the system voice meanwhile |
| the first music run is slow | uv is fetching numpy, once |
| "music too loud" or "too quiet" on a line | change `duck_db` in `config.json` and run `mix.py` again |

## Next

- Square social cuts, release-notes videos from a changelog, hero loops, README GIFs, more local voices (Kokoro, Piper).
- Live recording of desktop apps, mobile simulators and games.
- Game engines (Godot, Unity, Unreal), longer tutorials, Windows and Linux fully tested.

## Development

```bash
git clone https://github.com/yasharth-0910/pitch && cd pitch
python3 skills/pitch/scripts/setup.py --install
python3 -m unittest discover -s tests -v
```

The tests run offline. Cloud voices are faked by a local server, so no keys or quota are used; browser tests are skipped without the renderer and the music tests without uv.

- `skills/pitch/`: the skill. `SKILL.md` routes to `steps/` (one file per step) and `recipes/` (motion, music, captions, thumbnails and more); `scripts/`, `blocks/` (motion, captions, terminal, clip playback), `template/` and `assets/sfx/` are what it builds with.
- `skills/reel-*`: the shortcuts.
- `tools/build_sfx.py`: rebuilds the sound set from a local Kenney download.

## Credits and license

Some early ideas came from [/brag](https://github.com/latent-spaces/brag) by latent-spaces (MIT). Animation by [GSAP](https://gsap.com), rendering with [Electron](https://www.electronjs.org) and [FFmpeg](https://ffmpeg.org). Sound effects from [Kenney](https://kenney.nl) (CC0). Optional voices: [VoiceStudio](https://github.com/debpalash/VoiceStudio), Gemini, ElevenLabs. The teaser shows Pitch's test videos of [2048](https://github.com/gabrielecirulli/2048) (Gabriele Cirulli), [pyfiglet](https://github.com/pwaller/pyfiglet) and [Rich](https://github.com/Textualize/rich) (Will McGugan), all MIT.

MIT. See [LICENSE](LICENSE).
