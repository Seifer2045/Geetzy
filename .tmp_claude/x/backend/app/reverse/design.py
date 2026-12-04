"""Step 2 of the video analyzer: Grok (vision) turns the measurements + contact sheets into a Geetzy template.

Grok gets:
- the measurements from analyze.py (shots, fades, pop-ins with their boxes, motion, overlay boxes, QR end card), already in
  OUR canvas (1080 x 1920), so it does not have to guess numbers it cannot see;
- the contact sheets (one row per shot), a close-up of the overlay text (fonts) and one full frame;
- the song tempo the admin's browser measured (optional).

It answers with ONE JSON object:
  {"breakdown": {...}, "form": {...}, "persistent_elements": [...], "template": {...}}
`persistent_elements` (a title that never moves) are written ONCE and we copy them into every scene: JSON2Video draws
movie-level elements over every scene, and copying them by hand costs Grok thousands of tokens.
The template is then checked by the same validator as a pasted design (native_template.validate). Problems left over are
repaired by the existing "Fix with AI" loop in a second call (service.py), never silently.

The photo count follows the video (admin's choice): photos_min = photos_max = the photos the template uses.
"""
from __future__ import annotations

import base64
import copy
import json
import re
from dataclasses import dataclass, field
from typing import Any

from ..video import native_template as native

STYLES = ("bollywood", "retro", "genz")
MIN_SEC, MAX_SEC = 5, 30
MAX_SONG_PROMPT = 400

SYSTEM = f"""You are a senior motion designer who REVERSE ENGINEERS short vertical videos (Reels, VN / CapCut templates) and rebuilds
them as reusable gift templates for the Geetzy app. A user later adds their own photos and the name of the person the gift is for,
and an AI song is generated for each gift. You rebuild the reference as faithfully as the format allows.

You get MEASUREMENTS (from OpenCV, already converted to our canvas: 1080 x 1920 px, times in seconds) and PICTURES (contact
sheets: one row per measured shot with its first / middle / last frame and pop-in frames; a close-up of the text overlay; one
full frame). Trust the measurements for numbers (timings, fade lengths, boxes) and the pictures for what things ARE (photos,
text, fonts, colours, shapes, layouts).

Reply with ONE JSON object only (no prose, no code fences) with exactly these keys:
{{
  "breakdown": {{
    "summary": "one sentence: what the video is and how it was made",
    "made_with": "e.g. 'VN app photo template', 'CapCut template', 'filmed', 'motion graphics'",
    "shots": [{{"n": 1, "start": 0.0, "end": 4.6, "what": "what is on screen", "how": "how it moves / changes"}}],
    "text": [{{"text": "exact words on screen", "font_guess": "closest Google Font", "where": "position", "when": "times"}}],
    "music": "what the music seems to be (style, mood) if you can tell from the pictures; else 'unknown'",
    "left_out": ["things you did NOT copy and why, e.g. 'QR promo end card (app advert)'"],
    "notes": ["anything the admin should check"]
  }},
  "form": {{
    "name": "template name, max 40 chars, e.g. 'Photo Wall Birthday'",
    "description": "one or two sentences for the app, max 200 chars",
    "style": "one of {list(STYLES)} (bollywood = rich Indian festive, retro = soft / vintage / pastel, genz = modern aesthetic, trendy)",
    "song_prompt": "prompt for the AI song: genre, mood, instruments, vocal or instrumental, tempo in BPM. No names. Max 300 chars."
  }},
  "persistent_elements": [ text / html elements that stay on screen, unchanged, across ALL scenes (e.g. a title) ],
  "template": {{ the JSON2Video movie: "resolution": "custom", "width": 1080, "height": 1920, "scenes": [...],
                "elements": [{{"type": "audio", "src": "{{{{audio}}}}"}}] }}
}}

HOW TO REBUILD (most important rules first):
1. One scene per measured shot, in order, with "duration" = the measured duration (a number). Leave out a shot that is a template-app
   advert (measured "promo": true, a QR code, "made with", "use this template", app logos) or a cover frame. At most
   {native.MAX_SCENES} scenes: merge the shortest neighbours if there are more. Scene durations should add up to the measured
   usable_duration.
2. Every photo or video of PEOPLE / moments becomes a user photo: an image whose "src" is exactly "{{{{photo_1}}}}", "{{{{photo_2}}}}" ...
   Number DISTINCT pictures in order of first appearance. If the same picture appears again (a collage first, then full screen) use
   the same number. The photo count of the template is the number of distinct pictures in the video (max {native.MAX_PHOTO_NUMBER};
   if there are more, reuse numbers). "{{{{photo_1}}}}" must be used. A full-screen photo has no x/y/width/height (we fill the canvas).
   A photo in a box (grid cell, frame, polaroid) has "position": "custom" and pixel "x", "y", "width", "height" from the measured
   boxes. NEVER set "resize" on photos. Never "pan" a user photo.
3. Pop-ins: an element that appears inside a shot gets "start": the measured t_in_shot (seconds from the scene start), no fade.
   Grid / collage cells: use the measured pop boxes (they are exact), snap to a clean grid (e.g. 3 x 3 cells of 360 x 640).
4. Fades: a shot that measures "enter": "from_black" -> its main picture gets "fade-in": measured fade_in; "exit": "to_black" ->
   "fade-out": measured fade_out; give such scenes "background-color": "#000000". That reproduces a dip through black.
   "cut" -> no transition and no fade. "gradual" -> look at the frames and use a scene "transition" on the LATER scene with a style
   from {sorted(native.TRANSITIONS)} and "duration" 0.3-1.0 (e.g. dissolve -> "dissolve", slide -> "slideleft").
5. Motion: measured zoom_in / zoom_out -> image "zoom": an integer, positive pushes in, negative pulls out (JSON2Video -10..10;
   1-2 = gentle, 3-5 = clear). "static" -> no zoom.
6. Text: copy the words, but personalise: the person's name becomes "{{{{name}}}}" (e.g. "Happy Birthday Priya" -> "Happy Birthday" +
   a "{{{{name}}}}" line). If the reference has a greeting but no name, ADD a "{{{{name}}}}" line under the main greeting in a matching
   (script or italic) font. "From Rahul" -> "From {{{{sender}}}}". Use the measured overlay boxes for position and size: a text box is
   {{"type": "text", "text": "...", "style": "001", "position": "custom", "x": .., "y": .., "width": .., "height": ..,
     "settings": {{"font-family": "<Google Font>", "font-size": "<n>vw", "font-weight": "400".."900", "color": "#FFFFFF",
                  "text-align": "center", "horizontal-position": "center", "vertical-position": "center",
                  "text-shadow": "0 2px 14px rgba(0,0,0,0.45)"}}, "z-index": 20}}
   (optional settings: "font-style": "italic", "letter-spacing": "0.1em", "line-height": "1.1"). font-size in vw of the 1080 px width:
   the measured text height in px / 10.8 * 0.75 is a good start. Pick the closest Google Font from the close-up (e.g. Playfair Display,
   Cormorant Garamond, Great Vibes, Dancing Script, Montserrat, Poppins, Bebas Neue, Pacifico, Lora). Text animation "style":
   "001" no animation, "002" fade, "003" word by word, "005" jumping letters, "006" letters revealing (typewriter-like).
   Never "004". Add "fade-in" / "fade-out" (seconds) when the text fades.
7. A title or frame that stays while the pictures change goes into "persistent_elements" ONCE (with the "fade-in" it has at the very
   start). We copy it into every scene (first scene keeps the fade, later scenes get none), so do NOT repeat it inside scenes.
8. Darkened photos (a title on a dimmed photo), gradients, shapes, borders, glows, simple decorations: an "html" element with inline
   CSS and PIXEL sizes on the div (e.g. <div style="width:1080px;height:1920px;background:rgba(0,0,0,0.22)"></div>), "position":
   "custom", x/y/width/height, a "z-index" between the photo (1) and the text (20). No <script>, no external links, max 6000 chars.
9. Do NOT copy: QR codes, app adverts, watermarks, logos, brand names, copyrighted artwork or stickers of known characters.
10. The song is added by us: keep exactly one top-level element {{"type": "audio", "src": "{{{{audio}}}}"}} and nothing else at the top level.

FORMAT RULES (a checker rejects anything else):
- Top level fields allowed: "comment", "resolution", "width", "height", "quality", "cache", "fps", "draft", "scenes", "elements".
- Every scene: "duration" a NUMBER from {native.MIN_SCENE_SEC} to {native.MAX_SCENE_SEC}, "elements" a non-empty list, optional
  "background-color", optional "transition" {{"style": <allowed style>, "duration": 0.3-1.5}}.
- Element types: image, text, html, audio (and video / component only with an existing https link). No "iterate", "condition",
  "variables", "template", no expressions like {{{{ x > 1 }}}}. The ONLY placeholders are {{{{photo_N}}}}, {{{{name}}}}, {{{{sender}}}},
  {{{{fun_fact}}}}, {{{{occasion}}}}, {{{{audio}}}}, {{{{background}}}}, written exactly like that.
- Text max {native.MAX_TEXT} characters. Never invent web links; never use http://.
"""


@dataclass
class Design:
    breakdown: dict[str, Any]
    form: dict[str, Any]
    movie: dict[str, Any] | None
    errors: list[str] = field(default_factory=list)


class DesignError(RuntimeError):
    pass


def _data_url(jpeg: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()


def _for_grok(measurements: dict[str, Any]) -> dict[str, Any]:
    """The measurements without noise Grok does not need."""
    m = copy.deepcopy(measurements)
    for sh in m.get("shots", []):
        sh.pop("brightness", None)
        if sh.get("motion", {}).get("kind") == "static":
            sh["motion"] = {"kind": "static"}
    return m


def messages(measurements: dict[str, Any], images: list[tuple[str, bytes]], *, bpm: float | None) -> list[dict[str, Any]]:
    """The user turn: measurements + tempo as text, then every picture (named, so Grok can refer to them)."""
    tempo = f"{bpm:.0f} BPM (measured from the audio in the admin's browser)" if bpm else "not measured"
    text = (
        "Reverse engineer this video into a Geetzy template.\n\n"
        f"Song tempo of the reference: {tempo}.\n"
        f"Pictures attached, in order: {', '.join(name for name, _ in images)}.\n\n"
        "MEASUREMENTS (canvas 1080 x 1920, seconds):\n" + json.dumps(_for_grok(measurements), separators=(",", ":"))
    )
    content: list[dict[str, Any]] = [{"type": "text", "text": text}]
    for _name, jpeg in images:
        content.append({"type": "image_url", "image_url": {"url": _data_url(jpeg), "detail": "high"}})
    return [{"role": "user", "content": content}]


def parse(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as e:
        # a reply cut off or wrapped in prose: take the outermost object
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start < 0 or end <= start:
            raise DesignError(f"Grok did not return JSON ({e}).") from e
        try:
            data = json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError as e2:
            raise DesignError(f"Grok returned broken JSON ({e2}). Try again.") from e2
    if not isinstance(data, dict):
        raise DesignError("Grok did not return a JSON object.")
    return data


def _is_marker(src: Any, name: str) -> bool:
    return isinstance(src, str) and src.replace(" ", "") == "{{" + name + "}}"


def expand_persistent(movie: dict[str, Any], persistent: Any) -> dict[str, Any]:
    """Copies the title (and other fixed layers) into every scene: first scene as given, later scenes without fades."""
    if not isinstance(persistent, list) or not isinstance(movie.get("scenes"), list):
        return movie
    keep = [e for e in persistent if isinstance(e, dict) and e.get("type") in ("text", "html", "image")
            and not str(e.get("src", "")).replace(" ", "").startswith("{{photo_")][:8]
    if not keep:
        return movie
    for i, scene in enumerate(movie["scenes"]):
        if not isinstance(scene, dict) or not isinstance(scene.get("elements"), list):
            continue
        for el in keep:
            copy_el = copy.deepcopy(el)
            if i:  # later scenes: already on screen, so no entrance
                for key in ("start", "fade-in", "duration"):
                    copy_el.pop(key, None)
            copy_el.pop("fade-out", None)  # it stays until the end of each scene; the next scene shows the same thing
            scene["elements"].append(copy_el)
    return movie


def tidy(movie: Any) -> Any:
    """Small, safe clean-ups that Grok often gets wrong. Everything else is left to the validator."""
    if not isinstance(movie, dict):
        return movie
    for key in list(movie):
        if key not in native.TOP_KEYS:
            movie.pop(key)
    movie.update({"resolution": "custom", "width": native.CANVAS[0], "height": native.CANVAS[1]})
    top = [e for e in movie.get("elements") or [] if isinstance(e, dict) and e.get("type") == "audio" and _is_marker(e.get("src"), "audio")]
    movie["elements"] = top[:1] or [{"type": "audio", "src": "{{audio}}"}]
    for scene in movie.get("scenes") or []:
        if not isinstance(scene, dict):
            continue
        if isinstance(scene.get("duration"), (int, float)) and not isinstance(scene["duration"], bool):
            scene["duration"] = round(min(native.MAX_SCENE_SEC, max(native.MIN_SCENE_SEC, float(scene["duration"]))), 3)
        for el in scene.get("elements") or []:
            if isinstance(el, dict) and el.get("type") == "image" and isinstance(el.get("src"), str) \
                    and el["src"].replace(" ", "").startswith("{{photo_"):
                el["src"] = el["src"].replace(" ", "")
                el.pop("resize", None)
                el.pop("pan", None)
    return movie


def photos_used(movie: Any) -> int:
    nums = [int(m) for m in re.findall(r"\{\{\s*photo_(\d{1,2})\s*\}\}", json.dumps(movie))] if movie else []
    return max(nums) if nums else 0


def normalise_form(form: Any, *, measurements: dict[str, Any], movie: Any, bpm: float | None) -> dict[str, Any]:
    f = form if isinstance(form, dict) else {}
    name = " ".join(str(f.get("name") or "Reverse engineered template").split())[:60]
    description = " ".join(str(f.get("description") or "").split())[:300]
    style = f.get("style") if f.get("style") in STYLES else "genz"
    prompt = " ".join(str(f.get("song_prompt") or "").split())
    if bpm and not re.search(r"\b\d{2,3}\s*bpm\b", prompt, re.I):
        prompt = f"{prompt.rstrip('. ')}. About {bpm:.0f} BPM.".lstrip(". ")
    photos = max(1, min(native.MAX_PHOTO_NUMBER, photos_used(movie) or 1))
    usable = float(measurements.get("usable_duration") or 15)
    if isinstance(movie, dict) and isinstance(movie.get("scenes"), list):
        total = sum(s.get("duration", 0) for s in movie["scenes"] if isinstance(s, dict) and isinstance(s.get("duration"), (int, float)))
        usable = total or usable
    duration = int(min(MAX_SEC, max(MIN_SEC, round(usable))))
    return {"name": name, "description": description, "style": style, "song_prompt": prompt[:MAX_SONG_PROMPT],
            "photos_min": photos, "photos_max": photos, "duration_sec": duration, "song_mode": "ai", "bpm": round(bpm) if bpm else None}


def build(reply_text: str, *, measurements: dict[str, Any], bpm: float | None) -> Design:
    """Grok's reply -> breakdown, form and a tidied, validated template."""
    data = parse(reply_text)
    movie = data.get("template")
    if isinstance(movie, dict):
        movie = tidy(expand_persistent(movie, data.get("persistent_elements")))
    breakdown = data.get("breakdown") if isinstance(data.get("breakdown"), dict) else {}
    form = normalise_form(data.get("form"), measurements=measurements, movie=movie, bpm=bpm)
    if not isinstance(movie, dict):
        return Design(breakdown=breakdown, form=form, movie=None, errors=["Grok did not return a template."])
    n = form["photos_max"]
    errors = native.validate(movie, photos_min=n, photos_max=n)
    return Design(breakdown=breakdown, form=form, movie=movie, errors=errors)
