# Profile hero

A compact, offline GIF inspired by the Readynaz `DotField` component. It uses the actual public Readynaz logo and portrait as halftone grids, pairs nearby cells along a Hilbert curve, and gently disperses and re-forms them. Static PNG is provided for reduced motion. No external assets are loaded by the animation at render time.

Source artwork: [logo](https://readynaz.com/content/assets/images/logo.svg) and [portrait](https://readynaz.com/content/assets/images/profile.webp). The original website animation is implemented in [Raksara](https://github.com/ygrip/raksara/blob/main/sveltekit/src/lib/components/DotField.svelte).

Optional regeneration (not required by the daily profile updater): use Python with Pillow and CairoSVG, the two original artwork files, and DM Sans/DM Mono font files under the specified font directory.

```sh
python3 scripts/render_hero.py --logo logo.svg --portrait profile.webp --font-dir /path/to/fonts --output assets
```

Only the rendered hero assets are stored here, not the original portrait. The profile updater is independent of the artwork: edit `scripts/project_topics.json` to add categories or canonical public site links, or assign the recognized GitHub topics to new public repositories. The scheduled workflow shows at most two projects in each category and three recent distinct public repos, and commits only if the generated section changes.
