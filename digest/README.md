# How the header is made

Every night at 02:00 UTC a GitHub Action runs four agents over my public commits:

```
commits (last 7 days; last 30 if fewer than 5)
  → planner    picks the repos with real work and a search query for each
  → retriever  ranks each repo's commits by that query (BM25) and keeps the top 4
  → writer     reads the full commit messages and drafts 3 to 6 one-line claims, each citing its commits
  → judge      checks every claim: code checks (cites exist, numbers and repo names match),
               then a model reads each claim against its cited commit messages
  → writer     rewrites or drops what the judge struck; the judge checks the rewrites
```

The header shows the result as a diff: kept lines in violet with their commit, struck lines in amber
with the judge's reason. If the writer or the judge cannot be reached, nothing is published and
yesterday's header stays up.

- Model: `openai/gpt-oss-120b` on Groq. Only public commit messages are sent.
- Code: [`agents.py`](agents.py) (the run), [`render.py`](render.py) (the SVG), [`commits.py`](commits.py) (GitHub API).
- Last run, in full: [`data/digest.json`](../data/digest.json).
- Tests: `python -m unittest tests.test_digest`
