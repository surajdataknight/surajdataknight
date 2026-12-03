"""python -m digest [--commits saved.json] [--out DIR]

Fetches public commits, runs the agents and writes assets/digest.svg and data/digest.json.
If the run cannot finish (no commits, model unreachable), nothing is written and it exits 1,
so yesterday's header stays up and the failure shows in the Actions tab.
"""
import argparse
import datetime as dt
import json
import os
import sys

from . import agents, commits, render


def main():
    ap = argparse.ArgumentParser(prog="digest")
    ap.add_argument("--commits", help="read commits from this JSON file instead of GitHub")
    ap.add_argument("--save-commits", help="also save the fetched commits to this JSON file")
    ap.add_argument("--out", default=".", help="repository root to write into")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    now = dt.datetime.now(dt.timezone.utc).replace(second=0, microsecond=0)
    if a.commits:
        with open(a.commits, encoding="utf-8") as f:
            saved = json.load(f)
        fetch = lambda since: [c for c in saved if c["date"] >= since.strftime("%Y-%m-%dT%H:%M:%SZ")]
    else:
        fetch = commits.fetch
    window = commits.choose_window(now, fetch)
    if a.save_commits:
        with open(a.save_commits, "w", encoding="utf-8") as f:
            json.dump(commits.fetch(now - dt.timedelta(days=30)) if not a.commits else saved, f, indent=1)
    print(f"{len(window['commits'])} commits in the last {window['label']}")

    run = agents.run(window)
    if run is None:
        print("no header written")
        return 1
    os.makedirs(os.path.join(a.out, "assets"), exist_ok=True)
    os.makedirs(os.path.join(a.out, "data"), exist_ok=True)
    with open(os.path.join(a.out, "assets", "digest.svg"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render.svg(run))
    with open(os.path.join(a.out, "data", "digest.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(run, f, indent=1, ensure_ascii=False)
        f.write("\n")
    for s in run["spans"]:
        print(f"  {s['name']:<10} {s['secs']:.2f}s")
    for r in run["rows"]:
        print(f"  {'+' if r['kind'] == 'add' else '-'} {r['text']}" + (f"   [{r['reason']}]" if r["kind"] == "del" else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
