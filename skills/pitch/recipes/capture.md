# Capturing real material, by project type

**The ladder,** for every type. Go down only when a rung fails, and say in the plan which rung you used:

1. **Run it and capture live.**
2. **Use media already in the repo:** screenshots, GIFs, videos, docs images, store listings, `Saved/Screenshots`, marketing folders.
3. **Rebuild faithfully from source:** render the project's own components and CSS with demo data. Label it "recreated from the source" on screen or in the description.
4. **Ask the user** with an exact shot list: what to open, what to click, window size, how long to record, where to save.
5. **Tell the story from real code and output:** code scenes, real command output, diagrams made from the docs.

**Never** fake a UI that pretends to be the product, use stock footage, or show someone else's product.

## Supported in v0.1

### Web app (React, Vue, Svelte, Next, Rails, Django, Laravel...)

1. **Start it.** Find the dev command in README or manifests (`npm run dev`, `rails s`...). Ask before installing dependencies. Start it in the background, note its process id, and wait for the port.
2. **Data.** If it needs a database or services, use `docker compose up` when the repo has one, plus its seed or fixture data. Otherwise ask.
   - For logins, use a test account the project seeds or the user gives for this local app, never real credentials.
   - Fill anything about people with demo data.
3. **Write `$WORK/shots.json`** for each flow (entry, key action, result): `url`, `steps` (JS run in the page: set values, click, dispatch events), `wait`, `out`.
   - Capture at 1440x900; at 430x932 too if the mobile layout is worth showing in a `short`.
   - For one card, table or heading, add `"selector": "<css>"` (and `"pad"`, default 24) to capture just that component, scrolled into view; full-page shots with the card in a corner leave a dead band the audit flags.
   - To point at something, mark the live page: `"highlight"`, `"strike"` or `"underline"` with a selector, plus `"accent": "#rrggbb"` from the design. The flags of the same names set them for every shot.
   - If the page calls a live LLM or API, make one throwaway request first so cold-start latency isn't recorded.
4. **Capture:** `$E $SK/scripts/capture.cjs $WORK/shots.json`. Each shot gets a fresh, in-memory browser session (no carried-over storage). Raise `"wait"` for pages that fade content in. Use `"read"` to save values shown on the page to `captures.json`, so any fact on screen can be checked.
   - A skipped shot names a pattern (key, token, email, phone). Switch to demo data. Use `"allow"` only after the user confirms the value is fake.
   - Pages that aren't local are refused unless the user adds their own staging host to `"allow_hosts"` and `--allow-remote` is passed on the command line.
   - Hide dev-server overlays (like the Next.js dev badge) and scrollbars: add this as the last step of each shot, then check the screenshot.
     `"(()=>{const s=document.createElement('style');s.textContent='nextjs-portal{display:none!important}::-webkit-scrollbar{display:none}';document.head.append(s)})()"`
5. **Stop the server** by its process id.

### Static site, docs, blog

Build it if it's a generator (Hugo, Astro, Jekyll...), serve the output folder on localhost (`python3 -m http.server`), and capture as above.

### CLI tool or TUI

1. **Pick 2 to 4 real commands** that show the value (from README, `--help`, examples, tests). Never `ls`, `tree`, `find` or other file listings (see "Proof shots" in `steps/capture.md`).
2. **Make a sandbox:** a temp folder with sample input. Use the repo's own fixtures or tiny files you write, never the user's real data.
3. **Write `$WORK/session.json`** (`cwd`, `cols`, `rows`, `steps`) and run `python3 $SK/scripts/term.py $WORK/session.json`.
   - Risky commands are refused. Output that looks like a secret or personal data drops the step.
4. **Play it back** with `$SK/blocks/terminal.js`: style the terminal in the design pass, then add a typing speed, prompt and palette.
5. **Long outputs:** cut to the lines that matter, by recording a narrower command rather than editing the output.

### Running a CLI or library from source

Many repos can't run as cloned: data files generated at build time, a package that has to be installed, a compiled extension.
1. **Copy, don't touch:** make a sandbox copy in `$WORK/sandbox/` (or a temp folder) and build or prepare it there.
2. **Python:** `uv run --no-project --python <absolute path to python3> --with <dep> ...` with `PYTHONPATH=<sandbox>`; read dependencies from `pyproject.toml` or `setup.py`. Put any shims in `$WORK/bin/` and add `"path": ["bin"]` to `session.json`; never name a shim `python` while calling uv from it.
3. **Node:** `npm ci` or `npm install` only in the sandbox copy, with the user's OK.
4. **Compiled (Rust, Go, C):** build in the sandbox if the toolchain is installed; otherwise ask the user for a built binary or fall to rung 2 of the ladder.
5. **Then** record as below. At the end, `git status` in the project must show nothing but `demo-output/`.

### Library, SDK, framework

1. **Write the smallest real example** (from README or `examples/`) in a temp folder, run it, and record it with `term.py`.
2. **Show the code** as a code scene: the few lines that matter, focused line by line, typeset in the design's mono face. Show the real output beside or after it.
3. **Before and after** works well: the problem without the library, then the same task with it. Both must be real and run.

### HTTP or GraphQL API

Run it locally, make 2 or 3 real requests with `curl` through `term.py` (or a tiny script), and show request and response. Use the OpenAPI spec for a map of endpoints.

## Not automated yet: use the ladder

| Type | Best rung today | Notes |
|---|---|---|
| Electron / Tauri desktop | 1: the renderer's dev server like a web app, or `record.cjs --cdp-url` on the dev build started with `--remote-debugging-port` | native menus and tray: rung 4 |
| Native desktop (Swift, WinUI, Qt, GTK) | 2 or 4: the user's Cmd+Shift+5 or OBS recording in `demo-output/rec/`, through `clips.py` | |
| iOS / Android / React Native / Flutter | 2 or 4: a simulator recording (`xcrun simctl io booted recordVideo`, `adb shell screenrecord`) through `clips.py`; Flutter and RN may have a web target (rung 1) | |
| Web game driven by the DOM (2048-style, keyboard or click input) | 1, fully: seed `Math.random` in a capture step, send synthetic `keydown`/`click` events step by step, capture the states that matter, and use `"read"` to record facts (score, moves) | label scripted play as scripted |
| Web game on a canvas (three.js, Phaser) | 1: `record.cjs` for real-time play, `capture.cjs` for still moments | label scripted play as scripted |
| Godot / Unity / Unreal | 2, then 4 with a shot list: the user's Movie Render Queue, Unity Recorder or OBS clip in `demo-output/rec/`, through `clips.py` | Never install an engine. For Unreal, look in `Saved/Screenshots` and `Saved/VideoCaptures`, and read the `.uproject` for maps and sequences to name in the shot list |
| AI / LLM app | 1 only with the user's OK (it may spend their credits); else 2 or recorded fixtures | label recorded runs |
| Bot (Discord, Slack, Telegram) | 3: run the bot logic on fixtures and show real replies in a chat view styled like the platform, labeled as a recreation | no real servers or users |
| Data / ML / notebook | 2: saved outputs, real charts, eval tables | don't retrain anything |
| Infra (Terraform, Kubernetes, CI) | 5: real `plan` or dry-run output on a sample, plus diagrams | never apply; scrub account ids and hosts |
| Hardware / embedded | 4: the user's photos and videos, plus real logs and plots | a simulator (Wokwi, Gazebo) if the repo uses one |
| Monorepo | ask which product the video is about | one video per product |
