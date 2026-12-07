import datetime as dt
import re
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

    def test_card_short_name_replaces_repo_name(self):
        svg = draw.card(REPOS[0], "short line", TODAY, name="Short Name")
        self.assertIn("Short Name", svg)
        self.assertNotIn(f'>{REPOS[0]["repo"]}<', svg)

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

    def test_languages_one_row_each_biggest_first_and_longest(self):
        svg = draw.languages(REPOS)
        mix = draw.shown_languages(REPOS)
        rows = re.findall(r'<rect class="bar"[^>]* width="([\d.]+)"', svg)
        self.assertEqual(len(rows), len(mix))
        self.assertEqual(float(rows[0]), 580.0)
        self.assertEqual(rows, sorted(rows, key=float, reverse=True))
        for lang, pct in mix:
            self.assertIn(f"{lang} {draw.esc(draw.pct_text(pct))}</title>", svg)

    def test_languages_only_the_chosen_four(self):
        repos = REPOS + [R("db", {"PLpgSQL": 1, "Python": 999})]
        mix = draw.shown_languages(repos)
        self.assertEqual(sorted(l for l, _ in mix), sorted(draw.SHOWN))
        svg = draw.languages(repos)
        self.assertNotIn("Shell", svg)
        self.assertNotIn(">other<", svg)
        self.assertTrue(parses(svg))
        self.assertIn("SQL &lt;1%</title>", svg)

    def test_card_lists_its_languages_one_row_each(self):
        repo = R("a", {"Go": 70, "Svelte": 25, "TypeScript": 5})
        svg = draw.card(repo, "short line", TODAY)
        self.assertTrue(parses(svg))
        for name in ("Go", "Svelte", "TS"):
            self.assertIn(f'class="xs">{name}</text>', svg)
        long = draw.card(repo, "word " * 29, TODAY)  # 3 description lines: room for 2 language rows
        self.assertIn('class="xs">Svelte</text>', long)
        self.assertNotIn('class="xs">TS</text>', long)


def CAL(end, counts, days=369):
    """A calendar like GitHub's: `days` days ending on `end`, counts given as {days_ago: n}."""
    return {(end - dt.timedelta(days=k)).isoformat(): counts.get(k, 0) for k in range(days)}


class Skyline(unittest.TestCase):
    def test_draws_and_counts(self):
        svg = draw.skyline(CAL(TODAY, {1: 26, 3: 2, 200: 5}))
        self.assertTrue(parses(svg))
        self.assertIn("33 contributions in the last year · 3 active days", svg)
        self.assertNotIn("busiest", svg)
        self.assertEqual(svg.count('class="r"'), 3)  # one rising bar per active day

    def test_today_is_marked_even_when_empty(self):
        svg = draw.skyline(CAL(TODAY, {5: 1}))
        self.assertEqual(svg.count('class="now"'), 1)
        self.assertIn("03 Dec 2026: 0 contributions", svg)

    def test_sunday_is_the_back_row(self):
        # 29 Nov 2026 is a Sunday, 28 Nov a Saturday: the Saturday bar stands lower on the page (front row)
        svg = draw.skyline(CAL(TODAY, {4: 1, 5: 1}))
        sun = svg.index("29 Nov 2026: 1")
        sat = svg.index("28 Nov 2026: 1")
        self.assertLess(sun, sat)  # back rows are drawn first

    def test_nothing_at_all(self):
        svg = draw.skyline(CAL(TODAY, {}))
        self.assertTrue(parses(svg))
        self.assertIn("no contributions in the last year", svg)
        self.assertNotIn("busiest", svg)

    def test_month_totals_under_month_names(self):
        # 03 Dec 2026 is today: 1 Nov is 32 days ago, 1 Dec 2 days ago
        svg = draw.skyline(CAL(TODAY, {2: 4, 0: 1, 32: 7, 40: 9}))
        self.assertIn('class="xs li">5</text>', svg)  # Dec 2026: 4 + 1
        self.assertIn('class="xs li">7</text>', svg)  # Nov: 7 (the 9 on 24 Oct is October's)
        self.assertIn('class="xs li">9</text>', svg)
        self.assertIn('class="xs f">·</text>', svg)  # an empty month shows a dot

    def test_current_run_counts_up_to_today(self):
        svg = draw.skyline(CAL(TODAY, {0: 1, 1: 2, 2: 1, 4: 3}))
        self.assertIn(">3 days in a row</text>", svg)

    def test_empty_today_does_not_break_the_run(self):
        # early in the day, today is often still empty
        svg = draw.skyline(CAL(TODAY, {1: 2, 2: 1, 3: 5, 4: 1}))
        self.assertIn(">4 days in a row</text>", svg)

    def test_no_run_label_for_a_single_day_or_a_gap(self):
        self.assertNotIn("in a row", draw.skyline(CAL(TODAY, {1: 2, 3: 1})))  # yesterday alone
        self.assertNotIn("in a row", draw.skyline(CAL(TODAY, {2: 2, 3: 1})))  # yesterday and today empty

    def test_run_label_stays_above_the_bars_under_it(self):
        svg = draw.skyline(CAL(TODAY, {0: 30, 1: 30, 2: 30}))
        y = float(__import__("re").search(r'y="([\d.]+)" text-anchor="end">3 days in a row', svg).group(1))
        tops = [float(v) for v in __import__("re").findall(r'points="[\d.]+,([\d.]+)', svg)]
        self.assertLess(y, min(tops))

    def test_longest_calendar_fits(self):
        # 54 week columns (GitHub starts on a Sunday up to 6 days before one year ago)
        svg = draw.skyline(CAL(dt.date(2026, 12, 5), {0: 1, 377: 1}, days=378))
        xs = [float(v) for v in __import__("re").findall(r'points="([\d.]+),', svg)]
        self.assertGreaterEqual(min(xs), 24)
        self.assertLessEqual(max(xs) + draw.CELL + draw.CELL_D, 816)


if __name__ == "__main__":
    unittest.main()
