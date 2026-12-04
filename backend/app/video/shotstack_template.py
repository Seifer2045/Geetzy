"""Shotstack templates: the Edit JSON the admin designs (Shotstack Studio, a starter from presets.py, the analyzer), with our
placeholders:

  {{photo_1}} … {{photo_10}}   the user's photos    (only as the `src` of an image asset)
  {{name}} {{sender}} {{fun_fact}} {{occasion}}      (in text / title / html assets; {{name}} {{sender}} in text-to-speech)
  {{birth_day}} {{birth_month}} {{birth_date}}       the user's birthday date ("1", "December", "1 December"; text / html).
                               A template that uses any of them asks the user for a date (`uses_birthday`).
  {{audio}}                    the song             (only as the `src` of an audio asset or the soundtrack; added when missing)
  {{background}}               the admin's uploaded background picture (only as the `src` of an image asset). Left out when
                               nothing was uploaded; when uploaded but not written anywhere, it is added as the bottom layer.

Shotstack has no scenes, every clip has its own start and length, so:
- a user with FEWER photos than the template's max gets their photos reused in turn ({{photo_4}} with 3 photos = photo 1);
- the timeline is stretched (or shrunk) so the video lasts exactly the template's `duration_sec`.

Our backend swaps the placeholders, adds the song (+ the spoken name), the watermark on previews, the output size and the
callback. Nothing else of the design is touched.

Rules that keep it safe and predictable:
- canvas 1080 x 1920 (9:16): pixel sizes in Shotstack are output pixels, and preview and HD use the same size;
- every clip has a number `start` and a number `length` (or "end"); no Shotstack merge fields, no `callback`/`output` of its own;
- no AI-generating assets (text-to-image, image-to-video …), they cost money per render.
"""
import copy
import html as html_lib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from ..placeholders import MAX_VALUE, _clean, drop_signoff
from .shotstack import CANVAS, EFFECTS, TRANSITIONS, audio_clip, box, output, voice_clip, watermark_track

MAX_BYTES = 80_000
MAX_TRACKS = 40
MAX_CLIPS = 250
MAX_TEXT = 200
MAX_VOICE_TEXT = 40
MAX_VOICES = 3
MAX_PHOTO_NUMBER = 10
MAX_LENGTH_SEC = 60

MARKER = re.compile(r"\{\{\s*([A-Za-z_0-9]+)\s*\}\}")
PHOTO = re.compile(r"^photo_(\d{1,2})$")
BIRTH_MARKERS = ("birth_day", "birth_month", "birth_date", "date_year")  # the user's own date (any occasion)
TEXT_MARKERS = ("name", "sender", "fun_fact", "occasion", *BIRTH_MARKERS)
VOICE_MARKERS = ("name", "sender")

ASSET_TYPES = {"image", "video", "audio", "html", "text", "title", "rich-text", "text-to-speech", "shape", "luma"}
TOP_KEYS = {"timeline", "output", "merge"}
TIMELINE_KEYS = {"background", "fonts", "tracks", "soundtrack", "cache"}
CLIP_KEYS = {"asset", "start", "length", "fit", "scale", "width", "height", "position", "offset", "effect", "filter", "opacity",
             "transition", "transform", "alias"}
COVER_FITS = (None, "cover", "crop")


class TemplateError(ValueError):
    pass


def _design_markers(movie: Any) -> list[str]:
    if not movie:
        return []
    return MARKER.findall(movie if isinstance(movie, str) else json.dumps(movie))


def uses_birthday(movie: Any) -> bool:
    """True when the design shows a date (birthday, anniversary, special day), so the app must ask the user for one."""
    return any(m in BIRTH_MARKERS for m in _design_markers(movie))


def uses_year(movie: Any) -> bool:
    """True when the design also shows the year ({{date_year}}), so the app asks for it too."""
    return "date_year" in _design_markers(movie)


@dataclass(frozen=True)
class RenderContext:
    kind: Literal["preview", "hd"]
    photo_urls: list[str]
    duration_sec: int = 15
    audio_url: str | None = None
    audio_seek: float = 0.0
    fade: bool = True
    background_url: str | None = None
    color_to: str = "#0A0A0F"
    values: dict[str, str] = field(default_factory=dict)  # name, sender, fun_fact, occasion, birth_*
    watermark: bool = True
    # Spoken-name slots from the template's song spec ({"at", "text", "volume"}); used when the template has no text-to-speech.
    song_slots: list[dict] = field(default_factory=list)
    voice: str = "Kajal"  # chosen by the backend (settings), never by a template
    # Photos cut for one frame each (services/photo_prep.py). Key = "{photo number}:{width}x{height}" of the frame.
    photo_variants: dict[str, str] = field(default_factory=dict)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _markers(text: str) -> list[str]:
    return [m.strip() for m in MARKER.findall(text)]


def is_shotstack(movie: Any) -> bool:
    return isinstance(movie, dict) and isinstance(movie.get("timeline"), dict)


def _clips(movie: dict) -> list[dict]:
    out = []
    for tr in (movie.get("timeline") or {}).get("tracks") or []:
        if isinstance(tr, dict):
            out += [c for c in tr.get("clips") or [] if isinstance(c, dict)]
    return out


def _asset(clip: dict) -> dict:
    a = clip.get("asset")
    return a if isinstance(a, dict) else {}


def _photo_marker(src: Any) -> int | None:
    """The photo number when `src` is exactly one {{photo_k}} placeholder."""
    if not isinstance(src, str):
        return None
    hit = MARKER.fullmatch(src.strip())
    m = PHOTO.match(hit.group(1)) if hit else None
    return int(m.group(1)) if m else None


def _exact_marker(src: Any, name: str) -> bool:
    return isinstance(src, str) and (hit := MARKER.fullmatch(src.strip())) is not None and hit.group(1) == name


def _frame_px(clip: dict) -> tuple[int, int]:
    """The pixel frame of a photo clip: its own width/height, else the whole canvas."""
    w, h = clip.get("width"), clip.get("height")
    if _is_num(w) and _is_num(h) and w > 0 and h > 0:
        return round(w), round(h)
    return CANVAS


def variant_key(k: int, frame: tuple[int, int]) -> str:
    return f"{k}:{frame[0]}x{frame[1]}"


def photo_number(k: int, n: int) -> int:
    """Photo k of the template, for a user with n photos: reused in turn when k > n."""
    return (k - 1) % n + 1


def photo_frames(movie: dict, *, n_photos: int) -> dict[int, set[tuple[int, int]]]:
    """{photo number: {(width, height)}} for every frame that shows a user photo cut to fill it."""
    out: dict[int, set[tuple[int, int]]] = {}
    if n_photos < 1:
        return out
    movie = copy.deepcopy(movie)
    heal(movie)  # same clips as the render sees (a "fit" written inside the asset counts)
    for clip in _clips(movie):
        a = _asset(clip)
        k = _photo_marker(a.get("src")) if a.get("type") == "image" else None
        if k and clip.get("fit") in COVER_FITS:
            out.setdefault(photo_number(k, n_photos), set()).add(_frame_px(clip))
    return out


def timeline_length(movie: dict) -> float:
    """End of the last clip with a number length."""
    ends = [c["start"] + c["length"] for c in _clips(movie) if _is_num(c.get("start")) and _is_num(c.get("length"))]
    return max(ends, default=0.0)


# ───────────────────────────────────────────────────────────── validation
def _stray_markers(node: Any, where: str, errs: list[str]) -> None:
    """Any {{...}} in a place the rules do not allow (Shotstack merge fields, typos, a marker in the wrong place)."""
    if isinstance(node, dict):
        for value in node.values():
            _stray_markers(value, where, errs)
    elif isinstance(node, list):
        for value in node:
            _stray_markers(value, where, errs)
    elif isinstance(node, str) and "{{" in node:
        errs.append(f"{where}: '{node[:40]}' contains a placeholder in a place where it is not allowed.")


def _check_text(text: Any, where: str, field_name: str, allowed: tuple[str, ...], limit: int, errs: list[str]) -> None:
    if not isinstance(text, str) or not text.strip():
        errs.append(f"{where}: {field_name} is empty.")
        return
    if len(text) > limit:
        errs.append(f"{where}: {field_name} is longer than {limit} characters.")
    for m in _markers(text):
        if m not in allowed:
            errs.append(f"{where}: {{{{{m}}}}} cannot be used here (allowed: {', '.join('{{' + k + '}}' for k in allowed)}).")
    rest = MARKER.sub("", text)
    if "{{" in rest or "}}" in rest:
        errs.append(f"{where}: {field_name} has '{{{{ … }}}}' that is not one of the placeholders "
                    f"({', '.join('{{' + k + '}}' for k in allowed)}). Shotstack merge fields are not supported.")


def _check_asset(a: Any, where: str, *, photos_max: int, errs: list[str]) -> None:
    if not isinstance(a, dict):
        errs.append(f"{where}: 'asset' must be an object.")
        return
    kind = a.get("type")
    if kind not in ASSET_TYPES:
        errs.append(f"{where}: asset type '{kind}' is not supported (use {', '.join(sorted(ASSET_TYPES))}).")
        return
    rest = dict(a)
    if kind == "image":
        src = rest.pop("src", None)
        if not isinstance(src, str) or not src.strip():
            errs.append(f"{where}: image needs a 'src': {{{{photo_1}}}}, {{{{background}}}} or an https link.")
        elif (k := _photo_marker(src)):
            if not 1 <= k <= min(photos_max, MAX_PHOTO_NUMBER):
                errs.append(f"{where}: {{{{photo_{k}}}}} is more than the template's max photos ({photos_max}).")
        elif _exact_marker(src, "background"):
            pass
        elif "{{" in src:
            errs.append(f"{where}: image src must be exactly one placeholder like {{{{photo_1}}}} or {{{{background}}}}, or an https link.")
        elif not src.startswith("https://"):
            errs.append(f"{where}: image src must be {{{{photo_1}}}}…, {{{{background}}}} or an https:// link.")
    elif kind == "audio":
        src = rest.pop("src", None)
        if not (_exact_marker(src, "audio") or (isinstance(src, str) and src.startswith("https://") and "{{" not in src)):
            errs.append(f"{where}: audio src must be {{{{audio}}}} (the song) or an https link.")
    elif kind in ("video", "luma"):
        src = rest.pop("src", None)
        if not (isinstance(src, str) and src.startswith("https://") and "{{" not in src):
            errs.append(f"{where}: {kind} src must be an https link (user photos only go into image assets).")
    elif kind in ("text", "title", "rich-text"):
        _check_text(rest.pop("text", None), where, "text", TEXT_MARKERS, MAX_TEXT, errs)
    elif kind == "text-to-speech":
        _check_text(rest.pop("text", None), where, "text", VOICE_MARKERS, MAX_VOICE_TEXT, errs)
        rest.pop("voice", None)  # the backend picks the voice
    elif kind == "html":
        markup = rest.pop("html", None)
        _check_text(markup, where, "html", TEXT_MARKERS, 6000, errs)
        for part in (markup, rest.get("css")):
            if isinstance(part, str) and re.search(r"<\s*script|javascript:|@import|url\s*\(", part, re.I):
                errs.append(f"{where}: html/css must not contain scripts, @import or url(…).")
                break
    _stray_markers(rest, where, errs)


def _check_transition(tr: Any, where: str, errs: list[str]) -> None:
    if not isinstance(tr, dict) or set(tr) - {"in", "out"}:
        errs.append(f"{where}: 'transition' must be {{\"in\": …, \"out\": …}}.")
        return
    for side in ("in", "out"):
        if side in tr and tr[side] not in TRANSITIONS:
            errs.append(f"{where}: transition '{tr[side]}' is not one of Shotstack's (fade, reveal, wipeLeft, slideUp, zoom…).")


def validate(movie: Any, *, photos_min: int = 1, photos_max: int = 5) -> list[str]:
    """Plain-English problems with a Shotstack template. Empty list = safe to render."""
    if not isinstance(movie, dict) or not isinstance(movie.get("timeline"), dict):
        return ["The template must be Shotstack JSON: an object with a 'timeline' that has 'tracks' (copy it from Shotstack Studio)."]
    if len(json.dumps(movie, ensure_ascii=False)) > MAX_BYTES:
        return [f"The template is too big (max {MAX_BYTES // 1000} KB)."]
    errs: list[str] = []
    extra = set(movie) - TOP_KEYS
    if extra:
        errs.append(f"Unknown or not allowed top-level field(s): {', '.join(sorted(extra))}. Output, callback and size are set by Geetzy.")
    if movie.get("merge") not in (None, []):
        errs.append("Shotstack 'merge' fields are not supported. Write our placeholders ({{name}}, {{photo_1}} …) straight into the clips.")
    out = movie.get("output")
    if out is not None:
        size = out.get("size") if isinstance(out, dict) else None
        if isinstance(size, dict) and (size.get("width"), size.get("height")) != CANVAS:
            errs.append(f"The canvas must be {CANVAS[0]} x {CANVAS[1]} (output size). Found {size.get('width')} x {size.get('height')}.")
        elif isinstance(out, dict) and not size and out.get("aspectRatio") not in (None, "9:16"):
            errs.append("The video must be vertical 9:16 (1080 x 1920).")

    tl = movie["timeline"]
    extra = set(tl) - TIMELINE_KEYS
    if extra:
        errs.append(f"Unknown timeline field(s): {', '.join(sorted(extra))}.")
    if "background" in tl and not (isinstance(tl["background"], str) and re.fullmatch(r"#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?", tl["background"])):
        errs.append("timeline 'background' must be a colour like #1A0B2E.")
    fonts = tl.get("fonts", [])
    if not isinstance(fonts, list) or len(fonts) > 10 or not all(
            isinstance(f, dict) and set(f) <= {"src"} and isinstance(f.get("src"), str) and f["src"].startswith("https://") for f in fonts):
        errs.append("timeline 'fonts' must be a list of at most 10 {\"src\": \"https://….ttf\"}.")
    st = tl.get("soundtrack")
    if st is not None:
        src = st.get("src") if isinstance(st, dict) else None
        if not (_exact_marker(src, "audio") or (isinstance(src, str) and src.startswith("https://") and "{{" not in src)):
            errs.append("soundtrack src must be {{audio}} (the song) or an https link.")

    tracks = tl.get("tracks")
    if not isinstance(tracks, list) or not tracks:
        return errs + ["'timeline.tracks' must be a list with at least one track."]
    if len(tracks) > MAX_TRACKS:
        errs.append(f"Too many tracks ({len(tracks)}); the maximum is {MAX_TRACKS}.")
    n_clips = 0
    for i, tr in enumerate(tracks[:MAX_TRACKS + 1], 1):
        clips = tr.get("clips") if isinstance(tr, dict) else None
        if not isinstance(clips, list) or not clips:
            errs.append(f"Track {i}: 'clips' must be a list with at least one clip.")
            continue
        for j, clip in enumerate(clips, 1):
            n_clips += 1
            where = f"Track {i}, clip {j}"
            if not isinstance(clip, dict):
                errs.append(f"{where}: must be an object.")
                continue
            extra = set(clip) - CLIP_KEYS
            if extra:
                errs.append(f"{where}: unknown field(s) {', '.join(sorted(extra))}.")
            if not (_is_num(clip.get("start")) and 0 <= clip["start"] <= MAX_LENGTH_SEC):
                errs.append(f"{where}: 'start' must be a number of seconds (0 to {MAX_LENGTH_SEC}).")
            ln = clip.get("length")
            if not ((_is_num(ln) and 0 < ln <= MAX_LENGTH_SEC) or ln == "end" or
                    (ln == "auto" and _asset(clip).get("type") in ("text-to-speech", "audio", "video"))):
                errs.append(f"{where}: 'length' must be a number of seconds (or \"end\").")
            if "effect" in clip and clip["effect"] not in EFFECTS:
                errs.append(f"{where}: effect '{clip['effect']}' is not one of Shotstack's (zoomIn, zoomOutSlow, slideLeft…).")
            if "transition" in clip:
                _check_transition(clip["transition"], where, errs)
            _check_asset(clip.get("asset"), where, photos_max=photos_max, errs=errs)
            _stray_markers({k: v for k, v in clip.items() if k != "asset"}, where, errs)
    if n_clips > MAX_CLIPS:
        errs.append(f"Too many clips ({n_clips}); the maximum is {MAX_CLIPS}.")

    if errs:
        return errs
    all_clips = _clips(movie)
    if timeline_length(movie) <= 0:
        errs.append("No clip has a number length, so the video would have no length.")
    if sum(1 for c in all_clips if _asset(c).get("type") == "text-to-speech") > MAX_VOICES:
        errs.append(f"At most {MAX_VOICES} text-to-speech clips are allowed.")
    used = {k for c in all_clips if _asset(c).get("type") == "image" and (k := _photo_marker(_asset(c).get("src")))}
    if not used:
        errs.append("The template shows no user photo. Add an image clip whose src is {{photo_1}}.")
    elif 1 not in used:
        errs.append("The first photo {{photo_1}} is never used.")
    if errs:
        return errs
    try:  # must still work with the minimum number of photos
        render(movie, RenderContext(kind="preview", photo_urls=[f"https://x/{k}.jpg" for k in range(max(1, photos_min))],
                                    audio_url="https://x/song.mp3", values={k: "x" for k in TEXT_MARKERS}))
    except TemplateError as e:
        errs.append(f"With only {photos_min} photo(s) the template breaks: {e}")
    return errs


# ───────────────────────────────────────────────────────────── rendering
def _fill(text: str, values: dict[str, str], *, escape: bool = False) -> str:
    def sub(m: re.Match) -> str:
        key = m.group(1).strip()
        if key not in TEXT_MARKERS:
            return ""
        value = _clean(values.get(key, ""), MAX_VALUE.get(key, 40))
        return html_lib.escape(value, quote=True) if escape else value

    return MARKER.sub(sub, text)


def _scale_times(clip: dict, factor: float) -> None:
    for key in ("start", "length"):
        if _is_num(clip.get(key)):
            clip[key] = round(clip[key] * factor, 3)


# What Shotstack accepts on media assets; anything else there is a 400 "Unknown property" for the WHOLE render.
MEDIA_ASSET_KEYS = {
    "image": {"type", "src", "crop"},
    "video": {"type", "src", "trim", "volume", "volumeEffect", "speed", "crop", "transcode"},
    "audio": {"type", "src", "trim", "volume", "speed", "effect"},
    "luma": {"type", "src", "trim"},
}


def heal_clip(clip: dict) -> list[str]:
    """Claude (and pasted JSON) sometimes put clip settings inside a media asset, e.g. {"asset": {"type": "image", "fit": "cover"}}.
    Clip settings (fit, scale, opacity …) move up to the clip when the clip has none; anything else unknown is dropped.
    Changes the clip in place, returns the keys moved or dropped."""
    a = clip.get("asset")
    allowed = MEDIA_ASSET_KEYS.get(a.get("type")) if isinstance(a, dict) else None
    if not allowed:
        return []
    extra = [k for k in a if k not in allowed]
    for k in extra:
        v = a.pop(k)
        if k in CLIP_KEYS and k not in clip:
            clip[k] = v
    return extra


def heal(movie: Any) -> list[str]:
    """heal_clip on every clip of a design (in place). Returns a note per clip that was changed."""
    if not isinstance(movie, dict):
        return []
    notes = []
    for c in _clips(movie):
        if isinstance(c, dict) and (moved := heal_clip(c)):
            notes.append(f"{c['asset'].get('type')} asset: moved/removed {', '.join(moved)}")
    return notes


def _build(clip: dict, ctx: RenderContext) -> dict | None:
    """One clip with the gift's data, or None when it must be left out."""
    out = copy.deepcopy(clip)
    heal_clip(out)
    a = out["asset"]
    kind = a["type"]
    n = len(ctx.photo_urls)
    if kind == "image":
        k = _photo_marker(a.get("src"))
        if k:
            k = photo_number(k, n)
            url = ctx.photo_urls[k - 1]
            if clip.get("fit") in COVER_FITS:
                url = ctx.photo_variants.get(variant_key(k, _frame_px(clip))) or url
            a["src"] = url
        elif _exact_marker(a.get("src"), "background"):
            if not ctx.background_url:
                return None
            a["src"] = ctx.background_url
    elif kind in ("text", "title", "rich-text"):
        text = " ".join(_fill(a["text"], ctx.values).split())
        if not ctx.values.get("sender"):  # "For me" video: no sender, so no "With love," left hanging
            text = drop_signoff(text)
        if not text:
            return None
        a["text"] = text
    elif kind == "html":
        a["html"] = _fill(a["html"], ctx.values, escape=True)
    elif kind == "text-to-speech":
        if not ctx.audio_url:
            return None
        spoken = " ".join(_fill(a["text"], ctx.values).split())
        if not spoken:
            return None
        a.update({"text": spoken, "voice": ctx.voice})
    elif kind == "audio" and _exact_marker(a.get("src"), "audio"):
        if not ctx.audio_url:
            return None
        song = audio_clip(ctx.audio_url, length=ctx.duration_sec, seek=ctx.audio_seek, fade=ctx.fade, volume=a.get("volume", 1))
        out.update({"asset": song["asset"], "start": 0, "length": song["length"]})
    return out


def render(movie_json: dict, ctx: RenderContext) -> dict:
    """Shotstack template + one gift's data → Shotstack body {timeline, output} (the caller adds `callback`)."""
    movie = copy.deepcopy(movie_json)
    if not ctx.photo_urls:
        raise TemplateError("no photos")
    tl = movie["timeline"]

    # keep the video length: stretch (or shrink) every clip time so the timeline lasts duration_sec
    total = timeline_length(movie)
    if total <= 0:
        raise TemplateError("the timeline has no length")
    factor = ctx.duration_sec / total

    tracks: list[dict] = []
    has_bg = False
    for tr in tl["tracks"]:
        clips = []
        for clip in tr["clips"]:
            src = _asset(clip).get("src")
            has_bg = has_bg or (_asset(clip).get("type") == "image" and _exact_marker(src, "background"))
            built = _build(clip, ctx)
            if built is None:
                continue
            if not (_asset(built).get("type") == "audio" and built.get("asset", {}).get("src") == ctx.audio_url):
                _scale_times(built, factor)
            clips.append(built)
        if clips:
            tracks.append({"clips": clips})

    if ctx.background_url and not has_bg:  # uploaded but not placed by the design: the bottom layer, full length
        tracks.append({"clips": [{"asset": {"type": "image", "src": ctx.background_url}, "start": 0, "length": ctx.duration_sec,
                                  "fit": "cover"}]})

    soundtrack = tl.get("soundtrack")
    timeline: dict[str, Any] = {"background": tl.get("background") or ctx.color_to}
    if tl.get("fonts"):
        timeline["fonts"] = tl["fonts"]
    if soundtrack and not _exact_marker(soundtrack.get("src"), "audio"):
        timeline["soundtrack"] = soundtrack

    used = _clips({"timeline": {"tracks": tracks}})
    if ctx.audio_url:
        # The song was already made (and paid for) for this gift: always play it, even if the template has no audio clip.
        if not any(_asset(c).get("type") == "audio" and _asset(c).get("src") == ctx.audio_url for c in used):
            tracks.append({"clips": [audio_clip(ctx.audio_url, length=ctx.duration_sec, seek=ctx.audio_seek, fade=ctx.fade)]})
        # The song spec says where the name is spoken. Added unless the template already speaks.
        if not any(_asset(c).get("type") == "text-to-speech" for c in used):
            voices = [voice_clip(spoken, start=float(s["at"]), voice=ctx.voice)
                      for s in ctx.song_slots if (spoken := " ".join(_fill(s["text"], ctx.values).split()))]
            if voices:
                tracks.insert(0, {"clips": voices})
    if ctx.kind == "preview" and ctx.watermark:
        tracks.insert(0, watermark_track(ctx.duration_sec))

    timeline["tracks"] = tracks
    body = {"timeline": timeline, "output": output()}
    # Last line of defence for "every placeholder is replaced": no marker may ever reach Shotstack.
    if "{{" in json.dumps(body, ensure_ascii=False):
        raise TemplateError("a placeholder was left in the video")
    return body


# Re-exported for presets / converters that place boxes in pixels.
__all__ = ["RenderContext", "TemplateError", "box", "is_shotstack", "photo_frames", "render", "validate", "variant_key"]
