import unittest

from update_profile import START, END, project_groups, render, replace_section, visible_repositories


def repo(name, pushed="2026-12-21T13:00:00Z", **kwargs):
    return dict(full_name="ygrip/" + name, private=False, fork=False, archived=False,
                disabled=False, pushed_at=pushed, topics=[], **kwargs)


def event(name, time, typ="PushEvent", **kwargs):
    return dict(repo=dict(name="ygrip/" + name), public=True, actor=dict(login="ygrip"),
                created_at=time, type=typ, payload={}, **kwargs)


class ProfileTests(unittest.TestCase):
    def test_public_only_and_three_distinct_repositories(self):
        r = [repo("one"), repo("two"), repo("three"), repo("four"), repo("ygrip"),
             {**repo("hidden"), "private": True}, {**repo("forked"), "fork": True}]
        e = [event("hidden", "2026-12-22T12:00:00Z"), event("ygrip", "2026-12-22T11:00:00Z"),
             event("one", "2026-12-22T10:00:00Z"), event("one", "2026-12-22T09:00:00Z"),
             event("two", "2026-12-22T08:00:00Z"), event("three", "2026-12-22T07:00:00Z"),
             event("four", "2026-12-22T06:00:00Z"),
             {**event("four", "2026-12-22T13:00:00Z"), "public": False},
             {**event("forked", "2026-12-22T13:00:00Z"), "actor": {"login":"bot"}}]
        activity = render(e, r, []).split("**Projects by topic**")[0]
        self.assertEqual(activity.count("- Updated"), 3)
        self.assertEqual(activity.count("[one]"), 1)
        for name in ["hidden", "[ygrip]", "four", "forked"]:
            self.assertNotIn(name, activity)

    def test_groups_sort_and_deduplicate_and_exclude_private(self):
        groups = [
            {"label":"Games","repositories":[],"topics":["game"],"sites":[
                {"label":"Puzzle","url":"https://txt.readynaz.com/","repository":"puzzle"}]},
            {"label":"Utilities","repositories":["tool-a"],"topics":["utility"]},
            {"label":"Testing","repositories":["tool-a", "tests"],"topics":["testing"]}
        ]
        r = [repo("tool-a", "2026-12-20"), {**repo("tool-b","2026-12-22"),"topics":["utility"]},
             {**repo("tool-c","2026-12-21"),"topics":["utility"]},
             {**repo("secret","2026-12-23"),"topics":["utility"],"private":True},
             {**repo("archived","2026-12-23"),"topics":["game"],"archived":True},
             repo("tests"), repo("unclassified")]
        lines = project_groups(visible_repositories(r), groups)
        joined = "\n".join(lines)
        self.assertIn("[Puzzle](https://txt.readynaz.com/)", joined)
        self.assertEqual(joined.count("[tool-a]"), 1)
        self.assertEqual(joined.count("[tool-b]"), 1)
        self.assertEqual(joined.count("[tool-c]"), 1)
        for name in ("secret", "archived", "unclassified"):
            self.assertNotIn(name, joined)

    def test_marker_idempotence_and_bad_marker_rejection(self):
        markdown = f"Hello\n{START}\nold\n{END}\nFooter\n"
        updated = replace_section(markdown, "new section")
        self.assertEqual(updated, f"Hello\n{START}\nnew section\n{END}\nFooter\n")
        self.assertEqual(replace_section(updated, "new section"), updated)
        for bad in ("", END+START, START+START+END):
            with self.assertRaises(ValueError):
                replace_section(bad, "new")

    def test_pr_uses_exact_number(self):
        e = {**event("one","2026-12-22T12:00:00Z","PullRequestEvent"),
             "payload":{"action":"closed","number":7,"pull_request":{"merged":True}}}
        text = render([e],[repo("one")],[])
        self.assertIn("Merged a PR in [one](https://github.com/ygrip/one/pull/7)", text)

if __name__ == "__main__":
    unittest.main()
