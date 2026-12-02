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

Then pass the 4-point gate at the top of `steps/render.md`. It's mandatory, even at effort `quick`.

**Rhythm:** stills can't show it. Partial-render the peak and the transitions (`render.cjs <scene.html> --from A --to B`) and watch them.

**At effort `max`,** do a second pass: name the 3 weakest moments in the plan and fix them.
