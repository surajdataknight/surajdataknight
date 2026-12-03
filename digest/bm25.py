"""BM25 over commit subjects: the retriever's ranking."""
import math
import re
from collections import Counter

K1, B = 1.2, 0.75
STOP = set("""a an and are as at be but by for from has have in into is it its of on or the to with""".split())
_camel = re.compile(r"([a-z0-9])([A-Z])")
_word = re.compile(r"[a-z0-9]+")


def stem(w):
    if len(w) <= 3 or w.isdigit():
        return w
    for suf, rep in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3 and not w.endswith("ss"):
            return w[: len(w) - len(suf)] + rep
    return w


def tokens(text):
    return [stem(w) for w in _word.findall(_camel.sub(r"\1 \2", text).lower()) if w not in STOP]


def rank(query, docs):
    """Indexes of `docs` (strings) ordered by BM25 score; only those that match a query word."""
    toks = [tokens(d) for d in docs]
    tf = [Counter(t) for t in toks]
    n = len(docs)
    avg = sum(map(len, toks)) / max(n, 1)
    df = Counter(w for t in tf for w in t)
    q = list(dict.fromkeys(tokens(query)))
    scored = []
    for i in range(n):
        s = 0.0
        for w in q:
            f = tf[i].get(w)
            if f:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * len(toks[i]) / max(avg, 1)))
        if s > 0:
            scored.append((s, i))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [i for _, i in scored]
