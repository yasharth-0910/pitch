# Revisions and second formats

Use this when `$WORK` already holds a plan and the user asks for a change. Rerun only the stage the change touches; keep the plan, captures, brand, design, seed and voice clips. Update `plan.md` with what changed and why.

| They say | Rerun only | How |
|---|---|---|
| "swap the song", "different music", "use my track" | the music, then the audio | Compose a new track (`compose.py`, another genre, seed or `--variant`, same `--seconds` and `--drop-at`), or analyse theirs with `beatgrid.py`. Point `CONFIG.music` (and `bpm`, `audioFrom`) at it, then `render.cjs scene.html --audio-only`: the picture is copied, only the audio is rebuilt with the sound effects. If the tempo changed, the cuts no longer sit on beats: say so, and offer a full re-render with the scene times moved. Then `mix.py` again for a voiced version. |
| "calmer voice", "different voice", "slower delivery" | the voice and the mix | `voice.py speak <script> --voice V --style "calm, unhurried"` (only the lines whose voice, style or model changed are re-voiced), then `captions.py` and `mix.py`. No video render, unless captions are burned into the scenes. |
| "redo line 3", "fix how it says X" | one line | `voice.py redo <script> 3`, then `captions.py` and `mix.py`. |
| "scene 3 is too slow / too fast" | that scene's timing | Move its times in `scene.js` (and every later time by the same amount, keeping cuts on beats), stills of scenes 2 to 4, a partial render `--from --to` around it, then the full render. |
| "fix the typo", "change that word" | the text | Edit `scene.html` or `scene.js`, stills at that scene, the gate, then the render. Fix the same word in `<type>.txt` and the `.srt`. |
| "different look", "less dark", "other archetype" | design onward | Keep the plan, captures and audio. Redo `## Design`, the CSS, stills, the gate and the render. |
| "now make a 9:16 Short from this", "a teaser too" | a new video, reusing everything | Reuse the Vision, captures, brand, design tokens, archetype and voice choice. New storyboard and layout for the new format (`recipes/short.md`, the layout floor in `steps/design.md`), music re-composed to the new length with the same genre and a new `--variant`, then build, check, render. |
| "a README GIF", "a lightweight MP4 for the README" | an export | From the rendered video, no new render: see below. |

## README exports

```bash
# GIF, 6 to 10 s, under ~5 MB
ffmpeg -ss <start> -t 8 -i $OUT/teaser.mp4 -vf "fps=12,scale=720:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer:bayer_scale=4" $OUT/readme.gif
# small silent MP4 (GitHub plays it inline)
ffmpeg -ss <start> -t 12 -i $OUT/teaser.mp4 -an -vf "scale=960:-2:flags=lanczos" -c:v libx264 -crf 28 -preset slow -pix_fmt yuv420p -movflags +faststart $OUT/readme.mp4
```

Pick a stretch that reads with no sound and no captions. Check the file size and look at the first frame.

## Rules

- Never start over from step 1 for an edit. If a change really needs earlier stages (a new feature to show), say which stages and why first.
- The gates still apply to whatever is re-rendered: stills, the anti-slop audit and the render gate.
- Append the revision to the history file (`python3 $SK/scripts/setup.py --history`) (what changed, new seed or voice).
