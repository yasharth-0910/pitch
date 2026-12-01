# Sound effects

Pitch ships 27 small sounds in `$SK/assets/sfx/` (167 KB in total). All of them are CC0, so they need no credit and can't cause copyright claims:
- 19 recorded sounds picked from Kenney's packs;
- 8 sounds synthesized for Pitch (whooshes, risers, swells, drops, a key click).

`assets/sfx/index.json` lists every sound with its length and what it's for. Place a sound in `scene.js` with:

```js
sfx("whoosh-short", b(8) - 0.2);     // name, time in seconds, optional gain (default 0.8)
```

`render.cjs` mixes the sounds over the music. They also survive `mix.py`, which treats music plus sound effects as one bed under the voice.

## Which sound for which moment

| Moment | Sounds |
|---|---|
| A cut or whip pan | `whoosh-short` (start it 0.15 to 0.25 s before the cut) |
| A big camera move, cube, flip | `whoosh-long` |
| Building into a drop or reveal | `riser-2s`, `riser-4s` (end exactly on the hit), `reverse-swell` (into a cut) |
| The drop, the big reveal | `hit-heavy` plus `sub-drop` underneath |
| Slams, stamps, word hits | `hit-medium`, `slam-plate` |
| Calm reveals, things settling | `thud-soft` |
| Cards, words, items appearing | `pop`, `pop-high`, `pop-low`, `tap` (vary them in a list) |
| A cursor click or button press | `click-ui`, `click-soft` |
| Toggles, mode changes | `toggle`, `switch-deep` |
| Hover, small slides | `hover`, `swish-short` |
| Typing | `key`: one per typed character or every second one, with tiny timing variation |
| Success, done, a milestone | `ding`, `sparkle`, `bell-hit` (good on the end card) |
| Errors, the problem scene | `error-buzz`, `glitch` |
| After the peak, into calm | `downlifter` |

## Mixing them

- **Sound follows motion.** A sound with nothing moving on screen feels wrong; a big move without sound feels empty at `wild` and `insane`.
- **Gain:**
  - about 0.8 for hits and whooshes;
  - 0.4 to 0.6 for pops, clicks and keys;
  - 0.3 to 0.5 for risers under music.

  Repeated small sounds stay quiet.
- **How many, per level:**

  | Level | Sound effects |
  |---|---|
  | `calm` | almost none: a click or two, `thud-soft` on reveals |
  | `bold` | one per scene change or reveal |
  | `wild` | most moves |
  | `insane` | nearly every move, layered (a riser into `hit-heavy` plus `sub-drop` plus a flash) |
- **Lock big hits to the music's strong beats** (`beatgrid.py`), so the effect and the drum hit land together.
- **Under a voice-over,** keep effects sparse and away from the words; `mix.py` dips the whole bed under each line anyway.
- **More sounds:** the user can drop their own files next to `scene.html` and use the file name: `sfx("my-sound.wav", t)`.
