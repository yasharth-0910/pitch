---
name: pitch
description: Turn the project in the current folder into honest, original videos made from the real product - a vertical Short (about 20 s), a landscape teaser (about 30 s) and a voiced demo (1 to 5 min) - with a look designed for the project, motion from calm to insane, a composed soundtrack, sound effects, an optional voice-over (local VoiceStudio, Gemini free tier, ElevenLabs or the system voice), word-synced captions, thumbnails, subtitles, titles and descriptions. Reads the code and the project's vision first and captures real screens or real terminal output. Use when the user asks for a demo video, launch video, YouTube Short, teaser, trailer, product video or walkthrough of their project, or types /pitch.
---

# Pitch

Pitch makes videos about the project in the current folder, from the real product, in a look made for this project alone.

| Type | Format | Length (default, max) | Led by | Voice |
|---|---|---|---|---|
| `short` | 1080x1920 | 20 s, 60 s | the music's beat | optional |
| `teaser` | 1920x1080 | 30 s, 60 s | music | none by default |
| `demo` | 1920x1080 | 90 s, 5 min | the voice | yes |

Default: `short` and `demo`. The user can name types, a length, a tone, a focus (a feature or a version), a music file or genre, a voice, or "no voice". Limits and defaults live in `config.json`.

Two dials, set in plain words or by name (both explained in `recipes/presets.md`, read it when either is set):
- **motion:** `calm`, `bold` (default), `wild` or `insane`;
- **effort:** `quick`, `standard` (default) or `max`.

The shortcut skills `/reel-short`, `/reel-hype` and `/reel-demo` preset them.

**Reference (`--ref`):** the user can point at a video, screenshots or a link they like as look and pacing inspiration. `scripts/ref.py` turns it into a contact sheet and numbers; how and when is in `steps/read.md`.

**Paths:**
- `$SK` is this skill's folder;
- `$OUT` is `demo-output/` in the project root. Only finished deliverables go there;
- `$WORK` is the project's scratch folder: `python3 $SK/scripts/setup.py --work-dir <project root>` creates it in pitch's cache and prints it. Everything intermediate goes there (plan, captures, recordings, frames, stills, scenes, voice scripts and clips, voice tries, spare music, shims, sample fixtures), never into the project;
- `$E` is the Electron path from `setup.py --electron`. Run browser scripts as `$E $SK/scripts/<name>.cjs`.

**Where things live:** `steps/` holds one file per stage, `recipes/` holds topic references, `scripts/` the tools, `blocks/` reusable scene mechanics, `template/` the scene engine, and `assets/sfx/` the sound effects.

## Ground rules (they hold at every step and beat everything else)

- **The project's own rules come first** (`CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING`, license and data notes).
- **Local and private.** Nothing about the project leaves the machine, except the narration text when the user picked a cloud voice. Never send code, screenshots, data or file names anywhere. Read no `.env*`, keys, credentials or private data. `voice.py` reads its own keys (environment, `~/.config/pitch/.env`, then `./.env`, read only) and never prints them.
- **Real, not fake.**
  - Show the real product, real output and real project material.
  - Never invent numbers, quotes, users or features.
  - Label recreations as recreations, and use demo data for anything about people.
- **Run only safe things:**
  - the project's own documented commands, in the project or a sandbox copy;
  - servers on localhost only, stopped by process id at the end;
  - never deploy, publish, push, apply, delete or `sudo`.
- **Ask first** before installing anything, and before spending money or more of a free quota than planned.
- **Write only into `$WORK` and `demo-output/`.** Run every `uv` command with `--no-project`. At the end `git status` may show only `demo-output/` as new.
- **No commits.** Suggest adding `demo-output/` to `.gitignore`; never edit it yourself.
- **Nothing is done until `scripts/gate.py` passes** (`steps/deliver.md`).
- **Look before you render.** Never run `render.cjs` until the stills gate in `steps/render.md` passes on a fresh `stills.cjs` sheet.
- **Plain copy, no template looks:** follow the anti-slop banlists (copy in `steps/plan.md`, visuals in `steps/design.md`); no emoji unless the project uses them.

## Before step 1: one quiet pre-flight

If the current folder is not a project (no git root, no manifest or source files), ask once for the project's path and stop. Don't go searching the disk for it.

```bash
python3 $SK/scripts/setup.py
python3 $SK/scripts/voice.py --probe
python3 $SK/scripts/setup.py --work-dir .
python3 $SK/scripts/gate.py --snapshot-repo . --out $WORK/repo-baseline.json
```

- Checks ffmpeg, Node 20+, Python 3.10+, the render runtime and the voice options, and makes `$WORK`.
- The snapshot records tracked files the user had already modified, so the gate at delivery fails only on what this run changed.
- Say nothing about it unless the user has to act: the runtime is missing, or they want a voice and none is ready (`steps/plan.md`). Otherwise it all goes into the one plan card.
- If the runtime is missing, ask, then run `setup.py --install`: the bundled headless browser, Electron + GSAP, about 100 MB, installed into the shared cache (`<cache>/pitch/runtime-<hash>`, or `$PITCH_RUNTIME_DIR`), never into the project or its `node_modules`. An old `$SK/runtime/` is still found. `setup.py --clean` removes stale `runtime-*` folders; `--clean-work` clears scratch folders.

## The steps

Work through them in order. **Read a step's file when you start that step, not before.** Each step says which recipes it needs.

| Step | File | Produces |
|---|---|---|
| 1. Read the project | `steps/read.md` | `## Vision` in `$OUT/plan.md` |
| 2. Capture real material | `steps/capture.md` | screenshots and terminal recordings in `$OUT/work/` |
| 3. Plan the story | `steps/plan.md` | storyboards, voice scripts, music and sound picks |
| 4. Design the look | `steps/design.md` | `## Design` in the plan |
| 5. Build the scenes | `steps/build.md` | `$OUT/work/<type>/scene.html` |
| 6. Check | `steps/check.md` | contact sheets, fixes |
| 7. Render | `steps/render.md` | `$OUT/<type>.mp4`, verified |
| 8. Voice and captions | `steps/voice.md` | `$OUT/<type>-vo.mp4`, word timings |
| 9. Deliver | `steps/deliver.md` | thumbnails, subtitles, titles, the report |

**Any voiced video is built audio-first, in this order:** (1) write the timed script, (2) generate the voice-over and measure the real `.wav` lengths, (3) lock the scene boundaries to the beat grid around those lengths, (4) build the scenes and render. So step 8's voicing runs right after the script is written in step 3. Never guess voice lengths first and squeeze the audio into scenes that are already cut. When something misbehaves, read `recipes/gotchas.md`.

**Edits after a render** ("swap the song", "scene 3 is too slow", "now a 9:16 Short", "a README GIF"): when `$WORK` already holds a plan, read `steps/revise.md` and rerun only the affected stage.
