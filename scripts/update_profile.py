#!/usr/bin/env python3
"""Refresh the GitHub profile's public activity carousel and topic grid."""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

LOGIN = "ygrip"
MAX_ITEMS = 3
START = "<!-- PROFILE-ACTIVITY:START -->"
END = "<!-- PROFILE-ACTIVITY:END -->"
TOPIC_CONFIG = Path(__file__).with_name("project_topics.json")
REPO_NAME = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SLUG = re.compile(r"^[a-z0-9-]+$")


def public_json(endpoint: str) -> list[dict]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ygrip-profile-updater",
    }
    # Actions supplies a short-lived repository token; local runs may be anonymous.
    # Only the two public GitHub endpoints are requested by main().
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(f"https://api.github.com{endpoint}", headers=headers)
    with urlopen(request, timeout=20) as response:
        result = json.load(response)
    if not isinstance(result, list):
        raise ValueError("GitHub did not return a list")
    return result


def safe_repo(name: object) -> bool:
    return (isinstance(name, str) and REPO_NAME.fullmatch(name) is not None
            and name.split("/", 1)[0].casefold() == LOGIN
            and name.casefold() != f"{LOGIN}/{LOGIN}")


def visible_repositories(repos: list[dict]) -> dict[str, dict]:
    return {
        repo["full_name"]: repo
        for repo in repos
        if repo.get("private") is False and not repo.get("archived")
        and not repo.get("disabled") and not repo.get("fork")
        and safe_repo(repo.get("full_name"))
    }


def clean_text(value: object, maximum: int = 100) -> str:
    if not isinstance(value, str):
        return ""
    text = " ".join(value.split())
    return text if len(text) <= maximum else text[:maximum-1].rstrip() + "…"


def h(value: object) -> str:
    return html.escape(clean_text(value), quote=True)


def date_label(value: object) -> str:
    if not isinstance(value, str):
        return ""
    try:
        date = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return ""
    return f"{date:%b} {date.day}, {date.year}"


def event_label(event: dict) -> tuple[str, str] | None:
    repo = (event.get("repo") or {}).get("name", "")
    url = f"https://github.com/{repo}"
    typ = event.get("type")
    data = event.get("payload") or {}
    action = data.get("action")
    if typ == "PushEvent":
        return "Updated", url
    if typ == "PullRequestEvent" and action in {"opened", "closed", "reopened"}:
        pr = data.get("pull_request") or {}
        number = data.get("number") or pr.get("number")
        label = "Merged a pull request in" if action == "closed" and pr.get("merged") is True else (
            "Opened a pull request in" if action in {"opened", "reopened"} else "Closed a pull request in"
        )
        return label, f"{url}/pull/{number}" if isinstance(number, int) and number > 0 else url
    if typ == "IssuesEvent" and action in {"opened", "closed", "reopened"}:
        number = (data.get("issue") or {}).get("number")
        label = {"opened": "Opened an issue in", "reopened": "Reopened an issue in", "closed": "Closed an issue in"}[action]
        return label, f"{url}/issues/{number}" if isinstance(number, int) and number > 0 else url
    if typ == "ReleaseEvent" and action == "published":
        return "Published a release for", url + "/releases"
    if typ == "CreateEvent" and data.get("ref_type") == "repository":
        return "Created", url
    return None


def activity_items(events: list[dict], public: dict[str, dict]) -> list[dict]:
    items = []
    seen = set()
    for event in sorted(events, key=lambda x: str(x.get("created_at", "")), reverse=True):
        repo = (event.get("repo") or {}).get("name", "")
        actor = (event.get("actor") or {}).get("login", "")
        if (event.get("public") is not True or not safe_repo(repo) or repo not in public
                or repo in seen or str(actor).casefold() != LOGIN):
            continue
        item = event_label(event)
        if item is None:
            continue
        verb, url = item
        items.append(dict(verb=verb, name=repo.split("/")[1], url=url,
                          when=date_label(event.get("created_at"))))
        seen.add(repo)
        if len(items) >= MAX_ITEMS:
            break
    return items


def public_site(url: object) -> bool:
    if not isinstance(url, str):
        return False
    parts = urlsplit(url)
    return (parts.scheme == "https" and parts.hostname is not None
            and (parts.hostname == "readynaz.com" or parts.hostname.endswith(".readynaz.com"))
            and not parts.username and not parts.password)


def project_groups(public: dict[str, dict], groups: list[dict]) -> list[tuple[dict, list[dict]]]:
    ordered = sorted(public.values(), key=lambda x: str(x.get("pushed_at") or ""), reverse=True)
    by_name = {repo["full_name"].split("/")[1].casefold(): repo for repo in ordered}
    explicit = {name.casefold(): group["id"] for group in groups for name in group.get("repositories", [])}
    assigned: dict[str, list[dict]] = {group["id"]: [] for group in groups}
    for repo in ordered:
        name = repo["full_name"].split("/")[1]
        category = explicit.get(name.casefold())
        if category is None:
            topics = {str(t).casefold() for t in (repo.get("topics") or [])}
            category = next((group["id"] for group in groups if topics.intersection(group.get("topics", []))), None)
        if category in assigned:
            assigned[category].append(repo)
    result = []
    for group in groups:
        slug = group["id"]
        if not SLUG.fullmatch(slug):
            raise ValueError("Invalid topic ID")
        limit = max(1, min(5, int(group.get("limit", 2))))
        items = []
        shown = set()
        for item in group.get("featured", []):
            name = str(item.get("repository", "")).casefold()
            title = clean_text(item.get("label"), 40)
            if not title or name in shown:
                continue
            repo = by_name.get(name)
            if public_site(item.get("url")):
                url = item["url"]
            elif repo:
                url = "https://github.com/" + repo["full_name"]
            elif item.get("nameOnly") is True:
                # Explicit owner-approved name only, never read private repository
                # metadata, manufacture a private URL, or infer visibility status.
                url = None
            else:
                continue
            items.append(dict(name=title, url=url))
            shown.add(name)
            if len(items) == limit:
                break
        for repo in assigned[slug]:
            if len(items) == limit:
                break
            name = repo["full_name"].split("/")[1]
            if name.casefold() not in shown:
                items.append(dict(name=group.get("displayNames", {}).get(name, name), url="https://github.com/" + repo["full_name"]))
                shown.add(name.casefold())
        if items:
            result.append((group, items))
    return result


ICONS = {
    "game": '<path d="M8 14h12m-6-6v12M29 12h.1M34 17h.1" stroke-width="3"/><rect x="4" y="5" width="35" height="24" rx="9"/>',
    "utility": '<rect x="3" y="5" width="36" height="27" rx="5"/><path d="m11 13 5 5-5 5m10 0h9"/>',
    "test": '<rect x="9" y="4" width="25" height="32" rx="4"/><path d="m14 13 3 3 5-6m-8 13 3 3 5-6m4-6h4m-4 10h4"/>',
    "ai": '<circle cx="21" cy="8" r="5"/><circle cx="7" cy="29" r="4"/><circle cx="35" cy="29" r="4"/><path d="m18 12-9 13m15-13 9 13M12 29h18"/>',
    "book": '<path d="M21 9c-6-5-12-5-18-3v26c6-2 12-2 18 3 6-5 12-5 18-3V6c-6-2-12-2-18 3v26"/><path d="M8 14h8m-8 6h8m10-6h8m-8 6h8"/>',
    "more": '<rect x="5" y="6" width="12" height="12" rx="3"/><rect x="24" y="6" width="12" height="12" rx="3"/><rect x="5" y="24" width="12" height="12" rx="3"/><rect x="24" y="24" width="12" height="12" rx="3"/>',
}
MORE = dict(id="more", label="Explore more", tagline="More things in the workshop", icon="more")


def topic_svg(group: dict) -> str:
    icon = ICONS.get(group.get("icon"), ICONS["more"])
    title = escape(clean_text(group["label"], 46))
    tagline = escape(clean_text(group.get("tagline"), 65))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="392" height="78" viewBox="0 0 392 78" role="img" aria-label="{h(group["label"])}">
<defs><pattern id="dots" width="8" height="8" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r=".85" fill="#d99a50" opacity=".16"/></pattern></defs>
<rect x=".5" y=".5" width="391" height="77" rx="11" fill="#171715" stroke="#594429"/>
<rect x="1" y="1" width="390" height="76" rx="11" fill="url(#dots)"/>
<rect x="13" y="16" width="46" height="46" rx="10" fill="#31271e" stroke="#8f683e"/>
<g transform="translate(16 19)" fill="none" stroke="#efb465" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{icon}</g>
<text x="73" y="31" font-family="Verdana,Arial,sans-serif" font-size="18" font-weight="bold" fill="#f8eedc">{title}</text>
<text x="73" y="51" font-family="Verdana,Arial,sans-serif" font-size="12.5" fill="#bcb09d">{tagline}</text>
</svg>
'''


def activity_svg(items: list[dict], animate: bool) -> str:
    records = items or [dict(verb="No recent public activity", name="Quiet for now", when="")]
    n = len(records)
    W, H, step = 880, 130, 848
    cards = []
    display = records + records[:1] if animate and n > 1 else records[:1]
    for idx, item in enumerate(display):
        i = idx % n
        dots = "".join(f'<circle cx="{780+j*13}" cy="67" r="3" fill="{("#f3b563" if j == i else "#66523a")}"/>' for j in range(n))
        cards.append(f'''<g transform="translate({idx*step} 0)">
<rect x="1" y="1" width="828" height="90" rx="12" fill="#211d18" stroke="#735538"/>
<path d="M14 13v64" stroke="#eab166" stroke-width="3" stroke-linecap="round"/>
<text x="29" y="28" font-family="Verdana,Arial,sans-serif" font-size="13" fill="#ecb775">{escape(clean_text(item["verb"],45))}</text>
<text x="29" y="60" font-family="Verdana,Arial,sans-serif" font-size="27" font-weight="bold" fill="#fff2e0">{escape(clean_text(item["name"],42))}</text>
<text x="811" y="28" text-anchor="end" font-family="Verdana,Arial,sans-serif" font-size="12" fill="#c5b398">{escape(clean_text(item.get("when"),25))}</text>
<text x="811" y="50" text-anchor="end" font-family="monospace" font-size="11" fill="#ba925d">{i+1:02}/{n:02}</text>{dots}</g>''')
    motion = ""
    if animate and n > 1:
        # Hold for 3.6 seconds, then move smoothly over 0.6 seconds. Final card
        # duplicates the first, so the periodic reset is visually seamless.
        times, values = ["0"], ["0 0"]
        for i in range(n):
            times.extend([f"{(i + 3.6/4.2)/n:.6f}", f"{(i+1)/n:.6f}"])
            values.extend([f"{-i*step} 0", f"{-(i+1)*step} 0"])
        times[-1] = "1"
        splines = ";".join("0 0 1 1" if i % 2 == 0 else "0.22 0.61 0.36 1" for i in range(len(times)-1))
        motion = f'<animateTransform attributeName="transform" type="translate" values="{";".join(values)}" keyTimes="{";".join(times)}" keySplines="{splines}" calcMode="spline" dur="{n*4.2:g}s" repeatCount="indefinite"/>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Recent public GitHub activity">
<defs><clipPath id="viewport"><rect width="831" height="92" rx="12"/></clipPath><pattern id="grid" width="9" height="9" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r=".8" fill="#d69c58" opacity=".14"/></pattern></defs>
<rect x=".5" y=".5" width="879" height="129" rx="15" fill="#161613" stroke="#594429"/>
<rect x="1" y="1" width="878" height="128" rx="15" fill="url(#grid)"/>
<g transform="translate(25 18)" clip-path="url(#viewport)"><g>{motion}{"".join(cards)}</g></g>
</svg>
'''


# Official 24px Octicons mark, from primer/octicons (MIT).
GITHUB_MARK = 'M10.226 17.284c-2.965-.36-5.054-2.493-5.054-5.256 0-1.123.404-2.336 1.078-3.144-.292-.741-.247-2.314.09-2.965.898-.112 2.111.36 2.83 1.01.853-.269 1.752-.404 2.853-.404 1.1 0 1.999.135 2.807.382.696-.629 1.932-1.1 2.83-.988.315.606.36 2.179.067 2.942.72.854 1.101 2 1.101 3.167 0 2.763-2.089 4.852-5.098 5.234.763.494 1.28 1.572 1.28 2.807v2.336c0 .674.561 1.056 1.235.786 4.066-1.55 7.255-5.615 7.255-10.646C23.5 6.188 18.334 1 11.978 1 5.62 1 .5 6.188.5 12.545c0 4.986 3.167 9.12 7.435 10.669.606.225 1.19-.18 1.19-.786V20.63a2.9 2.9 0 0 1-1.078.224c-1.483 0-2.359-.808-2.987-2.313-.247-.607-.517-.966-1.034-1.033-.27-.023-.359-.135-.359-.27 0-.27.45-.471.898-.471.652 0 1.213.404 1.797 1.235.45.651.921.943 1.483.943.561 0 .92-.202 1.437-.719.382-.381.674-.718.944-.943'
SITE_MARK = '<circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M3 12h18M12 3c-5 5-5 13 0 18 5-5 5-13 0-18" fill="none" stroke="currentColor" stroke-width="1.4"/>'
PRIVATE_MARK = '<rect x="6" y="10" width="12" height="10" rx="2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M9 10V7a3 3 0 0 1 6 0v3" fill="none" stroke="currentColor" stroke-width="1.6"/>'


def project_icon(icon: str) -> str:
    """Shared icon only; project names and links remain native HTML."""
    if icon == "github":
        mark = f'<path d="{GITHUB_MARK}" fill="currentColor"/>'
    elif icon == "site":
        mark = SITE_MARK
    else:
        mark = PRIVATE_MARK
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 36 36" aria-hidden="true">
<rect x=".5" y=".5" width="35" height="35" rx="11" fill="#26221c" stroke="#795c39"/>
<g transform="translate(7 7) scale(.92)" color="#e8b97b">{mark}</g>
</svg>
'''


def project_grid(groups: list[tuple[dict, list[dict]]], assets: dict[str, str]) -> str:
    cards = groups + [(MORE, [dict(name="All repositories", url="https://github.com/ygrip?tab=repositories")])]
    rows = ["<table>", "  <tbody>"]
    for i in range(0, len(cards), 2):
        rows.append("    <tr>")
        for group, projects in cards[i:i+2]:
            links = []
            for item in projects:
                label = h(item["name"])
                url = item.get("url")
                icon = "github" if url and url.startswith("https://github.com/") else "site" if url else "private"
                filename = f"icons/{icon}.svg"
                assets[filename] = project_icon(icon)
                if url:
                    img = f'<img src="assets/{filename}" alt="" width="22" height="22" align="middle">'
                    label = label.removesuffix(" ↗")
                    links.append(f'<a href="{html.escape(url, quote=True)}">{img}&nbsp;<sub>{label}</sub>&nbsp;</a>')
                else:
                    links.append(f'<img src="assets/{filename}" alt="Private" width="22" height="22" align="middle">&nbsp;<sub>{label}</sub>')
            # GitHub auto-links standalone images to their assets. Picture keeps the
            # header image inside the native summary toggle rather than a nested link.
            header = (f'<summary><picture><img width="92%" align="middle" '
                      f'alt="{h(group["label"])}" src="assets/topics/{group["id"]}.svg"></picture></summary>')
            rows.append(f'      <td width="50%" valign="top"><details>{header}<p>{"<br>".join(links)}</p></details></td>')
        if len(cards[i:i+2]) == 1:
            rows.append('      <td width="50%"></td>')
        rows.append("    </tr>")
    rows.extend(["  </tbody>", "</table>"])
    return "\n".join(rows)


def render(events: list[dict], repos: list[dict], groups: list[dict]) -> tuple[str, dict[str, str]]:
    public = visible_repositories(repos)
    activity = activity_items(events, public)
    categorized = project_groups(public, groups)
    assets = {}
    lines = [project_grid(categorized, assets), "", "### Recent activity", "",
             "Automatically refreshed daily from my public GitHub activity. [View on GitHub](https://github.com/ygrip?tab=overview) · [Refresh workflow](https://github.com/ygrip/ygrip/actions/workflows/profile.yml)", "", "<picture>",
             '  <source media="(prefers-reduced-motion: reduce)" srcset="assets/activity-static.svg">',
             '  <img src="assets/activity-carousel.svg" alt="Carousel of recent public GitHub activity. Open Activity links below for individual entries." width="100%">',
             "</picture>", "", "<details>", "  <summary>Activity links</summary>", "  <ul>"]
    if activity:
        for item in activity:
            if item["url"].startswith("https://github.com/"):
                lines.append(f'    <li>{h(item["verb"])} <a href="{html.escape(item["url"], quote=True)}">{h(item["name"])}</a> · {h(item["when"])}</li>')
    else:
        lines.append("    <li>No recent public activity in the current feed.</li>")
    lines += ["  </ul>", "</details>"]
    assets.update({"activity-carousel.svg": activity_svg(activity, True), "activity-static.svg": activity_svg(activity, False)})
    for group, _ in categorized + [(MORE, [])]:
        assets[f'topics/{group["id"]}.svg'] = topic_svg(group)
    return "\n".join(lines), assets


def replace_section(markdown: str, section: str) -> str:
    if markdown.count(START) != 1 or markdown.count(END) != 1:
        raise ValueError("Expected one generated section")
    head, rest = markdown.split(START, 1)
    if END not in rest or START in section or END in section:
        raise ValueError("Invalid generated section markers")
    _, tail = rest.split(END, 1)
    return f"{head}{START}\n{section}\n{END}{tail}"


def write_if_changed(path: Path, text: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readme", type=Path, default=Path(__file__).resolve().parents[1] / "README.md")
    parser.add_argument("--assets-dir", type=Path, default=None)
    parser.add_argument("--events-file", type=Path)
    parser.add_argument("--repos-file", type=Path)
    args = parser.parse_args()
    events = json.loads(args.events_file.read_text()) if args.events_file else public_json(f"/users/{LOGIN}/events/public?per_page=100")
    repos = json.loads(args.repos_file.read_text()) if args.repos_file else public_json(f"/users/{LOGIN}/repos?type=owner&sort=pushed&direction=desc&per_page=100")
    groups = json.loads(TOPIC_CONFIG.read_text(encoding="utf-8"))
    section, assets = render(events, repos, groups)
    previous = args.readme.read_text(encoding="utf-8")
    updated = replace_section(previous, section)
    root = args.assets_dir or args.readme.parent / "assets"
    changed = write_if_changed(args.readme, updated)
    for path, content in assets.items():
        changed = write_if_changed(root / path, content) or changed
    print("Updated public activity and topic cards" if changed else "Profile unchanged")


if __name__ == "__main__":
    main()
