# How the board is made

The cards, the repo lanes, the language bar and the year skyline under the header are redrawn every night at 02:00 UTC by the
same GitHub Action as the header. No model is involved: it is all counted from the GitHub API.

- **Cards**: one per project listed in [`projects.json`](projects.json), with its one-line description.
  The language bar is that repo's share of code by bytes; the small chart is commits per day over the last 15 days.
- **Where the work went**: commits per repo per day over the last 30 days (UTC). Bigger and brighter = more commits.
  Only repos with commits in that window get a row.
- **What it is written in**: every public repo counts once, split by its own languages, so one large repo
  does not drown out the rest.

Only my own commits to public, non-fork repos are counted; this profile repo is left out.

- **A year on GitHub**: the same days and counts as the contribution graph on my profile, drawn as a small city:
  one week per column, Sunday at the back, taller = more contributions. Unlike the parts above, this is GitHub's own
  count, so it includes issues, new repos and private work (as bare numbers, nothing more).
  Under each month's name: that month's total. Above today: the current run of active days in a row (shown from
  2 days; a still-empty today does not break it, since the nightly run starts the day).

- Code: [`github.py`](github.py) (GitHub API), [`draw.py`](draw.py) (the SVGs).
- Numbers behind the last drawing: [`data/board.json`](../data/board.json).
- Tests: `python -m unittest tests.test_board`
