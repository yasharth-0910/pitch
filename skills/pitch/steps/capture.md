# Step 2: Capture real material

Find the project's type in `recipes/capture.md` and follow its notes. Every type falls back down the same ladder; say in the plan which rung you used:

1. **Run it and capture live.**
2. **Use media already in the repo.**
3. **Rebuild faithfully from source,** labeled as a recreation.
4. **Ask the user** for screenshots or a recording, with an exact shot list.
5. **Tell the story from real code and output.**

**Two strikes, then ask.** If the dev server won't start, or a page is behind a login or keeps failing, try one fix (the documented command, a seeded test account the project ships). On the second failure stop: never loop, never fake the UI. Ask the user for 2 to 4 screenshots or a short screen recording of the exact flows (name them), saved into `demo-output/byo/` (move them to `$WORK/byo/` before delivery), and carry on with those.

## Tools

**Web UI:**
```bash
$E $SK/scripts/capture.cjs $WORK/shots.json
```
- localhost and local files only (local files must be inside the project; a remote staging host needs `"allow_hosts"` plus `--allow-remote`, only with the user's OK);
- click and type steps run before the capture;
- every shot gets a fresh, in-memory browser session;
- each page is scanned for keys, tokens, emails and phone numbers first. A match skips the shot and names the pattern, never the value;
- `"read"` saves values shown on the page to `captures.json`, so any fact you put on screen can be checked;
- raise `"wait"` for pages that fade things in.

**CLI or library:**
```bash
python3 $SK/scripts/term.py $WORK/session.json
```
- records real commands in a pseudo-terminal, with timing and colors;
- refuses risky commands;
- scans the output the same way as screenshots;
- writes `.rec.js` files that `blocks/terminal.js` plays back in a scene;
- **redacts by default:** your home folder and virtualenv paths with your username become `~`, and key or token shapes become `<REDACTED>`. Pass `--no-redact` only when the user wants the raw paths on screen.

Run commands in a sandbox copy or a samples folder, never against the user's real data.

**Warm up live endpoints first.** When a shot or recording calls a live LLM, API or model server (and the user has OK'd it), make one throwaway call before recording so cold-start latency, model loading or a first-request spinner doesn't end up on screen. Don't record the warm-up.

**Component shots and marks:** `capture.cjs --selector "<css>" [--pad 24]` (or `"selector"` / `"pad"` per shot) captures exactly that component plus padding, scrolled into view, so cards and headings are never cut in half or stranded in empty page. `--highlight`, `--strike` and `--underline "<css>"` with `--accent #rrggbb` draw the mark on the real page before the capture. Use these instead of lines or boxes placed over a flat screenshot later: the audit flags those as `FLOATING OVERLAY`.

## No sudo, no real data

Never run `sudo`. Never change the user's real databases, accounts or production state. When a live run would need elevated rights, credentials or hardware you don't have, run the real CLI or app against **sandboxed sample inputs** in `$WORK`, built from the repo's own test fixtures or builders, and label that footage `sample capture`.

## Proof shots

- **Proof is the product doing its job:** a real query and its answer, a real command and its output, an eval or test result, a live UI state.
- **Never use `ls`, `ls -la`, `tree`, `find`, `pwd`, `cat` of a config or any directory listing as proof.** A file list proves nothing. If no real run is possible, go down the ladder instead.
- **Legible on a phone:** in a `short`, a terminal or screenshot spans at least 90% of the safe width and its text renders at 36 px or more. Record terminals for a `short` at 40 to 50 `cols` and 12 to 18 `rows`; crop screenshots to the region that matters. Never a small box in a big empty frame.

## Turning shots into motion

Flat screenshots on black are on the banlist. Frame them the way the archetype does: a device or window with soft depth (`hardware-clean`, where `blocks/wall.js` can stage several captures), a grid crop with a rule (`swiss-editorial`), terminal chrome (`terminal-noir`), `blocks/browser.js` for a web product's closing beat, `blocks/ui-stage.js` for a lit 3D stage with a cursor and a match-cut lift-off (`studio-3d`). At effort `max`, give at least one section that archetype's staging.

## Before moving on

- Look at every capture yourself.
- Pick crop regions by eye, as `[x, y, w, h]` fractions of the image, and note them in the plan.
- Stop any server you started, by its process id.
