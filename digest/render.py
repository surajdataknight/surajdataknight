"""Draws the header: the run as a code-review diff. Kept lines in violet, struck lines in amber
with the judge's comment under them. Self-contained SVG; CSS animation only."""
from xml.sax.saxutils import escape

from .llm import MODEL

W = 840
MONO = "ui-monospace,'Cascadia Code','JetBrains Mono',SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
CW = 0.6  # monospace character width in em
S, M = 12.5, 13.5  # small and main text sizes in px
NAME = "Suraj Das"
BG, PANEL, LINE = "#0b0911", "#110e1a", "#272038"
V, LI, P, D, F, A, G = "#a78bfa", "#c4b5fd", "#f1ecff", "#827a96", "#4a4260", "#fbbf24", "#86efac"

CSS = f"""text{{font-family:{MONO};font-size:14px;fill:#ddd7ea}}
.d{{fill:{D}}}.f{{fill:{F}}}.v{{fill:{V}}}.li{{fill:{LI}}}.p{{fill:{P}}}.a{{fill:{A}}}.g{{fill:{G}}}
.b{{font-weight:700}}.s{{font-size:{S}px}}.m{{font-size:{M}px}}
.xl{{font-size:32px;font-weight:700;letter-spacing:-.5px;fill:{P}}}"""
REDUCED = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def esc(s):
    return escape(s, {'"': "&quot;"})


def fit(s, px, size):
    """Cut `s` to fit `px` pixels of monospace text at `size`."""
    n = int(px / (size * CW))
    return s if len(s) <= n else s[: max(n - 1, 1)].rstrip() + "…"


def wrap(s, n):
    lines, cur = [], ""
    for w in s.split():
        if cur and len(cur) + 1 + len(w) > n:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + ([cur] if cur else [])


class Timeline:
    def __init__(self, T):
        self.T, self.rules, self.n = T, [], 0

    def p(self, t):
        return round(max(0.0, min(100.0, t / self.T * 100)), 2)

    def _name(self):
        self.n += 1
        return f"k{self.n}"

    def appear(self, t, dur=0.2):
        n, end = self._name(), self.T - 0.6
        self.rules.append(f"@keyframes {n}{{0%,{self.p(t)}%{{opacity:0}}{self.p(t + dur)}%,{self.p(end)}%{{opacity:1}}100%{{opacity:0}}}}")
        return f"animation:{n} {self.T}s linear infinite"

    def glow(self, t0, t1):
        n = self._name()
        self.rules.append(f"@keyframes {n}{{0%,{self.p(t0)}%{{opacity:0}}{self.p(t0 + .15)}%,{self.p(t1)}%{{opacity:1}}{self.p(t1 + .3)}%,100%{{opacity:0}}}}")
        return f"animation:{n} {self.T}s linear infinite"

    def grow(self, t0, t1):
        n, end = self._name(), self.T - 0.6
        self.rules.append(f"@keyframes {n}{{0%,{self.p(t0)}%{{transform:scaleX(0);animation-timing-function:cubic-bezier(.3,.7,.3,1)}}"
                          f"{self.p(t1)}%,{self.p(end)}%{{transform:scaleX(1);opacity:1}}100%{{transform:scaleX(1);opacity:0}}}}")
        return f"transform-box:fill-box;transform-origin:left;animation:{n} {self.T}s linear infinite"


def svg(run):
    rows, spans = run["rows"], run["spans"]
    n_del = sum(r["kind"] == "del" for r in rows)
    n_add = sum(r["kind"] == "add" for r in rows)
    label = run["window"]["label"]
    # timeline: draft lines arrive one by one, then the judge strikes, then fixes arrive
    n_draft = len(run["draft"])
    t_strike = 0.4 + 0.35 * n_draft + 0.5
    T = max(11.0, t_strike + 2.5 + 0.35 * n_add + 4)
    tl = Timeline(T)
    out = []

    name_end = 36 + len(NAME) * 32 * CW
    out.append(f'<text x="36" y="56" class="xl">{NAME}</text><text x="{name_end + 14:.0f}" y="56" class="li" style="font-size:16px">AI engineer</text>')
    out.append(f'<text x="36" y="80" class="m d">every night one agent drafts my {label} and another strikes what no commit backs</text>')
    out.append(f'<text x="{W - 36}" y="48" text-anchor="end" class="s d">{esc(run["ran_at"])} · {sum(x["secs"] for x in spans):.1f}s</text>')
    out.append(f'<text x="{W - 36}" y="66" text-anchor="end" class="s f">public commits only</text>')
    out.append(f'<line x1="36" y1="98" x2="{W - 36}" y2="98" stroke="{LINE}"/>')

    judge_note = f"{n_del} change{'s' if n_del != 1 else ''}"
    n_repos, n_pool = len(run["plan"]["tasks"]), len(run["pool"])
    chips = [("planner", f"{n_repos} repo{'s' if n_repos != 1 else ''}", 0.2, V),
             ("retriever", f"{n_pool} of {run['window']['commits']} commits", 0.6, V),
             ("writer", f"{n_draft} claims", 1.0, V),
             ("judge", judge_note, t_strike - 0.2, A if n_del else G)]
    x = 36
    for i, (name, note, at, col) in enumerate(chips):
        w = 36 + len(name + note) * S * CW
        out.append(f'<rect x="{x}" y="114" width="{w}" height="26" rx="13" fill="{PANEL}" stroke="{LINE}"/>')
        out.append(f'<rect x="{x}" y="114" width="{w}" height="26" rx="13" fill="none" stroke="{col}" style="opacity:0;{tl.glow(at, at + .9)}"/>')
        out.append(f'<circle cx="{x + 13}" cy="127" r="3.5" fill="{col}"/>')
        out.append(f'<text x="{x + 23}" y="131" class="s"><tspan class="p">{name}</tspan><tspan class="d"> {esc(note)}</tspan></text>')
        x += w
        if i < len(chips) - 1:
            out.append(f'<line x1="{x + 4}" y1="127" x2="{x + 20}" y2="127" stroke="{F}" stroke-width="1.3"/>'
                       f'<path d="M{x + 17},123.5 L{x + 21},127 L{x + 17},130.5" fill="none" stroke="{F}" stroke-width="1.3"/>')
            x += 26

    y0, X0, X1 = 158, 36, W - 36
    fname = f"this-{label}.md"
    del_cls = "a" if n_del else "f"
    status = (f'judge requested {judge_note} · <tspan class="g">resolved</tspan>' if n_del
              else '<tspan class="g">judge passed every line</tspan>')
    head = [f'<rect x="{X0}" y="{y0}" width="{X1 - X0}" height="36" rx="8" fill="#151022" stroke="{LINE}"/>',
            f'<text x="{X0 + 16}" y="{y0 + 23}" class="m"><tspan class="p b">{fname}</tspan><tspan class="v">  +{n_add}</tspan><tspan class="{del_cls}"> −{n_del}</tspan></text>',
            f'<text x="{X1 - 16}" y="{y0 + 23}" text-anchor="end" class="s d">{status}</text>']

    since, until = run["window"]["since"], run["window"]["until"]
    body, y, ln = [], y0 + 36, 1
    entries = [("ctx", f"## this {label} · {since} → {until[5:]}", None, 0.4)]
    t_draft, t_fix = 0.75, t_strike + 1.2
    for r in rows:
        if r.get("fix"):  # a rewrite of the struck line just above
            entries.append(("add", r["text"], r["cites"], t_fix))
            t_fix += 0.35
            continue
        if r["kind"] == "del":
            entries.append(("del", r["text"], r["reason"], t_draft))
            entries.append(("comment", r["reason"], None, t_strike + 0.4))
        else:
            entries.append(("add", r["text"], r["cites"], t_draft))
        t_draft += 0.35

    for kind, text, extra, t in entries:
        if kind == "comment":
            lines = wrap(text, int((X1 - X0 - 150) / (M * CW)))[:2]
            h = 50 + 18 * len(lines)
            g = [f'<g style="{tl.appear(t, .4)}"><rect x="{X0 + 64}" y="{y + 8}" width="{X1 - X0 - 80}" height="{h - 16}" rx="7" fill="#17121f" stroke="#5c4a1e"/>',
                 f'<circle cx="{X0 + 88}" cy="{y + 27}" r="10" fill="#2a2210" stroke="{A}"/><text x="{X0 + 88}" y="{y + 31}" text-anchor="middle" class="s a b">J</text>',
                 f'<text x="{X0 + 106}" y="{y + 31}" class="s"><tspan class="p b">judge</tspan><tspan class="d">  agent · grounding check</tspan></text>']
            for k, line in enumerate(lines):
                g.append(f'<text x="{X0 + 106}" y="{y + 51 + 18 * k}" class="m">{esc(line)}</text>')
            g.append("</g>")
            body.append("".join(g))
            y += h
            continue
        h = 26
        bg = {"add": "#a78bfa14", "del": "#fbbf241c", "ctx": "none"}[kind]
        sign = {"add": "+", "del": "−", "ctx": " "}[kind]
        scl = {"add": "v", "del": "a", "ctx": "f"}[kind]
        g = [f'<g style="{tl.appear(t, .15)}"><rect x="{X0}" y="{y}" width="{X1 - X0}" height="{h}" fill="{bg}"/>',
             f'<text x="{X0 + 30}" y="{y + 17}" text-anchor="end" class="s f">{ln}</text><text x="{X0 + 44}" y="{y + 17}" class="m {scl}">{sign}</text>']
        if kind == "ctx":
            g.append(f'<text x="{X0 + 64}" y="{y + 17}" class="m v">{esc(text)}</text>')
        else:
            # repo name only: with a commit id a long line no longer fits (ids stay in data/digest.json)
            right = "no source" if kind == "del" else extra[0].split("@")[0] + (f" +{len(extra) - 1}" if len(extra) > 1 else "")
            room = (X1 - 16) - len(right) * S * CW - 20 - (X0 + 64)
            shown = fit(text, room, M)
            g.append(f'<text x="{X0 + 64}" y="{y + 17}" class="m">{esc(shown)}</text>')
            g.append(f'<text x="{X1 - 16}" y="{y + 17}" text-anchor="end" class="s {"a" if kind == "del" else "d"}">{esc(right)}</text>')
            if kind == "del":
                w = len(shown) * M * CW
                g.insert(1, f'<rect x="{X0}" y="{y}" width="3" height="{h}" fill="{A}"/>')
                g.append(f'<rect x="{X0 + 62}" y="{y + 12.5}" width="{w + 4:.1f}" height="1.6" fill="{A}" style="{tl.grow(t_strike - .3, t_strike)}"/>')
        g.append("</g>")
        body.append("".join(g))
        y += h
        ln += 1

    out.append(f'<rect x="{X0}" y="{y0 + 36}" width="{X1 - X0}" height="{y - y0 - 36}" fill="#0e0b16"/>')
    out += head + body
    out.append(f'<rect x="{X0}" y="{y0}" width="{X1 - X0}" height="{y - y0 + 8}" rx="8" fill="none" stroke="{LINE}"/>')
    out.append(f'<line x1="{X0}" y1="{y0 + 36}" x2="{X1}" y2="{y0 + 36}" stroke="{LINE}"/>')
    kept = sum(1 for r in rows if r["kind"] == "add")
    model = MODEL.split("/")[-1]
    out.append(f'<text x="36" y="{y + 32}" class="s f">writer drafted {n_draft} claims · {kept} published · '
               f'model {esc(model)} on Groq · runs nightly in GitHub Actions</text>')
    H = y + 46
    alt = f"This {label}'s changes in my public repos, written by a writer agent and checked by a judge agent"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(alt)}">\n'
            f'<style>{CSS}\n{"".join(tl.rules)}\n{REDUCED}</style>\n'
            f'<defs><radialGradient id="vig" cx="85%" cy="0%" r="90%"><stop offset="0" stop-color="#6d28d9" stop-opacity=".18"/>'
            f'<stop offset="1" stop-color="#6d28d9" stop-opacity="0"/></radialGradient></defs>\n'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="{BG}" stroke="{LINE}"/>'
            f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="url(#vig)"/>\n'
            + "\n".join(out) + "\n</svg>\n")
