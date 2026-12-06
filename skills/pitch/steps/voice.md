# Step 8: Voice and captions

Skip the voicing part when the video has no voice. Captions still work without one.

## Choosing the voice

```bash
python3 $SK/scripts/voice.py --probe          # one JSON line: what works right now (no keys printed, nothing sent)
python3 $SK/scripts/voice.py status           # the same in words, with costs and setup steps
```

On `auto` it uses VoiceStudio if it's running, then Gemini if a key is set, then the system voice. ElevenLabs (paid) is never picked by `auto`. Use it only when the user said so in chat, and run with `--yes` only after they OK the character count.

**Pick a voice for this video, not a habit.** Every video gets its own voice and delivery, matched to the design's mood and motion level. Check `$SK/state/history.md` and don't reuse the last video's voice + style pair.

```bash
python3 $SK/scripts/voice.py --list-voices --provider gemini       # 30 voices with a style tag and what each suits
python3 $SK/scripts/voice.py --list-voices --provider elevenlabs   # curated archetypes, models, the account's voices
```

- **Gemini 3.8:** pick a voice from the list (an Extended Voice Library name or a custom `voice_...` id also works). Add `"style"` to the script (or `--style`) with a short delivery direction, for example `"calm, warm, unhurried"` or `"fast, punchy, grinning"`. It goes in `speech_metadata.style`, so it is never read aloud. Never write directions into the line text.
- **ElevenLabs:** an archetype name or a raw voice id. `--model eleven_multilingual_v2` (default) for steady demos, `eleven_v4` for expressive launch cuts.
- **VoiceStudio and the system voice:** `--list-voices --provider voicestudio|os`, then `--voice <id>`.
- Rough match: `calm` demos get an even or warm voice with a slow style; `bold` gets firm or bright; `wild`/`insane` get excitable or forward with a fast, punchy style.

If only the system voice is available, **ask the user once**, passing on that list in plain words:
- the system voice now (free, local, basic);
- the VoiceStudio app (free, local, much better; its default model is non-commercial);
- a `GEMINI_API_KEY` (free tier, about 10 voice-overs a day);
- an `ELEVENLABS_API_KEY` (paid per character; the count is shown first).

Keys go in their shell environment or `$SK/.env`. **Never ask for a key in chat**, and never write one yourself. `setup.py --voice NAME` saves their choice. If no one can be asked, use the system voice and say so in the report.

**To compare voices,** run `voice.py try "<line>" --provider P --voice V [--style S]`, which writes a sample to `demo-output/voice-tries/`. A Gemini try costs 1 request; ElevenLabs needs `--yes`.

## Voicing

```bash
python3 $SK/scripts/voice.py speak $OUT/work/<type>.json [--provider P] [--voice V] [--style S] [--model M]
```

The script's `"voice"`, `"style"` and `"model"` are the defaults; flags override them. Changing any of them re-voices the lines (unchanged lines with the same voice, style and model stay cached).

- **Requests:** it prints the count before sending, and unchanged lines cost nothing.
- **VoiceStudio and Gemini** voice the whole script in as few requests as their limits allow, then cut it into lines. VoiceStudio and ElevenLabs also save each word's time for captions.
- **The system voice** goes line by line; its first line can take minutes while the OS loads a voice.
- **Gemini's free tier** allows 3 requests a minute and 10 a day per model, reset at midnight Pacific. Plan at most 1 request per video (or per chapter), and ask before any redo. If the budget is gone, deliver without a voice and say when it resets.
- **VoiceStudio:** remind the user its default model is non-commercial.
- **ElevenLabs:** ask with the character count before `--yes`.
- **Cloning:** only the user's own voice, or one they have permission to use.
- **Disclosure:** say in the description when the voice is AI.

## Captions

```bash
python3 $SK/scripts/captions.py $OUT/work/<type>.json [--bpm N]
```

It times every word:
- from the voice's own times;
- estimated from the real clips;
- spread evenly with no voice;
- or on the beat with `--bpm`.

Show them with `blocks/captions.js`, as described in `recipes/captions.md`. Run it again after any line is re-voiced.

## Mixing

```bash
python3 $SK/scripts/mix.py $OUT/<type>.mp4 $OUT/work/<type>.json $OUT/<type>-vo.mp4 [--target youtube|social]
```

It:
- brings voice and music to the same loudness;
- dips the music (and sound effects) a fixed amount under each line;
- normalizes to the target (YouTube -14 LUFS, social -16);
- keeps true peaks under -1 dB after encoding.

It prints each line's voice-over-music gap with a verdict (aim 9 to 14 dB). If lines say "music too loud" or "too quiet", change `duck_db` in `config.json` and run it again.
