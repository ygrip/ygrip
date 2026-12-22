# Profile assets and updating

The hero alternates the original [Readynaz logo](https://readynaz.com/content/assets/images/logo.svg) and the official [GitHub mark](https://github.com/primer/octicons/blob/main/icons/mark-github-24.svg) (Octicons, [MIT](https://github.com/primer/octicons/blob/main/LICENSE)). Both marks hold as clean silhouettes, with a gentle diagonal dotted dissolve between them. No portrait is used. The PNG is the reduced-motion fallback.

Optional hero regeneration: use Python with Pillow and CairoSVG, the two source SVGs, and DM Sans/DM Mono font files under the specified font directory.

```sh
python3 scripts/render_hero.py --logo logo.svg --github-logo mark-github-24.svg --font-dir /path/to/fonts --output assets
```

## Activity and project cards

The [Refresh public profile](https://github.com/ygrip/ygrip/actions/workflows/profile.yml) workflow reads the public GitHub Events and repository APIs daily at 02:17 UTC (09:17 WIB). It regenerates the topic grid, native text project links, three-slide recent-activity carousel and static fallback, and commits only changed files. Activity is a generated snapshot, not a hand-written list. GitHub's public event feed may be delayed, is limited, and does not expose private activity. Entries are selected from three distinct owned public repositories, newest first.

To refresh immediately, open the workflow on GitHub and select **Run workflow** (main). No personal access token is required. For a local refresh:

```sh
python3 -m unittest discover -s scripts -p 'test_*.py'
python3 scripts/update_profile.py
git diff
```

Commit the changed README and generated assets if running locally. Edit `scripts/project_topics.json` to curate categories, featured labels and public site links; recognized GitHub topics automatically fill available slots (up to five projects per topic). Public site links use a globe, repository links use the GitHub mark, and explicitly curated name-only entries have a lock icon. Each project category is independently collapsed by default using GitHub’s native details/summary element. Click its image (or disclosure arrow) to reveal the projects. Each project name is real selectable HTML text, not embedded in an image. Compact 22px icons and smaller native label text reduce wrapping in GitHub's mobile app. The script never retrieves private repositories. The bio and social links are outside the generated section and can be edited normally.
