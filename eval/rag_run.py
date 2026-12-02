"""Run the full pipeline (retrieval + writer + checks + judge) on every test question, for review by hand.

Needs LLM_API_KEY. Prints each answer with its sources so wrong or unsupported sentences can be spotted,
then counts how often each gate stopped the model."""
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ask import rag  # noqa: E402
from ask.__main__ import load_index, retrieve  # noqa: E402

HERE = Path(__file__).parent


def main():
    index = load_index()
    qs = [x["q"] for x in json.loads((HERE / "questions.json").read_text(encoding="utf-8"))]
    qs += json.loads((HERE / "adversarial.json").read_text(encoding="utf-8"))
    modes, stopped = Counter(), Counter()
    for q in qs:
        kept, _ = retrieve(index, q)
        r = rag.answer(q, kept)
        modes[r["mode"]] += 1
        for t in r["trace"]:
            if not t["ok"]:
                stopped[t["step"]] += 1
        print(f"\n[{r['mode']}] {q}")
        for s in r["sentences"]:
            print(f"   {s['text']} " + "".join(f"[{n}]" for n in s["sources"]))
        for n, h in enumerate(kept, 1):
            print(f"   [{n}] {h['repo']}/{h['path']}:{h['line']}")
        for t in r["trace"]:
            if not t["ok"] or t.get("note"):
                print(f"   · {t['step']}: {t.get('note', '')}")
        time.sleep(2)  # stay well under the free plan's per-minute limit
    print(f"\nmodes: {dict(modes)} · stopped by: {dict(stopped)}")


if __name__ == "__main__":
    main()
