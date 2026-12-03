"""Public commits of one GitHub user, read through the REST API."""
import datetime as dt
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
USER = os.environ.get("DIGEST_USER", "surajdataknight")
SKIP = {USER}          # the profile repo: its commits are this job's own output
MIN_COMMITS = 5        # fewer than this in 7 days -> widen to 30 days


def _get(path, params=None):
    url = f"{API}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-digest",
               "X-GitHub-Api-Version": "2022-11-28"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.loads(r.read())


BODY_CHARS = 600  # the subject line is often shorthand; the body says what it means
_TRAILER = re.compile(r"^\s*([\w-]+-by:|change-id:)|generated with", re.I)


def _trim(body):
    """Commit body without trailers (Signed-off-by etc.), cut at a line end near BODY_CHARS."""
    lines = [l.rstrip() for l in body.strip().splitlines() if not _TRAILER.search(l)]
    text = "\n".join(lines).strip()
    if len(text) > BODY_CHARS:
        text = text[:BODY_CHARS].rsplit("\n", 1)[0] + "\n[...]"
    return text


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch(since):
    """Commits authored by USER since `since`, newest first, from public non-fork repos."""
    out, seen = [], set()
    for r in _get(f"/users/{USER}/repos", {"type": "owner", "per_page": 100, "sort": "pushed"}):
        if r["fork"] or r["private"] or r["archived"] or r["name"] in SKIP:
            continue
        if r["pushed_at"] and r["pushed_at"] < _iso(since):
            continue
        try:
            items = _get(f"/repos/{USER}/{r['name']}/commits",
                         {"since": _iso(since), "author": USER, "per_page": 100})
        except urllib.error.HTTPError as e:
            if e.code == 409:  # empty repository
                continue
            raise
        for c in items:
            subject, _, body = c["commit"]["message"].partition("\n")
            subject, body = subject.strip(), _trim(body)
            key = (r["name"], subject.lower())
            if not subject or subject.startswith("Merge ") or key in seen:
                continue
            seen.add(key)
            out.append({"repo": r["name"], "sha": c["sha"][:7], "subject": subject, "body": body,
                        "date": c["commit"]["author"]["date"], "repo_description": r.get("description") or ""})
    out.sort(key=lambda c: c["date"], reverse=True)
    return out


def choose_window(now, fetch_fn=fetch):
    """Last 7 days; if that holds fewer than MIN_COMMITS, the last 30 days."""
    since = now - dt.timedelta(days=7)
    commits = fetch_fn(since)
    label = "week"
    if len(commits) < MIN_COMMITS:
        since = now - dt.timedelta(days=30)
        commits = fetch_fn(since)
        label = "month"
    return {"label": label, "since": since, "until": now, "commits": commits}
