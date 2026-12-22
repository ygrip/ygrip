#!/usr/bin/env python3
"""Refresh a small, public-only section of the GitHub profile README."""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

LOGIN = "ygrip"
MAX_ITEMS = 3
MAX_PROJECTS_PER_TOPIC = 2
TOPIC_CONFIG = Path(__file__).with_name("project_topics.json")
START = "<!-- PROFILE-ACTIVITY:START -->"
END = "<!-- PROFILE-ACTIVITY:END -->"
REPO_NAME = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def public_json(endpoint: str) -> list[dict]:
    # Deliberately use public endpoints without a personal access token.
    request = Request(f"https://api.github.com{endpoint}", headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "ygrip-profile-updater",
    })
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


def label_text(value: object, maximum: int = 94) -> str:
    if not isinstance(value, str):
        return ""
    clean = " ".join(value.split())
    if len(clean) > maximum:
        clean = clean[: maximum - 1].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"
    # Treat descriptions as text, not Markdown or HTML.
    return re.sub(r"([\\`*_{}\[\]()#!|~])", r"\\\1", html.escape(clean)).replace("@", "&#64;")


def date_label(value: object) -> str:
    if not isinstance(value, str):
        return ""
    try:
        date = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return ""
    return f"{date:%b} {date.day}, {date.year}"


def event_label(event: dict) -> tuple[str, str] | None:
    repo = event.get("repo", {}).get("name", "")
    url = f"https://github.com/{repo}"
    typ = event.get("type")
    data = event.get("payload", {})
    action = data.get("action")
    if typ == "PushEvent":
        return "Updated", url
    if typ == "PullRequestEvent" and action in {"opened", "closed", "reopened"}:
        pr = data.get("pull_request") or {}
        number = data.get("number") or pr.get("number")
        label = "Merged a PR in" if action == "closed" and pr.get("merged") is True else (
            "Opened a PR in" if action in {"opened", "reopened"} else "Closed a PR in"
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


def project_groups(public: dict[str, dict], groups: list[dict]) -> list[str]:
    # Explicit categorization wins over topics. New public repositories may
    # appear automatically by assigning one of the configured GitHub topics.
    ordered = sorted(public.values(), key=lambda x: str(x.get("pushed_at") or ""), reverse=True)
    explicit = {name.casefold(): group["label"] for group in groups for name in group.get("repositories", [])}
    assigned: dict[str, list[dict]] = {group["label"]: [] for group in groups}
    for repo in ordered:
        name = repo["full_name"].split("/")[1]
        label = explicit.get(name.casefold())
        if label is None:
            topics = {str(t).casefold() for t in repo.get("topics", [])}
            label = next((group["label"] for group in groups if topics.intersection(group.get("topics", []))), None)
        if label in assigned:
            assigned[label].append(repo)
    result = []
    for group in groups:
        label = group["label"]
        items = []
        shown_names = set()
        for repo in assigned[label][:MAX_PROJECTS_PER_TOPIC]:
            name = repo["full_name"].split("/")[1]
            shown_names.add(name.casefold())
            # Prefer the verified public product site if one is curated.
            site = next((site for site in group.get("sites", []) if site["repository"].casefold() == name.casefold()), None)
            if site:
                items.append(f"[{label_text(site['label'])}]({site['url']})")
            else:
                items.append(f"[{label_text(name)}](https://github.com/{repo['full_name']})")
        for site in group.get("sites", []):
            # Manual public site links are not proof of a public source repo.
            # Never add private repository links or disclose private metadata.
            if len(items) >= MAX_PROJECTS_PER_TOPIC:
                break
            if site["repository"].casefold() not in shown_names:
                items.append(f"[{label_text(site['label'])}]({site['url']})")
        if items:
            result.append(f"- **{label_text(label)}** · " + " · ".join(items))
    return result


def render(events: list[dict], repos: list[dict], groups: list[dict]) -> str:
    public = visible_repositories(repos)
    lines = ["**Recent public activity**", ""]
    seen: set[str] = set()
    for event in sorted(events, key=lambda x: str(x.get("created_at", "")), reverse=True):
        repo = event.get("repo", {}).get("name", "")
        if (event.get("public") is not True or not safe_repo(repo) or repo not in public
                or repo in seen or event.get("actor", {}).get("login", "").casefold() != LOGIN):
            continue
        item = event_label(event)
        if item is None:
            continue
        verb, url = item
        when = date_label(event.get("created_at"))
        lines.append(f"- {verb} [{label_text(repo.split('/')[1])}]({url})" + (f" · {when}" if when else ""))
        seen.add(repo)
        if len(seen) == MAX_ITEMS:
            break
    if not seen:
        lines.append("_No recent public activity in the current GitHub feed._")

    lines.extend(["", "**Projects by topic**", ""])
    projects = project_groups(public, groups)
    lines.extend(projects or ["_No public projects yet._"])
    return "\n".join(lines)


def replace_section(markdown: str, section: str) -> str:
    if markdown.count(START) != 1 or markdown.count(END) != 1:
        raise ValueError("Expected one generated section")
    head, rest = markdown.split(START, 1)
    if END not in rest or START in section or END in section:
        raise ValueError("Invalid generated section markers")
    _, tail = rest.split(END, 1)
    return f"{head}{START}\n{section}\n{END}{tail}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readme", type=Path, default=Path(__file__).resolve().parents[1] / "README.md")
    parser.add_argument("--events-file", type=Path, help="Use public-events fixture instead of HTTP")
    parser.add_argument("--repos-file", type=Path, help="Use public-repos fixture instead of HTTP")
    args = parser.parse_args()
    events = json.loads(args.events_file.read_text()) if args.events_file else public_json(f"/users/{LOGIN}/events/public?per_page=100")
    # Sort by last push; a narrow public set keeps the profile concise.
    repos = json.loads(args.repos_file.read_text()) if args.repos_file else public_json(f"/users/{LOGIN}/repos?type=owner&sort=pushed&direction=desc&per_page=100")
    previous = args.readme.read_text(encoding="utf-8")
    groups = json.loads(TOPIC_CONFIG.read_text(encoding="utf-8"))
    updated = replace_section(previous, render(events, repos, groups))
    if previous != updated:
        args.readme.write_text(updated, encoding="utf-8")
        print("Updated public activity and projects")
    else:
        print("Profile unchanged")


if __name__ == "__main__":
    main()
