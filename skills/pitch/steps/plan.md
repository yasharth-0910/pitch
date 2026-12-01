# Step 3: Plan the story

Read the structure for each video type: `recipes/short.md`, `recipes/teaser.md`, `recipes/demo.md`. If a dial is set, read `recipes/presets.md`.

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

At effort `standard` and up, show the user the hooks and the shot list before building. At `max`, offer 2 or 3 hooks to pick from.
