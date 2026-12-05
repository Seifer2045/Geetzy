"""Shotstack (Edit API): talks to the API and builds the built-in fallback design.

Docs: https://shotstack.io/docs/api/ — create `POST {base}/{env}/render`, status `GET {base}/{env}/render/{id}`.
`env` is "stage" (free sandbox, every video carries a Shotstack watermark) or "v1" (production, paid). Set by SHOTSTACK_ENV.

Things learned from real renders (2026-11-27):
- every pixel size (asset width/height, font size) is in OUTPUT pixels, so we always render 1080 x 1920 (preview and HD);
- the FIRST track is drawn on top;
- a clip with width/height + fit "cover" shows the photo inside that box; a zoom `effect` grows the whole box,
  so boxed photos never get an effect (only full-screen photos zoom);
- html assets draw text fine but NOT css gradients; decorations are `shape` clips (rectangle / circle with opacity);
- `text` assets know Montserrat, Open Sans, Roboto, Arapey, Permanent Marker … and any TTF listed in `timeline.fonts`.
"""
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx

from ..config import get_settings
from ..placeholders import drop_signoff
from ..studio.layouts import Slot

CANVAS = (1080, 1920)
HORIZONTAL_CANVAS = (1920, 1080)
FPS = 25
TRANSITION_SEC = 0.6

HEADLINE = {
    "birthday": "Happy Birthday, {name}!",
    "anniversary": "Happy Anniversary, {name}!",
    "apology": "Forever us, {name}!",  # slug 'apology' = the "Couple" category since 2026-12-03
    "festival": "Happy Festival, {name}!",
}
# Built-in look per style: font of the captions and the clip transition.
STYLE_DEFAULTS: dict[str, dict[str, str]] = {
    "bollywood": {"font": "Arapey", "transition": "fade"},
    "retro": {"font": "Permanent Marker", "transition": "wipeLeft"},
    "genz": {"font": "Montserrat ExtraBold", "transition": "slideLeft"},
}
WATERMARK_TEXT = "GEETZY · PREVIEW"

RenderKind = Literal["preview", "hd"]
DONE, FAILED = "done", "failed"


class ShotstackError(RuntimeError):
    pass


# ───────────────────────────────────────────────────────────── API
def _url(path: str = "") -> str:
    s = get_settings()
    return f"{s.shotstack_base.rstrip('/')}/{s.shotstack_env}/render{path}"


def _headers() -> dict[str, str]:
    return {"x-api-key": get_settings().shotstack_api_key, "Content-Type": "application/json", "Accept": "application/json"}


def create_render(body: dict) -> str:
    """Starts a render, returns the Shotstack render id."""
    res = httpx.post(_url(), headers=_headers(), json=body, timeout=30)
    data = res.json() if res.headers.get("content-type", "").startswith("application/json") else {}
    rid = (data.get("response") or {}).get("id")
    if res.status_code >= 400 or not data.get("success") or not rid:
        resp = data.get("response") if isinstance(data.get("response"), dict) else {}
        # 422: {"error": "..."}; 400 validation: {"message": "...", "errors": [{"message": "Unknown property ..."}]}
        detail = resp.get("error") or "; ".join(str(e.get("message")) for e in resp.get("errors") or [] if isinstance(e, dict))             or resp.get("message")
        msg = data.get("message") or res.text[:300]
        raise ShotstackError(f"Render not started ({res.status_code}): {msg}{f' — {detail}' if detail else ''}")
    return str(rid)


def get_render(render_id: str) -> dict:
    """{status: queued|fetching|rendering|saving|done|failed (and other in-between words), url, error}."""
    res = httpx.get(_url(f"/{render_id}"), headers=_headers(), timeout=30)
    data = res.json() if res.headers.get("content-type", "").startswith("application/json") else {}
    if res.status_code >= 400 or not data.get("success"):
        raise ShotstackError(f"Status failed ({res.status_code}): {data.get('message') or res.text[:300]}")
    r = data.get("response") or {}
    return {"status": r.get("status") or "", "url": r.get("url"), "error": r.get("error") or ""}


def output(canvas: tuple[int, int] = CANVAS) -> dict:
    return {"format": "mp4", "size": {"width": canvas[0], "height": canvas[1]}, "fps": FPS}


# Admin template previews only (Home / Explore / template page sample videos): the design is still laid out at 1080x1920,
# Shotstack scales the file down to 576x1024 (checked with a real render 2026-12-05). About a fifth of the full-size file,
# which matters because every phone downloads these. Gift previews and HD keep the full size.
SMALL_PREVIEW = {"scaleTo": "sd", "quality": "medium"}


def small_preview(body: dict) -> dict:
    """The same render body with the small template-preview output."""
    return {**body, "output": {**body["output"], **SMALL_PREVIEW}}


# ───────────────────────────────────────────────────────────── layout helpers (shared with the templates)
def box(left: float, top: float, w: float, h: float, canvas: tuple[int, int] = CANVAS) -> dict:
    """Clip fields that put a w x h box with its top-left corner at (left, top) pixels. Shotstack offsets are fractions of
    the output, measured from the centre, and positive y goes UP."""
    cw, ch = canvas
    return {
        "width": round(w), "height": round(h), "position": "center",
        "offset": {"x": round((left + w / 2 - cw / 2) / cw, 4), "y": round(-(top + h / 2 - ch / 2) / ch, 4)},
    }


def text_clip(text: str, *, start: float, length: float, top: float, height: float, size: int, font: str, color: str = "#FFFFFF",
              canvas: tuple[int, int] = CANVAS, transition: dict | None = None) -> dict:
    cw, _ = canvas
    clip = {
        "asset": {"type": "text", "text": text, "font": {"family": font, "size": size, "color": color},
                  "alignment": {"horizontal": "center", "vertical": "center"}, "width": cw - 80, "height": round(height)},
        "start": round(start, 3), "length": round(length, 3), **box(40, top, cw - 80, height, canvas),
    }
    clip.pop("width"), clip.pop("height")  # the asset has the size; the clip only places it
    if transition:
        clip["transition"] = transition
    return clip


def watermark_track(length: float, canvas: tuple[int, int] = CANVAS) -> dict:
    cw, ch = canvas
    h = round(ch * 0.1)
    clip = {
        "asset": {"type": "html", "html": f"<p>{WATERMARK_TEXT}</p>",
                  "css": f"p {{ font-family: 'Montserrat ExtraBold'; font-size: {round(cw * 0.075)}px; color: rgba(255,255,255,0.45); "
                         "text-align: center; font-weight: 800; }",
                  "width": cw, "height": h},
        "start": 0, "length": round(length, 3), **box(0, ch * 0.08, cw, h, canvas),
    }
    clip.pop("width"), clip.pop("height")
    return {"clips": [clip]}


def audio_clip(src: str, *, length: float, seek: float, fade: bool, volume: float = 1) -> dict:
    asset: dict[str, Any] = {"type": "audio", "src": src, "volume": volume}
    if seek > 0:
        asset["trim"] = round(seek, 2)  # skip into the song (own song trim)
    if fade:
        asset["effect"] = "fadeInFadeOut" if seek > 0 else "fadeOut"
    return {"asset": asset, "start": 0, "length": round(length, 3)}


def voice_clip(text: str, *, start: float, voice: str) -> dict:
    """The name spoken over the song (Shotstack text-to-speech)."""
    return {"asset": {"type": "text-to-speech", "text": text, "voice": voice}, "start": round(start, 2), "length": "auto"}


# ───────────────────────────────────────────────────────────── built-in design (no template JSON, or a broken one)
@dataclass(frozen=True)
class MovieInput:
    kind: RenderKind
    occasion: str
    style: str
    recipient_name: str
    sender_name: str
    photo_urls: list[str]
    audio_url: str | None = None  # None = silent video (template song mode "none")
    audio_seek: float = 0.0
    fade: bool = True
    lyric_lines: list[str] = field(default_factory=list)
    color_from: str = "#FF4D8D"
    color_to: str = "#0A0A0F"
    render_config: dict[str, Any] = field(default_factory=dict)
    duration_sec: int = 15
    orientation: Literal["vertical", "horizontal"] = "vertical"
    # Template Studio "slot mode": photos sit in `slot`, the art PNG (transparent hole) is laid over them.
    art_url: str | None = None
    slot: Slot | None = None
    watermark: bool = True  # False for the admin's template preview
    # Admin's "video prompt", already filled with the names: line 1 = opening headline, line 2 = closing caption.
    headline: str = ""
    closing: str = ""
    # Photos cut for their frame (services/photo_prep.py): key "{photo number}:{w}x{h}" at HD size -> url.
    photo_variants: dict[str, str] = field(default_factory=dict)
    voice: str = ""
    name_slots: list[dict] = field(default_factory=list)


def _canvas(orientation: str) -> tuple[int, int]:
    return HORIZONTAL_CANVAS if orientation == "horizontal" else CANVAS


def builtin_frames(
    n_photos: int, *, orientation: str = "vertical", art_url: str | None = None, slot: Slot | None = None,
) -> dict[int, set[tuple[int, int]]]:
    """Frame size (pixels) of every photo in the built-in design; the same decision `build_movie` makes below."""
    width, height = _canvas(orientation)
    if art_url and slot:
        _, _, w, h = slot.px((width, height))
        frame = (w, h)
    else:
        frame = (width, height)
    return {k: {frame} for k in range(1, n_photos + 1)}


def _variant(m: MovieInput, k: int, frame: tuple[int, int]) -> str:
    """The cut of photo k for this frame, else the plain photo."""
    return m.photo_variants.get(f"{k}:{frame[0]}x{frame[1]}") or m.photo_urls[k - 1]


def build_movie(m: MovieInput) -> dict:
    """Shotstack body {timeline, output} for the built-in design (the caller adds `callback`)."""
    if not m.photo_urls:
        raise ValueError("At least one photo is needed")
    canvas = _canvas(m.orientation)
    width, height = canvas
    horizontal = m.orientation == "horizontal"
    cfg = {**STYLE_DEFAULTS.get(m.style, STYLE_DEFAULTS["bollywood"]), **m.render_config}
    font, transition = cfg["font"], cfg["transition"]
    if transition not in TRANSITIONS:
        transition = "fade"

    n = len(m.photo_urls)
    # each photo overlaps the next by its transition, so the total stays duration_sec
    clip_sec = round((m.duration_sec + (n - 1) * TRANSITION_SEC) / n, 3)
    step = clip_sec - TRANSITION_SEC
    caption_h = height * (0.3 if horizontal else 0.28)
    caption_top = height * (0.66 if horizontal else 0.62)
    scale = 0.55 if horizontal else 1.0

    slot_mode = bool(m.art_url and m.slot)
    frame = next(iter(builtin_frames(n, orientation=m.orientation, art_url=m.art_url, slot=m.slot)[1]))
    photos, captions = [], []
    for i in range(n):
        start = round(i * step, 3)
        clip: dict[str, Any] = {"asset": {"type": "image", "src": _variant(m, i + 1, frame)}, "start": start, "length": clip_sec, "fit": "cover"}
        if slot_mode:
            left, top, w, h = m.slot.px(canvas)  # type: ignore[union-attr]
            clip.update(box(left, top, w, h, canvas))  # boxed: no zoom (it would grow the box past the art's hole)
        else:
            clip["effect"] = "zoomInSlow" if i % 2 == 0 else "zoomOutSlow"
        if i > 0:
            clip["transition"] = {"in": transition}
        photos.append(clip)

        text = ""
        if i == 0:
            text = m.headline or HEADLINE.get(m.occasion, "For {name}").format(name=m.recipient_name)
            size = 96
        elif i == n - 1:
            text = m.closing or (f"With love, {m.sender_name}" if m.sender_name else "")
            if not m.sender_name:  # "For me" video: no dangling "With love,"
                text = drop_signoff(text)
            size = 76
        elif i - 1 < len(m.lyric_lines):
            text, size = m.lyric_lines[i - 1], 64
        if text:
            captions.append(text_clip(text, start=start + 0.2, length=clip_sec - 0.4, top=caption_top, height=caption_h,
                                      size=round(size * scale), font=font, canvas=canvas, transition={"in": "fade", "out": "fade"}))
    if captions and n == 1 and m.closing:  # one photo: the closing line comes in the second half
        captions[0]["length"] = round(clip_sec / 2, 3)
        captions.append(text_clip(m.closing, start=clip_sec / 2, length=clip_sec / 2 - 0.2, top=caption_top, height=caption_h,
                                  size=round(76 * scale), font=font, canvas=canvas, transition={"in": "fade"}))

    tracks: list[dict] = []
    if m.kind == "preview" and m.watermark:
        tracks.append(watermark_track(m.duration_sec, canvas))
    if captions:
        tracks.append({"clips": captions})
    if slot_mode:
        tracks.append({"clips": [{"asset": {"type": "image", "src": m.art_url}, "start": 0, "length": m.duration_sec, "fit": "cover"}]})
    tracks.append({"clips": photos})
    if m.audio_url:
        if m.voice and m.name_slots:
            voices = [voice_clip(t, start=s["at"], voice=m.voice) for s in m.name_slots if (t := s.get("spoken"))]
            if voices:
                tracks.append({"clips": voices})
        tracks.append({"clips": [audio_clip(m.audio_url, length=m.duration_sec, seek=m.audio_seek, fade=m.fade)]})

    return {"timeline": {"background": m.color_to, "tracks": tracks}, "output": output(canvas)}


def split_video_prompt(filled: str) -> tuple[str, str]:
    """(headline, closing) from the admin's video prompt. Line 1 = opening, line 2 = closing; empty = defaults."""
    lines = [ln.strip() for ln in (filled or "").splitlines() if ln.strip()]
    return (lines[0][:80] if lines else ""), (lines[1][:80] if len(lines) > 1 else "")


# Clip transitions of the Shotstack reference (in / out). Used by the validator and the built-in design.
TRANSITIONS = {
    "none", "fade", "fadeSlow", "fadeFast", "reveal", "revealSlow", "revealFast",
    "wipeLeft", "wipeLeftSlow", "wipeLeftFast", "wipeRight", "wipeRightSlow", "wipeRightFast",
    "slideLeft", "slideLeftSlow", "slideLeftFast", "slideRight", "slideRightSlow", "slideRightFast",
    "slideUp", "slideUpSlow", "slideUpFast", "slideDown", "slideDownSlow", "slideDownFast",
    "carouselLeft", "carouselLeftSlow", "carouselLeftFast", "carouselRight", "carouselRightSlow", "carouselRightFast",
    "carouselUp", "carouselUpSlow", "carouselUpFast", "carouselDown", "carouselDownSlow", "carouselDownFast",
    "shuffleTopRight", "shuffleRightTop", "shuffleRightBottom", "shuffleBottomRight", "shuffleBottomLeft",
    "shuffleLeftBottom", "shuffleLeftTop", "shuffleTopLeft", "zoom",
}
EFFECTS = {
    "none", "zoomIn", "zoomInSlow", "zoomInFast", "zoomOut", "zoomOutSlow", "zoomOutFast",
    "slideLeft", "slideLeftSlow", "slideLeftFast", "slideRight", "slideRightSlow", "slideRightFast",
    "slideUp", "slideUpSlow", "slideUpFast", "slideDown", "slideDownSlow", "slideDownFast",
}
