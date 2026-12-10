# Motion: the craft

Read this before building scenes at any motion level. `presets.md` says how much motion each level allows; this says how to make it good. The moves are in `$SK/blocks/motion.js`. The look (colors, type, shapes) still comes from the design pass: the same move should look different in every project.

## The motion intensity dial

Set one level per video in the design pass, next to the reveal archetype (`recipes/archetypes.md`). It decides what kind of motion the video speaks; the motion level (`calm` to `insane`, `presets.md`) still decides how much. `Motion.dial(level)` returns the camera defaults for it (`push`, `tilt`, `pan`, `parallax`, `perspective`).

| Level | Feels like | Camera | Moves | Never |
|---|---|---|---|---|
| `editorial` | crisp Swiss type, a printed page | a subtle drift only (push to 1.015, no tilt) | clean hard cuts, `maskIn`, `scan`, `highlight` + `context`, `roll` for real numbers | 3D tilt, slams, beams |
| `kinetic` | the words are the show | always moving: push to 1.03, a small tilt, a pan | beat-locked `slam`s, `scan` and `shutter` wipes, split-screen callouts (two panes, one cause and one effect), `flap` | a still frame longer than 1.2 s outside a proof hold |
| `studio-3d` | a product film shot on a set | `camera` with push 1.0 to 1.045, `perspective(1200px)` tilt, multi-plane parallax (`planes`) | `UIStage` for real screens, `layers`, `sweep` + `stamp`, `packets`, `beam`/`threads`, `waveform`, a physical object metaphor | flat full-screen recordings with a basic zoom |

The dial counts as one of the 2 or 3 families: a `studio-3d` video spends a family on the camera and the stage.

## Studio primitives (all pure functions of time)

Every one registers with `Motion.every`, so it needs `Motion.tick(t)` in `__seek` (the template already calls it), and every frame renders the same whatever the seek order.

| Move | What it does | Sound |
|---|---|---|
| `camera(sel, from, to, {push, pan, tilt, tiltTo, planes})` | the virtual 3D camera rig: a continuous push, a pan and a `perspective(1200px) rotateX/Y` tilt; `planes: [{sel, depth}]` gives multi-plane parallax (0.3 a far background, 1.6 a foreground). Chains in time order on one element | none, or a low `whoosh-long` on big moves |
| `scan(sel, at, {from, color, bar})` | optical scanner wipe: a hard bar in the signature color sweeps across and the text exists only behind it (`clip-path`, zero blur) | `scan-sweep` |
| `flap(sel, at)` | split-flap: each character flips through seeded glyphs and lands, left to right | `tactile-click` per few characters |
| `roll(sel, at, {from, to, fmt})` | slot-roll counter morph: each digit column rolls like an odometer and lands (real numbers only) | `tactile-click` on the landing |
| `highlight(sel, at)` + `context(sel, at, {from, x, y})` | a highlighter stroke behind the line that matters, then a zoom-out from that detail to the page it lives on | `paper-slide` |
| `layers(sel, at, {tilt, gap, step})` | 3D tilted layered cards: a stack fans out into a tilted spread | `paper-slide` |
| `sweep(sel, at, {gap})` + `stamp(sel, at)` | a multi-page scan sweep (a hard line runs down each page in turn), then a stamp landing with a spring overshoot (`back.out`) | `scan-sweep`, then `lock-thud` |
| `packets(sel, {lockAt, lanes, rate})` | physics barrier lock: packets stream in fixed, non-overlapping Y-lanes; the barrier slams down and blocked packets recoil and fade. Returns `hits` for sfx | `lock-thud` on lock, `tactile-click` on hits |
| `beam(paths, at, {every})`, `threads(paths, from, to)`, `shimmer(sel, at)` | SVG accents: a light segment running along a path, dashes marching along data threads, a hard thin shimmer line across a card | none, or a quiet `scan-sweep` |
| `waveform(sel, {env})` | a Canvas2D waveform, frame-stepped at 30 fps, seeded or driven by the track's energy | none |
| `UIStage.mount(el, {...})` (`blocks/ui-stage.js`) | the staged 3D UI frame: a real capture or a frame sequence in a lit 3D world (tilt, soft shadow, vignette), a vector cursor with click ripples, smooth scroll, and a match-cut zoom where one element lifts off and fills the frame (`ui.liftEnd` is the cut) | `tactile-click` on `ui.clicks`, `sub-hit` on the match cut |

**Staging real screens:** never a flat full-screen recording with a basic zoom. Put it in `UIStage` (or a `wall.js` wall, a device, a cropped component), crop away browser chrome, debug breadcrumbs and legal text before the capture goes in, and cut on `ui.liftEnd` to a scene that starts on the same element. Crop at semantic edges (a whole panel, card, window or row), never through a text column or mid-word; to keep the eye on one card, dim and blur the rest (`focus`) rather than slicing it off (`recipes/archetypes.md`, "Clean crops").

## Principles (every level)

1. **Motion explains.** Every move points at something: the result appearing, the number that matters, the line of code that changed. If a move points at nothing, cut it.
2. **Contrast makes energy.** A fast move needs a still moment next to it. Fast-slow-fast reads as rhythm; fast-fast-fast reads as noise. Hold key frames (the product name, the result) still for 0.3 s per word.
3. **Anticipation, action, settle.** Big moves get a small wind-up (2 to 4 frames the other way, or a short hold), then the move, then a settle with slight overshoot (`back.out(1.6)`, `expo.out`). Things that just start and stop look like slides.
4. **One leader per moment.** Only one element makes the big move at a time; the others follow with stagger (0.02 to 0.06 s between items) or stay still.
5. **Cut on action.** Change scenes during a move (a whip, a push, a zoom-through), not after everything has stopped.
6. **Lock to the music, then break it.** Put scene changes and big reveals on bar lines or strong cues (`beatgrid.py`); put small entrances on beats. Lock at most 1 to 3 moments to strong cues in a 20 s video (more in `wild` / `insane`), and let the rest breathe. Never let the beat grid hurt readability.
7. **Easing has a voice.** `expo.out` is confident and premium; `back.out` is playful; `power2.inOut` is calm and documentary; `steps(n)` is mechanical or retro; `elastic` is cartoonish (use rarely). Pick 2 or 3 eases for the whole video and stay with them.
8. **Depth sells it.** Layers moving at different speeds (`parallax`), a slight 3D tilt on screens (`tilt3d`), a dimmed or scaled-back layer behind. Flat things sliding look cheap.
9. **Crisp, not blurry.** Never put a CSS `filter: blur()` transition or an SVG `<feTurbulence>` noise overlay on a full-frame layer: headless Chromium re-rasterizes it every frame (renders slow to a crawl) and blur-fades look mushy. Move with `clip-path` (`maskIn`), opacity and transform; for texture use a small pre-baked grain image or the canvas grain in `blocks/`. `focus` is for one card or screenshot, not the stage. `render.cjs` prints `SLOW RENDER` when it finds either.
10. **Two or three families, never all of them.** Pick 2 or 3 move families from the catalog below (say type, transitions and energy) that fit the style vocabulary, and use only those for the whole video. Higher motion levels mean more density, layering and beat locks *within* those families, not more kinds of effect. A video that uses every move looks like a demo reel of the library, not like the project.
11. **Masks contain their scene.** Whatever an `iris`, `maskIn` or `shutter` reveals lives inside the masked element. Overlays outside it (SVG lines, canvas bursts, cursors) start after the reveal finishes, or they peek out around the opening mask.
12. **Reveals land with the word.** A word or name on screen finishes revealing on the spoken word or slightly before it (0 to 0.15 s early), never mid-reveal while it is said (`Shior` on screen as the voice says "Shiori"). Time the end of the reveal from the word times in `<type>-words.json` (`captions.py`), not its start.
13. **Seekable or it doesn't exist.** Everything must be a tween on the timeline or a pure function of time (`Motion.every`). No `setTimeout`, no CSS animations, no `Math.random()`: use the seeded moves.

## The move catalog

| Family | Moves | Use it for |
|---|---|---|
| Type | `slam`, `rise`, `stretch`, `scramble`, `wave`, `countUp`, `maskIn`, `marquee`, template `typeIn` / `capIn` | headlines, the hook line, numbers that matter (`countUp` only for real numbers), code and terminal text (`scramble` for dev tools, `typeIn` for commands) |
| Transitions | `whip`, `push`, `flip`, `cube`, `iris`, `shutter`, `through` | scene changes; `iris` from the exact UI element that leads to the next scene; `shutter` in the accent color on a strong cue |
| Camera | `tilt3d`, `parallax`, `focus`, `dolly`, template `crop` | real screens: tilt a screenshot in, push into the moment that matters, dim the context away (`focus` on one card only) |
| Energy | `punch`, `pulse`, `shake`, `flash`, `glitch`, `lightLeak`, `grain` | hits on the drop and big reveals; `grain` and `lightLeak` as texture under a whole section |
| Shapes | `draw` (SVG strokes), `burst` (particles) | underline the key result, connect two things (an answer to its source), celebrate a real milestone |
| UI | `cursor` (with click ripples), template `typeIn` | show a real flow being used: move, click, the result appears |
| Studio (v0.4) | `camera`, `scan`, `flap`, `roll`, `highlight` + `context`, `layers`, `sweep` + `stamp`, `packets`, `beam` / `threads` / `shimmer`, `waveform`, `UIStage` | the `kinetic` and `studio-3d` dial levels: see the dial and studio tables above (each counts toward the 2 or 3 families) |
| Audio-reactive | `react` with `beatgrid.py --envelope` | subtle life in backgrounds, glows, the logo on the end card |
| Craft blocks | `Dither.wipe` / `Dither.field`, `Wall.mount`, `Polarity.mount` / `.counter`, `Browser.mount` | pixel dissolves and an ambient floor; a 3D wall of real screens; crisp 3-color flips and `01 / 03` counters; a URL typed and the real CTA clicked (each counts toward the 2 or 3 families) |

**Block scope:** `Dither.*` only in `brutalist-pixel` videos (or when a `--ref` shows pixel dithering), never as generic texture. Pick at most one or two of the craft blocks per video, the ones the archetype calls for; never all four.

`chars(sel)` splits text into per-character spans (used by `rise`, `stretch`, `scramble`, `wave`). Don't animate the same property of the same element with two moves at once. Wrap it, and move the wrapper.

## Style vocabularies

Pick one per video in the design pass, the one that fits the project's subject and users. These are starting points, not looks to copy. The palette, type and signature device are still the project's own.

| Style | Feels like | Typical moves | Fits |
|---|---|---|---|
| Kinetic type | the words are the show | `slam`, `stretch`, `wave`, `marquee`, hard cuts on beats, giant type filling the frame | launches, CLIs, bold consumer apps |
| Product cinematic | an Apple-style reveal | `tilt3d`, `dolly`, `focus`, `lightLeak`, slow `expo` moves, long holds | polished apps, design tools, hardware |
| Terminal / hacker | a dev tool coming alive | `scramble`, `typeIn`, `steps()` eases, `glitch` on errors, scanline texture | CLIs, libraries, security, infra |
| Editorial / Swiss | a magazine spread | `maskIn` wipes, grid layouts, `push`, strict alignment, one color accent | docs, data, research, B2B |
| Playful | a toy | `back.out` and `rise`, `burst`, bouncy `punch`, rounded shapes | games, consumer, education |
| Data story | numbers with meaning | `countUp`, `draw` on charts, `maskIn` bars, calm `power2` eases | analytics, finance, benchmarks |
| Glitch / cyber | loud and electric | `glitch`, `shake`, `flash`, `shutter`, RGB splits, `grain` | games, music, hype launches (`wild`/`insane` only) |
| Paper / handmade | warm, crafted | `draw` like ink, small rotations, paper texture, `power2` eases | writing tools, personal projects, local-first |

## What changes per level

| | `calm` | `bold` | `wild` | `insane` |
|---|---|---|---|---|
| Families | 1 to 2 (camera, gentle type) | 2 to 3 | 2 to 3 | 2 to 3, the same rule: insane is density, not variety |
| Moves in play | camera, `maskIn`, `capIn` | + type moves, `push`, `iris`, `punch`, `draw` | + `whip`, `flip`, `cube`, `shutter`, `slam`, `glitch`, `flash`, `burst`, `react` (from the chosen families) | the chosen families, layered: two moves per beat at the peak, texture always on |
| Beat locks per 20 s | 0 to 1 | 1 to 3 | 4 to 8 | most beats at the peak |
| Texture | none | optional `grain` | `grain` or `lightLeak` | `grain` + `lightLeak` + `react` backgrounds |
| Calm spots | most of it | between sections | before the drop and on the end card | only the end card and the key result |

## Checks (stills tell you more than you think)

- **Take stills at the middle of every transition** and every big move, not just the settled frames. Look for elements popping in early, layers covering the scene, blank frames, and anything visible outside a mask while it opens.
- **Count the families** in the plan's move list. More than 3 means cut some, even at `insane`.
- **Partial-render the peak** (`render.cjs --from A --to B`) and play it. Rhythm can't be judged from stills.
- **Holds:** `stills.cjs --audit` samples every beat's whole span 0.5 s apart (pass the script with `--scenes` for the real scene edges), so a frozen opening or a frozen stamp or stat is a DEAD HOLD: advice over 1.2 s, blocking over 2.5 s. Keep something alive (a slow push, a drift, a cursor, a counter) or cut the beat shorter. A drift alone doesn't save a shot: one that shows nothing new for over 5 s is SAME SHOT, blocking for the first shot (the hook can't be 7 s of papers floating).
- **Readability:** key lines settled for 0.3 s per word, even at `insane`.
- **Seek order:** a move that looks right in order but wrong when seeked alone is broken; stills and the render only seek forward, but each frame must still be right on its own.
- **Safety:** no more than 3 flashes per second (`Motion.flash` enforces it), no full-frame red flashes, no strobing patterns.
