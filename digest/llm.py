"""A minimal client for any OpenAI-compatible chat API (Groq by default)."""
import json
import os
import re
import time
import urllib.error
import urllib.request

BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.groq.com/openai/v1")
MODEL = os.environ.get("LLM_MODEL", "openai/gpt-oss-120b")


class LLMError(Exception):
    pass


MAX_WAIT = 65  # a per-minute limit clears within this; a longer wait means the daily quota is spent
# The model thinks before it answers. Its thinking alone has passed 3,000 tokens, leaving no room for the
# answer; the budget is only spent if used.
MAX_TOKENS = 6000
CUT_OFF = "reply cut off: the model used its whole token budget"


def _wait(headers, attempt):
    """Seconds to wait after a 429 or 5xx: what the server says (may be long), else a growing pause."""
    for name in ("Retry-After", "x-ratelimit-reset-tokens"):
        v = headers.get(name) if headers else None
        if v:
            secs = 0.0
            for num, unit in re.findall(r"([\d.]+)(ms|h|m|s)?", v):
                secs += float(num) * {"ms": .001, "h": 3600, "m": 60}.get(unit, 1)
            if secs > 0:
                return secs + 1
    return min(10 * 2 ** attempt, MAX_WAIT)


def chat(messages, max_tokens=MAX_TOKENS, retries=5, reasoning_effort=None):
    """reasoning_effort (low, medium, high) sets how long the model thinks; unset, the server default (medium)."""
    key = os.environ.get("LLM_API_KEY")
    if not key:
        raise LLMError("LLM_API_KEY is not set")
    payload = {"model": MODEL, "messages": messages, "temperature": 0,
               "max_tokens": max_tokens, "response_format": {"type": "json_object"}}
    if reasoning_effort:
        payload["reasoning_effort"] = reasoning_effort
    for attempt in range(retries + 1):
        req = urllib.request.Request(f"{BASE_URL}/chat/completions", data=json.dumps(payload).encode(), headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "profile-digest"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                choice = json.loads(r.read())["choices"][0]
            if choice.get("finish_reason") == "length":
                raise LLMError(CUT_OFF)
            return choice["message"]["content"]
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("error", {}).get("code") or ""
            except (ValueError, AttributeError):
                msg = ""
            # json_validate_failed: the server's JSON check rejected the reply. Ask again without
            # the check; parse_json then pulls the JSON object out of the plain reply.
            if msg == "json_validate_failed" and attempt < retries:
                payload.pop("response_format", None)
                continue
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                wait = _wait(e.headers, attempt)
                if wait > MAX_WAIT:
                    raise LLMError(f"HTTP {e.code} {msg}: quota resets in {wait / 60:.0f} min".strip()) from None
                time.sleep(wait)
                continue
            raise LLMError(f"HTTP {e.code} {msg}".strip()) from None
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as e:
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise LLMError(type(e).__name__) from None
    raise LLMError("no response")


def parse_json(text):
    """Parse a JSON object, tolerating text around it."""
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        pass
    if isinstance(text, str) and "{" in text and "}" in text:
        try:
            return json.loads(text[text.index("{"): text.rindex("}") + 1])
        except ValueError:
            pass
    raise LLMError("reply was not JSON")
