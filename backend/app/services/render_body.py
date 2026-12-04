"""One place that decides HOW a video is described to Shotstack:
the template's own Shotstack JSON when it has one (from Shotstack Studio / a starter / the analyzer), else the built-in design.
Used by real gifts (pipeline.py) and by the admin's template preview (studio/service.py)."""
import logging

from ..config import get_settings
from ..services.birthday import birthday_values
from ..studio.layouts import Slot
from ..video import shotstack_template as st
from ..video import fonts, song_spec
from ..video.shotstack import MovieInput, build_movie, builtin_frames
from ..video.shotstack_template import _fill

log = logging.getLogger("geetzy.render")


def has_template(tpl: dict) -> bool:
    return st.is_shotstack(tpl.get("movie_json"))


def photo_frames(tpl: dict, *, n_photos: int, studio_art: bool, slot: Slot | None) -> dict[int, set[tuple[int, int]]]:
    """Every frame (pixels) in which a user photo is shown, per photo number. Mirrors the choice `movie_body` makes."""
    if has_template(tpl):
        try:
            return st.photo_frames(tpl["movie_json"], n_photos=n_photos)
        except Exception:  # noqa: BLE001 — same fallback as movie_body
            log.exception("could not read the photo frames of %s", tpl.get("id"))
    return builtin_frames(n_photos, orientation=tpl.get("orientation") or "vertical", art_url="x" if studio_art else None, slot=slot)


def movie_body(
    tpl: dict, *, kind: str, occasion: str, recipient: str, sender: str, fun_fact: str, photo_urls: list[str],
    audio_url: str | None, audio_seek: float, fade: bool, lyric_lines: list[str], art_url: str | None,
    background_url: str | None, slot: Slot | None, watermark: bool, callback_url: str,
    headline: str = "", closing: str = "", song_json: dict | None = None,
    photo_variants: dict[str, str] | None = None, birth_day: int | None = None, birth_month: int | None = None,
    birth_year: int | None = None,
) -> dict:
    s = get_settings()
    values = {"name": recipient, "sender": sender, "fun_fact": fun_fact, "occasion": occasion,
              **birthday_values(birth_day, birth_month, birth_year)}
    slots = song_spec.name_slots(song_json)
    if has_template(tpl):
        try:
            if not tpl.get("art_upload_path"):
                # No picture uploaded: the design's own colours and shapes ARE the background.
                # (The free auto gradient made by the studio is only for the built-in design.)
                background_url = None
            ctx = st.RenderContext(
                kind=kind,  # type: ignore[arg-type]
                photo_urls=photo_urls, duration_sec=tpl["duration_sec"], audio_url=audio_url, audio_seek=audio_seek, fade=fade,
                background_url=background_url, color_to=tpl["color_to"], watermark=watermark, values=values,
                song_slots=slots, voice=s.name_voice, photo_variants=photo_variants or {},
            )
            movie, dropped = fonts.without_broken(tpl["movie_json"])  # one dead font link would fail the whole render
            if dropped:
                log.warning("template %s: dropped font links that do not open: %s", tpl.get("id"), dropped)
            return {**st.render(movie, ctx), "callback": callback_url}
        except Exception:  # noqa: BLE001 — a bad template must never block a gift: use the built-in design
            log.exception("Shotstack template of %s could not be rendered, using the built-in design", tpl.get("id"))

    body = build_movie(
        MovieInput(
            kind=kind,  # type: ignore[arg-type]
            occasion=occasion, style=tpl["style"], recipient_name=recipient, sender_name=sender, photo_urls=photo_urls,
            audio_url=audio_url, audio_seek=audio_seek, fade=fade, lyric_lines=lyric_lines,
            color_from=tpl["color_from"], color_to=tpl["color_to"], render_config=tpl.get("render_config") or {},
            duration_sec=tpl["duration_sec"], orientation=tpl.get("orientation") or "vertical", art_url=art_url, slot=slot,
            watermark=watermark, headline=headline, closing=closing, photo_variants=photo_variants or {},
            voice=s.name_voice,
            name_slots=[{"at": sl["at"], "spoken": " ".join(_fill(sl["text"], values).split())} for sl in slots],
        ),
    )
    return {**body, "callback": callback_url}
