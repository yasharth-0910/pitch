# Step 6: Check

```bash
$E $SK/scripts/stills.cjs $WORK/<type>/scene.html $WORK/stills-<type> <t1> <t2> ...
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
$E $SK/scripts/stills.cjs $WORK/<type>/scene.html $WORK/audit-<type> <scene1> <scene2> ... --audit
```

It exits 1 on blocking problems: `BLANK FRAME 0`, `LOW CONTRAST`, `EDGE CLIPPED`, `TEXT OVERFLOW`, `UNDERSIZED HERO`, `OVERLAP` (two foreground things covering each other), `FLOATING OVERLAY` (a hand-placed line or box over a screenshot), `DEAD BAND` (a screenshot frame with over 45% flat empty space on one side) and `NOT FITTED` (the stage isn't scaled into the window). Opt-outs are in `steps/build.md`. Fix all of those. It also flags `NEAR EMPTY`, `SAME LAYOUT` (as the scene before), `PURPLE GLOW`, `SAME PACING`, `DEAD HOLD` (frames sampled 0.5 s apart inside a beat barely change for over 1.2 s: it plays as a frozen slide even though the still looks fine), `REPEATED LAYOUT` (the same arrangement of three or more boxes, say crop + arrow + card, in three or more scenes), `DEBUG CHROME` (a breadcrumb like `real app · localhost` or `fields · 12` left in the frame) and `LEGAL TEXT` (multi-line fine print in a beat before the end card) as advice. A centered hero with matching dark space around it (the Raycast or Apple look) is a composition, not a `DEAD BAND` or `UNDERSIZED HERO`: don't fill the frame just to please the audit. The report is saved as `audit.json` in the stills folder (`gate.py` reads it at delivery); `--json` prints it instead of the text. Then look at the sheet yourself for what numbers can't see: a generic template feel, the banlist in `steps/design.md`, copy from the banlist in `steps/plan.md`. Fix each advisory flag, or write in the plan why it's intended.

Then pass the gate at the top of `steps/render.md`. It's mandatory, even at effort `quick`.

**Rhythm:** stills can't show it. Partial-render the peak and the transitions (`render.cjs <scene.html> --from A --to B`) and watch them.

**At effort `max`,** do two critique passes after the gate: each one names the 3 weakest frames in the plan (what's wrong, what changes), fixes them, and re-runs `stills.cjs`.
