# Step 9: Deliver

Into `$OUT/`:

| File | What |
|---|---|
| `<type>.mp4`, `<type>-vo.mp4` | the video, and the voiced version |
| `<type>.jpg` | the poster (also frame 0) |
| `<type>-thumb.jpg` | 1280x720 thumbnail for `demo` and `teaser`: two variants at effort `standard`, three at `max` (`recipes/thumbnail.md`) |
| `social-card.png` | 1200x630 link preview |
| `<type>.txt` | title (under 60 characters); description (what it is, who it's for, the link, credits, an AI-voice note); chapters for `demo` (first at 0:00, each at least 10 s); a caption and 3 to 5 tags for `short` |
| `<type>.srt` | subtitles: `python3 $SK/scripts/subtitles.py $WORK/<type>.json $OUT/<type>.srt --video $OUT/<type>.mp4` |

Render thumbnails and the social card with `render.cjs <page> --still <t> --out <file>`, and check the 168 px preview it writes.

`$OUT/` holds only these. Scratch stays in `$WORK`.

## Gate (mandatory, per video)

```bash
python3 $SK/scripts/gate.py $OUT/<type>-vo.mp4 --type <type> --audit $WORK/audit-<type>/audit.json --script $WORK/<type>.json --repo .
```

Unvoiced: pass `$OUT/<type>.mp4` and drop `--script`. Don't report the video as done until it prints `gate: passed`. Fix what failed and run it again. If it says tracked files are modified and they were the user's own edits from before, never revert them: rerun without `--repo` and say so.

## Then

- **Append to the history file** (the path `python3 $SK/scripts/setup.py --history` prints; it copies the old `$SK/state/history.md` over once): date, project, video types, archetype, hook type and line, palette hexes, fonts, framing, signature device, move families, music (source, or genre + seed + variant, tempo), and voice (provider, name, style).
- **Check `git status`** in the project: only `demo-output/` is new.
- **If `git check-ignore -q demo-output/` fails** (inside a git repo), put this one line in the report and leave `.gitignore` alone: `echo "demo-output/" >> .gitignore`
- **Report to the user:**
  - where each file is;
  - the angle in one sentence;
  - the storyboard with times;
  - the ffprobe numbers you saw;
  - voice requests used and left;
  - what you couldn't check yourself (you can't hear: ask them to listen);
  - how to preview, and how to redo one line or one scene.
