# Step 3: Plan the story

## Turn the user's words into settings

Users rarely name flags. Map what they say, then confirm with the plan card below.

| They say | Archetype | Music | Voice + style | Motion, pacing | Effort |
|---|---|---|---|---|---|
| "sick fast video", "make it hype", "go crazy" | `kinetic-mono` | `kinetic` (`phonk` only if they ask for it) | `Fenrir`, "fast, punchy, grinning" (or none in a `short`) | `wild`, slams on beats | `standard` |
| "Apple-clean", "premium", "minimal and polished" | `hardware-clean` | `ambient-pulse` or `calm` | `Algieba`, "calm, warm, precise" | `calm` to `bold`, long holds | `standard` |
| "Linear / Vercel look", "crisp", "sharp dark UI" | `swiss-editorial` (dark: ink as background) | `minimal-tech` | `Iapetus`, "clear, confident, even" | `bold`, cuts on bar lines | `standard` |
| "chaotic hacker energy", "terminal vibes", "cyberpunk" | `terminal-noir` | `breakbeat` or `dnb` | `Algenib`, "low, dry, quick" | `wild` to `insane` | `standard` |
| "chill founder walkthrough", "no hype", "just explain it" | `swiss-editorial` (light) or `hardware-clean` | `jazz-hop` or `lofi` | `Umbriel`, "relaxed, conversational, unhurried" | `calm`, demo | `standard` |
| "fun", "playful", "for gamers" | `arcade-punch` | `chiptune` or `uk-garage` | `Puck`, "playful, bright, quick" | `bold` | `standard` |
| "retro", "pixel", "8-bit" | `brutalist-pixel` | `chiptune` | `Sadachbia`, "lively, quick" | `bold` | `standard` |
| "serious", "enterprise", "trustworthy" | `swiss-editorial` | `minimal-tech` or `cinematic` | `Schedar`, "even, measured" | `calm` | `standard` |
| "quick one", "just a short" / "go all out", "make it perfect" | | | | | `quick` / `max` |
| "no voice" / "music only", "no music", "use my track x.mp3", "like ./ref.mp4" | voice `none` (only when they say so); music none; the user's track; `--ref` | | | | |

The project's brand and the honesty rules still win over every row. When the user's words don't name a look, pick the archetype from the project's domain (`steps/design.md`), never a default; `brutalist-pixel` only when they ask for pixel, retro or 8-bit, or the project is.

## One stop before building

Probe quietly first (the pre-flight in `SKILL.md`), and list `demo-output/rec/`: every `.mp4` / `.mov` there is the user's own footage, to probe with `clips.py` and name in the `Proof` row (`steps/capture.md`). Interrupt before planning only if something needs the user's hands: the runtime install, or a voice they asked for that has no setup. Otherwise ask once: angle and hook, format, duration and voice all go in the one plan card below. No chain of separate questions.

If `demo-output/` already holds an earlier run's files that this run will replace, archive them before you render, into a fresh timestamped folder so a second run never overwrites the first run's backups (`social-card.png`, `teaser-thumb.jpg`); subfolders (`rec/`, `docs/`) are not touched:

```bash
ARCH="$WORK/old/$(date +%Y%m%d-%H%M%S)"; mkdir -p "$ARCH" && find "$OUT" -maxdepth 1 -type f -exec mv {} "$ARCH"/ \;
```

If the current folder has no project or git root, ask once for the project path instead of searching around for it.

## Three taste questions (ask them with the plan card, once)

Ask all three together, each with your recommended answer from the project's domain, the user's words and the history, so "go" accepts all three:

1. **Reveal archetype and motion intensity:** one of `fragmented-dark`, `cause-effect`, `physical-mechanism`, `editorial-broadsheet`, `lab-notebook` (`recipes/archetypes.md`), and the dial `editorial`, `kinetic` or `studio-3d` (`recipes/motion.md`).
2. **Palette and polarity:** the project's colors in the three roles, and where the surface flips (dark to light, paper to ink). Never 40 s or more on one surface.
3. **Signature metaphor or a reference video:** the one object or move that carries the idea (a gate, a filter, a scanner, a press), or a `--ref` video whose feel to borrow.

The answers fill the `Taste` row. Music follows from the archetype (`compose.py --archetype`) unless the user names a genre or brings a track.

## The plan card (show it before building)

Seven lines plus the hooks, nothing else. Fill it from what you read, `voice.py --probe` and the table above:

```
Format   short 20 s + demo 90 s · effort standard · motion bold
Taste    fragmented-dark · studio-3d · ink to paper at the reveal · signature: the scanner bar
Look     terminal-noir · accent #39ff88 (from tailwind.config.js) · logo public/logo.svg
Sound    noir-minimal 108 BPM D minor (--archetype fragmented-dark) seed 12 · sfx on the scans
Voice    Gemini Algenib "low, dry, quick" (ready)
Proof    1) `tool convert sample.md` output  2) the diff it writes  3) README benchmark, with its caveat  (or: rec/gameplay.mov 12-20 s via clips.py, a record.cjs run of the login)
Say      go · faster · calmer · music only · elevenlabs · max effort · use ./ref.mp4 · other look
```

## The Voice row (never skipped, never silently "no voice")

Every card has a `Voice` row. Fill it from `voice.py --probe` and the user's words. Write `music only` only when the user asked for music only or no voice.

If `--probe` shows no ready neural voice (`voicestudio` and `gemini` both not ready), and the user has not already chosen, **ask whether they want voiceover** and show all six options:

1. **VoiceStudio:** free local neural voice. Start the app if it is installed.
2. **Gemini 3.8 TTS:** 30+ voices, free tier. Needs `GEMINI_API_KEY` in `~/.config/pitch/.env`.
3. **ElevenLabs:** paid, opt-in. Needs `ELEVENLABS_API_KEY` in `~/.config/pitch/.env`.
4. **Your own recording:** a local `.m4a`, `.wav` or `.mp3` file.
5. **OS built-in voice:** `say` or `espeak-ng`, offline, basic.
6. **Music only:** no voiceover.

If a neural voice is ready, put it in the row and let the user override it.

**API key safety (hard rule).** Never ask the user to paste an API key into chat. Never tell them to put a key in the target repository's `.env` (an existing `./.env` is read, never written). If `--probe` lists `commented_keys`, the key is there but still commented out: tell them to remove the leading `# ` from that line. If they pick Gemini or ElevenLabs and `--probe` shows no key:
1. Run `python3 $SK/scripts/voice.py --init-env`. It creates the file if missing (never overwrites) and prints only its path.
2. Tell them to run `python3 $SK/scripts/voice.py --set-key gemini` (or `elevenlabs`) in their own terminal, which asks for the key without showing it. Or open that file (macOS: `open -e ~/.config/pitch/.env`), paste the key after the matching `=` and save. Then reply `done`.
3. Run `voice.py --probe` again and check the provider says ready. Do not read the file's contents.

**If they paste a key into chat anyway,** don't repeat it back. Save it to `~/.config/pitch/.env` by piping it into `voice.py --set-key <provider>` on stdin (a heredoc, never as a command-line argument), and tell them once that the key is still in this chat's history, so they may want to rotate it.

Wait for "go" or an override, apply it, and only reprint the card if something changed. If no one can answer, go with the card and say so in the report. ElevenLabs, extra Gemini requests and installs still need their own yes.

## Hooks: no clichés

Option 1, the one you recommend, opens on something concrete pulled from the repo: an artifact it makes, a failure it prevents, real command output, or a hard number. Never recommend a generic buzzword line first: "100% OFFLINE", "NO TELEMETRY", "BLAZINGLY FAST", "REVOLUTIONARY", "GAME-CHANGING", "NEXT-GEN", "SUPERCHARGE".

## Copy rules (anti-slop)

Never use: "revolutionize", "supercharge", "next-gen", "seamless", "built for modern teams", "all-in-one", "game-changer", "unleash", "unlock", "elevate", "empower", "effortless", "cutting-edge", "revolutionary". Say what it does, with a real verb and a real noun from the project ("turns a README into a 20 s Short", "answers in 0.8 s on a laptop", with the caveat). No emoji unless the project uses them.

Read the structure for each video type: `recipes/short.md`, `recipes/teaser.md`, `recipes/demo.md`. If a dial is set, read `recipes/presets.md`.

If there is a reference (`$WORK/ref/ref-style.json`), pace from it: use its average and shortest shots for this video's scene lengths, its `cuts_per_10s` for cut density, and its `audio.bpm` (when present) as the tempo for a composed track. Take the shape of its energy curve for where the peak goes. Never copy its shots or text.

## Add to `plan.md`, per video

- **Scenes:** times and what's on screen. Cuts sit on the music's beats.
- **The hook** (first 2 seconds, never later than 2.5 s): the viewer's problem, or the product's most surprising true detail. Use a hook type the history (the path `python3 $SK/scripts/setup.py --history` prints) hasn't used.
- **Voice lines,** with start times, or "no voice".
- **Music:**
  - the user's track, analysed with `beatgrid.py`;
  - or a composed track: name the genre and seed, from `recipes/music.md`;
  - or none.
- **Sound effects** on the key moves (`recipes/sound.md`).
- **Captions:** synced, a style, or none (`recipes/captions.md`).
- **Open questions** for the user: meaning, claims, permissions.

## Voice scripts

- **Pace:** `short` about 2.5 words a second, at most 60 words; `demo` about 2.3 words a second.
- **Launch teasers** (a `teaser`, or any voiced launch cut): the hook lands within 2.5 s, the product name within 6 s, and the cut runs 28 to 35 s (about 65 to 80 words voiced) by default. A 42 s or longer walkthrough is a `demo`: make one only when the user asks for it. No slow build-up before the hook, no title card before the first real frame.
- **Words and text together:** on-screen text that matches a spoken word (the name, a number, the key line) finishes revealing on that word or slightly before it, never after (`recipes/motion.md`, "Reveals land with the word").
- **Timing:** start times at this point are a rough order, not the cut. Edit like film, not like slides: a line may run over several quick cuts (an L-cut, where the voice carries on over the next shots, or a J-cut, where it starts under the shot before), and a scene may have no line at all (a 2 to 4 s motion showcase). Mark both, so `mix.py` checks what you meant:
  - a line over several scenes: `"scene_span": ["proof-a", "proof-c"]` (or `"scenes": [...]`); it must start in the first and end in the last;
  - an intended quiet beat: `"visual_hold": true` (or `"hold": true`) on the scene, or `"visual_holds": [[from, to]]` in the script. It doesn't count as dead air.
- **Content:** the voice says what the screen shows, never the caption word for word. In a `short` the captions must carry the message alone, for people watching muted.
- **Saved as** `$WORK/<type>.json`:
  ```json
  {"voice": "", "end": 22.0,
   "scenes": [{"id": "hook", "start": 0, "end": 4.0}, {"id": "proof-a", "start": 4.0, "end": 6.2},
              {"id": "proof-b", "start": 6.2, "end": 8.4}, {"id": "showcase", "start": 8.4, "end": 11.4, "visual_hold": true}],
   "holds": [],
   "lines": [{"t": 0.3, "scene": "hook", "text": "..."}, {"t": 4.2, "scene_span": ["proof-a", "proof-b"], "text": "..."}]}
  ```

## Audio first (every voiced video: `short`, `teaser` or `demo`)

Do these in order, before any scene is built:
1. **Write the script** above.
2. **Voice it now** (`steps/voice.md`, "Voicing") and read the real clip times `voice.py` prints.
3. **Lock the scenes around those lengths.** Each scene is: 0.2 to 0.6 s of breath, the clip, at least 0.3 s of tail, then rounded up to the next beat (`beatgrid.py` for a track, `60 / bpm` for a composed one). Write `scenes`, each line's `t` and `scene`, and `end` into the script. Compose the music to that total length.
4. **Then** design, build and render to those boundaries.

Never estimate voice lengths and squeeze the audio into pre-cut scenes. `mix.py` fails the mix when a line starts before its scene, spills past it, overlaps another, or leaves more than 3.5 s of quiet. A musical break or visual showcase you mean to keep goes in `"holds": [[from, to]]` or on its scene as `"visual_hold": true`; a line that bridges cuts gets `"scene_span"`. Spoken length varies a lot by provider; the system voice runs long.

At effort `standard` and up, show the user the hooks and the shot list with the plan card. At `max`, offer 2 or 3 hooks to pick from.

**Pacing:** never a uniform scene length. Follow the archetype's pacing curve; at `max`, lock slams (~0.8 s) and proof beats (~1.8 s) to the beat grid.
