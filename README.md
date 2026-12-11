<p align="center"><img src="assets/banner.png" alt="pitch. Real builds. Honest launch videos." width="100%"></p>

Pitch is an agent skill that turns the project in your current folder into launch videos made from the real product: a vertical Short, a landscape teaser and a voiced demo. Your agent reads the repo, runs it, records what it really does, and designs a look and an original soundtrack for it, all on your machine.

**[Showcase](https://pitch.yasharth.xyz)** · **[Teaser on YouTube](https://youtu.be/pjcnLHDpWe4)** · **[YouTube Short](https://youtube.com/shorts/zmVvofmRxwc)**

https://github.com/user-attachments/assets/46d7016a-e5de-448f-b2ee-060451d4f735

> **v0.4.3.** A studio motion engine (a camera rig, scanner wipes, split-flaps, a lit 3D UI stage) and five Reveal Archetypes that set framing, pacing and polarity. New music genres plus `--track` for your own song, a fast `--preview` draft render, native Whisper word timings and J/L-cuts in the voice sync. v0.4.1 adds live interaction recording over CDP (`record.cjs`: crisp 2x clicks, typing and scrolling) and external clip ingestion (`clips.py`) for games, native mobile and desktop apps, and OBS or Cmd+Shift+5 recordings, both played frame-exact by `blocks/footage.js`. v0.4.2 hardens the stills audit (empty frames, dead panes, unreadable captions and sleepy openings now block, checked every half second) and makes captions fix their own contrast. v0.4.3 is a polish patch: voice cuts keep soft openers like "Sh", `voice.py --speed` retimes without changing pitch, `"spoken"` respellings keep exact caption timing, and the offline suite passes on Linux CI. The v0.2 pipeline is tested end to end in Claude Code on a web game (2048), a CLI (pyfiglet) and a library (Rich); the v0.3 and v0.4 additions are covered by the offline tests. Codex and other agents read the same files but are untested.

## Install

Needs **ffmpeg**, **Node.js 20+** and **Python 3.10+**. [uv](https://docs.astral.sh/uv/) is recommended (the composer and beat detection fetch numpy through it without touching your project).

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

**Other agents** (Cursor, Gemini CLI, opencode, Copilot, any Agent Skills reader)

```bash
npx skills add yasharth-0910/pitch
```

Works live on web apps, static sites, CLIs and TUIs, libraries, local APIs and page-driven web games; for desktop, mobile, engines and hardware it uses your own recordings or screenshots.

The first time you ask for a video, your agent runs `setup.py` and offers to install the renderer (Electron + GSAP, about 100 MB, into a shared cache).

## Use it

| Command | Makes |
|---|---|
| `/pitch` | whatever you describe (default: a Short and a demo) |
| `/pitch:reel-hype` | a fast teaser and Short, type on the beat |
| `/pitch:reel-short` | a 20 s vertical Short |
| `/pitch:reel-demo` | a calm, voiced walkthrough with chapters |

Installed with `npx skills`, the shortcuts are `/reel-hype`, `/reel-short` and `/reel-demo`.

Plain English works, no flags needed. Pitch maps the vibe to a look, music, voice and pacing, then shows one short plan card before it builds:

```
make a sick fast video for this
an Apple-clean demo of the export feature, no hype
chill founder walkthrough, calmer voice, use my track music/x.mp3
make it look like ./demo-output/ref.mp4
```

- **Effort:** `quick` (one Short, one proven look), `standard` (default: brand-matched look, voice and music paired, full checks), `max` (two directions compared, a signature motif throughout, beat-locked cuts, two critique passes).
- **Motion:** `calm`, `bold` (default), `wild`, `insane`.
- **Reference (`--ref`):** a local video, screenshots, or a link (only with your OK) as look and pacing inspiration. Pitch keeps frames and numbers only, never text from the source. Put outside recordings inside the project folder first (for example `demo-output/`), since paths must stay inside the project.
- **Edits after a render:** "swap the song", "scene 3 is too slow", "calmer voice", "fix the typo", "now a 9:16 Short", "a README GIF". Pitch reruns only the stage that changed.

Finished files land in `demo-output/` (scratch files stay in pitch's cache): the videos, a poster frame, thumbnails, subtitles, and a text file with title, description, chapters and tags.

## What's inside

**Voices**

| Provider | Models and voices | Cost, where the script goes |
|---|---|---|
| VoiceStudio | any local voice, exact word timing | free, stays local (default model is non-commercial) |
| Gemini 3.8 TTS | `gemini-3.8-flash-tts` → `gemini-3.8-flash-lite-tts`; 30 studio voices, Extended Voice Library and custom ids; `--style` delivery direction (never read aloud) | free tier, about 1 request a video; Google's API |
| ElevenLabs | `eleven_multilingual_v2` (steady), `eleven_v4` (expressive); 10 curated archetypes or any voice id | paid; never picked on its own, waits for your yes (`--yes`) |
| System voice | macOS `say`, Windows SAPI, Linux `espeak-ng` | free, stays local |
| `none` | captions carry the message | |

`voice.py --probe` reports every option (VoiceStudio, Gemini, ElevenLabs, system voice, your own recording, none) as ready or needs setup, plus where the keys file is (booleans only, never a key). Each video picks a voice and style for its look instead of reusing a default.

**Where things live.**
- **Keys:** `~/.config/pitch/.env` (`$XDG_CONFIG_HOME/pitch/.env` if set, `%APPDATA%\pitch\.env` on Windows). `python3 $SK/scripts/voice.py --set-key gemini` (or `elevenlabs`) asks for the key without showing it and saves it there (file `0600`). `--init-env` creates the file with empty `GEMINI_API_KEY=` and `ELEVENLABS_API_KEY=` lines (never overwrites). Lookup order: shell environment, that file, a `./.env` in the current folder (read only, never written), an old skill `.env`. Empty values count as unset, symlinked files are refused, and `--probe` tells you if a key is still commented out.
- **Scratch files** (captures, scenes, frames, voice clips and tries, spare music): `<cache>/pitch/work/<name>-<hash>`, one per project (`setup.py --work-dir .` prints it). `setup.py --clean-work` deletes them; `--clean --all` also prunes old runtimes.
- **Render runtime** (Electron + GSAP, about 100 MB): shared by every project in `<cache>/pitch/runtime-<hash>` (`$XDG_CACHE_HOME`, else `~/Library/Caches` on macOS, `~/.cache` on Linux, `%LOCALAPPDATA%` on Windows). The hash covers the pinned versions, OS and CPU. Lookup order: `$PITCH_RUNTIME_DIR`, the shared cache, then an old `$SK/runtime/` (so v0.3.0 installs keep working). A project's `node_modules` is never used. `setup.py --clean` deletes stale `runtime-*` folders.
- **History** of past looks and voices: `$XDG_STATE_HOME/pitch/history.md`, else `~/Library/Caches/pitch/history.md` (macOS), `~/.local/state/pitch/history.md` (Linux) or `%LOCALAPPDATA%\pitch\history.md`. `setup.py --history` prints it and copies the old `$SK/state/history.md` over once.

**Music and sound**

| | |
|---|---|
| Genres (20) | house, synthwave, lofi, cinematic, hype, chiptune, calm, bright, uk-garage, dnb, minimal-tech, indie-electro, jazz-hop, phonk, ambient-pulse, breakbeat, editorial, kinetic, noir-minimal, cinematic-pulse; `--archetype` picks genre, key and tempo for the reveal archetype and skips what your history used |
| Variation | `--seed` picks the melody, `--variant` the groove, bassline, lead and arc; same arguments, byte-identical file |
| Your track | `compose.py --track`: tempo, beats and drops detected, cut so the drop lands on a beat, same cues as a composed track |
| Sound effects | 38 CC0 sounds (19 from Kenney, 19 synthesized, including paper, click, lock, scan and sub foley), about 290 KB |

**Visual craft**

| | |
|---|---|
| Archetypes (6) | `hardware-clean`, `swiss-editorial`, `terminal-noir`, `kinetic-mono`, `brutalist-pixel`, `arcade-punch`: strict 3-color palettes, font stacks, motifs, pacing, music and voice defaults. Picked from your project's domain and brand, never a default |
| Reveal archetypes (5) | `fragmented-dark`, `cause-effect`, `physical-mechanism`, `editorial-broadsheet`, `lab-notebook`: framing, pacing, polarity and transitions, with a motion intensity dial (`editorial`, `kinetic`, `studio-3d`) |
| Blocks | a staged 3D UI frame (tilt, shadow, cursor, scroll, match-cut lift-off), studio moves (camera rig, scanner wipe, split-flap, slot-roll counters, layered cards, scan sweep and stamp, barrier lock, beams and waveforms), a 3D screenshot wall, polarity-flip cards and `01 / 03` counters, browser chrome with URL typing and a CTA click, pixel-dither wipes (pixel looks only), plus motion, terminal playback, captions and frame-exact footage playback with speed ramps and click-to-word sync. One or two per video, all seekable and frame-exact |
| Anti-slop | banned copy ("supercharge", "seamless", "all-in-one"...), banned looks (purple glow cards, flat screenshots on black, uniform pacing, repeated layouts), and a stills audit before every render |
| Fonts | Space Grotesk, JetBrains Mono, Silkscreen, Instrument Serif bundled (OFL, 128 KB), so offline renders never fall back |
| Gate | legibility, alignment, real proof, distinct ending, anti-slop audit, no font fallback |

**Local-first guarantees**

| What leaves your machine | When |
|---|---|
| the voice script | only with Gemini, or ElevenLabs after you confirm |
| npm packages (Electron, GSAP, pinned) | once, during setup |
| a reference link's frames | only with `--allow-remote`, through `yt-dlp` you installed yourself (90 s / 50 MB cap) or a sandboxed screenshot |

Nothing else: no telemetry. It skips `.env*` files and credentials, captures only localhost or local files in a sandboxed, in-memory browser, scans every capture for keys, tokens, emails and phone numbers, strips secrets from recorded commands, redacts your home path and key shapes from terminal output (`--no-redact` to keep them), keeps paths inside the project (symlinks included), never follows redirects with an API key, and never commits, pushes or posts.

## Run the scripts yourself

`$SK` is the skill folder; `$E` is the Electron path from `setup.py --electron`. Each script documents its options at the top.

| Command | Does |
|---|---|
| `python3 $SK/scripts/setup.py [--install] [--test] [--clean] [--clean-work] [--work-dir .]` | check tools, install the renderer, test render, prune old runtimes and scratch folders |
| `python3 $SK/scripts/ref.py <file \| folder \| URL> [--allow-remote]` | reference contact sheet and style numbers |
| `$E $SK/scripts/capture.cjs shots.json` | screenshots of your local app |
| `python3 $SK/scripts/term.py session.json` | record real terminal commands |
| `$E $SK/scripts/record.cjs --url http://localhost:3000/ --actions a.json --out rec/login` | record clicks, typing and scrolling at 2x (`--cdp-url` attaches to a running dev build) |
| `python3 $SK/scripts/clips.py probe \| ingest clip.mov --out rec/clip [--start S --end S --speed 2 --audio keep]` | turn a game, mobile or OBS recording into frame-exact sRGB footage |
| `$E $SK/scripts/stills.cjs scene.html out/ 1.5 4 8 [--audit]` | contact sheet, safe zones, anti-slop, layout and motion audit (`--json`) |
| `$E $SK/scripts/render.cjs scene.html [--from S --to S] [--audio-only] [--preview]` | render to mp4, rebuild only its audio, or a fast 720p 15 fps draft to check motion |
| `uv run --no-project --with numpy python $SK/scripts/compose.py --genre phonk --seconds 22 --seed 4` | compose a soundtrack (`--list`) |
| `python3 $SK/scripts/voice.py --probe \| --init-env \| --set-key \| --list-voices \| try \| speak` | voice-over (cuts takes on word boundaries with local Whisper when installed) |
| `python3 $SK/scripts/mix.py video.mp4 script.json out.mp4 [--scenes s.json] [--track music.wav] [--clip-audio clip-audio.wav:S:dB]` | sync check, then voice over music, loudness-matched |
| `python3 $SK/scripts/gate.py final.mp4 --type short --audit audit.json [--script s.json] [--repo .]` | the pass/fail check before delivery: video, loudness, sync, one voice model, layout audit, subtitles, clean `demo-output/`, clean repo |

## Troubleshooting

| Problem | Fix |
|---|---|
| `runtime not installed` | `python3 $SK/scripts/setup.py --install` (installs to the shared cache) |
| a screenshot was "skipped" | the page showed something like a key or an email: use demo data |
| `FONT FALLBACK` | ship the font file next to the scene (`@font-face`) or change the stack |
| `--ref` refused a file | it's outside the project: copy it into `demo-output/` |
| `yt-dlp is not installed` | pass a local screen recording or screenshots, or install yt-dlp yourself |
| no Gemini budget left | the free tier resets at midnight Pacific |

## Development

```bash
git clone https://github.com/yasharth-0910/pitch && cd pitch
python3 skills/pitch/scripts/setup.py --install
python3 -m unittest discover -s tests -v       # offline; cloud voices faked locally
python3 tools/build_banner.py                  # re-render assets/banner.png
```

`skills/pitch/SKILL.md` routes to `steps/` (one file per stage, plus `revise.md`) and `recipes/`; `scripts/`, `blocks/`, `template/` and `assets/sfx/` are what it builds with. `skills/reel-*` are the shortcuts.

## Credits and license

Early ideas from [/brag](https://github.com/latent-spaces/brag) by latent-spaces (MIT). Fonts: [Space Grotesk](https://github.com/floriankarsten/space-grotesk), [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono), [Silkscreen](https://github.com/googlefonts/silkscreen), [Instrument Serif](https://github.com/Instrument/instrument-serif), all SIL OFL 1.1. Animation by [GSAP](https://gsap.com), rendering with [Electron](https://www.electronjs.org) and [FFmpeg](https://ffmpeg.org). Sound effects from [Kenney](https://kenney.nl) (CC0). Optional voices: [VoiceStudio](https://github.com/debpalash/VoiceStudio), Gemini, ElevenLabs. The teaser shows Pitch's test videos of [2048](https://github.com/gabrielecirulli/2048), [pyfiglet](https://github.com/pwaller/pyfiglet) and [Rich](https://github.com/Textualize/rich), all MIT.

MIT. See [LICENSE](LICENSE).
