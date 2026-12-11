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

`$OUT/` holds only these. Scratch stays in `$WORK`. Iterating leaves drafts behind (`teaser-v2.mp4`, a `-preview.mp4`, a `-part.mp4`, a social card from an earlier look, a poster or thumbnail of a video you dropped): move them into `$WORK/old/<YYYYMMDD-HHMMSS>/` as you go (a new folder per move, so an earlier `social-card.png` or `teaser-thumb.jpg` backup is never overwritten; folders like `demo-output/docs/` and `rec/` stay where they are), and render thumbnails and the social card again after the last full render. The gate's `deliverables` check fails on any of them.

```bash
ARCH="$WORK/old/$(date +%Y%m%d-%H%M%S)"; mkdir -p "$ARCH" && mv "$OUT"/<draft file> "$OUT"/<another> "$ARCH"/
```

## Gate (mandatory, per video)

```bash
python3 $SK/scripts/gate.py $OUT/<type>-vo.mp4 --type <type> --audit $WORK/audit-<type>/audit.json --script $WORK/<type>.json --repo . --baseline $WORK/repo-baseline.json
```

Unvoiced: pass `$OUT/<type>.mp4` and drop `--script`. Don't report the video as done until it prints `gate: passed`. Fix what failed and run it again. With `--baseline`, files the user had modified before the run pass as long as the run left them exactly as they were; a new modification, or a further change to one of theirs, fails. Never revert the user's own edits. If the baseline is missing (the snapshot was skipped), say so in the report instead of dropping `--repo`.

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
