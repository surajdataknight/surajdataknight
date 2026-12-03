"""What the board needs from the GitHub REST API: public repos, their languages, and commit days."""
import datetime as dt
import urllib.error

from digest.commits import USER, _get, _iso

DAYS = 30


def _commit_dates(repo, since):
    """Author dates (UTC, ISO) of USER's commits in `repo` since `since`, all pages."""
    out, page = [], 1
    while True:
        try:
            items = _get(f"/repos/{USER}/{repo}/commits",
                         {"since": _iso(since), "author": USER, "per_page": 100, "page": page})
        except urllib.error.HTTPError as e:
            if e.code == 409:  # empty repository
                return out
            raise
        out += [c["commit"]["author"]["date"] for c in items if len(c.get("parents", [])) < 2]
        if len(items) < 100:
            return out
        page += 1


def _last_commit(repo):
    try:
        items = _get(f"/repos/{USER}/{repo}/commits", {"author": USER, "per_page": 1})
    except urllib.error.HTTPError as e:
        if e.code == 409:
            return None
        raise
    return items[0]["commit"]["author"]["date"] if items else None


def fetch(now):
    """One record per public, non-fork, non-archived repo except the profile repo itself."""
    since = dt.datetime.combine(now.date() - dt.timedelta(days=DAYS - 1), dt.time(), dt.timezone.utc)
    repos = []
    for r in _get(f"/users/{USER}/repos", {"type": "owner", "per_page": 100, "sort": "pushed"}):
        if r["fork"] or r["private"] or r["archived"] or r["name"] == USER:
            continue
        name = r["name"]
        repos.append({
            "repo": name,
            "url": r["html_url"],
            "description": r.get("description") or "",
            "languages": _get(f"/repos/{USER}/{name}/languages"),
            "commits": sorted(_commit_dates(name, since)),
            "last_commit": _last_commit(name),
        })
    return {"user": USER, "date": now.date().isoformat(), "days": DAYS, "repos": repos}
