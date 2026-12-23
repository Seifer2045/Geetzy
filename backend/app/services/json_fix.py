"""Claude repairs a pasted video design ("Fix with AI" in the admin). It does NOT design anything.

The admin pastes JSON (from Shotstack Studio, or edited by hand) and our checker lists what is wrong. Claude gets the JSON and
that list and returns the same design with only those problems fixed, plus the conversion of a raw Studio export (merge fields,
sample photos) into our placeholders. Every answer is checked again by the same validator before the admin sees it, and nothing is saved until the admin
presses Save.

Cost rules: no call when the JSON is already valid · at most 2 Claude calls per click · input size cap · a daily cap for all admins
· every call is logged in `ai_requests` · on any failure the admin's own JSON is left untouched.
"""
import json
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from ..config import get_settings
from ..db import db
from ..providers import claude
from ..video import shotstack_template as st
from ..video.shotstack import EFFECTS, TRANSITIONS

log = logging.getLogger("geetzy.json_fix")

MAX_INPUT_CHARS = 200_000  # pasted text incl. indents; the design itself must still fit st.MAX_BYTES
MAX_ATTEMPTS = 2
MAX_CLIP_DRIFT = 3  # a fix may not add or drop more clips than this: it repairs, it does not redesign
PROVIDER = "anthropic"  # ai_requests.provider (cost dashboard + daily cap)

SYSTEM = f"""You repair Shotstack video templates so they pass a strict checker. You do NOT redesign. Reply with ONE JSON object only (the full
corrected template), no prose, no code fences.

CHANGE AS LITTLE AS POSSIBLE. Keep every clip, text, colour, font, size, position, timing, effect and transition the designer chose. Only fix what
the problem list says and what the rules below require. Never invent web links. Never add or remove clips unless a rule forces it.

THE FORMAT (Shotstack Edit API JSON, 1080 x 1920 vertical):
- Top level fields allowed: "timeline", "output", "merge". Remove everything else (for example "callback", "id", "owner"). "merge" must be an empty
  list or left out. If "output" has a size it must be {{"width": 1080, "height": 1920}}.
- "timeline" fields allowed: "background" (a colour like #1A0B2E), "fonts" (list of {{"src": "https://….ttf"}}), "tracks", "soundtrack", "cache".
- "tracks": 1 to {st.MAX_TRACKS} tracks, each {{"clips": [...]}} with at least one clip. The FIRST track is drawn on top. At most {st.MAX_CLIPS} clips in total.
- Clip fields allowed: {", ".join(sorted(st.CLIP_KEYS))}. Every clip needs a NUMBER "start" (seconds) and a NUMBER "length" (seconds) or "end".
- "effect" must be one of {sorted(EFFECTS)}. "transition" is {{"in": …, "out": …}} with values from {sorted(TRANSITIONS)}.
  Replace an unknown one with the closest one (for example "zoomin" -> "zoom", "slide" -> "slideLeft", "kenBurns" -> "zoomInSlow").
- Asset types allowed: {", ".join(sorted(st.ASSET_TYPES))}. Remove others (caption, text-to-image, image-to-video …).
- NO Shotstack merge fields like {{{{ NAME }}}} or {{{{ IMAGE_1 }}}}: replace them with our placeholders below.

PLACEHOLDERS (written exactly like this, with double curly braces):
- User photos: an image asset whose "src" is exactly {{{{photo_1}}}}, {{{{photo_2}}}} ... (max {st.MAX_PHOTO_NUMBER}). Replace every hard-coded sample photo of a person
  (and every merge field for a photo) with the next photo placeholder, in order of appearance. {{{{photo_1}}}} MUST be used. A photo in a box has the clip's
  "width" and "height" in pixels and "fit": "cover" (that is the frame the photo is cut to). A boxed photo gets no zoom effect (it would grow the box).
- Texts (in "text" of text/title assets, or in html): {{{{name}}}} = who the gift is for, {{{{sender}}}} = who sends it, {{{{fun_fact}}}}, {{{{occasion}}}}. Replace a
  hard-coded person name by {{{{name}}}} (for example "Happy Birthday Priya" -> "Happy Birthday {{{{name}}}}") and "From Rahul" -> "From {{{{sender}}}}".
  text-to-speech assets may use only {{{{name}}}} or {{{{sender}}}}.
- Date (texts only; a birthday, anniversary or special day): {{{{birth_day}}}} = "1", {{{{birth_month}}}} = "December",
  {{{{birth_date}}}} = "1 December", {{{{date_year}}}} = "2021". Replace a hard-coded calendar date with them, keeping the same font,
  size and position. Using any of them makes the app ask the user for their date ({{{{date_year}}}}: also the year).
- Song: an audio asset (or the soundtrack) whose "src" is exactly {{{{audio}}}}. It is added automatically if missing, so you may leave it out.
- Background picture: an image asset whose "src" is exactly {{{{background}}}} (optional).
- Static decoration images, videos and lumas may keep an https:// link they already have. Never use http:// and never invent a link.
- Text is at most {st.MAX_TEXT} characters; html at most 6000 characters, no <script>, no url(…) and no @import.

Return the full corrected JSON object."""


@dataclass
class FixResult:
    movie: dict | None = None        # the corrected design (None = nothing usable to show)
    errors: list[str] = field(default_factory=list)  # problems that are STILL there after the fix
    changed: bool = False
    note: str = ""
    used_ai: bool = False


def _validate(movie: Any, photos_min: int, photos_max: int) -> list[str]:
    return st.validate(movie, photos_min=photos_min, photos_max=photos_max)


def _strings(node: Any):
    if isinstance(node, dict):
        for v in node.values():
            yield from _strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v)
    elif isinstance(node, str):
        yield node


def _extra_checks(candidate: dict, original: Any) -> list[str]:
    """Rules for a REPAIR: it must not redesign or smuggle in insecure links."""
    errs: list[str] = []
    if any(s.strip().lower().startswith("http://") for s in _strings(candidate)):
        errs.append("The fixed design contains an http:// link; only https:// is allowed.")
    if st.is_shotstack(original) and st.is_shotstack(candidate):
        before, after = len(st._clips(original)), len(st._clips(candidate))
        if abs(before - after) > MAX_CLIP_DRIFT:
            errs.append(f"The fix changed the number of clips from {before} to {after}; it must only repair, not redesign.")
    return errs


def _parse(text: str) -> Any:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    return json.loads(cleaned)


def _calls_today() -> int:
    since = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    return db().table("ai_requests").select("id", count="exact", head=True).eq("kind", "movie").eq("provider", PROVIDER) \
        .gte("created_at", since).execute().count or 0


def _log_ai(model: str, ok: bool, started: float, error: str | None) -> None:
    db().table("ai_requests").insert({
        "user_id": None, "gift_id": None, "kind": "movie", "model": model, "est_cost_usd": claude.EST_COST_USD if ok else 0,
        "provider": PROVIDER, "ok": ok, "latency_ms": int((time.monotonic() - started) * 1000), "error": error[:300] if error else None,
    }).execute()


def fix(raw: Any, *, photos_min: int = 1, photos_max: int = 5) -> FixResult:
    """Returns the repaired design. Raises claude.ClaudeError / RuntimeError with a plain-English message when Claude cannot be used."""
    s = get_settings()
    text = raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False)
    if len(text) > MAX_INPUT_CHARS:
        raise RuntimeError(f"The JSON is too big to fix with AI (max {MAX_INPUT_CHARS // 1000} KB).")
    if not text.strip():
        raise RuntimeError("Paste the JSON first.")

    original: Any
    try:
        original = _parse(text)
        errors = _validate(original, photos_min, photos_max)
    except (ValueError, json.JSONDecodeError) as e:
        original, errors = None, [f"The text is not valid JSON ({e}). Fix the commas, quotes and brackets."]

    if not errors:
        return FixResult(movie=original, errors=[], changed=False, note="The JSON is already valid. Nothing to fix.")
    if isinstance(original, dict) and not st.is_shotstack(original) and isinstance(original.get("scenes"), list):
        raise RuntimeError("This looks like an old JSON2Video design (with 'scenes'). Geetzy now uses Shotstack: start from a starter template.")
    if not s.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set on the backend, so Fix with AI is off.")
    if _calls_today() + 1 > s.ai_fix_calls_per_day:
        raise RuntimeError("The daily Fix with AI limit is reached. Try again tomorrow or fix the JSON by hand.")

    before = len(errors)
    messages = [{"role": "user", "content": f"The Shotstack template JSON to repair:\n{text}\n\nProblems found by our checker:\n- " + "\n- ".join(errors[:12])}]
    best: dict | None = None
    best_errors: list[str] = errors
    for attempt in range(1, MAX_ATTEMPTS + 1):
        started = time.monotonic()
        try:
            reply = claude.chat_json(SYSTEM, messages, speed=s.ai_speed)
            _log_ai(s.ai_model, True, started, None)
        except Exception as e:
            _log_ai(s.ai_model, False, started, str(e))
            raise
        try:
            candidate = _parse(reply)
            if not isinstance(candidate, dict):
                raise ValueError("the reply is not a JSON object")
            cand_errors = _validate(candidate, photos_min, photos_max) + _extra_checks(candidate, original)
        except (ValueError, json.JSONDecodeError) as e:
            candidate, cand_errors = None, [f"The reply was not valid JSON ({e})."]
        if candidate is not None and (best is None or len(cand_errors) < len(best_errors)):
            best, best_errors = candidate, cand_errors
        if candidate is not None and not cand_errors:
            break
        messages += [
            {"role": "assistant", "content": reply},
            {"role": "user", "content": "Still rejected. Fix these problems and return the full corrected JSON only:\n- " + "\n- ".join(cand_errors[:12])},
        ]

    if best is None:
        return FixResult(movie=None, errors=errors, changed=False, used_ai=True,
                         note="Claude could not repair this JSON. Your own text is unchanged.")
    after = len(best_errors)
    note = (f"Fixed with AI: {before} problem(s) before, {after} left." if after else f"Fixed with AI: all {before} problem(s) are gone.")
    return FixResult(movie=best, errors=best_errors, changed=best != original, note=note, used_ai=True)
