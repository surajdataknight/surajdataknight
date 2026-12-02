"""Answer an "ask:" issue: reply with the answer and sources, close it, and redraw the panel.

Run by .github/workflows/ask.yml. Reads the event from GITHUB_EVENT_PATH.
With DRY_RUN=1 it writes nothing to GitHub and prints the reply instead."""
import datetime as dt
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from . import corpus, rag, render
from .__main__ import CACHE, THRESHOLD, USER, load_index, retrieve
from .bm25 import tokens

REPO = f"{USER}/{USER}"
PER_PERSON_PER_DAY = 3
ALL_PER_DAY = 60
LABEL = "ask"
LATEST = Path("data/latest.json")
PANEL = Path("assets/ask.svg")
DRY = os.environ.get("DRY_RUN") == "1"


def api(method, path, body=None):
    if DRY and method != "GET":
        print(f"[dry run] {method} {path}")
        return {}
    req = urllib.request.Request(f"https://api.github.com{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None, headers={
                                     "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
                                     "Accept": "application/vnd.github+json", "User-Agent": "profile-ask"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    return json.loads(data) if data else {}


def question_of(issue):
    """Issue form body is '### Your question\\n\\n<text>'; a hand-made issue uses its title."""
    body = (issue.get("body") or "").strip()
    if body.startswith("###"):
        body = body.split("\n", 1)[1] if "\n" in body else ""
    text = body.strip() or issue["title"].split(":", 1)[-1]
    return " ".join(text.split())[:rag.MAX_QUESTION]


def over_limit(login):
    if DRY:
        return False
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    recent = api("GET", f"/repos/{REPO}/issues?labels={LABEL}&state=all&since={since}&per_page=100")
    recent = [i for i in recent if i["created_at"] >= since]
    mine = [i for i in recent if i["user"]["login"] == login]
    return len(mine) > PER_PERSON_PER_DAY or len(recent) > ALL_PER_DAY


def link(s):
    return f"https://github.com/{USER}/{s['repo']}/blob/{s['commit']}/{s['path']}#L{s['line']}"


def cited_only(sentences, kept):
    """Keep only the sources the answer cites, highest confidence first, renumbered 1..n."""
    cited = sorted({n for x in sentences for n in x["sources"]}, key=lambda n: (-kept[n - 1]["score"], n))
    remap = {old: new for new, old in enumerate(cited, 1)}
    return ([dict(x, sources=[remap[n] for n in x["sources"]]) for x in sentences],
            [kept[n - 1] for n in cited])


def reply_text(question, r, kept, best):
    if r["mode"] == "not_found":
        why = ("Some passages share words with your question, but none of them answers it."
               if r.get("why") == "writer" else
               f"The closest passage scored {best:.2f}, below the {THRESHOLD} I need before answering.")
        return (f"Nothing in my public repos answers this. {why}\n\n"
                "Try naming a project (modelmesh, last-ferry, todo-cli) or a topic from their docs.")
    out = []
    if r["mode"] == "answer":
        sentences, sources = cited_only(r["sentences"], kept)
        out.append("\n".join(x["text"] + " " + "".join(f"[{n}]" for n in x["sources"]) for x in sentences))
        out.append("**Sources**\n" + "\n".join(
            f"{n}. [{h['repo']}/{h['path']}:{h['line']}]({link(h)})" for n, h in enumerate(sources, 1)))
    else:
        out.append("I found passages that may help, but no written answer passed every check, so here they are as they are:")
        out.append("\n".join(f"{n}. [{h['repo']}/{h['path']}:{h['line']}]({link(h)})\n   > {render.clean(h['quote'])}"
                             for n, h in enumerate(kept, 1)))
    out.append("<sub>BM25 search over my public repos picks the passages. An LLM (on Groq) writes from those "
               "passages only; code checks every number and name against them, and a second LLM call checks each "
               "sentence. If anything fails, you get the passages instead. "
               f"[How it works](https://github.com/{REPO}/blob/main/docs/how-it-works.md)</sub>")
    return "\n\n".join(out)


def shareable(question, index):
    """Only put a question on the profile panel if every word in it is a word my docs use,
    so nobody can write arbitrary text onto the profile."""
    vocab = index.idf
    return all(t in vocab for t in tokens(question)) and len(question) <= 120


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    issue = event["issue"]
    num, login = issue["number"], issue["user"]["login"]
    if issue["user"].get("type") == "Bot":
        return
    api("POST", f"/repos/{REPO}/issues/{num}/labels", {"labels": [LABEL]})
    if over_limit(login):
        api("POST", f"/repos/{REPO}/issues/{num}/comments",
            {"body": f"Daily limit reached ({PER_PERSON_PER_DAY} questions per person). Please ask again tomorrow."})
        api("PATCH", f"/repos/{REPO}/issues/{num}", {"state": "closed", "state_reason": "not_planned"})
        return

    question = question_of(issue)
    if not CACHE.exists():
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_text(json.dumps(corpus.fetch(USER, skip=(USER,)), ensure_ascii=False), encoding="utf-8")
    index = load_index()
    t = time.perf_counter()
    kept, hits = retrieve(index, question)
    r = rag.answer(question, kept)
    ms = round((time.perf_counter() - t) * 1000)
    best = hits[0]["score"] if hits else 0.0

    body = reply_text(question, r, kept, best)
    if DRY:
        print(f"--- mode: {r['mode']}\n{body}\n---")
    api("POST", f"/repos/{REPO}/issues/{num}/comments", {"body": body})
    api("PATCH", f"/repos/{REPO}/issues/{num}",
        {"state": "closed", "state_reason": "completed" if r["mode"] != "not_found" else "not_planned"})

    if r["mode"] == "not_found" or not shareable(question, index):
        print("panel unchanged")
        return
    if r["mode"] == "answer":
        sentences, sources = cited_only(r["sentences"], kept)
    else:
        sentences, sources = [], sorted(kept, key=lambda h: -h["score"])[:2]
    latest = {"question": question, "mode": r["mode"], "sentences": sentences, "ms": ms,
              "date": dt.date.today().isoformat(),
              "sources": [{k: s[k] for k in ("repo", "path", "line", "score", "quote", "commit")} for s in sources]}
    LATEST.parent.mkdir(exist_ok=True)
    LATEST.write_text(json.dumps(latest, ensure_ascii=False, indent=1), encoding="utf-8")
    PANEL.parent.mkdir(exist_ok=True)
    PANEL.write_text(render.panel(latest), encoding="utf-8")
    print("panel redrawn")


if __name__ == "__main__":
    sys.exit(main())
