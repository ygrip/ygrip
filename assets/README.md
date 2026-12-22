# Profile hero

A compact, offline GIF inspired by the Readynaz `DotField` component. It uses the actual public Readynaz logo and portrait as halftone grids, pairs nearby cells along a Hilbert curve, and reproduces the source motion model: a 45% stagger, eased curved trajectories, alternating curl, outward bloom, and exact grid landing. Four-second holds and 2.4-second flights follow Readynaz. Subpixel supersampling reduces flicker. Static PNG is provided for reduced motion. No external assets are loaded by the animation at render time.

Source artwork: [logo](https://readynaz.com/content/assets/images/logo.svg) and [portrait](https://readynaz.com/content/assets/images/profile.webp). The original website animation is implemented in [Raksara](https://github.com/ygrip/raksara/blob/main/sveltekit/src/lib/components/DotField.svelte).

Optional regeneration (not required by the daily profile updater): use Python with Pillow and CairoSVG, the two original artwork files, and DM Sans/DM Mono font files under the specified font directory.

```sh
python3 scripts/render_hero.py --logo logo.svg --portrait profile.webp --font-dir /path/to/fonts --output assets
```

Only the rendered hero assets are stored here, not the original portrait. The profile updater is independent of the artwork: edit `scripts/project_topics.json` to add categories or canonical public site links, or assign the recognized GitHub topics to new public repositories. The scheduled workflow generates a compact two-column topic grid (up to three entries per topic) and an auto-rotating activity SVG (three recent distinct public repos). Static artwork is provided for reduced motion, and individual activity links remain accessible. Explicit owner-curated name-only entries are plain text unless a matching repository is publicly listed; the updater never retrieves private repositories. It commits only when generated files change.
