"""xAI Grok: one chat call that returns JSON. Admin only, never per gift: "Fix with AI" (repairs a pasted video design) and the
Video analyzer (reads contact sheets of a reference video and writes a template; message content may then include images).

POST https://api.x.ai/v1/chat/completions, header `Authorization: Bearer <XAI_API_KEY>`, OpenAI-style body.
"""
from typing import Any

import httpx

from ..config import get_settings

API = "https://api.x.ai/v1/chat/completions"
TIMEOUT_SEC = 150
MAX_TOKENS = 16_000  # a full design is about 4k tokens; leave room for a bigger one
EST_COST_USD = 0.03  # rough, shown on the admin cost dashboard only


class XaiError(RuntimeError):
    pass


def chat_json(system: str, messages: list[dict[str, Any]], *, temperature: float = 0.1, max_tokens: int = MAX_TOKENS,
              model: str | None = None, timeout: float = TIMEOUT_SEC) -> str:
    """Returns the assistant's text (JSON mode). `messages` = user/assistant turns after the system prompt; a turn's content may be
    a list of parts ({"type": "text"} / {"type": "image_url"}) for vision models."""
    s = get_settings()
    if not s.xai_api_key:
        raise XaiError("XAI_API_KEY is not set on the backend")
    try:
        res = httpx.post(
            API,
            headers={"Authorization": f"Bearer {s.xai_api_key}", "Content-Type": "application/json"},
            json={
                "model": model or s.xai_model,
                "messages": [{"role": "system", "content": system}, *messages],
                "temperature": temperature,
                "max_tokens": max_tokens,
                "response_format": {"type": "json_object"},
            },
            timeout=timeout,
        )
    except httpx.HTTPError as e:
        raise XaiError(f"Could not reach xAI: {e}") from e
    if res.status_code >= 400:
        raise XaiError(f"Grok failed ({res.status_code}): {res.text[:300]}")
    try:
        text = res.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError) as e:
        raise XaiError(f"Grok: unexpected reply: {res.text[:200]}") from e
    if not isinstance(text, str) or not text.strip():
        raise XaiError("Grok: empty reply")
    return text
