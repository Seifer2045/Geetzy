"""Anthropic Claude: one call that returns JSON text. Admin only, never per gift: "Fix with AI" (repairs a pasted video design)
and the video analyzer (reads contact sheets of a reference video and writes a template; the user turn then has images).

Model: the cheapest Claude (`AI_MODEL`, default claude-haiku-5-5, $0.10 / $0.50 per million tokens). Thinking is adaptive (on
by default on this model); `effort` sets how hard it thinks. The system prompt + first turn are cached, so the analyzer's
second look (same pictures) costs a tenth for the repeated part. No temperature: this model refuses non-default sampling.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..config import get_settings

TIMEOUT_SEC = 150
# Thinking counts too; a full design is about 4-8k tokens of JSON. At effort "high" the analyzer's thinking alone used up the
# old 32k cap (2026-12-03: two runs cut off at ~150 s, so Haiku streams ~215 tokens/s). 48k still ends inside the 240 s
# design timeout, and the task budget below makes Claude pace its thinking so the JSON is written before the cap.
MAX_TOKENS = 48_000
BUDGET_SHARE = 0.75          # task budget = this share of max_tokens: room left for the reply if Claude overshoots
MIN_TASK_BUDGET = 20_000     # the API's minimum task budget
TASK_BUDGET_BETA = "task-budgets-2026-03-13"
EST_COST_USD = 0.005  # rough, shown on the admin cost dashboard only (Haiku: a fix is ~20k tokens in, ~8k out)


if TYPE_CHECKING:
    import anthropic


def _sdk():
    """The Anthropic SDK, imported on first use: it takes ~0.85 s to import (most of a cold start), and only the admin's
    Fix with AI and the analyzer need it, never the app's API calls."""
    import anthropic

    return anthropic


class ClaudeError(RuntimeError):
    pass


def image_block(jpeg_b64: str) -> dict[str, Any]:
    """A picture in a user turn (base64 JPEG)."""
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": jpeg_b64}}


def chat_json(system: str, messages: list[dict[str, Any]], *, max_tokens: int = MAX_TOKENS, model: str | None = None,
              effort: str | None = None, timeout: float = TIMEOUT_SEC) -> str:
    """Returns the assistant's text (the prompt asks for ONE JSON object). `messages` = user/assistant turns in Anthropic
    format; a user turn's content may be a list of {"type": "text"} / {"type": "image"} blocks. Ends with a user turn."""
    s = get_settings()
    if not s.anthropic_api_key:
        raise ClaudeError("ANTHROPIC_API_KEY is not set on the backend")
    anthropic = _sdk()
    client = anthropic.Anthropic(api_key=s.anthropic_api_key, timeout=timeout, max_retries=1)
    output_config: dict[str, Any] = {"effort": effort or s.ai_effort}
    budget = int(max_tokens * BUDGET_SHARE)
    if budget >= MIN_TASK_BUDGET:
        # max_tokens is a hard cut the model cannot see; a task budget is a countdown it CAN see, so it stops thinking in
        # time to write the whole JSON instead of being cut off mid-thought
        output_config["task_budget"] = {"type": "tokens", "total": budget}
    try:
        # streamed so a long design never hits an HTTP timeout; get_final_message() returns the whole reply
        with client.beta.messages.stream(
            model=model or s.ai_model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
            thinking={"type": "adaptive"},
            output_config=output_config,
            cache_control={"type": "ephemeral"},  # caches system + turns up to the last block (the review turn reuses them)
            betas=[TASK_BUDGET_BETA] if "task_budget" in output_config else [],
        ) as stream:
            msg = stream.get_final_message()
    except anthropic.AuthenticationError as e:
        raise ClaudeError("Claude rejected the API key (ANTHROPIC_API_KEY). Check or rotate it in the admin.") from e
    except anthropic.PermissionDeniedError as e:
        raise ClaudeError(f"This Anthropic key may not use {model or s.ai_model}: {e.message[:200]}") from e
    except anthropic.NotFoundError as e:
        raise ClaudeError(f"Unknown Claude model '{model or s.ai_model}' (AI_MODEL / AI_DESIGN_MODEL).") from e
    except anthropic.RateLimitError as e:
        raise ClaudeError("Claude is busy or the account hit its rate or spend limit. Try again in a minute.") from e
    except anthropic.BadRequestError as e:
        raise ClaudeError(f"Claude refused the request (400): {e.message[:300]}") from e
    except anthropic.APIStatusError as e:
        raise ClaudeError(f"Claude failed ({e.status_code}): {e.message[:300]}") from e
    except anthropic.APIConnectionError as e:  # includes timeouts
        raise ClaudeError(f"Could not reach Claude: {e}") from e

    if msg.stop_reason == "refusal":
        raise ClaudeError("Claude declined this request (safety filter). Try other directions or another video.")
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    if msg.stop_reason == "max_tokens" and not text.rstrip().endswith("}"):
        raise ClaudeError("Claude's reply was cut off (it thought too long). Press Retry, or set AI_DESIGN_EFFORT=low "
                          "on the backend if it keeps happening.")
    if not text:
        raise ClaudeError("Claude: empty reply")
    return text
