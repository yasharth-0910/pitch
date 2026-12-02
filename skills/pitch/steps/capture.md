# Step 2: Capture real material

Find the project's type in `recipes/capture.md` and follow its notes. Every type falls back down the same ladder; say in the plan which rung you used:

1. **Run it and capture live.**
2. **Use media already in the repo.**
3. **Rebuild faithfully from source,** labeled as a recreation.
4. **Ask the user** for screenshots or a recording, with an exact shot list.
5. **Tell the story from real code and output.**

## Tools

**Web UI:**
```bash
$E $SK/scripts/capture.cjs $OUT/work/shots.json
```
- localhost and local files only (local files must be inside the project; a remote staging host needs `"allow_hosts"` plus `--allow-remote`, only with the user's OK);
- click and type steps run before the capture;
- every shot gets a fresh, in-memory browser session;
- each page is scanned for keys, tokens, emails and phone numbers first. A match skips the shot and names the pattern, never the value;
- `"read"` saves values shown on the page to `captures.json`, so any fact you put on screen can be checked;
- raise `"wait"` for pages that fade things in.

**CLI or library:**
```bash
python3 $SK/scripts/term.py $OUT/work/session.json
```
- records real commands in a pseudo-terminal, with timing and colors;
- refuses risky commands;
- scans the output the same way as screenshots;
- writes `.rec.js` files that `blocks/terminal.js` plays back in a scene.

Run commands in a sandbox copy or a samples folder, never against the user's real data.

## Proof shots

- **Proof is the product doing its job:** a real query and its answer, a real command and its output, an eval or test result, a live UI state.
- **Never use `ls`, `ls -la`, `tree`, `find`, `pwd`, `cat` of a config or any directory listing as proof.** A file list proves nothing. If no real run is possible, go down the ladder instead.
- **Legible on a phone:** in a `short`, a terminal or screenshot spans at least 90% of the safe width and its text renders at 36 px or more. Record terminals for a `short` at 40 to 50 `cols` and 12 to 18 `rows`; crop screenshots to the region that matters. Never a small box in a big empty frame.

## Before moving on

- Look at every capture yourself.
- Pick crop regions by eye, as `[x, y, w, h]` fractions of the image, and note them in the plan.
- Stop any server you started, by its process id.
