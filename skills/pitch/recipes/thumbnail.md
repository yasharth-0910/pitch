# Thumbnails and covers

On YouTube the thumbnail decides whether anyone watches. Design it like a poster, in the project's own look, after the video's design pass.

| File | Size | Where it's used |
|---|---|---|
| `<type>-thumb.jpg` | 1280x720 | YouTube thumbnail for `demo` and `teaser` (upload it in YouTube Studio) |
| `<type>.jpg` | the video's size | the poster, which is also frame 0, so feeds and Shorts show it as the cover |
| `social-card.png` | 1200x630 | link previews on X, LinkedIn, Slack, and a repo or website `og:image` |

## How to make one

1. **Make a page.** Copy the video's `scene.html`, `scene.js` and assets to `$WORK/thumb/`. Set `CONFIG.width`/`height` to 1280x720 (1200x630 for the social card), keep only a single composed frame (one static layout, no timeline needed beyond a `.set`), and set `CONFIG.out` to `../../<type>-thumb.mp4` (only the name is used).
   - **Keep the `#fit` / `#stage` wrapper and `fit()` from `scene.js`.** `render.cjs` opens the page at half size, and only that wrapper scales the stage into the window. A hand-made page laid out at full size would come out zoomed in on its top-left corner, so `render.cjs` stops with `NOT FITTED` instead.
2. **Render it** with `$E $SK/scripts/render.cjs $WORK/thumb/scene.html --still 0 --out $OUT/<type>-thumb.jpg`. It also writes `<type>-thumb-small.png` at 168 px wide.
3. **Look at the small one.** If the words or the main object don't read at 168 px, make them bigger, cut words, or raise contrast.
4. **At effort `standard`, make two variants** (a different hook line or focal crop) and show both to the user. At `max`, make three.
5. **The social card** is the same idea at 1200x630, with the product name and the one-line promise.

## What works

- **One focal point:** the real product at its best moment (a cropped, zoomed real screen), or the project's signature device. Not a collage.
- **Two to five words, huge.** At least a third of the height. Not the video title repeated: the hook, the result, or the surprise.
- **High contrast and a simple background.** It's seen small, on white and on dark mode.
- **The project's own look.** The same palette, type and device as the video, so the thumbnail and the video feel like one thing.
- **Keep clear of YouTube's corner badges:** nothing important in the bottom-right corner, where the duration badge sits.

## What doesn't

- Claims the video doesn't back up, fake numbers, fake faces or reactions, arrows pointing at nothing.
- Tiny UI screenshots without a crop: nobody can read a full window at 168 px.
- Stock photos or anything not from the project.
