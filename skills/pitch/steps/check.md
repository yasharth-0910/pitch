# Step 6: Check

```bash
$E $SK/scripts/stills.cjs $OUT/work/<type>/scene.html $OUT/work/stills-<type> <t1> <t2> ...
```

**Which times:**
- every scene, settled;
- the middle of every transition and big move;
- each exit's end and the next entry's start;
- the poster.

**Read `sheet.png`.** Vertical videos have the safe zone drawn on it. Fix:
- overflow and collisions;
- low contrast and orphan words;
- empty frames;
- anything visible before its time, such as stray dots, lines or cursors;
- anything outside a mask while it opens.

**Anti-slop audit:** run it once more with one settled time per scene, in order:

```bash
$E $SK/scripts/stills.cjs $OUT/work/<type>/scene.html $OUT/work/audit-<type> <scene1> <scene2> ... --audit
```

It flags `LOW CONTRAST`, `NEAR EMPTY`, `SAME LAYOUT` (as the scene before), `PURPLE GLOW` and `SAME PACING`. Then look at the sheet yourself for what numbers can't see: a generic template feel, the banlist in `steps/design.md`, copy from the banlist in `steps/plan.md`. Fix each flag, or write in the plan why it's intended.

Then pass the gate at the top of `steps/render.md`. It's mandatory, even at effort `quick`.

**Rhythm:** stills can't show it. Partial-render the peak and the transitions (`render.cjs <scene.html> --from A --to B`) and watch them.

**At effort `max`,** do two critique passes after the gate: each one names the 3 weakest frames in the plan (what's wrong, what changes), fixes them, and re-runs `stills.cjs`.
