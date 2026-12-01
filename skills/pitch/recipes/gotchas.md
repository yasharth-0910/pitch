# Gotchas

Things that have actually gone wrong, and the fix for each.

**Scenes and rendering**
- **Seek forward only.** A `fromTo` in and a `to` out on the same property can render wrong after a backward seek. The scripts only seek forward; keep one in and one out tween per element and property.
- **Things showing before their time:** moves that bring something in must set its hidden state at build time (`gsap.set`) and tween with `immediateRender: false`. A rounded line cap shows as a dot even when the line is "undrawn", so hide the element too.
- **Hidden scenes:** use `display: none` or opacity 0, not `visibility` (a child's `visibility: visible` overrides it).
- **Copied pages:** check every `<script src>` points at the right file, and copy blocks fresh from the skill (a stale copy brings back fixed bugs).
- **`file://` pages can't `fetch()` local JSON.** Load data as `.js` files (`term.py`, `captions.py` and `beatgrid.py --envelope` all write them).
- **Fonts and images:** wait for them before any capture (`__ready`). No web fonts from a CDN; copy font files locally. macOS system fonts are `.ttc` collections: use the family name and `font-weight`, or a single-weight file.

**Audio**
- **Gemini TTS reads a style prefix aloud** ("Say calmly: ..."). Send plain text and steer the tone with punctuation.
- **ffmpeg fades after trims:** use `atrim=a:b,asetpts=PTS-STARTPTS` before fades. An output `-ss` with `afade` uses the source clock and can silence the whole clip.
- **`alimiter`** defaults to auto gain (`level=1`). Use `level=0`.
- **`amix` and `sidechaincompress` stop with their shortest input.** Pad the voice to the video length (`mix.py` does).
- **AAC overshoots** a limited signal on sharp synthesized sounds. `mix.py` re-encodes quieter when the measured true peak is over -1 dB.

**Tools**
- **`uv`:** always `--no-project` (otherwise it writes `.venv/` and `uv.lock` into the project). Never call `uv run --python` from a folder where a shim named `python` is on PATH: it recurses. The first numpy download can take minutes.
- **Some ffmpeg builds have no `drawtext`.** Don't depend on it.
- **zsh doesn't split `$VAR` into words.** Use arrays, or pass arguments one by one.
- **YouTube chapters:** the first at 0:00, at least 3, each at least 10 s.
