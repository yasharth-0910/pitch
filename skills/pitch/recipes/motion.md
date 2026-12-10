# Motion: the craft

Read this before building scenes at any motion level. `presets.md` says how much motion each level allows; this says how to make it good. The moves are in `$SK/blocks/motion.js`. The look (colors, type, shapes) still comes from the design pass: the same move should look different in every project.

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
12. **Seekable or it doesn't exist.** Everything must be a tween on the timeline or a pure function of time (`Motion.every`). No `setTimeout`, no CSS animations, no `Math.random()`: use the seeded moves.

## The move catalog

| Family | Moves | Use it for |
|---|---|---|
| Type | `slam`, `rise`, `stretch`, `scramble`, `wave`, `countUp`, `maskIn`, `marquee`, template `typeIn` / `capIn` | headlines, the hook line, numbers that matter (`countUp` only for real numbers), code and terminal text (`scramble` for dev tools, `typeIn` for commands) |
| Transitions | `whip`, `push`, `flip`, `cube`, `iris`, `shutter`, `through` | scene changes; `iris` from the exact UI element that leads to the next scene; `shutter` in the accent color on a strong cue |
| Camera | `tilt3d`, `parallax`, `focus`, `dolly`, template `crop` | real screens: tilt a screenshot in, push into the moment that matters, dim the context away (`focus` on one card only) |
| Energy | `punch`, `pulse`, `shake`, `flash`, `glitch`, `lightLeak`, `grain` | hits on the drop and big reveals; `grain` and `lightLeak` as texture under a whole section |
| Shapes | `draw` (SVG strokes), `burst` (particles) | underline the key result, connect two things (an answer to its source), celebrate a real milestone |
| UI | `cursor` (with click ripples), template `typeIn` | show a real flow being used: move, click, the result appears |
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
- **Readability:** key lines settled for 0.3 s per word, even at `insane`.
- **Seek order:** a move that looks right in order but wrong when seeked alone is broken; stills and the render only seek forward, but each frame must still be right on its own.
- **Safety:** no more than 3 flashes per second (`Motion.flash` enforces it), no full-frame red flashes, no strobing patterns.
