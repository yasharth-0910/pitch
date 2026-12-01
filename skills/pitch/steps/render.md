# Step 7: Render

```bash
$E $SK/scripts/render.cjs $OUT/work/<type>/scene.html
```

- **Streaming:** frames stream straight into ffmpeg, so a long video costs no disk.
- **Order:** the page is only ever seeked forward. Each frame waits for the page to finish painting, and the poster comes from a second, fresh copy of the page.
- **Audio:** the music and the `sfx()` sounds are mixed in, with a fade at the end.
- **Time:** it prints an estimate (roughly 0.05 to 0.1 s per frame). Run anything over a few minutes in the background and watch it by process id.

## Verify the file, not just the frames

```bash
ffprobe -v error -count_frames -show_entries stream=codec_type,width,height,nb_read_frames:format=duration -of compact <file>
```

- the frame count equals duration x fps;
- a frame pulled at a known time shows what the plan puts there;
- frame 0 is the poster.
