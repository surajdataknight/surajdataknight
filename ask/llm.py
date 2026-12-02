"""A minimal client for any OpenAI-compatible chat API (Groq by default)."""
import json
import os
import time
import urllib.error
import urllib.request

BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.groq.com/openai/v1")
MODEL = os.environ.get("LLM_MODEL", "openai/gpt-oss-120b")


class LLMError(Exception):
    pass


def chat(messages, max_tokens=700, retries=2):
    key = os.environ.get("LLM_API_KEY")
    if not key:
        raise LLMError("LLM_API_KEY is not set")
    body = json.dumps({"model": MODEL, "messages": messages, "temperature": 0,
                       "max_tokens": max_tokens, "response_format": {"type": "json_object"}}).encode()
    for attempt in range(retries + 1):
        req = urllib.request.Request(f"{BASE_URL}/chat/completions", data=body, headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "profile-ask"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(min(float(e.headers.get("Retry-After") or 2 ** attempt), 20))
                continue
            try:
                msg = json.loads(e.read()).get("error", {}).get("code") or ""
            except (ValueError, AttributeError):
                msg = ""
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
