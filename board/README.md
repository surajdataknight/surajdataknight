# How the board is made

The cards, the repo lanes, the language rows and the year skyline under the header are redrawn every hour by the
same GitHub Action as the header (which runs once a night, at 02:00 UTC); a new version is saved only when a
picture changed. No model is involved: it is all counted from the GitHub API.

- **Cards**: one per project listed in [`projects.json`](projects.json), with its one-line description
  (and a short `name` shown in place of the repo name when that is too long for the card).
  Its top languages, one row each, with that repo's share of code by bytes (the biggest share gets the longest bar);
  the small chart is commits per day over the last 15 days.
- **Where the work went**: commits per repo per day over the last 30 days (UTC). Bigger and brighter = more commits.
  Only repos with commits in that window get a row.
- **What it is written in**: one row each for Go, Python, TypeScript and SQL (my choice, `SHOWN` in
  [`draw.py`](draw.py); PL/pgSQL counts as SQL), with its own bar and % of all code, so the rows need not add up to 100. Every public repo counts once, split by its
  own languages, so one large repo does not drown out the rest. No colour codes: GitHub's pinned repos below use
  their own language colours.

Only my own commits to public, non-fork repos are counted; this profile repo is left out.

- **A year on GitHub**: the same days and counts as the contribution graph on my profile, drawn as a small city:
  one week per column, Sunday at the back, taller = more contributions. Unlike the parts above, this is GitHub's own
  count, so it includes issues, new repos and private work (as bare numbers, nothing more).
  Under each month's name: that month's total. Above today: the current run of active days in a row (shown from
  2 days; a still-empty today does not break it, since the day may have only just begun).

- Code: [`github.py`](github.py) (GitHub API), [`draw.py`](draw.py) (the SVGs).
- Numbers behind the last drawing: [`data/board.json`](../data/board.json).
- Tests: `python -m unittest tests.test_board`
