"""python -m ask fetch          download the Markdown of my public repos
python -m ask "question"     answer from it with cited sources, quote it, or say nothing was found"""
import json
import sys
from pathlib import Path

from . import corpus, rag
from .bm25 import Index
from .chunk import chunk

USER = "surajdataknight"
CACHE = Path(".cache/corpus.json")
THRESHOLD = 0.4


def load_index():
    docs = json.loads(CACHE.read_text(encoding="utf-8"))
    return Index([c for d in docs for c in chunk(d)])


RARE = 2.5  # a one-word question must use a word this rare to be answered


def retrieve(index, question, k=3, threshold=THRESHOLD):
    """Answer only if the top-ranked chunk clears the threshold and matches at least two words
    of the question (or the question's only word is rare). Later chunks are cited only if they
    also clear it and rank at least half as high as the top one."""
    hits = index.search(question, k=k)
    if not hits or hits[0]["score"] < threshold:
        return [], hits
    top = hits[0]
    if top["matched"] < 2 and not (top["q_words"] == 1 and top["q_rarity"] >= RARE):
        return [], hits
    kept = [h for h in hits if h["score"] >= threshold and h["bm25"] >= 0.5 * hits[0]["bm25"]]
    return kept, hits


def main(argv):
    if argv[:1] == ["fetch"]:
        CACHE.parent.mkdir(exist_ok=True)
        docs = corpus.fetch(USER, skip=(USER,))
        CACHE.write_text(json.dumps(docs, ensure_ascii=False), encoding="utf-8")
        print(f"{len(docs)} files")
        return
    index = load_index()
    question = " ".join(argv)
    kept, _ = retrieve(index, question)
    r = rag.answer(question, kept)
    print(f"[{r['mode']}]")
    if r["mode"] == "answer":
        for s in r["sentences"]:
            print(f"  {s['text']} " + "".join(f"[{n}]" for n in s["sources"]))
    elif r["mode"] == "not_found":
        print(f"  nothing in my public repos scores above {THRESHOLD}")
    for n, h in enumerate(kept, 1):
        print(f"  [{n}] {h['score']:.2f}  {h['repo']}/{h['path']}:{h['line']}  \"{h['quote'][:110]}\"")
    for t in r["trace"]:
        print(f"  · {t['step']:7} {'ok  ' if t['ok'] else 'FAIL'} {t.get('ms', '')}{'ms ' if 'ms' in t else ''}{t.get('note', '')}")

if __name__ == "__main__":
    main(sys.argv[1:])
