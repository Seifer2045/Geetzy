"""App language (English / हिन्दी) for texts the server writes for users.

- Per request: the app sends `Accept-Language: en|hi` on signed-in calls; `LanguageMiddleware` stores it for the
  request, and `tr("English", "हिन्दी")` picks one (error details, voucher labels, prize hints).
  The public catalogue (CDN-cached) is called without it and stays English.
- Outside a request (the video pipeline, pushes): pass the user's `profiles.app_language` explicitly, `tr(en, hi, lang=...)`.
"""
from contextvars import ContextVar
from typing import Literal

AppLanguage = Literal["en", "hi"]
LANGUAGES: tuple[str, ...] = ("en", "hi")

_current: ContextVar[str] = ContextVar("app_language", default="en")


def parse(header: str | None) -> AppLanguage:
    """'hi', 'hi-IN', 'hi,en;q=0.8' -> 'hi'; anything else -> 'en'."""
    first = (header or "").split(",")[0].strip().lower()
    return "hi" if first.startswith("hi") else "en"


def clean(value: object) -> AppLanguage:
    """A stored language value ('en' / 'hi'); unknown or empty -> 'en'."""
    return "hi" if value == "hi" else "en"


def current() -> AppLanguage:
    return clean(_current.get())


def tr(en: str, hi: str, *, lang: str | None = None) -> str:
    """The text for `lang` (default: the language of the current request)."""
    return hi if clean(lang if lang is not None else _current.get()) == "hi" else en


class LanguageMiddleware:
    """Pure ASGI middleware (runs in the request's own context, so sync endpoints in the threadpool see the value)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        header = next((v.decode("latin-1") for k, v in scope.get("headers", []) if k == b"accept-language"), None)
        token = _current.set(parse(header))
        try:
            await self.app(scope, receive, send)
        finally:
            _current.reset(token)
