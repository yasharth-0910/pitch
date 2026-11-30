# Music

**Order:**

1. **A track the user gives.**
2. **A synthesized track** written for this video.
3. **None.**

**Never download music on your own.** The user picks the source and is responsible for its license (for example a royalty-free library they trust, YouTube Audio Library, or their own). Record the source and license in the plan and in the video description.

## A user's track

```bash
uv run --no-project --with numpy python $SK/scripts/beatgrid.py <track> --drop-at 4
```

- **Output:** tempo, beat length, the first beat, a bar-by-bar bass chart and up to 3 drop candidates. Pick the drop the structure needs; the user can tell you which one they hear.
- **Use it:** set `CONFIG.bpm`, `CONFIG.music` (copy the file next to `scene.html`) and `CONFIG.audioFrom` (the printed value). Every cut then sits on `b(n)`.
- **Requirements:** `beatgrid.py` needs numpy. Use `uv run --no-project --with numpy python ...` (never plain `uv run` inside the project: it would create `.venv/` and `uv.lock` there), or `pip install numpy` with the user's OK. The first run downloads numpy once.

## A synthesized track

Write `$OUT/work/music.py` for this video, starting from `$SK/reference/music_example.py`, and make it this project's:
- tempo from the plan;
- a key and instruments that fit the subject and the design's mood (do not reuse the example's sound);
- drums, bass, melody and the hits on scene cuts all on one beat grid from frame 0;
- a soft, real mix: effects under the music, nothing harsh, about -16 LUFS;
- the exact length of the video, with a 0.6 s fade at the end.

Run it with `uv run --no-project --with numpy python music.py`, render to `music.wav` next to `scene.html`, and set `CONFIG.music`. Measure its loudness with `ffmpeg -hide_banner -i music.wav -af ebur128 -f null -` (the summary's `I:` line); `mix.py` normalizes it anyway when a voice is added.

## Under a voice

In `demo`, keep music low and steady. `mix.py` brings voice and music to the same loudness and dips the music by a fixed `duck_db` (config.json) under each line, then prints the gap for every line with a verdict (aim 9 to 14 dB).
