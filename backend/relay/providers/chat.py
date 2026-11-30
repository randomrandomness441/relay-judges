"""Sarvam chat: understands a parent's own wording and replies to open talk. Without a key, saved answers are used."""
import logging
import time

import httpx

from .. import config

log = logging.getLogger("relay.chat")
URL = "https://api.sarvam.ai/v1/chat/completions"
FAST = "sarvam-105b-conversations"  # labelling a question
BETTER = "sarvam-105b"  # replying to open talk
TIMEOUT = 6.0  # a parent is waiting on the line
RETRY_AFTER = (0.7, 1.5)

# One connection kept open, so each question skips the network handshake.
_http = httpx.Client(timeout=TIMEOUT)


def available() -> bool:
    return bool(config.env("SARVAM_API_KEY"))


def reply(messages: list[dict], max_tokens: int = 300, model: str = FAST, temperature: float = 0.2) -> str | None:
    """The model's text, or None on any failure so the caller can answer from saved facts."""
    if not available():
        return None
    try:
        for wait in (*RETRY_AFTER, None):
            res = _http.post(URL, headers={"api-subscription-key": config.env("SARVAM_API_KEY")},
                             json={"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": temperature,
                                   "reasoning_effort": None})  # reasoning off: it would add seconds
            if wait is None or res.status_code not in (429, 502, 503):
                break
            time.sleep(wait)  # too many requests at once: try again shortly
        res.raise_for_status()
        return (res.json()["choices"][0]["message"]["content"] or "").strip() or None
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
        status = getattr(getattr(error, "response", None), "status_code", "")
        log.warning("Sarvam chat failed (%s %s); a saved answer will be used", type(error).__name__, status)
        return None
