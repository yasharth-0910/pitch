# Step 4: Design the look

The template has no look. Design this project's video from its own brand, its subject and its users, and write `## Design` in the plan.

**Two archetypes, two jobs.** The reveal archetype (`recipes/archetypes.md`, chosen in the taste questions) sets framing, pacing, polarity and transitions; the look archetype (below) sets palette, type and motif. Write both, plus the motion dial, in `## Design`.

**Start from an archetype** (below) when there is no `--ref`, then fit it to the project: the project's own colors and fonts take the archetype's three color roles and type slots. A `--ref` informs the feel instead. The archetype gives structure, motif, pacing and sound, never a reason to drop the project's brand.

**Never pick a default archetype, and never pick by list order.** Choose from, in this order: what the user asked for, a `--ref`, the extracted brand, then the project's actual domain:
- CLIs, security, infra, terminals → `terminal-noir`;
- desktop apps, docs, SaaS dashboards, B2B → `swiss-editorial` or `hardware-clean` (`hardware-clean` for premium, device-like or design-led products);
- developer tools, libraries, frameworks with a punchy launch → `kinetic-mono`;
- games, playful consumer apps, education → `arcade-punch`;
- `brutalist-pixel` only for pixel art, retro or 8-bit projects, or when the user or a `--ref` asks for that look.

Write the reason in `## Design` ("terminal-noir: a CLI for secrets scanning, brand accent #39ff88"), and don't reuse the last video's archetype from the history unless the project's domain clearly calls for it.

- **Palette:** 4 to 6 named hex values, from the project's CSS or brand where it has them. One accent, used only where the eye should go.
- **Type:** the project's own fonts (copied locally), or a face chosen for its subject. Decide how captions sit and move.
- **Framing of real screens:** chosen for this product. For example a device, a bare crop, floating sheets, a terminal, a browser, a phone, a blueprint, or split screens.
- **One signature device** that belongs only to this project and carries its core idea: a mark, a motion, an object from its world. It's the one memorable thing; keep everything around it quiet.
- **Motion:** read `recipes/motion.md`. Pick a style vocabulary and **2 or 3 move families**, and stay with them for the whole video, whatever the motion level.
- **Sound:** a genre or track, and which moments get a hit.
- **Frame 0 is a real frame:** feeds autoplay from frame 0 and ignore poster thumbnails, so the opening visual or headline is already on screen at `t=0`. Never fade in from an empty background; animate in from a state that already shows something. `stills.cjs --audit` flags a near-blank frame 0 as BLANK FRAME 0.
- **End card:** built as the conclusion, not a logo slide.

## With a reference

Look at `$WORK/ref/ref-sheet.png` and the palette in `ref-style.json`. Borrow the feel: contrast, density, how much of the frame the type takes, framing, color temperature. The project's own colors and fonts still win. Take a reference color only where the project has none, and never reproduce another product's look, logo or layout. Note in `## Design` what came from the reference.

## The 6 visual archetypes

Strict three-color systems: `ink` (darkest), `paper` (lightest), one `accent`, used only where the eye should go. Swap in the project's own brand colors (and fonts) by role when it has them.

**Fonts:** Space Grotesk, JetBrains Mono, Silkscreen and Instrument Serif ship with the skill (OFL, Latin `.woff2`, 128 KB in all) in `$SK/assets/fonts/`: copy that folder next to `scene.html` as `fonts/` and link `fonts/fonts.css` (`steps/build.md`). The other stacks are system fonts. Render and stills print `FONT FALLBACK` if a stack's first font isn't really there.

| Archetype | Ink / paper / accent | Type (display, text) | Signature motif | Pacing curve | Music | Voice + style |
|---|---|---|---|---|---|---|
| `hardware-clean` | `#0e0f11` / `#fafafa` / `#2f6bff` | `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` 600 / 400 | `blocks/wall.js` 3D screenshot staging, slow `dolly`, soft depth | long holds (2.5 to 3.5 s) with one quick reveal | `ambient-pulse`, `calm` | `Algieba`, "calm, warm, precise" |
| `swiss-editorial` | `#111111` / `#f4f1ea` / `#e2412f` | `"Helvetica Neue", Helvetica, Arial, sans-serif` 700 at -0.02em; numbers and quotes in `"Instrument Serif"` (bundled) | a strict 12-column grid, `blocks/polarity.js` flips, `01 / 03` counters for real sequences only, `maskIn` wipes | measured: 1.6 to 2.4 s shots, cuts on bar lines | `editorial`, `minimal-tech` | `Schedar`, "even, measured, precise" |
| `terminal-noir` | `#0d1110` / `#d8e0dc` / `#39ff88` | `"JetBrains Mono"` (bundled), 300 to 800, for both | real `term.py` recordings, `typeIn`, a block cursor, faint scanline `grain` | slow burn, then fast cuts after the drop | `dnb`, `minimal-tech` | `Iapetus`, "clear, low, deadpan" |
| `kinetic-mono` | `#000000` / `#ffffff` / `#ffd400` | `"Space Grotesk"` (bundled) 700, uppercase, tight, frame-filling; `"JetBrains Mono"` for labels | type slams and marquees, black/white `polarity.js` flips on beats | 0.5 to 0.9 s slams on beats, one 2 s proof hold per section | `kinetic`, `uk-garage`, `hype` | `Fenrir`, "fast, punchy, grinning"; or none |
| `brutalist-pixel` | `#0b0b0c` / `#e9e6df` / `#ff3b1f` | `"Silkscreen"` (bundled) uppercase for short display words; `"JetBrains Mono"` (bundled) for everything else | `blocks/dither.js` wipes and a floor field, hard 2 px rules, a chunky block cursor | punchy: 0.8 s slams early, 1.8 s proof beats, one held 3 s result | `breakbeat`, `chiptune` | Gemini `Algenib`, "dry, low, quick"; or none |
| `arcade-punch` | `#0f1724` / `#fff3d6` / `#2ee6a6` | `"Space Grotesk"` (bundled) 700 for display; scores and HUD labels in `"Silkscreen"` (bundled) | real score `countUp`s, `burst` on real wins, `back.out` bounce, a rounded HUD frame around real play | bouncy 1.0 to 1.4 s, quick combos into the peak | `chiptune`, `indie-electro`, `uk-garage` | `Puck`, "playful, bright, quick" |

## Block scope

- **`blocks/dither.js` is only for `brutalist-pixel`**, or when a `--ref` sheet clearly shows pixel dithering. Never add pixel-dither waves, fields or wipes to the other five archetypes.
- **Never force the new blocks in.** Use only those that serve this archetype and this story, usually one, at most two per video: `wall.js` suits `hardware-clean` and several real captures; `polarity.js` suits `swiss-editorial` and `kinetic-mono`; `browser.js` is a closing beat for web products with a real URL (the URL typed, a cursor clicking the real CTA, with `key-mech` and `cursor-click`). Never all four in one video.
- Blocks count toward the 2 or 3 move families (`recipes/motion.md`).

## Anti-slop banlist (visual)

These read as AI-made templates. Never ship them, whatever the motion level:
- neon-blue or cyan cyberpunk grids as the default for "futuristic" or "AI";
- flat full-screen recordings with only a basic zoom: stage them (`blocks/ui-stage.js`, a device, a wall, a cropped component);
- 40 s or more on one surface or gradient: plan the polarity shifts (`recipes/archetypes.md`);
- the same diagram layout twice (three boxes and two arrows, a hub and spokes);
- debug breadcrumbs, cookie banners or legal walls on a hero frame;
- dark purple or violet glowing SaaS gradient cards, glows behind everything;
- plain Inter (or the default system sans) everywhere with no type decision behind it;
- flat, unframed screenshots on a black background: frame them (device, browser chrome, a 3D wall, a crop with a rule, a polarity card);
- uniform pacing, every scene about 2.5 s: vary shot lengths along the archetype's curve;
- the same layout in two consecutive scenes;
- flat CSS-rectangle props as the hero (ribbons, vertical divider bars, flat banners), or one flat prop repeated across more than 2 beats;
- thin-outline whiteboard box-and-arrow architecture diagrams (`[Your computer] | [Outside servers]`);
- clip-art tilted rubber stamps over tiny faded pages;
- the product mark or emblem twice on the end card;
- UI crops that slice text mid-word (`r time)`, half a kanji) or leave a dead blank rectangle beside the panel: crop at the panel, card or window edge, or dim and blur outside the active card (`recipes/archetypes.md`, "Clean crops");
- frames that are mostly empty backdrop (a lone strip, a lone giant digit, a split with one dead pane): the audit blocks them as VOID and EMPTY HALF;
- captions with an active-word color that disappears on the surface (burnt orange on near-black ink) or a hard opaque black slab across a split: `captions.js` lifts every word to 4.5:1 and turns an opaque box into a frosted pill (`recipes/captions.md`);
- the older defaults below (cream + serif + terracotta, near-black + one neon, decorative gradient washes...).

`stills.cjs --audit` checks contrast, emptiness, repeated layouts, purple glow and uniform pacing, plus clipped edges, cut-off text, an undersized hero, frames that are mostly void or have a dead half, caption contrast, holds frozen across a beat, overlapping elements, marks floated over screenshots and screenshot frames with a big empty band (`steps/check.md`). Design for it: size the hero to the frame, keep foreground things clear of each other and of persistent bars, crop screenshots to the component, and mark intended bleed, sparse cards and backdrops with the opt-outs in `steps/build.md`.

**Flashes on dark looks:** a colored flash fading over a dark frame passes through muddy browns and olives. `Motion.flash` screens a saturated color on and cuts it on dark surfaces; for your own transitions use the same (a brief screen-blended peak, or a hard cut), never a slow mid-alpha warm wash over ink.

## Editing rules (every type)

- **No spoilers:** a montage or cold open never shows a card, number or screen that a later scene reveals. Tease with something else.
- **One hero card:** the exact same headline card appears at most once before the end card. A callback changes the words, the crop or the layout.
- **Readable UI cuts:** a cut that shows a UI screenshot or terminal stays on screen at least 0.6 s, longer if it has text to read. Faster flashes of UI read as noise.
- **Launch pacing:** a launch teaser hooks within 2.5 s, names the product within 6 s and runs 28 to 35 s by default (`steps/plan.md`). Design the cold open as the strongest real frame, not a slow build.
- **Text with the voice:** a word on screen finishes its reveal on the spoken word or just before it, never mid-word while it is said.

## `short` layout floor (1080x1920, hard rules)

The safe width is about 920 px (80 px side margins). A phone shows the frame at about a third of its size, so:
- **Headlines command the frame:** 110 px or more, filling 70 to 85% of the safe width. A one- or two-word headline goes bigger.
- **Supporting lines** (subtitles, captions under a headline): 60 px or more. Nothing readable under 48 px.
- **No dead frames:** each scene's content block fills at least a third of the safe zone's height. A small text block floating in a mostly blank canvas is a bug.
- **One axis:** a headline and its subtitle sit in the same container with one `text-align` and one `align-items`. No per-line `left`, `margin-left`, absolute offsets or settled `x`/`translateX`. Move lines sideways only while entering or exiting; settled, they share the axis.
- **No repeat endings:** the product name is a headline at most twice (the name-and-promise scene and the end card). The scene before the end card is proof or payoff, never a title or brand card, and no two consecutive scenes share the same layout and text.

## Originality check

1. Read the history file (the path `python3 $SK/scripts/setup.py --history` prints; it starts empty and grows with each delivery). The new design must differ from every entry in palette, framing, signature device, hook type and transitions.
2. Avoid the generic defaults that read as AI-made, unless the project's own brand already is one:
   - cream with a serif and a terracotta accent;
   - near-black with one neon accent;
   - 01/02/03 markers on content that isn't a sequence;
   - all-caps eyebrow labels;
   - identical rounded cards with soft grey shadows;
   - decorative gradient washes.
3. If any part could belong to any product's video, change it, and note what changed.

At effort `max`, design two directions (two archetypes that both fit the domain, or one archetype two ways), show 3 stills of each side by side, and pick the stronger with a reason. Weave **one archetype-appropriate motif** through the intro, the transitions and the outro, for example: a hairline editorial grid and rule (`swiss-editorial`), clean device or window framing with soft depth (`hardware-clean`), terminal chrome and a block cursor (`terminal-noir`), a kinetic type rhythm on the beat (`kinetic-mono`), a HUD frame and score ticks (`arcade-punch`), or dither wipes (`brutalist-pixel` only).
