# Step 3: Plan the story

## Turn the user's words into settings

Users rarely name flags. Map what they say, then confirm with the plan card below.

| They say | Archetype | Music | Voice + style | Motion, pacing | Effort |
|---|---|---|---|---|---|
| "sick fast video", "make it hype", "go crazy" | `kinetic-mono` | `phonk` or `dnb` | `Fenrir`, "fast, punchy, grinning" (or none in a `short`) | `wild`, slams on beats | `standard` |
| "Apple-clean", "premium", "minimal and polished" | `hardware-clean` | `ambient-pulse` or `calm` | `Algieba`, "calm, warm, precise" | `calm` to `bold`, long holds | `standard` |
| "Linear / Vercel look", "crisp", "sharp dark UI" | `swiss-editorial` (dark: ink as background) | `minimal-tech` | `Iapetus`, "clear, confident, even" | `bold`, cuts on bar lines | `standard` |
| "chaotic hacker energy", "terminal vibes", "cyberpunk" | `terminal-noir` | `breakbeat` or `dnb` | `Algenib`, "low, dry, quick" | `wild` to `insane` | `standard` |
| "chill founder walkthrough", "no hype", "just explain it" | `swiss-editorial` (light) or `hardware-clean` | `jazz-hop` or `lofi` | `Umbriel`, "relaxed, conversational, unhurried" | `calm`, demo | `standard` |
| "fun", "playful", "for gamers" | `arcade-punch` | `chiptune` or `uk-garage` | `Puck`, "playful, bright, quick" | `bold` | `standard` |
| "retro", "pixel", "8-bit" | `brutalist-pixel` | `chiptune` | `Sadachbia`, "lively, quick" | `bold` | `standard` |
| "serious", "enterprise", "trustworthy" | `swiss-editorial` | `minimal-tech` or `cinematic` | `Schedar`, "even, measured" | `calm` | `standard` |
| "quick one", "just a short" / "go all out", "make it perfect" | | | | | `quick` / `max` |
| "no voice", "no music", "use my track x.mp3", "like ./ref.mp4" | voice `none`; music none; the user's track; `--ref` | | | | |

The project's brand and the honesty rules still win over every row. When the user's words don't name a look, pick the archetype from the project's domain (`steps/design.md`), never a default; `brutalist-pixel` only when they ask for pixel, retro or 8-bit, or the project is.

## The plan card (show it before building)

Five lines, nothing else. Fill it from what you read, `voice.py --probe` and the table above:

```
Format   short 20 s + demo 90 s · effort standard · motion bold
Look     terminal-noir · accent #39ff88 (from tailwind.config.js) · logo public/logo.svg
Sound    breakbeat seed 12 variant 3 · voice Gemini Algenib "low, dry, quick" (ready)
Proof    1) `tool convert sample.md` output  2) the diff it writes  3) README benchmark, with its caveat
Say      go · faster · calmer · no voice · elevenlabs · max effort · use ./ref.mp4 · other look
```

Wait for "go" or an override, apply it, and only reprint the card if something changed. If no one can answer, go with the card and say so in the report. ElevenLabs, extra Gemini requests and installs still need their own yes.

## Copy rules (anti-slop)

Never use: "revolutionize", "supercharge", "next-gen", "seamless", "built for modern teams", "all-in-one", "game-changer", "unleash", "unlock", "elevate", "empower", "effortless", "cutting-edge", "revolutionary". Say what it does, with a real verb and a real noun from the project ("turns a README into a 20 s Short", "answers in 0.8 s on a laptop", with the caveat). No emoji unless the project uses them.

Read the structure for each video type: `recipes/short.md`, `recipes/teaser.md`, `recipes/demo.md`. If a dial is set, read `recipes/presets.md`.

If there is a reference (`$OUT/work/ref/ref-style.json`), pace from it: use its average and shortest shots for this video's scene lengths, its `cuts_per_10s` for cut density, and its `audio.bpm` (when present) as the tempo for a composed track. Take the shape of its energy curve for where the peak goes. Never copy its shots or text.

## Add to `plan.md`, per video

- **Scenes:** times and what's on screen. Cuts sit on the music's beats.
- **The hook** (first 2 seconds): the viewer's problem, or the product's most surprising true detail. Use a hook type the history (`$SK/state/history.md`) hasn't used.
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
- **Timing:** one line per scene, starting 0.2 to 0.6 s after the cut and ending before the next line.
- **Content:** the voice says what the screen shows, never the caption word for word. In a `short` the captions must carry the message alone, for people watching muted.
- **Saved as** `$OUT/work/<type>.json`: `{"voice": "", "end": <seconds>, "lines": [{"t": <start>, "text": "..."}]}`.

**A voice-led `demo` is voiced now, not at the end.**
1. Run `steps/voice.md`'s "Voicing" section on the script.
2. Read the line times `voice.py` prints.
3. Move each line's `t` and the scene cuts so no line runs into the next.
4. Then go on to design.

Spoken length varies a lot by provider; the system voice runs long.

At effort `standard` and up, show the user the hooks and the shot list with the plan card. At `max`, offer 2 or 3 hooks to pick from.

**Pacing:** never a uniform scene length. Follow the archetype's pacing curve; at `max`, lock slams (~0.8 s) and proof beats (~1.8 s) to the beat grid.
