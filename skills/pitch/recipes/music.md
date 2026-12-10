# Music

Three ways to score a video, in this order of preference unless the user says otherwise:

1. **The user's own track.** They choose it and are responsible for its license.
2. **A composed track** from `compose.py`: written for this video, from a seed. It has no samples and no license, nothing for Content ID to claim, and no two videos share it.
3. **No music**, for silent loops, or a voice with nothing under it.

**Never download music on your own.** If the user wants a library track, they pick and download it (for example YouTube Audio Library, a royalty-free library they trust, or their own). Record the source and the license in the plan and in the video's description.

## Composing a track

```bash
uv run --no-project --with numpy python $SK/scripts/compose.py --list
uv run --no-project --with numpy python $SK/scripts/compose.py --genre house --seconds 22 --drop-at 4 --seed 3 --out $WORK/short/music.wav
```

| Genre | BPM | For |
|---|---|---|
| `house` | 124 | four-on-the-floor, pumping, confident: launches, product reveals, Shorts |
| `synthwave` | 100 | neon retro, driving bass, big snare: dev tools, games, night-mode products |
| `lofi` | 84 | warm, dusty, swung: personal projects, writing tools, calm demos |
| `cinematic` | 90 | drums and strings, an epic swell: big claims, teasers, trailers |
| `hype` | 140 | half-time 808s, hi-hat rolls, a hard drop: `wild` and `insane` edits |
| `chiptune` | 150 | 8-bit squares and arps, playful: games, retro, fun tools |
| `calm` | 80 | soft pads, gentle plucks, no hard drums: under a voice-over, tutorials |
| `bright` | 116 | uplifting pop plucks and claps: consumer apps, friendly products |
| `uk-garage` | 132 | 2-step shuffle, skippy kicks, chopped chord stabs: playful launches, social Shorts |
| `dnb` | 172 | fast breakbeats, a rolling reese bass: speed, performance, fast dev tools |
| `minimal-tech` | 126 | dry clicks and rims (no claps), a rolling 16th sub that skips the kick, one muted note opening up over 4 bars, no chords: infra, CLIs, serious tools |
| `indie-electro` | 118 | driving eighth-note bass, muted arps, claps: consumer and creative tools |
| `jazz-hop` | 88 | swung boom-bap, jazzy seventh chords, soft keys: indie makers, notes and writing apps |
| `phonk` | 140 | cowbell melody, distorted 808s, dark drive: gaming, edgy hype edits |
| `ambient-pulse` | 96 | soft pulsing pads, a gentle kick, airy: AI and research tools, calm teasers |
| `breakbeat` | 130 | broken beats, punchy snares, an acid bass: bold teasers, hacker tools |
| `editorial` | 92 | restrained and modern: a warm low-mid pulse, soft attacks, a quiet rim-and-shaker groove, no plucks or chip leads: paper and ink looks, serious engineering products |
| `kinetic` | 128 | the clean high-energy default: tight punchy drums, warm sub bass, muted synth stabs, a fill every 4 bars and a hard drop, no chimes: hype reels and launches |
| `noir-minimal` | 108 (98 to 118) | dark and dry: rim, wood and click percussion, a sparse kick, warm sub swells, a slow low atmosphere, one low note per phrase, no chord stabs, no riser: `fragmented-dark` reveals, security, infra |
| `cinematic-pulse` | 110 (100 to 116) | a tight analog sub ostinato, low toms, a dark string bed, controlled tension risers into each phrase, a low-end impact on the drop and every phrase: `physical-mechanism` films, hardware-like products |

**High energy (120 to 132 BPM):** use `kinetic` for `/reel-hype` and any `wild` edit unless the user names a genre or brings a track. It has no bells and no arcade plucks. `phonk` (a cowbell melody) and `chiptune` (8-bit squares) are loud, narrow sounds on purpose: only when the user asks for that sound. For calmer cuts use `editorial` (92 BPM).

**`minimal-tech` vs `kinetic`:** both run at about 126 to 128 BPM, but `kinetic` is a house-shaped groove (claps on 2 and 4, chord stabs, a crash and a fill every phrase) and `minimal-tech` has no chords and no claps at all: rims, clicks, a rolling sub and one hypnotic note. Pick `minimal-tech` for serious infra and dark looks, `kinetic` for launches and hype.

**`noir-minimal` vs `cinematic-pulse`:** `noir-minimal` is dry and close (wood, rims, clicks, sub swells, almost no reverb on the drums) and never builds; `cinematic-pulse` is wide and driving (a 16th sub ostinato, toms, a string bed) and builds tension every 4 bars into a low impact.

**Every lead's body stays under 1.5 kHz** (the ringing guard: no narrow 1.5 to 6 kHz tone may hold over the edit), so no genre has a bell, a chime or a piercing pluck on top. `editorial`, `ambient-pulse`, `calm` and `jazz-hop` let each note's attack through up to 4 kHz and let it die away within 50 to 80 ms, like a real key: clear and open, never ringing.

**`editorial` vs `breakbeat` vs `ambient-pulse`:** pick `editorial` when the look is paper, ink, grids and real data (`swiss-editorial`, research, infra, compilers, anything that should feel considered rather than hyped), and under a calm voice-over that still needs a pulse. It has no riser, no drop hit and almost nothing above 3 kHz, so it never sounds bouncy. Pick `breakbeat` when the edit is `bold` or louder and the cuts hit hard. Pick `ambient-pulse` when the mood is airy and floating (soft keys, wide pads) rather than grounded.

How it's built:
- **Arrangement:** an intro, a build with a riser and a snare roll, the drop on the first bar line at or after `--drop-at`, the main section with a melody that varies every other bar (from 116 BPM up it sits lower, is low-passed and, except in `hype` and `chiptune`, plays two bars then rests two), and an ending that resolves on the last bar.
- **Sync:** it writes `music.cues.json` next to the track, with the tempo, beat, bar times, the drop and the sections. Put `bpm` into `CONFIG.bpm`, keep `audioFrom: 0`, and every `b(n)` lands on the track's beats; put the reveal at `cues.drop`.
- **Loudness:** about -14 LUFS, peaks near -1.5 dBFS. `mix.py` normalizes again when a voice is added.
- **Variation:** `--seed` picks the progression and melody; `--variant N` (default: from the seed) picks the arrangement: drum groove, bassline, lead sound and arc (straight, a breakdown bar before the end, or a lift an octave up in the second half). `--bpm` and `--key` move tempo and pitch. The picks land in `cues.json` under `"variation"`. Record genre + seed + variant in the history so the next video doesn't repeat them. The same arguments always give the same file, byte for byte.
- **Archetype picks:** `--archetype <name>` picks the genre for the reveal archetype (`recipes/archetypes.md`), a key and a tempo in the genre's range, skipping the genres, keys and tempos the last tracks in `--history` used:
  ```bash
  uv run --no-project --with numpy python $SK/scripts/compose.py --archetype fragmented-dark --history "$(python3 $SK/scripts/setup.py --history)" --seconds 22 --drop-at 4 --seed 3 --out $WORK/short/music.wav
  ```
  | Archetype | Genres it picks from |
  |---|---|
  | `fragmented-dark` | `noir-minimal`, `minimal-tech` |
  | `cause-effect` | `kinetic`, `indie-electro` |
  | `physical-mechanism` | `cinematic-pulse` |
  | `editorial-broadsheet` | `editorial` |
  | `lab-notebook` | `ambient-pulse`, `editorial` |

  `--genre`, `--key` and `--bpm` still win. Record the printed genre, key and tempo in the history.
- **Picking:** choose the genre from the design pass (the mood, the motion level), not by habit. Change `--seed` until the melody fits, then `--variant` for a different groove under the same melody. At effort `standard` and up, offer the user two seeds or two genres as short clips before rendering.
- **Requirements:** numpy, through `uv run --no-project --with numpy` (never plain `uv run` inside a project: it would create `.venv/` and `uv.lock` there). The first run downloads numpy once.

## A user's track

```bash
uv run --no-project --with numpy python $SK/scripts/compose.py --track <track> --seconds 22 --drop-at 4 --out $WORK/short/music.wav
```

- **What it does:** finds the track's beat grid (onset-flux tempo and phase) and its drops (the biggest bar-to-bar rises in kick and bass energy), then cuts the track so the strongest drop at or after `--drop-at` lands on a beat of the video, and the cut starts on a beat. It writes `music.wav` and `music.cues.json` with the same fields as a composed track (`bpm`, `beat`, `bars`, `drop`, plus `drops`, `audioFrom` and `source`), so the rest of the pipeline is the same: `CONFIG.bpm` from cues, `audioFrom: 0`, the reveal at `cues.drop`.
- **Other drops:** `drops` lists every candidate inside the cut. If the user hears a different one as the drop, cut again with a different `--drop-at`.
- **Mixing:** `mix.py --track <file> [--track-from S]` uses a track as the music bed under the voice instead of the video's own audio.
- **Just the analysis:** `beatgrid.py <track> --drop-at 4` prints tempo, the first beat, a bar-by-bar bass chart and the drop candidates, and the `audioFrom` that puts each at 4 s, for a page that plays the original file.
- **`--envelope`** writes the track's energy per frame for audio-reactive visuals (`Motion.react`, with `offset: audioFrom`). It works on composed tracks too.

## Under a voice

In `demo`, prefer `calm` or `lofi`, or a user track that stays out of the voice's way. `mix.py` brings voice and music to the same loudness and dips the music by a fixed `duck_db` (in `config.json`) under each line, then prints the gap for every line with a verdict (aim 9 to 14 dB).
