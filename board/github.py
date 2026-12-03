"""What the board needs from GitHub: public repos, their languages and commit days (REST),
and the profile's contribution graph for the last year (GraphQL)."""
import datetime as dt
import json
import os
import urllib.error
import urllib.request

from digest.commits import API, USER, _get, _iso

DAYS = 30


def _graphql(query, variables):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("the contribution graph needs GITHUB_TOKEN: GitHub's GraphQL API has no anonymous access")
    req = urllib.request.Request(f"{API}/graphql", data=json.dumps({"query": query, "variables": variables}).encode(),
                                 headers={"Authorization": f"Bearer {token}", "User-Agent": "profile-digest",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.loads(r.read())
    if out.get("errors"):
        raise RuntimeError(f"GraphQL: {out['errors'][0].get('message')}")
    return out["data"]


CALENDAR = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
  weeks{contributionDays{date contributionCount}}}}}}"""


def calendar():
    """{date: contributions} for the last year, exactly the days and counts the profile's own graph shows
    (private work is in it as bare counts when the profile shares private contributions)."""
    weeks = _graphql(CALENDAR, {"login": USER})["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}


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
    return {"user": USER, "date": now.date().isoformat(), "days": DAYS, "repos": repos, "calendar": calendar()}
