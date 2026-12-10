# Reveal archetypes

A reveal archetype is how the video tells and shows: framing, pacing, surface polarity and transitions. It sits on top of the look archetype in `steps/design.md` (palette and type) and the motion intensity dial in `recipes/motion.md` (what kind of motion). Pick one per video in the taste questions (`steps/plan.md`), write it in `## Design`, and use its rules for every scene. The names describe a kind of film; never copy any product's look, logo, layout or footage.

`compose.py --archetype <name>` picks the music for it (genre, key and tempo) and skips what the history already used. The genres per archetype below are the ones it picks from.

## 1. `fragmented-dark`: the fragmented dark reveal (Raycast-like)

- **Dial:** `kinetic` or `studio-3d`.
- **Framing:** the product arrives in fragments on near-black: a corner of the UI, one row, a key cap, a number. Each fragment is a tight crop of the real product, never the whole screen. The whole thing assembles only once, at the reveal.
- **Pacing:** 0.6 to 1.0 s fragments on beats for the first third, one 2 s assembled hold at the drop, then 1.4 to 2.2 s proof beats. Silence or a single hit before the reveal.
- **Polarity:** dark the whole way, with one hard flip: the reveal frame (or the end card) goes to the light surface for at least one beat. Never light-to-light.
- **Transitions:** `scan` wipes in the accent, hard cuts on bar lines, `UIStage` lift-off into the next fragment (match cut). No soft dissolves.
- **Signature:** one bright accent edge (the scanner bar, a key outline) that recurs in every fragment.
- **Music:** `noir-minimal`, `minimal-tech`. **Sound:** `tactile-click`, `scan-sweep`, `sub-hit` on the reveal.

## 2. `cause-effect`: the cause-and-effect split (Figma Motion-like)

- **Dial:** `kinetic`.
- **Framing:** the frame splits into two panes, cause on the left (the input, the command, the click) and effect on the right (the output, the change). The split line is a design element: it moves, it slides open, it snaps shut on the result.
- **Pacing:** each pair is a two-beat phrase: cause on beat 1, effect lands on beat 3. 1.6 to 2.4 s per pair, never two pairs with the same layout in a row (swap sides, go vertical, go 70/30).
- **Polarity:** the two panes take opposite surfaces (paper cause, ink effect) and swap at the midpoint of the video.
- **Transitions:** the split line itself (a `scan` or `shutter` along it), `flap` for labels that change, `roll` for numbers that move between panes.
- **Signature:** the split line in the accent, with an arrow or a cursor crossing it.
- **Music:** `kinetic`, `indie-electro`. **Sound:** `tactile-click` on causes, `paper-slide` on the split moving.

## 3. `physical-mechanism`: the physical object mechanism (Dyson-like)

- **Dial:** `studio-3d`.
- **Framing:** the idea becomes a machine with parts: layered cards as filter stages, a barrier that locks, a scanner that sweeps pages, packets in lanes. Shot like a product film: a slow camera push, tilt, parallax planes, a soft shadow on a staged surface.
- **Pacing:** slow, then decisive: 2.5 to 3.5 s mechanism shots with a continuous camera, each ending on one hard mechanical event (a lock, a stamp, a drop) on a bar line.
- **Polarity:** a dark staged set with one lit subject; the end card goes to the paper surface.
- **Transitions:** camera moves through the mechanism (a push into the next part), `sweep` + `stamp`, `packets` barrier lock, `UIStage` match cut from the machine to the real screen that does the same thing.
- **Signature:** one physical metaphor for the core idea (a filter, a gate, a press, a lens), used once in full and quoted at the end.
- **Music:** `cinematic-pulse`. **Sound:** `lock-thud`, `sub-hit`, `scan-sweep`.

## 4. `editorial-broadsheet`: the editorial broadsheet

- **Dial:** `editorial`.
- **Framing:** a printed page: a strict column grid, big serif or grotesk headlines, real captures cropped as figures with captions and rules. The camera moves like eyes across a page: across a column, down to a figure.
- **Pacing:** measured, 1.8 to 2.8 s shots, cuts on bar lines, one long read (3 to 4 s) for the key figure.
- **Polarity:** paper surface with ink type; one full ink spread (a pull quote, the number) in the middle of the video. Never more than 40 s without that shift.
- **Transitions:** hard cuts, `maskIn` column wipes, `highlight` + `context` (the line that matters, then the page it lives on), `roll` for real figures.
- **Signature:** a rule, a folio or a drop cap that carries through every scene.
- **Music:** `editorial`. **Sound:** `paper-slide`, a quiet `tactile-click`.

## 5. `lab-notebook`: the lab notebook

- **Dial:** `editorial` or `kinetic`.
- **Framing:** an engineer's notebook: graph paper or a dot grid, hand-drawn style annotations (`draw`), real terminal output and plots pinned in as exhibits, numbered observations that are a real sequence.
- **Pacing:** experiment, observation, result: 1.4 s setup, 2 s observation, a 2.5 s result hold. Results land on bar lines.
- **Polarity:** light notebook pages; the result frames flip to an ink exhibit (a terminal, a plot on dark) and back.
- **Transitions:** page turns (`push` up), `draw` annotations, `beam` along the line that connects a cause to its measurement, `waveform` for anything audio or signal.
- **Signature:** a margin note or a measuring mark that points at every result.
- **Music:** `ambient-pulse`, `editorial`. **Sound:** `paper-slide`, `tactile-click`.

## Hard bans (every archetype)

- **No neon-blue or cyan cyberpunk grids** as the way to say "futuristic" or "AI". Futuristic means precise: a scanner bar, a clean mechanism, a staged screen. Cyan grids only when the project's own brand is exactly that.
- **No flat full-screen recordings with a basic zoom.** Stage real screens (`UIStage`, a device, a wall, a cropped component).
- **Intentional polarity shifts:** never more than 40 s on one surface or gradient. Plan where the flips go; each archetype above says where.
- **No repeated diagram layouts:** the same diagram shape (three boxes and two arrows, a hub and spokes) at most once. `stills.cjs --audit` flags REPEATED LAYOUT.
- **No flat CSS props as heroes:** never make the hero object a flat CSS rectangle (a ribbon, a vertical divider bar, a flat banner), and never repeat one flat prop across more than 2 beats. A prop earns the frame as a staged object (light, depth, a material) or as a crop of the real product.
- **No whiteboard diagrams:** no thin-outline box-and-arrow architecture sketches in the Excalidraw or whiteboard style (`[Your computer] | [Outside servers]`). Show the real thing crossing the boundary (the request in the network panel, the file that never leaves the disk), or build the mechanism (`physical-mechanism`).
- **No clip-art stamps:** no tilted rubber stamp ("APPROVED", "PRIVATE") slapped over a tiny faded page. If a stamp is the signature move, the page is full size, readable and real.
- **One mark on the end card:** the product mark or emblem appears once on the end card, never twice (a logo above a wordmark that already holds it, a watermark of the same logo behind it).
- **Clean crops, never mid-word:** a crop of real UI follows its semantic edges: a whole panel, card, window or row. Never slice text mid-word (`r time)`, half a kanji) and never leave a dead blank rectangle beside a cropped panel. If part of a card has to stay off screen, crop at the container's edge, or dim and blur everything outside the active card (`focus`), never through a text column.
- **Fill the frame:** `stills.cjs --audit` blocks VOID (over 65% of the frame flat backdrop: a lone strip, a lone giant digit, a small line of text on a big empty field) and EMPTY HALF (a split with one dead pane), on every 0.5 s sample, not only the stills you pick. `data-pitch-minimal` doesn't excuse a beat that sits frozen for over 1.2 s.
- **No debug breadcrumbs or legal walls on hero frames:** crop out `app · debug · v0.3` chrome, cookie banners and license text before a capture becomes a hero. `stills.cjs --audit` flags DEBUG CHROME and LEGAL TEXT.
