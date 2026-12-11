"""
Tech4Good GenAI Division — Gemini Client Utility
Calls the Gemini generateContent API with pacing, retries and a fallback model.
Zero pip dependencies — runs purely on the Python standard library.

Settings (all optional, set in your terminal before running):
  GEMINI_API_KEY            your key from aistudio.google.com (required for live calls)
  GEMINI_MODEL              model to use first            (default: gemini-3.5-flash-lite)
  GEMINI_FALLBACK_MODELS    comma-separated backups used when the first model is
                            overloaded, rate-limited or unavailable (default: gemini-3.8-flash)
  GEMINI_REQUEST_INTERVAL   seconds between calls         (default: 13, fits 5 requests/minute)
  GEMINI_CACHE              set to 0 to turn the response cache off (default: on)
  GEMINI_CACHE_DIR          where cached responses are stored (default: .gemini_cache/ in the repo)

Response cache (saves your free quota):
  Every successful answer is saved, keyed by the exact model + prompt. If you run the same
  prompt again, the saved answer is returned instantly and no API call is made. Change a
  prompt and only the calls whose text changed go to the API; everything else is reused.
  To force fresh answers: `export GEMINI_CACHE=0`, or delete the .gemini_cache folder.

What it handles for you:
  - 503 "model is experiencing high demand" (and 500/502/504): waits and retries, then
    switches to the fallback model instead of failing the question.
  - 429 rate limits: waits (using Google's suggested delay when given), then retries.
  - Spacing calls out so free-tier keys don't hit the per-minute limit.
"""

import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "").strip() or "gemini-3.5-flash-lite"
FALLBACK_MODELS = [m.strip() for m in os.environ.get("GEMINI_FALLBACK_MODELS", "gemini-3.8-flash").split(",") if m.strip()]
RATE_LIMIT_DELAY = float(os.environ.get("GEMINI_REQUEST_INTERVAL", "13"))
REQUEST_TIMEOUT = 60      # seconds per request (cold starts / campus networks)
RETRYABLE = {429, 500, 502, 503, 504}
MAX_WAIT = 60             # never wait longer than this between retries

_CACHE_ON = os.environ.get("GEMINI_CACHE", "1").strip() != "0"
_CACHE_DIR = os.environ.get("GEMINI_CACHE_DIR", "").strip() or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".gemini_cache")
_cache_stats = {"hits": 0, "calls": 0}
_last_call = [0.0]
_warned_mock = [False]


class GeminiError(RuntimeError):
    """A Gemini call that failed for a reason retrying won't fix (bad key, bad request...)."""


def _cache_path(model: str, prompt: str, system_instruction: Optional[str], response_json: bool) -> str:
    key = json.dumps([model, system_instruction or "", prompt, response_json], ensure_ascii=False)
    return os.path.join(_CACHE_DIR, hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".json")


def _cache_get(path: str) -> Optional[str]:
    if not _CACHE_ON or not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)["response"]
    except (OSError, ValueError, KeyError):
        return None  # a damaged cache file just means "not cached"


def _cache_put(path: str, model_used: str, response: str) -> None:
    if not _CACHE_ON or not response:
        return
    try:
        os.makedirs(_CACHE_DIR, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"model": model_used, "response": response, "saved_at": time.time()}, f)
    except OSError:
        pass  # caching is a convenience; never fail a run because of it


def cache_summary() -> str:
    """One line for the end of a run, e.g. 'cache: 4 reused, 1 new API call'."""
    return f"cache: {_cache_stats['hits']} reused, {_cache_stats['calls']} new API call(s)"


def _pace(delay: float) -> None:
    """Wait only as long as needed since the previous call, not a fixed delay every time."""
    gap = delay - (time.monotonic() - _last_call[0])
    if gap > 0:
        time.sleep(gap)
    _last_call[0] = time.monotonic()


def _suggested_wait(err_body: str, attempt: int) -> float:
    """Google's 429 replies often include 'retryDelay': '23s'. Use it; otherwise back off."""
    try:
        for detail in json.loads(err_body).get("error", {}).get("details", []):
            delay = detail.get("retryDelay")
            if delay:
                return min(MAX_WAIT, float(str(delay).rstrip("s")) + 1)
    except (ValueError, AttributeError):
        pass
    return min(MAX_WAIT, 5 * (2 ** attempt))  # 5, 10, 20, 40, 60...


def _call_generate_content_api(prompt: str, model: str, api_key: str,
                               system_instruction: Optional[str], response_json: bool) -> str:
    clean_model = model if model.startswith("models/") else f"models/{model}"
    url = f"https://generativelanguage.googleapis.com/v1beta/{clean_model}:generateContent"

    payload: Dict[str, Any] = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    if system_instruction:
        payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
    if response_json:
        payload["generationConfig"] = {"responseMimeType": "application/json"}
    # No temperature: it's deprecated on current Gemini models.

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        # The key goes in a header, not the URL, so it never shows up in error messages or logs.
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    candidates = body.get("candidates") or []
    if not candidates:
        reason = body.get("promptFeedback", {}).get("blockReason", "no candidates returned")
        raise GeminiError(f"Gemini returned no answer ({reason}).")
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts if isinstance(p, dict) and "text" in p)


def call_gemini(
    prompt: str,
    system_instruction: Optional[str] = None,
    response_json: bool = False,
    model: str = DEFAULT_MODEL,
    max_retries: int = 4,
    delay: float = RATE_LIMIT_DELAY,
    mock_response: Optional[str] = None,
) -> str:
    """
    Calls Gemini and returns the response text.

    Tries `model` first. If it keeps failing with overload (503) or rate-limit (429) errors,
    or doesn't exist for your key (404), it moves on to each model in GEMINI_FALLBACK_MODELS.
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if mock_response is not None:
        return mock_response
    if not api_key:
        if not _warned_mock[0]:
            print("[gemini_client] GEMINI_API_KEY is not set: returning a SIMULATED answer, "
                  "not a real model call. Scores from this run are not meaningful.", file=sys.stderr)
            _warned_mock[0] = True
        return ('{"final_answer": "Simulated Answer", "supporting_evidence": [], '
                '"reasoning_chain": "Mock mode active (set GEMINI_API_KEY to call the live model)", '
                '"confidence": 0.5}')

    cache_file = _cache_path(model, prompt, system_instruction, response_json)
    cached = _cache_get(cache_file)
    if cached is not None:
        _cache_stats["hits"] += 1
        return cached

    models: List[str] = [model] + [m for m in FALLBACK_MODELS if m != model]
    problems = []
    for current in models:
        for attempt in range(max_retries):
            _pace(delay)
            try:
                answer = _call_generate_content_api(prompt, current, api_key, system_instruction, response_json)
                _cache_stats["calls"] += 1
                _cache_put(cache_file, current, answer)
                return answer
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", errors="replace") if e.fp else ""
                if e.code in RETRYABLE:
                    if attempt == max_retries - 1:
                        problems.append(f"{current}: HTTP {e.code} after {max_retries} tries")
                        break  # give up on this model, try the next one
                    wait = _suggested_wait(body, attempt)
                    label = "rate limit" if e.code == 429 else "model busy / server error"
                    print(f"[gemini_client] {current}: HTTP {e.code} ({label}); "
                          f"retrying in {wait:.0f}s (try {attempt + 2}/{max_retries})")
                    time.sleep(wait)
                elif e.code == 404:
                    problems.append(f"{current}: not found for this key (404)")
                    break  # try the next model
                elif e.code in (401, 403):
                    raise GeminiError(f"Gemini rejected the API key (HTTP {e.code}). Create a new key at "
                                      "aistudio.google.com and export it again.") from None
                else:
                    raise GeminiError(f"Gemini HTTP {e.code}: {body[:500]}") from None
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == max_retries - 1:
                    problems.append(f"{current}: network error ({e})")
                    break
                wait = 4 * (attempt + 1)
                print(f"[gemini_client] {current}: network problem ({e}); retrying in {wait}s")
                time.sleep(wait)
        if current != models[-1]:
            print(f"[gemini_client] switching from {current} to {models[models.index(current) + 1]}")

    raise GeminiError("Gemini call failed on every model tried:\n  - " + "\n  - ".join(problems) +
                      "\nGoogle may be overloaded right now: wait a few minutes and run again, or set "
                      "GEMINI_MODEL to a different model.")
