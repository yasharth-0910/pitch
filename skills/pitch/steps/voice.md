# Step 8: Voice and captions

Skip the voicing part when the video has no voice. Captions still work without one.

**Order matters:** voicing runs right after the script, before scenes are cut (`steps/plan.md`, "Audio first"). By the time you mix, the scenes already fit the clips.

## Choosing the voice

```bash
python3 $SK/scripts/voice.py --probe          # one JSON line: what works right now (no keys printed, nothing sent)
python3 $SK/scripts/voice.py status           # the same in words, with costs and setup steps
```

On `auto` it uses VoiceStudio if it's running, then Gemini if a key is set, then the system voice. ElevenLabs (paid) is never picked by `auto`. Use it only when the user said so in chat, and run with `--yes` only after they OK the character count.

**Pick a voice for this video, not a habit.** Every video gets its own voice and delivery, matched to the design's mood and motion level. Check the history file (`$(python3 $SK/scripts/setup.py --history)`) and don't reuse the last video's voice + style pair.

```bash
python3 $SK/scripts/voice.py --list-voices --provider gemini       # 30 voices with a style tag and what each suits
python3 $SK/scripts/voice.py --list-voices --provider elevenlabs   # curated archetypes, models, the account's voices
```

- **Gemini 3.8:** pick a voice from the list (an Extended Voice Library name or a custom `voice_...` id also works). Add `"style"` to the script (or `--style`) with a short delivery direction, for example `"calm, warm, unhurried"` or `"fast, punchy, grinning"`. It goes in `speech_metadata.style`, so it is never read aloud. Never write directions into the line text.
- **ElevenLabs:** an archetype name or a raw voice id. `--model eleven_multilingual_v2` (default) for steady demos, `eleven_v4` for expressive launch cuts.
- **VoiceStudio and the system voice:** `--list-voices --provider voicestudio|os`, then `--voice <id>`.
- Rough match: `calm` demos get an even or warm voice with a slow style; `bold` gets firm or bright; `wild`/`insane` get excitable or forward with a fast, punchy style.

**Cast the voice to the cut's mood.** The music genre (from the reveal archetype, `recipes/archetypes.md`) sets the energy the voice has to sit in:

| Music / mood | Voice (Gemini) | Style direction | Delivery |
|---|---|---|---|
| `noir-minimal`, `minimal-tech` (dark, sparse) | `Algenib`, `Iapetus`, `Orus`: dry, low, grounded | "dry, low, crisp, no smile" | tight: short lines, quick pickups, no lingering on the last word |
| `cinematic-pulse` (staged, physical) | `Orus`, `Alnilam`, `Gacrux`: firm, mature | "measured, grounded, confident" | each line ends on the mechanical event, then silence |
| `kinetic`, `indie-electro`, `hype` | `Kore`, `Fenrir`, `Puck`: firm or forward | "fast, punchy, grinning" | quick and on the beat |
| `editorial`, `ambient-pulse` (documentary) | `Schedar`, `Charon`, `Sadaltager`: even, informative | "even, precise, unhurried" | measured, room between lines |
| `calm`, `jazz-hop`, `lofi` (walkthrough) | `Umbriel`, `Algieba`: easy-going, smooth | "relaxed, warm, conversational" | unhurried |

Never pair a slow, upbeat tutorial voice (`Puck`, `Umbriel` at a relaxed pace, a smiling "friendly explainer" style) with a sparse dark track (`noir-minimal`, `cinematic-pulse`, `minimal-tech`): over a sparse bed it sounds like a different video. On those cuts write shorter lines, ask for a drier, crisper style, and keep the lines tight to the cuts. With ElevenLabs or VoiceStudio, pick the voice whose description matches the same row.

If only the system voice is available, follow the Voice row rules in `steps/plan.md` (ask once with all six options, never paste or request a key in chat).

Keys live in the user-global file `~/.config/pitch/.env` (`$XDG_CONFIG_HOME/pitch/.env` if set, `%APPDATA%\\pitch\\.env` on Windows), or the shell environment. `voice.py --init-env` creates the file and `voice.py --set-key gemini|elevenlabs` saves a key into it (the user runs it, the key is not shown). A `./.env` in the project is read as a fallback and never written. Order: environment, the user-global file, `./.env`, an old skill `.env`. `--probe` says which one each key came from. **Never ask for a key in chat** (if one gets pasted anyway, see `steps/plan.md`). `setup.py --voice NAME` saves their choice. If no one can be asked, use the system voice and say so in the report.

**To compare voices,** run `voice.py try "<line>" --provider P --voice V [--style S]`, which writes a sample to `$WORK/voice-tries/` and prints the path. A Gemini try costs 1 request; ElevenLabs needs `--yes`. Every sample is cached in the skill's state folder, so trying the same provider, voice, style, model and line again (in this project or the next) replays it with zero requests, even with no budget left. `--list-voices --provider gemini` marks the voices that already have a cached sample: start there when picking.

## Pronunciation check

Before voicing, read the script for words a voice may get wrong: non-English product names, brand names and acronyms (`Pragya`, `Qdrant`, `kubectl`, `SQLite`, `OAuth`). For each one, give that line a `"spoken"` field: the same line with the word respelled the way it should sound. The voice reads `"spoken"`; `"text"` stays exact for subtitles, captions and `teaser.txt`.

```json
{"t": 0.3, "text": "Pragya stores vectors in Qdrant.", "spoken": "Prag-ya stores vectors in Quadrant."}
{"t": 4.1, "text": "Then kubectl apply.", "spoken": "Then cube control apply."}
```

Short CLI and ML terms trip voices too. Respellings that work:

| Word | `"spoken"` |
|---|---|
| `curl` | `curl` as one word, "kurl" (never "C U R L") |
| `kubectl` | `cube control` |
| `ffmpeg` | `F F mpeg` |
| `reranker` | `re-ranker` |
| `sRGB` | `S R G B` |
| `LUFS` | `luffs` |
| `SRT` | `S R T` |
| `SQLite` | `S Q Lite` (or `sequel-ite`, if the project says it that way) |
| `npm`, `CLI`, `API` | `N P M`, `C L I`, `A P I` |
| `nginx` | `engine X` |
| `.json`, `.md` | `dot JSON`, `dot M D` |

Keep the same words in the same order where you can (respell, don't rephrase), so the voice's word times still line up with the captions. A respelling that changes the word count (`sRGB` as `ess R G B`) is fine: `captions.py` lines it up with the words around it and gives the displayed word the whole span, so the line keeps Whisper's exact times. Not sure how a name is said? Check the project's README or ask the user once. A cheap check: `voice.py try "<spoken line>"` with a local voice, or a Gemini try if the budget allows.

## Voicing

```bash
python3 $SK/scripts/voice.py speak $WORK/<type>.json [--provider P] [--voice V] [--style S] [--model M] [--speed S]
```

The script's `"voice"`, `"style"` and `"model"` are the defaults; flags override them. Changing any of them re-voices the lines (unchanged lines with the same voice, style and model stay cached).

- **Pace (`--speed S`, 0.75 to 1.35, default 1.0; also on `redo` and `split`):** retimes every clip without changing pitch (ffmpeg `rubberband` when it has it, else `atempo`). `meta.json` records `speed` and its word times are already scaled by 1/S, so captions, `mix.py` and the Whisper cuts stay exact: never retime a clip by hand. A different `--speed` than the earlier lines re-voices every line (same cost as a new voice); `redo` and a plain `speak` keep the recorded pace.

- **Requests:** it prints the count before sending, and unchanged lines cost nothing.
- **VoiceStudio and Gemini** voice the whole script in as few requests as their limits allow, then cut it into lines. VoiceStudio and ElevenLabs return each character's time, so the cuts and word times are exact.
- **Local Whisper** (`faster-whisper`, or the `whisper` command from `openai-whisper`; found automatically) makes Gemini takes just as exact: the take is transcribed on this machine with word times, and each cut lands in the silence between the last word of one line and the first word of the next, so a short opener like "On" or "Shiori." never ends up in the previous clip. Each cut starts 70 ms before Whisper's word start (never past the middle of the silence to the previous line, with a 10 ms fade-in), because Whisper anchors a word on its vowel and a quiet "Sh", "S" or "F" would otherwise be clipped; the word times in `meta.json` are shifted by exactly that pad. The word times go into `meta.json` for captions, kinetic word slams and cursor clicks (`captions.py` writes them per word). It uses the smallest Whisper model already downloaded (or `PITCH_WHISPER_MODEL`; `base` downloads once); `PITCH_WHISPER=off` skips it. If Whisper isn't installed, or its transcript doesn't match the script, the pause splitter runs instead: each cut is checked against the line's share of the words, and a `SPLIT DRIFT` warning means a phrase likely landed in the wrong clip (say "then reranked." at the start of the next line): listen to the two clips it names and `redo` the one that's off before mixing. Suggest `pip install faster-whisper` to users who voice with Gemini often.
- **The system voice** goes line by line; its first line can take minutes while the OS loads a voice.
- **Gemini's free tier** allows 3 requests a minute and 10 a day per model, reset at midnight Pacific. Plan at most 1 request per video (or per chapter), and ask before any redo. If the budget is gone, deliver without a voice and say when it resets.
- **One model per video.** When `gemini-3.8-flash-tts` is out for the day, Gemini falls back to `gemini-3.8-flash-lite-tts`, which sounds different. `meta.json` records each line's model, and `speak`/`redo` print `WARNING MIXED VOICE MODELS` when a video ends up with both. Never ship that: offer the user the uniform re-voice it prints (`voice.py speak <script> --model <model>`, every line in one take, about 1 request). `gate.py` fails a voiced video with mixed models.
- **VoiceStudio:** remind the user its default model is non-commercial.
- **ElevenLabs:** ask with the character count before `--yes`.
- **Cloning:** only the user's own voice, or one they have permission to use.
- **Disclosure:** say in the description when the voice is AI.

## Captions

```bash
python3 $SK/scripts/captions.py $WORK/<type>.json [--bpm N]
```

It times every word:
- from the voice's own times;
- estimated from the real clips;
- spread evenly with no voice;
- or on the beat with `--bpm`.

Show them with `blocks/captions.js`, as described in `recipes/captions.md`. Run it again after any line is re-voiced.

## Mixing

```bash
python3 $SK/scripts/mix.py $OUT/<type>.mp4 $WORK/<type>.json $OUT/<type>-vo.mp4 [--scenes scenes.json] [--target youtube|social]
```

First it checks sync against the script's `scenes` (or `--scenes`). On `SYNC FAILED` nothing is written: fix the named lines or scene times (re-render if the cuts moved), don't work around it. A line that runs over several quick cuts (an L-cut or J-cut) says so with `"scene_span": ["first", "last"]`; a quiet visual showcase is a scene with `"visual_hold": true` (see `steps/plan.md`).

It:
- brings voice and music to the same loudness;
- dips the music (and sound effects) a fixed amount under each line;
- normalizes to the target (YouTube -14 LUFS, social -16);
- trims each line toward the middle of the voice-over-music gap;
- keeps the file within -16 to -12 LUFS and true peak at -1 dB or under, and fails if it can't.

It prints each line's voice-over-music gap with a verdict (aim 9 to 14 dB). If lines say "music too loud" or "too quiet", change `duck_db` in `config.json` and run it again.
