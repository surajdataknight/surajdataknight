"""Split Markdown into small chunks that keep their heading path and line number."""
import re

MAX_WORDS = 110
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def _blocks(lines, start):
    """Group a section's lines into blocks: paragraphs, lists, tables, code fences."""
    blocks, cur, cur_start, in_code = [], [], None, False
    for i, line in enumerate(lines):
        n = start + i
        if line.strip().startswith("```"):
            if not in_code and cur:
                blocks.append((cur_start, cur)); cur = []
            if not cur:
                cur_start = n
            cur.append(line)
            in_code = not in_code
            if not in_code:
                blocks.append((cur_start, cur)); cur = []
            continue
        if in_code:
            cur.append(line); continue
        if not line.strip():
            if cur:
                blocks.append((cur_start, cur)); cur = []
            continue
        if not cur:
            cur_start = n
        cur.append(line)
    if cur:
        blocks.append((cur_start, cur))
    return blocks


def _split_big(start, lines):
    """Split a block that is too long by lines; table pieces keep the header row."""
    is_table = lines[0].lstrip().startswith("|")
    head = lines[:2] if is_table and len(lines) > 2 else []
    body = lines[len(head):]
    out, cur, cur_start, words = [], [], None, 0
    for i, line in enumerate(body):
        w = len(line.split())
        if cur and words + w > MAX_WORDS:
            out.append((cur_start, head + cur)); cur, words = [], 0
        if not cur:
            cur_start = start + len(head) + i
        cur.append(line); words += w
    if cur:
        out.append((cur_start, head + cur))
    return out


def chunk(doc):
    lines = doc["text"].splitlines()
    sections, path, sec_start, sec_lines, in_code = [], [], 1, [], False
    for i, line in enumerate(lines, 1):
        if line.strip().startswith("```"):
            in_code = not in_code
        m = None if in_code else HEADING.match(line)
        if m:
            sections.append((list(path), sec_start, sec_lines))
            level, title = len(m.group(1)), m.group(2)
            path = path[:level - 1] + [title]
            sec_start, sec_lines = i + 1, []
        else:
            sec_lines.append(line)
    sections.append((list(path), sec_start, sec_lines))

    chunks = []
    for heads, start, sec in sections:
        pieces = []
        for b_start, b_lines in _blocks(sec, start):
            if len(" ".join(b_lines).split()) > MAX_WORDS:
                pieces.extend(_split_big(b_start, b_lines))
            else:
                pieces.append((b_start, b_lines))
        cur, cur_start, words = [], None, 0
        for p_start, p_lines in pieces:
            w = len(" ".join(p_lines).split())
            if cur and words + w > MAX_WORDS:
                chunks.append(_make(doc, heads, cur_start, cur)); cur, words = [], 0
            if not cur:
                cur_start = p_start
            cur.extend(p_lines + [""]); words += w
        if cur:
            chunks.append(_make(doc, heads, cur_start, cur))
    return chunks


def _make(doc, heads, line, lines):
    return {"repo": doc["repo"], "path": doc["path"], "commit": doc["commit"], "line": line,
            "heading": " > ".join(heads), "text": "\n".join(lines).strip()}
