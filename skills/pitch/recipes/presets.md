# The two dials: motion and effort

Users pick these in plain words ("make it wild", "quick one", "go all out") or by name. Defaults: `motion: bold`, `effort: standard`.

Neither dial changes the rules (real material, honesty, privacy, the budget), and neither changes the design pass. The palette, type, framing and signature device still come from the project. `wild` changes how things move, not who the project is.

## Motion

The craft, the move catalog and the style vocabularies are in `$SK/recipes/motion.md`; read it at every level. At every level, a video uses only 2 or 3 move families: the dial changes how densely they're used, not how many kinds of effect appear.

| | `calm` | `bold` (default) | `wild` | `insane` |
|---|---|---|---|---|
| Feel | a clear walkthrough, trustworthy | a modern launch video | a high-energy hype reel, kinetic and loud | the densest motion design Pitch does: 2 or 3 move families, layered on most beats, texture always on, a peak that hits hard |
| Scenes per 20 s | 3 to 4 | 5 to 6 | 8 to 12 (cuts every beat or half beat at the peak) | 10 to 16, cuts on beats and half beats through the peak |
| Cuts | fades and gentle slides | mask wipes, line reveals, snappy camera moves | hard cuts, whip pans, flips, zoom-throughs | the chosen transitions, two moves per beat at the peak |
| Type | captions word by word, settled | big captions, line reveals, one moving accent | kinetic type: words slam in on beats, frame-filling type, outline/stroke text, marquees | kinetic type as the main layer: slams, stretches, scrambles, marquees behind the real screens |
| Camera on screenshots | slow push-ins | fast moves that land on beats | punches on hits, speed ramps, split screens and grids of the real screens | constant movement: 3D tilts, parallax layers, focus pulls, punches on hits |
| Hits | none or one | one per section | flashes on the drop, shakes on stamps, glitch on reveals | every strong cue, from the chosen energy moves; backgrounds react to the music |
| Sound | soft bed | beat-led, hits on cuts | driving, risers into drops, a hit on every big move | driving, with sound effects on almost every move |
| Best for | `demo`, tutorials, serious tools | `short`, `teaser` | `teaser`, launches, social | hype launches and social clips; never for `demo` unless asked |

`$SK/blocks/motion.js` has the moves, all seekable and repeatable: `punch`, `shake`, `flash`, `whip`, `slam`, `glitch`, `flip`, `marquee`, `through`. Load it in `scene.html` after gsap. Design passes may add their own moves; keep them as pure functions of time.

### Rules that still hold at `wild`

- **Key lines stay readable.** The product name, the promise, the conclusion and the URL settle on screen for 0.3 s per word. Only texture words (words repeated as pattern) may fly by unread.
- **The real product is still the star.** Every wild sequence includes real screens or real output, not only type.
- **Photosensitive safety:** no more than 3 flashes in any second (WCAG 2.3.1). `Motion.flash` enforces it. No large red flashes, and no full-frame strobing patterns.
- **Wild on purpose:** one peak (usually the drop), with calmer moments before and after, so the peak lands. Constant chaos reads as noise.
- **Check transitions closely:** take stills at the middle of each whip, flip and glitch, as well as at the settled frames.

## Effort

Effort buys craft and iteration, not just reading time.

| | `quick` | `standard` (default) | `max` |
|---|---|---|---|
| Videos | one (`short` unless named) | `short` and `demo` (or what's named) | `short`, `teaser` and `demo` |
| Reading | a fast scan: README, entry points, brand tokens and logo | all of `steps/read.md`, with brand extraction | all of it, plus local decision records, eval reports, the full local git history (never GitHub issues or PR comments), and a `--ref` analysis when given |
| Look | the archetype that fits the project's domain, brand colors mapped in | an archetype matched to the domain and brand, tuned, with the originality check | two fitting directions compared; one archetype-appropriate motif (a hairline editorial grid, clean hardware framing, terminal chrome, a kinetic type rhythm, a HUD frame; dither only for `brutalist-pixel`) woven through intro, transitions and outro |
| Captures | 3 to 6 clean proof captures | 6 to 20 | up to 60, desktop and mobile widths, staged the archetype's way (for example a `wall.js` wall for `hardware-clean`, terminal chrome for `terminal-noir`, an editorial grid crop for `swiss-editorial`) |
| Sound | one composed genre | genre + variant and voice + style paired with the archetype | written for the cut: hits on every scene change, a riser into the drop |
| Pacing | the archetype's default curve | varied shot lengths, never uniform | tight beat-locked cuts: ~0.8 s slams, ~1.8 s proof beats, one held result |
| Checks | one stills sheet through the full gate | stills of every scene and transition, the full gate with `--audit`, a partial render of the peak | the full gate, then **2 visual critique passes** with `stills.cjs` (each names and fixes the 3 weakest frames) before the final render |
| Voice requests | at most 1 | at most 1 per video | at most 1 per video, or per chapter |
| Typical time | 10 to 20 min | 30 to 60 min | 1 to 2 hours |

At any effort, stop and ask the user before anything the dials don't cover: installs, extra voice requests, longer renders than estimated.

## Shortcut commands

| Command | Same as |
|---|---|
| `/pitch` | everything from the user's words; defaults `bold`, `standard`, `short` + `demo` |
| `/reel-short` | type `short`, motion `bold`, effort `standard` |
| `/reel-hype` | types `short` + `teaser`, motion `wild`, effort `standard` (say "insane" for the maximum) |
| `/reel-demo` | type `demo`, motion `calm`, effort `standard`, voice on |

Anything the user says on top wins: `/reel-hype quick`, `/reel-demo wild`, `/reel-short max with my track`.
