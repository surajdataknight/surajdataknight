"""Fetch the Markdown files of a user's public repos from the GitHub API."""
import json
import os
import urllib.request

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
MAX_BYTES = 200_000


def _get(url, raw=False):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-ask"})
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith(API):
        req.add_header("Authorization", f"Bearer {token}")
    if not raw:
        req.add_header("Accept", "application/vnd.github+json")
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
    return body.decode("utf-8", "replace") if raw else json.loads(body)


def public_repos(user, skip=()):
    repos = _get(f"{API}/users/{user}/repos?type=owner&per_page=100")
    return [r for r in repos
            if not r["fork"] and not r["private"] and r["name"] not in skip]


def fetch(user, skip=()):
    """Return a list of {repo, path, commit, text} for every .md file."""
    docs = []
    for repo in public_repos(user, skip):
        name, branch = repo["name"], repo["default_branch"]
        commit = _get(f"{API}/repos/{user}/{name}/branches/{branch}")["commit"]["sha"]
        tree = _get(f"{API}/repos/{user}/{name}/git/trees/{commit}?recursive=1")["tree"]
        for item in tree:
            path = item["path"]
            if item["type"] != "blob" or not path.lower().endswith(".md"):
                continue
            if item.get("size", 0) > MAX_BYTES:
                continue
            text = _get(f"{RAW}/{user}/{name}/{commit}/{path}", raw=True)
            docs.append({"repo": name, "path": path, "commit": commit, "text": text})
    return docs
