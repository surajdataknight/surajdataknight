import datetime as dt
import unittest
import xml.dom.minidom

from board import draw

TODAY = dt.date(2026, 12, 3)


def R(name, langs, days_ago=(), last=None):
    commits = sorted(f"{TODAY - dt.timedelta(days=d)}T10:00:00Z" for d in days_ago)
    return {"repo": name, "url": f"https://github.com/u/{name}", "description": "", "languages": langs,
            "commits": commits, "last_commit": last or (commits[-1] if commits else None)}


REPOS = [
    R("big", {"Python": 900, "TypeScript": 100}, [0, 1, 1]),
    R("small", {"Go": 10}, [20]),
    R("quiet", {"Go": 50, "Shell": 50}, [], last="2026-01-01T00:00:00Z"),
]


def parses(svg):
    xml.dom.minidom.parseString(svg)
    return True


class Shares(unittest.TestCase):
    def test_top_languages_then_other(self):
        out = draw.shares({"A": 70, "B": 20, "C": 5, "D": 3, "E": 2})
        self.assertEqual([l for l, _ in out], ["A", "B", "C", "other"])
        self.assertAlmostEqual(sum(p for _, p in out), 100)

    def test_no_bytes(self):
        self.assertEqual(draw.shares({}), [])


class LanguageMix(unittest.TestCase):
    def test_each_repo_counts_once(self):
        mix = dict(draw.language_mix(REPOS))
        # big: Python .9 TS .1; small: Go 1; quiet: Go .5 Shell .5 -> divided by 3 repos
        self.assertAlmostEqual(mix["Go"], 50)
        self.assertAlmostEqual(mix["Python"], 30)
        self.assertAlmostEqual(mix["Shell"], 100 / 6)

    def test_main_language_counts(self):
        self.assertEqual(draw.main_language_counts(REPOS), [("Go", ["small", "quiet"]), ("Python", ["big"])])


class Ago(unittest.TestCase):
    def test_words(self):
        self.assertEqual(draw.ago("2026-12-03T01:00:00Z", TODAY), "last commit today")
        self.assertEqual(draw.ago("2026-12-02T01:00:00Z", TODAY), "last commit 1 day ago")
        self.assertEqual(draw.ago("2026-11-29T01:00:00Z", TODAY), "last commit 4 days ago")
        self.assertEqual(draw.ago(None, TODAY), "no commits yet")


class Drawings(unittest.TestCase):
    def test_card(self):
        svg = draw.card(REPOS[0], "A line about the project & what it does.", TODAY)
        self.assertTrue(parses(svg))
        self.assertIn("&amp;", svg)
        self.assertIn("02 Dec: 2", svg)  # two commits yesterday in the spark's tooltip

    def test_card_line_too_long_is_refused(self):
        with self.assertRaises(ValueError):
            draw.card(REPOS[0], "word " * 60, TODAY)

    def test_lanes_rows_only_for_active_repos_newest_first(self):
        svg = draw.lanes(REPOS, TODAY)
        self.assertTrue(parses(svg))
        self.assertLess(svg.index(">big<"), svg.index(">small<"))
        self.assertNotIn(">quiet<", svg)

    def test_lanes_empty(self):
        svg = draw.lanes([REPOS[2]], TODAY)
        self.assertTrue(parses(svg))
        self.assertIn("no public commits", svg)

    def test_languages(self):
        svg = draw.languages(REPOS)
        self.assertTrue(parses(svg))
        self.assertIn("3 public repos", svg)


if __name__ == "__main__":
    unittest.main()
