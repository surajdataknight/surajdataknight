"""Draw the "ask my profile" panel as an SVG from the latest answered question."""
import re
import textwrap
from html import escape

MONO = "ui-monospace,'JetBrains Mono','Cascadia Code',SFMono-Regular,Consolas,'Liberation Mono',Menlo,monospace"
BG, PANEL, LINE = "#0b0911", "#110e1a", "#272038"
TEXT, DIM, FAINT = "#ddd7ea", "#827a96", "#4a4260"
VIOLET, LILAC, PALE, DEEP = "#a78bfa", "#c4b5fd", "#f1ecff", "#6d28d9"
GREEN, AMBER = "#86efac", "#fbbf24"
W = 840
WRAP = 104  # characters per line at 12px monospace inside the panel

STYLE = f"""text{{font-family:{MONO};font-size:13.5px;fill:{TEXT}}}
.d{{fill:{DIM}}} .f{{fill:{FAINT}}} .v{{fill:{VIOLET}}} .li{{fill:{LILAC}}} .p{{fill:{PALE}}} .g{{fill:{GREEN}}} .a{{fill:{AMBER}}}
.b{{font-weight:700}} .s{{font-size:12px}}
.blink{{animation:bl 1.1s steps(1) infinite}} @keyframes bl{{50%{{fill-opacity:0}}}}
.grow{{transform-box:fill-box;transform-origin:left;animation:gr .9s cubic-bezier(.2,.8,.2,1) both}} @keyframes gr{{from{{transform:scaleX(0)}}}}
.fade{{opacity:0;animation:fd .4s ease-out forwards}} @keyframes fd{{to{{opacity:1}}}}
@media (prefers-reduced-motion:reduce){{.blink,.grow,.fade{{animation:none!important;opacity:1;fill-opacity:1}}}}"""


def e(s):
    return escape(s, quote=True)


def clean(line):
    """Markdown source line → plain text for quoting."""
    line = line.strip()
    if line.startswith("|"):
        line = " · ".join(c.strip() for c in line.strip("|").split("|") if c.strip())
    line = re.sub(r"\*\*|__|`", "", line)
    line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
    return re.sub(r"^(?:[-*+]|\d+\.)\s+", "", line)


def panel(latest):
    """latest: {"question", "mode", "sentences", "sources": [{repo, path, line, score, quote}], "ms", "date"}"""
    g = []
    y = 34
    g.append(f'<text x="32" y="{y}"><tspan class="v b">ask my profile</tspan>'
             f'<tspan class="s d">  · search my public repos, then an LLM writes and a second one checks</tspan></text>')
    g.append(f'<text x="{W-32}" y="{y}" text-anchor="end" class="s d">latest · {e(latest["date"])}</text>')
    y += 30
    q = textwrap.shorten(latest["question"], 96, placeholder="…")
    g.append(f'<rect x="32" y="{y-20}" width="{W-64}" height="32" rx="6" fill="{PANEL}" stroke="{LINE}"/>')
    g.append(f'<text x="46" y="{y+1}"><tspan class="v b">?</tspan>  <tspan class="p">{e(q)}</tspan></text>')
    y += 38

    srcs = latest["sources"]
    if latest["mode"] == "answer":
        k = 0
        for s in latest["sentences"]:
            marks = "".join(f"[{n}]" for n in s["sources"])
            lines = textwrap.wrap(re.sub(r"\*\*|`", "", s["text"]), WRAP)
            for j, ln in enumerate(lines):
                tail = f' <tspan class="v">{marks}</tspan>' if j == len(lines) - 1 else ""
                g.append(f'<text x="32" y="{y}" class="s fade" style="animation-delay:{.3 + k*.12:.2f}s">{e(ln)}{tail}</text>')
                y += 18; k += 1
            y += 5
        y += 5
    else:
        g.append(f'<text x="32" y="{y}" class="s d">no answer written · closest passages in my docs:</text>')
        y += 22

    for n, s in enumerate(srcs, 1):
        g.append(f'<text x="32" y="{y}" class="s d">[{n}]</text>')
        g.append(f'<rect x="66" y="{y-9}" width="80" height="7" rx="2" fill="{LINE}"/>')
        g.append(f'<rect class="grow" style="animation-delay:{.4 + n*.15:.2f}s" x="66" y="{y-9}" '
                 f'width="{max(80*s["score"], 3):.0f}" height="7" rx="2" fill="{VIOLET}"/>')
        g.append(f'<text x="154" y="{y}" class="s li">{s["score"]:.2f}</text>')
        g.append(f'<text x="200" y="{y}" class="s v">{e(s["repo"])}/{e(s["path"])}:{s["line"]}</text>')
        y += 19
        if latest["mode"] != "answer":
            quote = textwrap.shorten(clean(s["quote"]), WRAP - 10, placeholder="…")
            g.append(f'<text x="200" y="{y}" class="s d">“{e(quote)}”</text>')
            y += 21
    y += 14
    g.append(f'<line x1="32" y1="{y-16}" x2="{W-32}" y2="{y-16}" stroke="{LINE}" stroke-dasharray="2 4"/>')
    if latest["mode"] == "answer":
        status = (f'<tspan class="g">answer</tspan>  {len(srcs)} source{"s" if len(srcs) != 1 else ""} · '
                  f'checks pass · judge pass <tspan class="d">· bm25 + groq · {latest["ms"]/1000:.1f} s</tspan>')
    else:
        status = f'<tspan class="a">quotes only</tspan>  <tspan class="d">{e(latest.get("why", "no answer passed every check"))}</tspan>'
    g.append(f'<text x="32" y="{y}" class="s">{status}</text>')
    g.append(f'<text x="{W-32}" y="{y}" text-anchor="end" class="s"><tspan class="li">ask your own below </tspan><tspan class="v blink">█</tspan></text>')
    H = y + 22
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Ask my profile: the latest question and its answer with sources">
<style>{STYLE}</style>
<defs>
<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1" fill="#ffffff" opacity=".018"/></pattern>
<radialGradient id="vig" cx="50%" cy="0%" r="90%"><stop offset="0" stop-color="{DEEP}" stop-opacity=".16"/><stop offset="1" stop-color="{DEEP}" stop-opacity="0"/></radialGradient>
</defs>
<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="10" fill="{BG}" stroke="{LINE}"/>
<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="10" fill="url(#vig)"/>
{chr(10).join(g)}
<rect x="1" y="1" width="{W-2}" height="{H-2}" rx="10" fill="url(#scan)" pointer-events="none"/>
</svg>
'''
