import unittest
from xml.etree import ElementTree
from update_profile import START, END, activity_items, project_groups, render, replace_section, visible_repositories, GITHUB_MARK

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
