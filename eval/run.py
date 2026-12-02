"""Score retrieval on eval/questions.json: right source at #1, in the top 3, and correct abstentions."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ask.__main__ import THRESHOLD, load_index, retrieve  # noqa: E402


def matches(hit, ok):
    return any(hit["repo"] == r and hit["path"] == p and h.lower() in hit["heading"].lower() for r, p, h in ok)


def main(threshold=THRESHOLD, verbose=True):
    index = load_index()
    qs = json.loads(Path(__file__).with_name("questions.json").read_text(encoding="utf-8"))
    top1 = top3 = answered_ok = abstain_ok = n_ans = n_abs = 0
    for item in qs:
        kept, hits = retrieve(index, item["q"], threshold=threshold)
        best = hits[0]["score"] if hits else 0.0
        if item["ok"]:
            n_ans += 1
            r1 = bool(kept) and matches(kept[0], item["ok"])
            r3 = any(matches(h, item["ok"]) for h in kept)
            top1 += r1; top3 += r3; answered_ok += bool(kept)
            tag = "ok  " if r1 else ("top3" if r3 else ("MISS" if kept else "SILENT"))
        else:
            n_abs += 1
            abstain_ok += not kept
            tag = "ok  " if not kept else "WRONG-ANSWER"
        if verbose:
            where = f"{hits[0]['repo']}/{hits[0]['path']} [{hits[0]['heading']}]" if hits else "-"
            print(f"{tag:12} {best:.2f}  {item['q'][:58]:58}  {where}")
    if verbose:
        print(f"\nthreshold {threshold}: right source #1 {top1}/{n_ans} · in top 3 {top3}/{n_ans} · "
              f"answered {answered_ok}/{n_ans} · correctly said not found {abstain_ok}/{n_abs}")
    return top1, top3, answered_ok, abstain_ok


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else THRESHOLD)
