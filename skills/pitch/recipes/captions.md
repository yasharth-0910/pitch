# Synced captions

Captions that follow the voice word by word keep people watching with the sound off. For a voice-less, music-led video they can land on the beat instead.

## 1. Time the words

```bash
python3 $SK/scripts/captions.py $OUT/work/<type>.json [--mode auto|even|beat] [--bpm N] [--per beat|half]
```

It writes `<type>-words.js` (`window.WORDS`) and `<type>-words.json` next to the script, and prints which way each line was timed:

| Mode | When | How |
|---|---|---|
| `voice` | VoiceStudio or ElevenLabs voiced the line | the provider's own word times (saved by `voice.py`) |
| `estimated` | a clip exists without word times (Gemini, the system voice) | the clip's real length shared out by syllables; the clip's real pauses matched to commas and full stops |
| `even` | no voice-over | each word gets its share of the time between the line's start and the next line, by syllables |
| `beat` | no voice-over, music-led (`--bpm`) | one word per beat (or half beat with `--per half`) from the line's start |

`--mode auto` (the default) picks the best available for each line: voice, then estimated, then even, or beat when `--bpm` is given. Run it again after `voice.py` re-voices a line.

## 2. Show them

Load the block and the timings in `scene.html`, after `motion.js`:

```html
<script src="captions.js"></script>
<script src="../short-words.js"></script>
```

Mount it in `scene.js`:

```js
Captions.mount($("#subs"), WORDS, { style: "karaoke", chunk: 3 });
```

| Style | What it does | Fits |
|---|---|---|
| `karaoke` | the phrase shows, the spoken word lights up (`.on`), spoken words stay (`.past`) | most videos |
| `pop` | words appear as they're spoken, the newest pops in | Shorts, `bold`/`wild` |
| `highlight` | a box (`.cap-box`) slides behind the spoken word | editorial, data, tutorials |
| `one` | one big word at a time | kinetic type, `wild`/`insane` |

The design pass styles `#subs`, `.cw`, `.on`, `.past` and `.cap-box`: font, size, colors, the box. In a `short`, keep captions inside the safe zone (13% to 80% of the height).

Burned-in captions and the `.srt` file come from the same script, so they always agree. Captions are still checked in stills like everything else.
