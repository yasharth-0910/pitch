# Step 7: Render

```bash
$E $SK/scripts/render.cjs $OUT/work/<type>/scene.html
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
