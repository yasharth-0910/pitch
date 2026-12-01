// pitch block: frame-exact playback of real footage (screen recordings, game footage, earlier videos) as an image
// sequence, so every rendered frame shows exactly the right source frame. Load after motion.js.
// Extract the frames once:
//   ffmpeg -ss <start> -t <seconds> -i in.mp4 -vf "fps=30,scale=<w>:<h>" -q:v 4 clips/<name>/f%03d.jpg
// In scene.js:
//   Clip.mount($("#tile1"), { src: "clips/2048/f%03d.jpg", count: 102, at: 0.2, fit: "cover", hold: true });
//   src: a pattern with %03d (1-based, like ffmpeg); at: when frame 1 shows; fps: the frames' rate (default 30);
//   loop: repeat; hold: keep the first frame before `at` and the last after the end (otherwise blank);
//   rate: playback speed (2 = twice as fast, 0.5 = slow motion).
// The template's __ready waits for Clip.ready(), so every frame is decoded before rendering starts.
(function () {
  const loads = [];
  window.Clip = {
    ready() { return Promise.all(loads); },
    mount(el, { src, count, fps = 30, at = 0, loop = false, hold = true, fit = "cover", rate = 1 } = {}) {
      const frames = [];
      for (let i = 1; i <= count; i++) {
        const img = new Image();
        img.src = src.replace("%03d", String(i).padStart(3, "0"));
        frames.push(img);
        loads.push(img.decode().catch(() => console.warn(`Clip: missing ${img.src}`)));
      }
      const canvas = document.createElement("canvas");
      Object.assign(canvas.style, { width: "100%", height: "100%", display: "block" });
      el.append(canvas);
      const ctx = canvas.getContext("2d");
      const draw = (t) => {
        // check both sides: a 150 px wide box wants width 300, the canvas default, and would keep the default height
        if (canvas.width !== el.offsetWidth * 2 || canvas.height !== el.offsetHeight * 2) { canvas.width = el.offsetWidth * 2; canvas.height = el.offsetHeight * 2; }
        let i = Math.floor((t - at) * fps * rate);
        if (loop) i = ((i % count) + count) % count;
        else if (i < 0 || i >= count) {
          if (!hold) { ctx.clearRect(0, 0, canvas.width, canvas.height); return; }
          i = i < 0 ? 0 : count - 1;
        }
        const img = frames[i];
        if (!img.naturalWidth) return;
        const cw = canvas.width, ch = canvas.height, ir = img.naturalWidth / img.naturalHeight, cr = cw / ch;
        let w = cw, h = ch;
        if ((fit === "cover") === (ir > cr)) w = ch * ir; else h = cw / ir;
        ctx.clearRect(0, 0, cw, ch);
        ctx.drawImage(img, (cw - w) / 2, (ch - h) / 2, w, h);
      };
      if (window.Motion) Motion.every(draw);
      return { draw };
    },
  };
})();
