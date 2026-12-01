# Step 8: Voice and captions

Skip the voicing part when the video has no voice. Captions still work without one.

## Choosing the voice

```bash
python3 $SK/scripts/voice.py status
```

It prints what's ready, what else exists, what each costs and how to set it up. On `auto` it uses VoiceStudio if it's running, then Gemini if a key is set, then the system voice. ElevenLabs (paid) is only used when chosen.

If only the system voice is available, **ask the user once**, passing on that list in plain words:
- the system voice now (free, local, basic);
- the VoiceStudio app (free, local, much better; its default model is non-commercial);
- a `GEMINI_API_KEY` (free tier, about 10 voice-overs a day);
- an `ELEVENLABS_API_KEY` (paid per character; the count is shown first).

Keys go in their shell environment or `$SK/.env`. **Never ask for a key in chat**, and never write one yourself. `setup.py --voice NAME` saves their choice. If no one can be asked, use the system voice and say so in the report.

**To compare voices,** run `voice.py voices --provider P`, then `voice.py try "<line>" --provider P --voice V`, which writes a sample to `demo-output/voice-tries/`. A Gemini try costs 1 request; ElevenLabs needs `--yes`.

## Voicing

```bash
python3 $SK/scripts/voice.py speak $OUT/work/<type>.json [--provider P]
```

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
