"""BM25 ranks the chunks. A separate confidence (0..1) decides whether to answer at all:
the share of the question's words, weighted by how rare they are, that the chunk contains."""
import math
import re
from collections import Counter

K1, B = 1.2, 0.75

STOP = set("""a an and are as at be been but by can could did do does doing for from had has have he her his how i if in
into is it its me my no not of on or our she so than that the their them then there these they this those to too us
was we were what when where which who whom why will with would you your yourself about any also just only own same
some such very should may might must shall suraj tell explain please describe show""".split())

_camel = re.compile(r"([a-z0-9])([A-Z])")
_word = re.compile(r"[a-z0-9]+")


def stem(w):
    if len(w) <= 3 or w.isdigit():
        return w
    for suf, rep in (("ations", ""), ("ation", ""), ("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3 and not w.endswith("ss"):
            return w[: len(w) - len(suf)] + rep
    return w


def tokens(text):
    text = _camel.sub(r"\1 \2", text).lower()
    return [stem(w) for w in _word.findall(text) if w not in STOP]


class Index:
    def __init__(self, chunks):
        self.chunks = chunks
        self.docs = [self._doc_tokens(c) for c in chunks]
        self.tf = [Counter(d) for d in self.docs]
        self.len = [len(d) for d in self.docs]
        self.avg = sum(self.len) / max(len(self.len), 1)
        n = len(chunks)
        df = Counter(t for d in self.tf for t in d)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.max_idf = math.log(1 + (n + 0.5) / 0.5)

    @staticmethod
    def _doc_tokens(c):
        # the heading counts twice; the repo name marks every chunk of that repo
        return (tokens(c["repo"].replace("-", " ")) + tokens(c["heading"]) * 2
                + tokens(c["path"]) + tokens(c["text"]))

    def _bm25(self, q, i):
        tf, dl, s = self.tf[i], self.len[i], 0.0
        for t in q:
            f = tf.get(t)
            if f:
                s += self.idf[t] * f * (K1 + 1) / (f + K1 * (1 - B + B * dl / self.avg))
        return s

    def search(self, question, k=3):
        q = list(dict.fromkeys(tokens(question)))
        if not q:
            return []
        # words the corpus has never seen count at full weight, so they pull confidence down
        w = {t: self.idf.get(t, self.max_idf) for t in q}
        total = sum(w.values())
        pairs = list(zip(q, q[1:]))
        ranked = []
        for i in range(len(self.docs)):
            s = self._bm25(q, i)
            if s <= 0:
                continue
            if pairs:  # phrase boost: query word pairs that also sit side by side in the chunk
                d = self.docs[i]
                adj = set(zip(d, d[1:]))
                s *= 1 + 0.2 * sum(p in adj for p in pairs) / len(pairs)
            ranked.append((s, i))
        ranked.sort(reverse=True)
        out = []
        for s, i in ranked[:k]:
            conf = sum(w[t] for t in q if t in self.tf[i]) / total
            out.append(dict(self.chunks[i], score=round(conf, 3), bm25=round(s, 2),
                            quote=self.best_line(i, q), matched=sum(t in self.tf[i] for t in q),
                            q_words=len(q), q_rarity=round(max(w.values()), 2)))
        return out

    def best_line(self, i, q):
        """The line of the chunk that holds the most question words, for quoting."""
        qs, best, best_s = set(q), "", -1.0
        lines = self.chunks[i]["text"].splitlines()
        for j, line in enumerate(lines):
            nxt = lines[j + 1].lstrip() if j + 1 < len(lines) else ""
            if (not line.strip() or line.lstrip().startswith(("|-", "|:", "```"))
                    or nxt.startswith(("|-", "|:"))):  # blank, table rule, code fence, table header
                continue
            s = sum(self.idf.get(x, 0) for x in qs & set(tokens(line)))
            if s > best_s:
                best, best_s = line.strip(), s
        return best
