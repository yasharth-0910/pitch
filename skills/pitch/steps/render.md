# Step 7: Render

## Gate: pass this on the latest `stills.cjs` sheet first

1. **Legibility:** headlines and captures are clearly readable at phone size; no small text floating in a mostly blank frame.
2. **Alignment:** each headline and its subtitle share one horizontal axis; no subtext shifted right or left.
3. **Proof quality:** the proof shot shows real product output or behavior, not a directory listing (`ls`, `tree`).
4. **Ending:** the last two scenes look different; no title or brand card followed by another.
5. **Anti-slop:** the `--audit` run exits 0 (and each advisory flag is fixed or explained in the plan), and nothing on the banlists in `steps/design.md` and `steps/plan.md` made it in.
6. **Fonts:** `stills.cjs` printed no `FONT FALLBACK` line, unless the fallback is the stack's intended font.

If any check fails, fix the HTML/CSS or re-capture, re-run `stills.cjs`, and check again. Run `render.cjs` only when all of them pass.

## Preview the motion first

```bash
$E $SK/scripts/render.cjs $WORK/<type>/scene.html --preview
```

Writes `<out>-preview.mp4` next to the real output path (move it to `$WORK` after watching): two thirds size (1280x720 for 1080p), 15 fps, ultrafast encode, no poster, usually well under a minute. Stills can't show pacing, so watch this for transitions, rhythm and frozen holds before spending 10+ minutes on the full render. Combines with `--from S --to S` to preview one stretch. Fix any `SLOW RENDER` line it prints (a full-frame blur or `<feTurbulence>` noise) before the full render.

## Run it

```bash
$E $SK/scripts/render.cjs $WORK/<type>/scene.html
```

- **Streaming:** frames stream straight into ffmpeg, so a long video costs no disk.
- **Order:** the page is only ever seeked forward. Each frame waits for the page to finish painting, and the poster comes from a second, fresh copy of the page.
- **Audio:** the music and the `sfx()` sounds are mixed in, with a fade at the end. If the encoded true peak is over -1 dB, the audio is encoded again a bit quieter.
- **Time:** it prints an estimate. Expect about 0.12 s per frame (each frame waits two paint frames), so 3 to 4 times the video's length at 30 fps, twice that at 60 fps. Run anything over a few minutes in the background and watch it by process id.

## Verify the file, not just the frames

```bash
ffprobe -v error -count_frames -show_entries stream=codec_type,width,height,nb_read_frames:format=duration -of compact <file>
```

- the frame count equals duration x fps;
- a frame pulled at a known time shows what the plan puts there;
- frame 0 is the poster.
