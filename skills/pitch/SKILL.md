---
name: pitch
description: Turn the project in the current folder into honest, original videos about it, made from the real product - a vertical Short (about 20 s), a landscape teaser (about 30 s) and a voiced product demo (1 to 5 min) - with music, an optional voice-over (local VoiceStudio, Gemini free tier, or the system voice), subtitles-ready scripts, posters, titles and descriptions. Reads the code and the project's vision first, captures real screens or real terminal output, and designs a look unique to the project. Use when the user asks for a demo video, launch video, YouTube Short, teaser, trailer, product video or walkthrough of their project, or types /pitch.
---

# Pitch

Make videos about the project in the current folder, from the real product, in a look made for this project alone.

| Type | Format | Length (default, max) | Led by | Voice |
|---|---|---|---|---|
| `short` | 1080x1920 | 20 s, 60 s | the music's beat | optional |
| `teaser` | 1920x1080 | 30 s, 60 s | music | none by default |
| `demo` | 1920x1080 | 90 s, 5 min | the voice | yes |

Default: `short` and `demo`. The user can name types, a length, a tone, a focus (a feature or version), a music file, a voice provider and voice name, or "no voice". Limits and defaults live in `config.json`.

Two dials, in plain words or by name (details in `$SK/recipes/presets.md`, read it when either is set):
- **motion:** `calm`, `bold` (default), or `wild` (kinetic type, whip pans, flips, punches, flashes on the drop; uses `$SK/blocks/motion.js`).
- **effort:** `quick` (one Short, fast), `standard` (default), or `max` (all three types, two design directions compared, extra review passes).

Shortcut skills set these for the user: `/reel-short`, `/reel-hype` (wild), `/reel-demo` (calm, voiced).

Paths below:
- `$SK` is this skill's folder (the folder holding this file);
- `$OUT` is `demo-output/` in the project root.

Scripts are in `$SK/scripts/`, the scene engine in `$SK/template/`, reusable mechanics in `$SK/blocks/`, story structures and capture notes in `$SK/recipes/`.

## Ground rules (these beat everything below)

- **Read the project's own rules first** (`CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING`, license and data notes) and follow them. They win over this skill.
- **Local and private.** Nothing about the project leaves the machine:
  - the only exception is the narration text, when the user picked a cloud voice;
  - never send code, screenshots, data or file names anywhere;
  - read no `.env*`, keys, credentials or private data folders (the voice key is read by `voice.py` itself from the environment or `$SK/.env`, never printed).
- **Real, not fake.**
  - Show the real product, real output, real project material.
  - Never invent numbers, quotes, users or features.
  - Label recreations as recreations. Use demo or placeholder data for anything about people.
- **Run only safe things:**
  - the project's own documented commands, in the project or a temp folder;
  - servers on localhost only, stopped by process id at the end;
  - never deploy, publish, push, apply, delete or `sudo`. The scripts refuse risky commands too.
- **Ask before installing anything** (project dependencies, the runtime, tools), and before anything that costs money or uses up a free quota beyond the plan.
- **Never write into the project** except `demo-output/`. In particular, run every `uv` command with `--no-project` (inside a project with a `pyproject.toml`, plain `uv run` creates `.venv/` and `uv.lock` there), and run the project's code from a sandbox copy in `$OUT/work/` when it needs building or writes files. Check `git status` at the end: only `demo-output/` may be new.
- **No commits.** Leave git to the user. Suggest adding `demo-output/` to `.gitignore`; don't add it yourself.
- **Copy reads like a person wrote it:** plain words, no hype ("revolutionary", "seamless", "unleash"), no emoji unless the project uses them.

## 0. Check the tools

```bash
python3 $SK/scripts/setup.py
```

It checks ffmpeg, Node 20+, Python 3.10+, the render runtime (Electron + GSAP) and the voice providers.

- If the runtime is missing, ask the user, then run `python3 $SK/scripts/setup.py --install` (about 100 MB download, into `$SK/runtime/` only).
- `python3 $SK/scripts/setup.py --electron` prints the Electron path. Call it `$E`, and run browser scripts as `$E $SK/scripts/<name>.cjs ...`.

**Choosing the voice.** `auto` uses VoiceStudio if it's running, then Gemini if a key is set, then the system voice. ElevenLabs (paid) is only used when chosen. Tell the user which one will be used; for Gemini, how many requests are left today.

If only the system voice is available and the videos need a voice, **ask the user once** before step 8, in plain words. `voice.py status` prints exactly what's ready, what else exists, what each costs and how to set it up; pass that on in a short list:
- use the system voice now (free, local, sounds basic);
- start the VoiceStudio app (free, local, much better; its default model is non-commercial);
- set `GEMINI_API_KEY` for Gemini's free tier, about 10 voice-overs a day;
- set `ELEVENLABS_API_KEY` for ElevenLabs (paid per character; the character count is shown first).

Keys go in their shell environment or in `$SK/.env`. **Never ask them to paste a key into the chat**, and never write one yourself. Their choice can be saved with `setup.py --voice NAME`. If they can't be asked (a non-interactive run), use the system voice and say so in the report.

**Trying voices:** `voice.py voices --provider P` lists a provider's voices, and `voice.py try "<line>" --provider P --voice V` writes one sample to `demo-output/voice-tries/` to compare. Gemini uses 1 request per try, and ElevenLabs needs `--yes`. Offer this when the user asks for a different voice; set the chosen one as `"voice"` in the script.

## 1. Understand the project and its vision

Read it like a new user, an engineer and its author:
- **Product:** README, docs, website folder, manifests, entry points, routes and screens, CLI commands, examples, tests that show real use.
- **Vision and status:** roadmap, changelog, decision records, design docs, issues and TODOs, benchmark or eval reports, and the git log (read only: the first and the recent commits).
- **Identity:** exact colors and fonts from its CSS or theme, logo, the name and what it means, tagline, its own copy and tone, and the visual world of its subject and its users.

Skip build output, lock files, `.git/` internals, `.env*`, keys, credentials and private data.

Write `$OUT/plan.md`, starting with `## Vision`:
- what it is, in one sentence;
- who it's for, and the moment they hit the problem;
- how they cope today;
- the idea and principles behind it;
- **the honest current status**: what works, how mature, real numbers with caveats, platforms, price, what's missing;
- what's next (the future vision);
- the one-line conclusion;
- what sets it apart;
- the 2 to 4 real flows worth showing.

Every claim in the videos must trace back to this section.

## 2. Capture real material

Find the project type in `$SK/recipes/capture.md` and follow its steps. Every type falls back down the same ladder:

1. **Run it and capture live.**
2. **Use media already in the repo.**
3. **Rebuild faithfully from source,** labeled as a recreation.
4. **Ask the user** for screenshots or a recording, with an exact shot list.
5. **Tell the story from real code and output.**

Tools:
- **Web UI:** `$E $SK/scripts/capture.cjs $OUT/work/shots.json`. It works on localhost and local files only, uses click/type steps, and scans each page for keys, tokens, emails and phones first. A match skips the shot and names the pattern.
- **CLI:** `python3 $SK/scripts/term.py $OUT/work/session.json`. It records real commands in a pseudo-terminal with timing and colors, refuses risky commands, and scans the output the same way. Play recordings with `$SK/blocks/terminal.js`.

Look at every capture yourself. Choose crop regions by eye, as `[x, y, w, h]` fractions of the image, and note them in the plan.

## 3. Plan the story

Add the storyboards to `plan.md`, using the structure for each type in `$SK/recipes/<type>.md`:
- scenes with times and what's on screen;
- the voice lines with start times;
- the music (a user's file analysed with `beatgrid.py`, or a synthesized track; see `$SK/recipes/music.md`);
- anything you are unsure of (meaning, claims, permissions) for the user to check.

Voice scripts:
- **Pace:** `short` about 2.5 words a second and at most 60 words; `demo` about 2.3 words a second.
- **Timing:** one line per scene, starting 0.2 to 0.6 s after the cut and ending before the next line.
- **Content:** the voice says what the screen shows and never reads the caption word for word. In a `short`, captions must carry the message alone, since many people watch muted.
- **Storage:** save as `$OUT/work/<type>.json`, with `{"voice": "", "end": <seconds>, "lines": [{"t": <start>, "text": "..."}]}`.
- **Voice-led videos (`demo`): voice them now, before building scenes.** Run step 8's `voice.py speak` right after writing the script, read the line times it prints, move each line's `t` and the scene cuts so no line runs into the next, and only then build. Beat-led videos (`short`, `teaser`) can be voiced after rendering. Spoken length varies a lot by provider (the system voice runs long).

## 4. Design pass (before any scene code)

The template has no look. Design this project's video from its own brand, subject and users, and write `## Design` in the plan:
- **Palette:** 4 to 6 named hex values, from the project's CSS or brand where it has them. One accent, used only where the eye should go.
- **Type:** the project's fonts (copied locally), or a face chosen for its subject. Decide how captions sit and move.
- **Framing of real screens:** chosen for this product. For example a device, a bare crop, floating sheets, a terminal, a browser, a phone, a blueprint, or split screens.
- **One signature device** that belongs only to this project and carries its core idea (a mark, a motion, an object from its world). It's the one memorable thing; keep the rest quiet.
- **Motion vocabulary:** entrances, camera moves and transitions that match the product's feel.
- **Sound:** tempo and mood, and which moments get a hit.
- **End card:** built as the conclusion, not a logo slide.

Originality check:
1. Read `$SK/state/history.md` if it exists (the user's earlier demos; it starts empty and is created on the first delivery). The new design must differ from every entry in palette, framing, signature device, hook type and transitions.
2. Avoid the generic AI-made defaults, unless the project's own brand already is one:
   - cream with a serif and a terracotta accent;
   - near-black with one neon accent;
   - 01/02/03 markers on content that is not a sequence;
   - all-caps eyebrow labels;
   - identical rounded cards with soft grey shadows;
   - decorative gradient washes.
3. If a part could belong to any product's video, change it and note what changed.

## 5. Build the scenes

For each video:
1. Copy `$SK/template/` to `$OUT/work/<type>/`.
2. Copy `$SK/runtime/node_modules/gsap/dist/gsap.min.js` in, plus the captures (`shots/`), any blocks used (for example `terminal.js` and the `.rec.js` recordings) and local font files.
3. Set `CONFIG` in `scene.js` (size and fps from `config.json`, `out: "../../<type>.mp4"`, music, `audioFrom`, `bpm`, `poster`).
4. Write the design into the CSS.
5. Replace the example scenes.

Helpers in `scene.js` (mechanics only; their motion and looks come from the design):
- `crop()`: camera moves on a screenshot;
- `ringAt()`: places this project's mark on an exact UI element;
- `capIn` / `capOut` with `WORD_IN` / `WORD_OUT`: captions word by word;
- `typeIn`: typing;
- `show`: switching screenshots;
- `b(n)`: beats.

Craft rules:
- **The hook decides everything** (first 2 seconds). Lead with the viewer's problem or the product's most surprising true detail. Use a hook type the history hasn't used.
- **Clear to a stranger.** After one viewing they know what it does, who it's for, and where to get it. Name the product early.
- **Show it working:** cursor moves, typing, results appearing, zooms into the moment that matters.
- **Readable.** Each line settled about 0.3 s per word. `short` captions 68 to 84 px at 1080 wide.
- **Short safe zone:** readable text only between 13% and 80% of the height, and out of the right 140 px in the lower half (platform buttons).
- **Transitions:** old content out, then new in. No muddy crossfades of two busy layouts.
- **Every frame postable**, especially the poster.

Preview: open `scene.html` in a browser, or `scene.html?t=12.5` for one frame.

## 6. Check before rendering

```bash
$E $SK/scripts/stills.cjs $OUT/work/<type>/scene.html $OUT/work/stills-<type> <t1> <t2> ...
```

- **Times to pick:** each scene settled, each exit end and next entry start, and the poster.
- **Read `sheet.png`** (vertical videos get the safe zone drawn on it) and fix overflow, collisions, contrast, orphan words and empty frames.
- **Long videos:** check pacing with a partial render: `render.cjs <scene.html> --from 20 --to 35`.

## 7. Render

```bash
$E $SK/scripts/render.cjs $OUT/work/<type>/scene.html
```

How it works:
- frames stream straight into ffmpeg, so there's no disk cost;
- the page is only ever seeked forward in time; the poster comes from a second fresh copy of the page;
- it prints a time estimate, about 0.05 s per frame on a fast laptop;
- run anything over a few minutes in the background, watched by process id.

Then verify the file:

```bash
ffprobe -v error -count_frames -show_entries stream=codec_type,width,height,nb_read_frames:format=duration -of compact <file>
```

- frames should equal duration x fps;
- a frame pulled at a known time should match the plan;
- frame 0 should be the poster.

## 8. Voice

```bash
python3 $SK/scripts/voice.py speak $OUT/work/<type>.json [--provider voicestudio|gemini|os]
python3 $SK/scripts/mix.py $OUT/<type>.mp4 $OUT/work/<type>.json $OUT/<type>-vo.mp4 [--target youtube|social]
```

What `voice.py` does:
- **Caching:** unchanged lines cost nothing.
- **Request count:** it prints how many requests it will send before sending.
- **VoiceStudio and Gemini** voice the whole script in as few requests as their size limits allow, then cut it into lines (VoiceStudio by exact character timings, Gemini at the pauses).
- **The system voice** goes line by line.

Rules:
- **Gemini** (free tier: 3 requests a minute, 10 a day per model, reset at midnight Pacific):
  - plan at most 1 request per video, or per chapter for long scripts;
  - ask the user before any redo;
  - if the budget is gone, deliver without voice and say when it resets.
- **VoiceStudio:** remind the user its default model is non-commercial, so commercial videos need a commercial engine chosen in its app.
- **ElevenLabs:** paid. `voice.py` prints the character count and sends nothing without `--yes`; ask the user with that count first.
- **Voice cloning:** only of the user's own voice, or one they have permission to use.
- **Disclosure:** say in the description when the voice is AI.

`mix.py` sets voice and music to the same loudness, dips the music a fixed amount under each line, normalizes to the platform target (`youtube` -14 LUFS, `social` -16) and keeps true peaks under -1 dB. It prints the voice-over-music gap for every line with a verdict (aim 9 to 14 dB) and the file's loudness; if lines say "music too loud" or "too quiet", change `duck_db` in `config.json` and run it again. `--levels` prints the same check without writing.
- **The system voice:** the first line can take minutes while the OS loads a voice; `voice.py` prints progress per line.

## 9. Deliver

Into `$OUT/`:
- `<type>.mp4`, `<type>-vo.mp4` and `<type>.jpg` (the poster);
- **`<type>.txt`:** title (under 60 characters), description (what it is, who it's for, the link, credits, AI-voice note), chapters for `demo` (`0:00 Intro` ...), a short caption and 3 to 5 tags for `short`;
- **`<type>.srt`:** subtitles from the voice script timing (`python3 $SK/scripts/subtitles.py $OUT/work/<type>.json`).

Then:
- **Append to `$SK/state/history.md`** (create the folder and file if missing): date, project, video types, hook type and line, palette hexes, fonts, framing, signature device, transitions, music (source, tempo), voice (provider, name).
- **Report to the user:**
  - where each file is;
  - the angle in one sentence;
  - the storyboard with times;
  - the ffprobe numbers you saw;
  - voice requests used and left;
  - what you could not check yourself (you can't hear: ask them to listen to the voice and music);
  - how to preview, and how to redo one line or one scene.

## Gotchas

- **Seek forward only.** GSAP timelines with a `fromTo` in and a `to` out on the same property can render wrong after a backward seek. `render.cjs` and `stills.cjs` only seek forward (stills sort their times); keep one in and one out tween per element and property, and give `fromTo` tweens that bring something in `immediateRender: false` if anything earlier touches the same element.
- **First runs download things:** `uv run --no-project --with numpy` fetches numpy once (can take minutes on a slow link); say so before starting music synthesis.
- **`uv` and shims:** never name a shim `python` in a folder on PATH and then call `uv run --python ...` from it (uv finds the shim and recurses). Give uv an absolute interpreter path.
- **YouTube chapters:** the first at 0:00, at least 3, each at least 10 s long.
- **System fonts on macOS are `.ttc` collections:** you can't pick one weight from a file; copy a single-weight font file, or use the family name with `font-weight` and let the system font load locally.

- **Gemini TTS reads a style prefix out loud** ("Say calmly: ..."). Send plain text only; steer the tone with punctuation and short sentences.
- **ffmpeg trims:** use `atrim=a:b,asetpts=PTS-STARTPTS` before fades. An output `-ss` with an `afade` uses the source clock and can fade the whole clip to silence.
- **`alimiter` auto gain:** it defaults to `level=1`, which pushes the mix to 0 dB. Use `level=0`.
- **Short inputs end the mix:** `amix` and `sidechaincompress` stop with their shortest input. Pad the voice to the video length (`mix.py` does).
- **Some ffmpeg builds have no `drawtext`.** Don't depend on it.
- **zsh does not split `$VAR` into words.** Use arrays, or pass arguments one by one.
- **A page opened over `file://` cannot `fetch()` local JSON.** Load data as `.js` files (`term.py` writes `.rec.js`).
- **Hidden scenes:** hide with `display: none` or opacity 0, not `visibility` (a child's `visibility: visible` overrides it).
- **Copied pages:** check the `<script src>` points at the new file.
- **Wait for fonts and images** before captures (`__ready`). No web fonts from a CDN: copy the font files locally.

Ideas partly adapted from /brag by latent-spaces (MIT).
