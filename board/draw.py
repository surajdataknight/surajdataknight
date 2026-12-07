"""Draws the board under the header: one card per project, the repo lanes, the language bar, the year skyline.
Self-contained SVGs in the header's palette; CSS animation only, off for reduced motion."""
import datetime as dt

from digest.render import MONO, BG, LINE, V, LI, P, D, F, A, CW, esc, fit, wrap

PANEL = "#120e1c"
EMPTY = "#15111f"
CSS = f"""text{{font-family:{MONO};font-size:14px;fill:#ddd7ea}}
.d{{fill:{D}}}.f{{fill:{F}}}.v{{fill:{V}}}.li{{fill:{LI}}}.p{{fill:{P}}}.a{{fill:{A}}}
.b{{font-weight:700}}.s{{font-size:12.5px}}.xs{{font-size:11.5px}}
@keyframes up{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:none}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}"""

SHORT = {"TypeScript": "TS", "JavaScript": "JS"}


def _svg(w, h, body, css=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<style>{CSS}{css}</style>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{BG}" stroke="{LINE}"/>{body}</svg>')


def day(iso):
    return dt.date.fromisoformat(iso[:10])


def per_day(dates):
    out = {}
    for d in dates:
        out[day(d)] = out.get(day(d), 0) + 1
    return out


def shares(langs, top=3, min_pct=1):
    """[(language, percent)] of one repo by bytes: the biggest `top` at min_pct or more, the rest as 'other'."""
    total = sum(langs.values())
    if not total:
        return []
    ranked = sorted(langs.items(), key=lambda kv: -kv[1])
    out = [(k, 100 * v / total) for k, v in ranked[:top] if 100 * v / total >= min_pct]
    rest = 100 - sum(p for _, p in out)
    if rest >= min_pct:
        out.append(("other", rest))
    return out


def ago(last, today):
    if not last:
        return "no commits yet"
    n = (today - day(last)).days
    return "last commit today" if n <= 0 else f"last commit {n} day{'s' if n != 1 else ''} ago"


# Project cards: one SVG per repo, so each can link to its repo ------------------------------------------
CARD_W, CARD_H, SPARK = 408, 134, 15  # 2 x 408 + a space fits GitHub's 831px README column


def card(repo, line, today, delay=0.0, name=None):
    w = CARD_W
    b = [f'<g style="animation:up .5s ease-out {delay:.2f}s both">',
         f'<text x="16" y="26" class="v b">{esc(name or repo["repo"])}</text>',
         f'<text x="{w - 16}" y="26" class="xs d" text-anchor="end">{ago(repo["last_commit"], today)}</text>']
    lines = wrap(line, 50)
    if len(lines) > 3:
        raise ValueError(f"{repo['repo']}: card line is too long for 3 lines of 50 characters")
    for k, ln in enumerate(lines):
        b.append(f'<text x="16" y="{48 + k * 16}" class="s">{esc(ln)}</text>')
    # one row per language (top 3; 2 when the description takes 3 lines), longest bar = biggest share
    sh = [(l, p) for l, p in shares(repo["languages"]) if l != "other"][:3 if len(lines) < 3 else 2]
    y0 = 85 if len(lines) < 3 else 98
    for k, (lang, pct) in enumerate(sh):
        y, lw = y0 + k * 13, 130 * pct / sh[0][1]
        b.append(f'<text x="16" y="{y + 7}" class="xs">{esc(fit(SHORT.get(lang, lang), 50, 11.5))}</text>'
                 f'<rect x="70" y="{y}" width="{max(lw, 2):.1f}" height="7" rx="1.5" fill="{V if k == 0 else LI}" '
                 f'opacity="{1 if k == 0 else .75}"/>'
                 f'<text x="{76 + max(lw, 2):.1f}" y="{y + 7}" class="xs d">{pct:.0f}%</text>')
    counts = per_day(repo["commits"])
    days = [today - dt.timedelta(days=SPARK - 1 - k) for k in range(SPARK)]
    vals = [counts.get(d, 0) for d in days]
    sx, top, mx = w - 16 - 140, 86, max(vals) or 1
    for k, v in enumerate(vals):
        h = 2 + 22 * v / mx
        b.append(f'<rect x="{sx + k * 9.6:.1f}" y="{top + 24 - h:.1f}" width="6.5" height="{h:.1f}" rx="1" '
                 f'fill="{V if v else "#2a2140"}"><title>{days[k]:%d %b}: {v}</title></rect>')
    b.append(f'<text x="{w - 16}" y="126" class="xs d" text-anchor="end">commits, last {SPARK} days</text></g>')
    return _svg(w, CARD_H, "".join(b))


# Repo lanes: the last 30 days, one row per repo ---------------------------------------------------------
LANES_W, MAX_ROWS = 840, 8


def lanes(repos, today, days=30):
    dates = [today - dt.timedelta(days=days - 1 - k) for k in range(days)]
    rows = [r for r in repos if r["commits"]]
    rows.sort(key=lambda r: r["commits"][-1], reverse=True)
    rows = rows[:MAX_ROWS]
    x0, y0, cell, gap = 150, 50, 19, 3
    css = ("@keyframes pop{from{opacity:0;transform:scale(.3)}to{opacity:1;transform:none}}"
           ".c{transform-box:fill-box;transform-origin:center;animation:pop .35s ease-out both}"
           "@keyframes sw{from{opacity:.9}to{opacity:.25}}.now{animation:sw 1.2s ease-in-out infinite alternate}")
    b = ['<text x="24" y="30" class="v b">where the work went</text>',
         f'<text x="816" y="30" class="s d" text-anchor="end">last {days} days · one row per repo · bigger = more commits</text>']
    if not rows:
        b.append(f'<text x="24" y="66" class="s d">no public commits in the last {days} days</text>')
        return _svg(LANES_W, 90, "".join(b), css)
    for r, repo in enumerate(rows):
        y = y0 + r * (cell + gap)
        counts = per_day(repo["commits"])
        b.append(f'<text x="136" y="{y + 14}" class="s li" text-anchor="end">{esc(fit(repo["repo"], 126, 12.5))}</text>')
        for k, d in enumerate(dates):
            x = x0 + k * (cell + gap)
            v = counts.get(d, 0)
            if not v:
                b.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{EMPTY}"/>')
                continue
            s = min(cell, 8 + 11 * min(v, 9) / 9)
            op = 0.45 + 0.55 * min(v, 9) / 9
            b.append(f'<rect class="c" style="animation-delay:{0.03 * k:.2f}s" x="{x + (cell - s) / 2:.1f}" '
                     f'y="{y + (cell - s) / 2:.1f}" width="{s:.1f}" height="{s:.1f}" rx="3" fill="{V}" opacity="{op:.2f}">'
                     f'<title>{esc(repo["repo"])}, {d:%d %b}: {v} commit{"s" if v != 1 else ""}</title></rect>')
    yb = y0 + len(rows) * (cell + gap) + 6
    for k, d in enumerate(dates):
        last = k == days - 1
        if last or (d.day in (5, 15, 25) and k < days - 4):
            x = x0 + k * (cell + gap) + cell / 2
            b.append(f'<text x="{x:.0f}" y="{yb + 12}" class="xs {"a" if last else "d"}" text-anchor="middle">'
                     f'{"today" if last else f"{d:%d %b}"}</text>')
    xn = x0 + (days - 1) * (cell + gap)
    b.append(f'<rect class="now" x="{xn - 2}" y="{y0 - 3}" width="{cell + 4}" height="{len(rows) * (cell + gap) + 2}" rx="4" '
             f'fill="none" stroke="{A}"/>')
    return _svg(LANES_W, yb + 26, "".join(b), css)


# Language bar: every repo counts once, split by its own languages ---------------------------------------
def language_mix(repos, min_pct=2):
    """[(language, percent)] where each repo weighs the same, then languages under min_pct as 'other'."""
    weights = {}
    counted = [r for r in repos if sum(r["languages"].values())]
    for r in counted:
        total = sum(r["languages"].values())
        for lang, v in r["languages"].items():
            weights[lang] = weights.get(lang, 0) + v / total / len(counted)
    ranked = sorted(weights.items(), key=lambda kv: -kv[1])
    out = [(k, 100 * w) for k, w in ranked if 100 * w >= min_pct]
    rest = 100 - sum(p for _, p in out)
    if rest > 0.5:
        out.append(("other", rest))
    return out


SHOWN = ["Go", "Python", "TypeScript", "SQL"]  # the only rows in "what it is written in", my choice
SAME = {"PLpgSQL": "SQL", "PLSQL": "SQL", "TSQL": "SQL"}  # GitHub's names for SQL dialects


def shown_languages(repos):
    """[(language, percent)] for SHOWN only, biggest first, each repo weighing the same (as in language_mix).
    The percent is of all code, so the rows need not add up to 100."""
    weights = dict.fromkeys(SHOWN, 0.0)
    counted = [r for r in repos if sum(r["languages"].values())]
    for r in counted:
        total = sum(r["languages"].values())
        for lang, v in r["languages"].items():
            lang = SAME.get(lang, lang)
            if lang in weights:
                weights[lang] += v / total / len(counted)
    return sorted(((k, 100 * w) for k, w in weights.items()), key=lambda kv: -kv[1])


def pct_text(p):
    return f"{p:.0f}%" if p >= 1 or not p else "<1%"


def main_language_counts(repos):
    counts = {}
    for r in repos:
        if r["languages"]:
            top = max(r["languages"].items(), key=lambda kv: kv[1])[0]
            counts.setdefault(top, []).append(r["repo"])
    return sorted(counts.items(), key=lambda kv: (-len(kv[1]), kv[0]))


def languages(repos):
    """One row per language: its name, its own bar (the biggest share fills the width) and its %."""
    mix = shown_languages(repos)
    css = (".bar{transform-box:fill-box;transform-origin:left;animation:gr 1.2s cubic-bezier(.3,.7,.3,1) both}"
           "@keyframes gr{from{transform:scaleX(0)}to{transform:scaleX(1)}}")
    b = ['<text x="24" y="30" class="v b">what it is written in</text>',
         f'<text x="816" y="30" class="s d" text-anchor="end">{len(repos)} public repos · each repo counts once</text>']
    for k, (lang, pct) in enumerate(mix):
        y, w = 52 + k * 20, 580 * pct / (mix[0][1] or 1)
        b.append(f'<text x="130" y="{y + 10}" class="s" text-anchor="end">{esc(fit(lang, 106, 12.5))}</text>'
                 f'<rect class="bar" style="animation-delay:{0.2 + 0.1 * k:.1f}s" x="142" y="{y}" width="{max(w, 2):.1f}" '
                 f'height="12" rx="2" fill="{V if k == 0 else LI}" opacity="{1 if k == 0 else .75}">'
                 f'<title>{esc(lang)} {esc(pct_text(pct))}</title></rect>'
                 f'<text x="{150 + max(w, 2):.1f}" y="{y + 10}" class="s d">{esc(pct_text(pct))}</text>')
    foot = 52 + len(mix) * 20 + 18
    by_repo = " · ".join(f'<tspan class="li">{esc(l)}</tspan> {len(n)} ({esc(", ".join(n))})' for l, n in main_language_counts(repos))
    b.append(f'<text x="24" y="{foot}" class="xs d">main language: {by_repo}</text>')
    return _svg(840, foot + 20, "".join(b), css)


# Year skyline: the profile's contribution graph for the last year, as a small city ------------------------
SKY_W = 840
SKY_TOP = ["#1a1527", "#4a3a7a", "#6b55b8", "#8b6fe0", "#c4b5fd"]
SKY_FRONT = ["#15111f", "#352a5a", "#4f3f8c", "#6a53b4", "#9a86d8"]
SKY_SIDE = ["#110d19", "#281f45", "#3b2f6a", "#4f3f8c", "#7a68b8"]
STEP, DEPTH, CELL, CELL_D, TALL = 12, 5, 10, 4, 56  # week step, row step, cell width, cell depth, tallest bar


def level(v):
    """GitHub's five shades: none, 1-3, 4-7, 8-12, 13+."""
    return 0 if not v else 1 if v < 4 else 2 if v < 8 else 3 if v < 13 else 4


def current_run(days):
    """Active days in a row up to today. Today still empty (the day may have only just begun) does not break it:
    then the run is counted up to yesterday."""
    vals = [v for _, v in days]
    if vals and not vals[-1]:
        vals.pop()
    n = 0
    for v in reversed(vals):
        if not v:
            break
        n += 1
    return n


def skyline(cal):
    """`cal` = {date: contributions} as GitHub's graph has it (weeks run Sunday to Saturday, the last day is today).
    Weeks run left to right, Sunday is the back row; bar height grows with the square root of the count.
    Under each month's name its total; above today's column the current run of active days, from 2 days on."""
    days = sorted((dt.date.fromisoformat(k), v) for k, v in cal.items())
    if not days:
        raise ValueError("empty contribution calendar")
    first = days[0][0] - dt.timedelta(days=(days[0][0].weekday() + 1) % 7)  # the Sunday that starts week 0
    today = days[-1][0]
    total = sum(v for _, v in days)
    active = sum(1 for _, v in days if v)
    top = max(v for _, v in days)
    weeks = (today - first).days // 7 + 1
    span = (weeks - 1) * STEP + 6 * DEPTH + CELL + CELL_D
    ox, oy = round((SKY_W - span) / 2), 166
    css = ("@keyframes rise{from{transform:scaleY(0)}to{transform:none}}"
           ".r{transform-box:fill-box;transform-origin:50% 100%;animation:rise .8s cubic-bezier(.3,.7,.3,1) both}"
           f"@keyframes now{{0%,100%{{fill:{A}}}50%{{fill:#7a5a10}}}}.now{{animation:now 1.6s ease-in-out 2s infinite}}"
           "@keyframes in{from{opacity:0}to{opacity:1}}.lab{animation:in .6s 2s both}")
    b = ['<text x="24" y="30" class="v b">a year on GitHub</text>',
         f'<text x="816" y="30" class="s d" text-anchor="end">{total} contribution{"s" if total != 1 else ""} in the last year'
         f' · {active} active day{"s" if active != 1 else ""} · today in amber</text>']
    cells, tops = [], []  # tops: (left x, right x, top y) of every bar, to keep the run label clear of them
    for d, v in days:
        wk, row = (d - first).days // 7, (d.weekday() + 1) % 7  # row 0 = Sunday
        cells.append((6 - row, wk, d, v))  # depth 0 = Saturday, the front row
    for z, wk, d, v in sorted(cells, key=lambda c: (-c[0], c[1])):  # back rows first, then left to right
        x, y = ox + wk * STEP + z * DEPTH, oy - z * DEPTH
        h = 4 + TALL * (v / top) ** 0.5 if v else 0
        tops.append((x, x + CELL + CELL_D, y - CELL_D - h))
        lv = level(v)
        now = ' class="now"' if d == today else ""
        face = (f'{x},{y - h:.1f} {x + CELL},{y - h:.1f} {x + CELL + CELL_D},{y - CELL_D - h:.1f} '
                f'{x + CELL_D},{y - CELL_D - h:.1f}')
        tip = f'<title>{d:%d %b %Y}: {v} contribution{"s" if v != 1 else ""}</title>'
        if not h:
            b.append(f'<polygon points="{face}" fill="{SKY_TOP[0]}"{now}>{tip}</polygon>')
            continue
        b.append(f'<g class="r" style="animation-delay:{0.2 + wk * 0.025:.3f}s">{tip}'
                 f'<polygon points="{x},{y - h:.1f} {x + CELL},{y - h:.1f} {x + CELL},{y} {x},{y}" fill="{SKY_FRONT[lv]}"/>'
                 f'<polygon points="{x + CELL},{y - h:.1f} {x + CELL + CELL_D},{y - CELL_D - h:.1f} '
                 f'{x + CELL + CELL_D},{y - CELL_D} {x + CELL},{y}" fill="{SKY_SIDE[lv]}"/>'
                 f'<polygon points="{face}" fill="{SKY_TOP[lv]}"{now}/></g>')
    if not total:
        b.append(f'<text x="{SKY_W / 2}" y="{oy - 50}" class="s d" text-anchor="middle">no contributions in the last year</text>')
    month_total = {}
    for d, v in days:
        month_total[d.year, d.month] = month_total.get((d.year, d.month), 0) + v
    for d, _ in days:
        if d.day == 1:
            x, n = ox + (d - first).days // 7 * STEP, month_total[d.year, d.month]
            b.append(f'<text x="{x}" y="{oy + 18}" class="xs d">{d:%b}</text>'
                     f'<text x="{x}" y="{oy + 33}" class="xs {"li" if n else "f"}">{n if n else "·"}</text>')
    run = current_run(days)
    if run >= 2:
        text = f"{run} days in a row"
        right = ox + (today - first).days // 7 * STEP + CELL + CELL_D
        left = right - len(text) * 11.5 * CW
        under = min([t for l, r, t in tops if r > left and l < right], default=oy)
        b.append(f'<text class="lab xs a" x="{right}" y="{max(50, under - 8):.0f}" text-anchor="end">{esc(text)}</text>')
    return _svg(SKY_W, oy + 48, "".join(b), css)
