# Step 5: Build the scenes

For each video (a voiced one only after its voice clips exist and its scene times are locked, `steps/plan.md`):
1. Copy `$SK/template/` to `$WORK/<type>/`.
2. Copy in fresh from the skill, every time: the file `python3 $SK/scripts/setup.py --gsap` prints (`gsap.min.js`), `$SK/blocks/motion.js`, any other block used (`terminal.js`, `captions.js`, `dither.js`, `wall.js`, `polarity.js`, `browser.js`, `ui-stage.js`; load them after `motion.js`), the captures (`shots/`), recordings (`.rec.js`), word timings (`-words.js`), the fonts (the project's own files, or `$SK/assets/fonts/` copied as `fonts/` with `<link rel="stylesheet" href="fonts/fonts.css">` in the head) and the music.
3. Set `CONFIG` in `scene.js`:
   - size and fps from `config.json`;
   - `out: "<absolute path of $OUT>/<type>.mp4"` (the page lives in `$WORK`, so a relative path would miss the project);
   - `music`, `audioFrom`, `bpm` (from the composer's cues or `beatgrid.py`);
   - `poster`.
4. Write the design into the CSS.
5. Replace the example scenes.

Scene cuts in `scene.js` are the same numbers as the script's `scenes`.

## Helpers

These are mechanics only; their look and motion come from the design.

| Helper | What it does | Reference |
|---|---|---|
| `crop()` | camera moves on a screenshot | |
| `ringAt()` | puts the project's mark on an exact UI element | |
| `capIn` / `capOut` | captions word by word, with `WORD_IN` / `WORD_OUT` | |
| `typeIn` | typing | |
| `show` | switches screenshots | |
| `b(n)` | the time of beat n | |
| `sfx(name, t)` | a sound effect at a time | `recipes/sound.md` |
| `Motion.*` | the move catalog | `recipes/motion.md` |
| `Terminal.mount` | plays back a terminal recording | `recipes/capture.md` |
| `Captions.mount` | word-synced captions | `recipes/captions.md` |
| `Dither.wipe` / `Dither.field` | seeded pixel-dither dissolves and an ambient floor/edge field on a canvas | top of `blocks/dither.js` |
| `Wall.mount` | 3D perspective wall of real screenshots, drifting columns | top of `blocks/wall.js` |
| `Polarity.mount` / `.counter` | crisp 3-color polarity flips; `01 / 03` counters with real labels | top of `blocks/polarity.js` |
| `Browser.mount` | browser chrome, URL typing, cursor click on the real CTA with a ripple | top of `blocks/browser.js` |
| `UIStage.mount` | a real capture or frame sequence staged in a lit 3D world: tilt, shadow, vignette, cursor and ripple, smooth scroll, match-cut lift-off | top of `blocks/ui-stage.js` |

## Craft

- **The hook decides everything.** Lead with the viewer's problem or the product's most surprising true detail.
- **Clear to a stranger.** After one viewing they know what it does, who it's for and where to get it. Name the product early.
- **Show it working:** cursor moves, typing, results appearing, zooms into the moment that matters.
- **Readable.** Each line stays settled about 0.3 s per word. `short` captions are 68 to 84 px at 1080 wide.
- **`short` safe zone:** readable text only between 13% and 80% of the height, and out of the right 140 px in the lower half.
- **Transitions:** the old content goes out, then the new comes in. No muddy crossfades of two busy layouts.
- **Masks contain their scene:** everything a mask (iris, mask wipe, shutter) reveals lives inside the masked element. Anything outside it (an SVG overlay, a canvas) starts after the reveal ends.
- **Every frame is postable,** the poster above all.
- **Seekable or it doesn't exist:** the blocks are pure functions of time; anything you add must be too (no `Math.random`, `setTimeout` or CSS animations).

## Framing marks for the audit

`stills.cjs --audit` measures real boxes. Keep text, badges, stamps, terminals and cards fully inside the frame, text unclipped inside its box, content spanning at least 18% of the frame, foreground things (text, counters, cards, screenshots, persistent top or bottom bars) clear of each other, and the stage inside the template's `#fit` wrapper. Opt-outs, only where it is really meant:
- `data-pitch-bleed="true"`: decoration that runs off the frame (a tilted wall, a marquee, a glow shape);
- `data-pitch-minimal="true"`: a deliberately sparse beat (a punchline, an end card);
- `data-pitch-layer="bg"`: a backdrop, watermark, ambient texture or decorative shape that other things sit on;
- `data-pitch-overlap="ok"`: something meant to sit on top (a cursor, a caption over footage);
- `data-pitch-overlay="ok"`: a mark drawn over a screenshot on purpose. Prefer marking the live page at capture (`capture.cjs --highlight / --strike / --underline`) or rebuilding a table in HTML: a line placed over a flat PNG drifts off the pixels it means.

The shipped blocks already mark their own layers (motion.js effect layers and cursor, browser.js cursor, wall.js, dither.js, captions.js, ui-stage.js and the studio moves).

Fix the layout first. Never add these just to quiet a real problem.

Preview by opening `scene.html` in a browser, or `scene.html?t=12.5` for one frame.
