// pitch block: plays back a term.py recording inside a scene. Seekable (a pure function of time).
// Load it in scene.html after gsap and before scene.js, together with the recording's .js file:
//   <script src="terminal.js"></script> <script src="rec/session.rec.js"></script>
// In scene.js:
//   const term = Terminal.mount($("#term"), REC.session, { prompt: "$ ", typeCps: 32, maxGap: 0.7, speed: 1 });
//   Options: prompt (HTML), typeCps (typing speed), instant (true: commands appear already typed, no dead time),
//   cmdPause (s after a command before its output), maxGap (longest pause kept from the recording), speed,
//   stepPause (s between commands), tail (s held at the end), palette (16 colors).
//   Keep an empty terminal on screen for at most half a second: use instant or a fast typeCps for long commands.
//   tl.add(term.play(), b(8));          // term.duration = its length in seconds
// Looks come from the design pass: style the element (font, size, background, padding) and pass
// `palette` (16 colors) and `prompt` (HTML allowed) that fit the project. The block only does mechanics.
(function () {
  const DEFAULT = ["#1d1f21", "#cc6666", "#b5bd68", "#f0c674", "#81a2be", "#b294bb", "#8abeb7", "#c5c8c6",
                   "#666666", "#d54e53", "#b9ca4a", "#e7c547", "#7aa6da", "#c397d8", "#70c0b1", "#eaeaea"];

  function color256(n, pal) {
    if (n < 16) return pal[n];
    if (n < 232) { n -= 16; const c = (v) => (v ? 55 + v * 40 : 0); return `rgb(${c(Math.floor(n / 36))},${c(Math.floor(n / 6) % 6)},${c(n % 6)})`; }
    const g = 8 + (n - 232) * 10; return `rgb(${g},${g},${g})`;
  }

  // A small screen model: enough for prompts, colored output, \r progress bars, erase-line and cursor moves.
  function Screen(cols, rows, pal) {
    this.cols = cols; this.rows = rows; this.pal = pal;
    this.lines = [[]]; this.r = 0; this.c = 0; this.st = {};
  }
  Screen.prototype.put = function (ch) {
    const line = this.lines[this.r] || (this.lines[this.r] = []);
    if (this.c >= this.cols) { this.nl(); return this.put(ch); }
    line[this.c++] = { ch, st: this.st };
  };
  Screen.prototype.nl = function () { this.r++; this.c = 0; if (!this.lines[this.r]) this.lines[this.r] = []; };
  Screen.prototype.sgr = function (params) {
    const p = params.length ? params : [0];
    let st = { ...this.st };
    for (let i = 0; i < p.length; i++) {
      const n = p[i];
      if (n === 0) st = {};
      else if (n === 1) st.b = true; else if (n === 2) st.dim = true; else if (n === 3) st.i = true; else if (n === 4) st.u = true;
      else if (n === 22) { st.b = false; st.dim = false; } else if (n === 23) st.i = false; else if (n === 24) st.u = false;
      else if (n >= 30 && n <= 37) st.fg = this.pal[n - 30]; else if (n >= 90 && n <= 97) st.fg = this.pal[n - 82];
      else if (n >= 40 && n <= 47) st.bg = this.pal[n - 40]; else if (n >= 100 && n <= 107) st.bg = this.pal[n - 92];
      else if (n === 39) delete st.fg; else if (n === 49) delete st.bg;
      else if ((n === 38 || n === 48) && p[i + 1] === 5) { st[n === 38 ? "fg" : "bg"] = color256(p[i + 2], this.pal); i += 2; }
      else if ((n === 38 || n === 48) && p[i + 1] === 2) { st[n === 38 ? "fg" : "bg"] = `rgb(${p[i + 2]},${p[i + 3]},${p[i + 4]})`; i += 4; }
    }
    this.st = st;
  };
  Screen.prototype.write = function (s) {
    for (let i = 0; i < s.length; i++) {
      const ch = s[i];
      if (ch === "\x1b") {
        const m = /^\x1b\[([0-9;?]*)([A-Za-z])/.exec(s.slice(i)) || /^\x1b\][^\x07]*(\x07|\x1b\\)/.exec(s.slice(i)) || /^\x1b./.exec(s.slice(i));
        if (m && m[2]) {
          const nums = m[1].replace("?", "").split(";").filter(Boolean).map(Number);
          const k = m[2], n = nums[0] || 1;
          if (k === "m") this.sgr(nums);
          else if (k === "K") { const line = this.lines[this.r] || []; line.length = Math.min(line.length, this.c); }
          else if (k === "J" && nums[0] === 2) { this.lines = [[]]; this.r = 0; this.c = 0; }
          else if (k === "A") this.r = Math.max(0, this.r - n);
          else if (k === "B") this.r += n;
          else if (k === "C") this.c += n;
          else if (k === "D") this.c = Math.max(0, this.c - n);
          else if (k === "G") this.c = Math.max(0, n - 1);
          if (!this.lines[this.r]) this.lines[this.r] = [];
        }
        i += (m ? m[0].length : 1) - 1;
      } else if (ch === "\n") this.nl();
      else if (ch === "\r") this.c = 0;
      else if (ch === "\b") this.c = Math.max(0, this.c - 1);
      else if (ch === "\t") { do this.put(" "); while (this.c % 8); }
      else if (ch >= " ") this.put(ch);
    }
  };
  Screen.prototype.html = function () {
    const esc = (t) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const css = (st) => [st.fg && `color:${st.fg}`, st.bg && `background:${st.bg}`, st.b && "font-weight:700", st.dim && "opacity:.6",
      st.i && "font-style:italic", st.u && "text-decoration:underline"].filter(Boolean).join(";");
    return this.lines.slice(-this.rows).map((line) => {
      let out = "", run = "", cur = null;
      const flush = () => { if (run) out += cur ? `<span style="${cur}">${esc(run)}</span>` : esc(run); run = ""; };
      for (let c = 0; c < line.length; c++) {
        const cell = line[c] || { ch: " ", st: {} };
        const s = css(cell.st);
        if (s !== cur) { flush(); cur = s; }
        run += cell.ch;
      }
      flush();
      return out;
    }).join("\n");
  };

  // Timeline of one recording: [time, kind, payload] with typing and output, gaps compressed.
  function plan(rec, o) {
    const ev = []; let t = 0;
    rec.steps.forEach((step, k) => {
      ev.push([t, "prompt", null]);
      const typing = o.instant ? 0 : step.cmd.length / o.typeCps;
      for (let i = 0; i < step.cmd.length; i++) ev.push([t + (o.instant ? 0 : i / o.typeCps), "type", step.cmd[i]]);
      t += typing + o.cmdPause;
      ev.push([t, "out", "\r\n"]);
      let last = 0, carry = "";
      for (const [time, raw] of step.events) {
        // A color code can be cut across two reads ("\x1b[3" then "1m..."): hold the cut-off part for the next chunk.
        let text = carry + raw;
        const cut = /\x1b(\[[0-9;?]*)?$|\x1b\][^\x07]*$/.exec(text);
        carry = cut ? text.slice(cut.index) : "";
        if (cut) text = text.slice(0, cut.index);
        t += Math.min(time - last, o.maxGap) / o.speed; last = time;
        ev.push([t, "out", text]);
      }
      if (carry) ev.push([t, "out", carry]);
      t += k < rec.steps.length - 1 ? o.stepPause : 0;
      if (k < rec.steps.length - 1) ev.push([t, "out", "\r\n"]);
    });
    return { ev, duration: t + o.tail };
  }

  window.Terminal = {
    mount(el, rec, opts = {}) {
      const o = { prompt: "$ ", typeCps: 32, instant: false, cmdPause: 0.35, maxGap: 0.7, speed: 1, stepPause: 0.8, tail: 1, palette: DEFAULT, ...opts };
      const { ev, duration } = plan(rec, o);
      el.style.whiteSpace = "pre";
      const render = (t) => {
        const s = new Screen(rec.cols, rec.rows, o.palette);
        let html = "", promptHtml = "";
        for (const [time, kind, p] of ev) {
          if (time > t) break;
          if (kind === "prompt") { s.write(""); promptHtml = o.prompt; s.lines[s.r].push({ ch: "\u0000", st: { prompt: true } }); s.c++; }
          else s.write(p);
        }
        html = s.html().replace(/\u0000/g, promptHtml);
        el.innerHTML = html;
      };
      render(-1);
      return {
        duration,
        render,
        play() { const proxy = { t: 0 }; return gsap.to(proxy, { t: duration, duration, ease: "none", onUpdate: () => render(proxy.t) }); },
      };
    },
  };
})();
