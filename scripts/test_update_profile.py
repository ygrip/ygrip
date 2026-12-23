import io
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from pathlib import Path
from tempfile import TemporaryDirectory
from html.parser import HTMLParser
from xml.etree import ElementTree
from update_profile import main, public_json, START, END, activity_items, project_groups, render, replace_section, visible_repositories, GITHUB_MARK

def repo(name, pushed="2026-12-21T13:00:00Z", **kwargs):
    value = dict(full_name="ygrip/" + name, private=False, fork=False, archived=False,
                 disabled=False, pushed_at=pushed, topics=[])
    value.update(kwargs)
    return value

def event(name, when, typ="PushEvent", **kwargs):
    value = dict(repo=dict(name="ygrip/" + name), public=True, actor=dict(login="ygrip"),
                 created_at=when, type=typ, payload={})
    value.update(kwargs)
    return value

class ProfileTests(unittest.TestCase):
    def test_github_token_authenticates_public_requests(self):
        endpoints = ["/users/ygrip/events/public?per_page=100", "/users/ygrip/repos?type=owner"]
        with patch.dict(os.environ, {"GITHUB_TOKEN": "test-token"}, clear=True), patch("update_profile.urlopen") as fetch:
            fetch.side_effect = lambda *args, **kwargs: io.BytesIO(b"[]")
            for endpoint in endpoints:
                self.assertEqual(public_json(endpoint), [])
                request = fetch.call_args.args[0]
                self.assertEqual(request.full_url, "https://api.github.com" + endpoint)
                self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
                self.assertEqual(fetch.call_args.kwargs["timeout"], 20)

    def test_anonymous_local_requests_have_no_authorization_header(self):
        with patch.dict(os.environ, {}, clear=True), patch("update_profile.urlopen", return_value=io.BytesIO(b"[]")) as fetch:
            self.assertEqual(public_json("/users/ygrip/events/public"), [])
            self.assertIsNone(fetch.call_args.args[0].get_header("Authorization"))

    def test_rate_limit_preserves_existing_profile_and_assets(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            readme = root / "README.md"
            assets = root / "assets"
            assets.mkdir()
            carousel = assets / "activity-carousel.svg"
            original = f"{START}\nExisting activity\n{END}\n"
            readme.write_text(original)
            carousel.write_text("existing carousel")
            with patch("sys.argv", ["update_profile.py", "--readme", str(readme), "--assets-dir", str(assets)]), patch("update_profile.public_json") as fetch:
                fetch.side_effect = [[], HTTPError("https://api.github.com/users/ygrip/repos", 403, "rate limit exceeded", {}, None)]
                with self.assertRaises(HTTPError):
                    main()
            self.assertEqual(readme.read_text(), original)
            self.assertEqual(carousel.read_text(), "existing carousel")
            self.assertEqual(list(assets.iterdir()), [carousel])

    def test_public_only_activity_deduplicated(self):
        r = [repo("one"), repo("two"), repo("three"), repo("four"), repo("ygrip"),
             repo("hidden", private=True), repo("forked", fork=True)]
        e = [event("hidden", "2026-12-22T12:00:00Z"), event("ygrip", "2026-12-22T11:00:00Z"),
             event("one", "2026-12-22T10:00:00Z"),event("one", "2026-12-22T09:00:00Z"),
             event("two", "2026-12-22T08:00:00Z"),event("three", "2026-12-22T07:00:00Z"),
             event("four", "2026-12-22T06:00:00Z"),event("four", "2026-12-22T13:00:00Z",public=False)]
        self.assertEqual([x["name"] for x in activity_items(e,visible_repositories(r))], ["one","two","three"])

    def test_group_grid_public_and_owner_approved_name_only(self):
        groups=[
            {"id":"game","label":"Games","repositories":[],"topics":["game"],"featured":[{"label":"Puzzle","url":"https://txt.readynaz.com/","repository":"puzzle"}]},
            {"id":"util","label":"Utilities","limit":3,"repositories":["jendral"],"topics":["utility"],"featured":[{"label":"Jendral","repository":"jendral"},{"label":"SON","repository":"son","nameOnly":True}]},
            {"id":"ai","label":"AI workflow","repositories":["pi-jar"],"topics":["agentic-workflow"],"featured":[{"label":"Punakawan","repository":"punakawan","nameOnly":True}]}
        ]
        repos=[repo("jendral"), repo("son",private=True), repo("punakawan",private=True), repo("pi-jar"),
               repo("newest","2026-12-22",topics=["utility"]),repo("old","2026-12-20",topics=["utility"]),repo("secret",private=True,topics=["utility"])]
        section,assets=render([],repos,groups)
        self.assertIn('<table>',section)
        self.assertIn('https://github.com/ygrip/jendral',section)
        self.assertIn('SON',section)
        self.assertIn('Punakawan',section)
        self.assertNotIn('github.com/ygrip/son',section)
        self.assertNotIn('github.com/ygrip/punakawan',section)
        self.assertIn('https://txt.readynaz.com/',section)
        self.assertIn('github.com/ygrip/newest',section)
        self.assertNotIn('github.com/ygrip/old',section)
        self.assertNotIn('secret',section)
        self.assertIn('topics/util.svg',assets)
        self.assertIn('height="22"',section)
        self.assertNotIn('<strong>',section)
        self.assertNotIn('↗&nbsp;',section)
        self.assertIn('<sub>Jendral</sub>',section)
        self.assertIn('<sub>Punakawan</sub>',section)
        self.assertNotIn('assets/chips/',section)
        self.assertIn('assets/icons/github.svg',section)
        self.assertNotIn('<text',assets["icons/github.svg"])
        self.assertIn('Automatically refreshed daily',section)
        self.assertTrue(any(GITHUB_MARK in svg for name,svg in assets.items() if name.startswith("icons/")))
        for name, svg in assets.items():
            if name.startswith("icons/"):
                ElementTree.fromstring(svg)
        self.assertEqual(render([],repos,groups),(section,assets))
        self.assertNotIn('<script', ''.join(assets.values()))

    def test_five_featured_entries_stay_visible(self):
        names=["jendral","son","trick-it","oslog","toon-world"]
        groups=[{"id":"util","label":"Utilities","limit":5,"featured":[{"label":name,"repository":name} for name in names]}]
        section, assets=render([], [repo(name) for name in names],groups)
        for name in names:
            self.assertIn(f'https://github.com/ygrip/{name}',section)
            self.assertIn(f'<sub>{name}</sub>',section)

    def test_category_summary_is_a_native_toggle_not_a_link(self):
        groups = [
            {"id": "util", "label": "Utilities", "repositories": ["jendral"]},
            {"id": "ai", "label": "AI workflows", "repositories": ["mom"]},
        ]
        section, _ = render([], [repo("jendral"), repo("mom")], groups)

        class Cards(HTMLParser):
            def __init__(self):
                super().__init__()
                self.table = False
                self.summary = False
                self.cards = []
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "table":
                    self.table = True
                if not self.table:
                    return
                if tag == "details":
                    self.cards.append(dict(open="open" in attrs, images=[], links=[], pictures=0))
                elif tag == "summary":
                    self.summary = True
                elif tag == "picture" and self.summary:
                    self.cards[-1]["pictures"] += 1
                elif tag == "img" and self.summary:
                    self.cards[-1]["images"].append(attrs["src"])
                elif tag == "a":
                    assert not self.summary, "a clickable image must toggle details, not open an asset"
                    self.cards[-1]["links"].append(attrs["href"])
            def handle_endtag(self, tag):
                if tag == "table":
                    self.table = False
                if tag == "summary":
                    self.summary = False

        cards = Cards()
        cards.feed(section)
        self.assertEqual(len(cards.cards), 3)
        for card in cards.cards:
            self.assertFalse(card["open"])
            self.assertEqual(card["pictures"], 1)
            self.assertEqual(len(card["images"]), 1)
        self.assertEqual(cards.cards[0]["links"], ["https://github.com/ygrip/jendral"])
        self.assertEqual(cards.cards[1]["links"], ["https://github.com/ygrip/mom"])
        self.assertEqual(cards.cards[2]["links"], ["https://github.com/ygrip?tab=repositories"])

    def test_activity_carousel_valid_xml_exact_links_static_fallback(self):
        e=[event("one","2026-12-22T12:00:00Z","PullRequestEvent",payload={"action":"closed","number":7,"pull_request":{"merged":True}}),event("two","2026-12-22T11:00:00Z")]
        section,assets=render(e,[repo("one"),repo("two")],[])
        self.assertIn('https://github.com/ygrip/one/pull/7',section)
        self.assertIn('prefers-reduced-motion',section)
        self.assertIn('animateTransform',assets["activity-carousel.svg"])
        self.assertNotIn('animateTransform',assets["activity-static.svg"])
        for content in assets.values():
            ElementTree.fromstring(content)

    def test_marker_idempotence(self):
        markdown=f"Hello\n{START}\nold\n{END}\nFooter\n"
        updated=replace_section(markdown,"new")
        self.assertEqual(updated,f"Hello\n{START}\nnew\n{END}\nFooter\n")
        self.assertEqual(replace_section(updated,"new"),updated)
        for bad in ("",END+START,START+START+END):
            with self.assertRaises(ValueError):
                replace_section(bad,"new")

if __name__=="__main__":
    unittest.main()
