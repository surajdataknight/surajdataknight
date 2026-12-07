"""python -m board [--data saved.json] [--out DIR]

Reads public repos from GitHub and writes the board under the header:
assets/card-<repo>.svg (one per project in board/projects.json), assets/lanes.svg, assets/languages.svg, assets/skyline.svg,
and the numbers they were drawn from in data/board.json. Needs no model.
"""
import argparse
import datetime as dt
import json
import os
import sys

from . import draw, github

HERE = os.path.dirname(__file__)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main():
    ap = argparse.ArgumentParser(prog="board")
    ap.add_argument("--data", help="draw from this saved data/board.json instead of GitHub")
    ap.add_argument("--out", default=".", help="repository root to write into")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    if a.data:
        with open(a.data, encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = github.fetch(dt.datetime.now(dt.timezone.utc))
    today = dt.date.fromisoformat(data["date"])
    repos = {r["repo"]: r for r in data["repos"]}
    with open(os.path.join(HERE, "projects.json"), encoding="utf-8") as f:
        cards = json.load(f)["cards"]
    missing = [c["repo"] for c in cards if c["repo"] not in repos]
    if missing:
        print(f"not public or not found: {', '.join(missing)}; nothing written")
        return 1

    out = {}
    for i, c in enumerate(cards):
        r = repos[c["repo"]]
        out[f"assets/card-{c['repo']}.svg"] = draw.card(r, c.get("line") or r["description"], today,
                                                     delay=0.12 * i, name=c.get("name"))
    out["assets/lanes.svg"] = draw.lanes(data["repos"], today, data["days"])
    out["assets/languages.svg"] = draw.languages(data["repos"])
    if "calendar" in data:  # older saved data has no contribution graph
        out["assets/skyline.svg"] = draw.skyline(data["calendar"])
    for path, svg in out.items():
        write(os.path.join(a.out, path), svg)
    if not a.data:
        write(os.path.join(a.out, "data", "board.json"), json.dumps(data, indent=1) + "\n")
    for r in data["repos"]:
        print(f"  {r['repo']:<16} {len(r['commits']):>3} commits in {data['days']} days")
    if "calendar" in data:
        print(f"  contribution graph: {sum(data['calendar'].values())} in {len(data['calendar'])} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
