"""One-off (2026-11-27): turn the templates saved in JSON2Video JSON into Shotstack JSON.

    .venv\\Scripts\\python.exe -m scripts.convert_templates_to_shotstack            # dry run: shows what would change
    .venv\\Scripts\\python.exe -m scripts.convert_templates_to_shotstack --apply    # saves, then asks for a new preview

What it does per template whose movie_json is not Shotstack yet:
- native JSON2Video JSON (scenes + elements): scenes are laid one after another, photos / texts / images / videos become clips
  (pixel boxes kept, zoom -> zoom effect on full-width photos, fades -> fade transitions, text styles -> text entrances,
  scene colours -> a full-screen shape). html layers are DROPPED (Shotstack does not draw CSS art) and listed, so the admin
  can redraw them with shapes. The result must pass shotstack_template.validate, else nothing is saved for that template.
- the older compact format (elements with "box"): not converted. The template is set to draft so the app stops showing it;
  rebuild it in the admin from a starter.
- Birthday pack templates (made from presets) are skipped: re-run `python -m scripts.seed_birthday_pack` for those.

Idempotent: a template that already has Shotstack JSON is left alone.
"""
import sys
from typing import Any

from app.db import db
from app.video import presets as P
from app.video import shotstack_template as st
from app.video.shotstack import box

PACK = {p["name"] for p in P.PRESETS}
STYLE_IN = {"002": "fade", "003": "fade", "004": "reveal", "005": "slideUp", "006": "reveal"}


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _vw_px(size: Any, default: float = 60) -> int:
    s = str(size or "").strip()
    try:
        if s.endswith("vw"):
            return round(float(s[:-2]) * 10.8)
        if s.endswith("px"):
            return round(float(s[:-2]))
        return round(float(s))
    except ValueError:
        return round(default)


def _timing(el: dict, scene_dur: float) -> tuple[float, float | None]:
    start = float(el["start"]) if _num(el.get("start")) and el["start"] > 0 else 0.0
    dur = float(el["duration"]) if _num(el.get("duration")) and el["duration"] > 0 else None
    if dur is not None:
        dur = min(dur, max(0.1, scene_dur - start))
    return start, dur


def _transition(el: dict, text_style: str | None = None) -> dict:
    tr: dict[str, str] = {}
    if text_style in STYLE_IN:
        tr["in"] = STYLE_IN[text_style]
    elif _num(el.get("fade-in")) and el["fade-in"] >= 0.2:
        tr["in"] = "fade"
    if _num(el.get("fade-out")) and el["fade-out"] >= 0.2:
        tr["out"] = "fade"
    return tr


def _image(el: dict, scene_dur: float) -> dict | None:
    clip: dict[str, Any] = {"asset": {"type": "image", "src": el["src"]}, "fit": "cover"}
    has_box = all(_num(el.get(k)) for k in ("width", "height"))
    if has_box and (el["width"], el["height"]) != (P.W, P.H):
        clip.update(box(el.get("x", 0) or 0, el.get("y", 0) or 0, el["width"], el["height"]))
    zoom = el.get("zoom")
    if _num(zoom) and zoom and (not has_box or el["width"] >= P.W):
        clip["effect"] = ("zoomIn" if zoom >= 4 else "zoomInSlow") if zoom > 0 else ("zoomOut" if zoom <= -4 else "zoomOutSlow")
    if tr := _transition(el):
        clip["transition"] = tr
    start, dur = _timing(el, scene_dur)
    z = el.get("z-index", 1) if _num(el.get("z-index")) else 1
    return P._layer(clip, z, start=start, dur=dur)


def _text(el: dict, scene_dur: float) -> dict:
    s = el.get("settings") or {}
    family = s.get("font-family") or "Montserrat"
    family = P.BUILTIN_FONTS.get(family, family if family in P.FONT_FILES else "Montserrat ExtraBold")
    hexc, alpha = P._color(s.get("color") or "#FFFFFF")
    w = el["width"] if _num(el.get("width")) else P.W - 80
    h = el["height"] if _num(el.get("height")) else 200
    x = el.get("x", (P.W - w) / 2) if _num(el.get("x")) else (P.W - w) / 2
    y = el.get("y", (P.H - h) / 2) if _num(el.get("y")) else (P.H - h) / 2
    try:
        weight = int(str(s.get("font-weight") or "700"))
    except ValueError:
        weight = 700
    asset = {"type": "text", "text": el["text"],
             "font": {"family": family, "size": _vw_px(s.get("font-size")), "color": hexc, "weight": weight, "lineHeight": 1.0},
             "alignment": {"horizontal": s.get("text-align") if s.get("text-align") in ("left", "right") else "center",
                           "vertical": "center"},
             "width": round(w), "height": round(h)}
    clip: dict[str, Any] = {"asset": asset, **P._pos(x, y, w, h)}
    if alpha < 1:
        clip["opacity"] = alpha
    if tr := _transition(el, el.get("style")):
        clip["transition"] = tr
    start, dur = _timing(el, scene_dur)
    z = el.get("z-index", 20) if _num(el.get("z-index")) else 20
    return P._layer(clip, z, start=start, dur=dur)


def convert(movie: dict) -> tuple[dict, list[str]]:
    """JSON2Video native JSON -> (Shotstack JSON, notes about what was left out)."""
    notes: list[str] = []
    scenes = []
    for i, sc in enumerate(movie.get("scenes") or [], 1):
        dur = float(sc.get("duration") or 3)
        layers: list[dict] = []
        for el in sc.get("elements") or []:
            kind = el.get("type")
            if kind == "image" and el.get("src"):
                layers.append(_image(el, dur))
            elif kind == "text" and el.get("text"):
                layers.append(_text(el, dur))
            elif kind == "video" and str(el.get("src", "")).startswith("https://"):
                start, d = _timing(el, dur)
                layers.append(P._layer({"asset": {"type": "video", "src": el["src"], "volume": 0}, "fit": "cover"}, el.get("z-index", 0) or 0,
                                       start=start, dur=d))
            elif kind == "html":
                notes.append(f"scene {i}: an html decoration was left out (redraw it with shapes)")
            elif kind:
                notes.append(f"scene {i}: a '{kind}' element was left out")
        tr = (sc.get("transition") or {}).get("style") if isinstance(sc.get("transition"), dict) else None
        scenes.append(P._scene(dur, layers, bg=sc.get("background-color") or "#000000", transition=tr))
    if not scenes:
        raise ValueError("no scenes")
    out = P._movie(scenes)
    total = round(sum(s["duration"] for s in scenes), 3)
    voices = [el for el in movie.get("elements") or [] if el.get("type") == "voice" and el.get("text")]
    if voices:
        out["timeline"]["tracks"].insert(0, {"clips": [
            {"asset": {"type": "text-to-speech", "text": v["text"], "voice": "Kajal"}, "start": float(v.get("start", v.get("at", 0)) or 0),
             "length": "auto"} for v in voices[:3]]})
    for el in movie.get("elements") or []:
        if el.get("type") in ("text", "image") and (el.get("text") or el.get("src")) and "{{audio}}" not in str(el.get("src", "")):
            ly = _text(el, total) if el["type"] == "text" else _image(el, total)
            out["timeline"]["tracks"].insert(0, {"clips": [{**ly["clip"], "start": 0, "length": total}]})
        elif el.get("type") == "html":
            notes.append("an html layer over the whole video was left out")
    return out, notes


def main(apply: bool) -> None:
    rows = db().table("templates").select("id,name,status,photos_min,photos_max,movie_json").not_.is_("movie_json", "null").execute().data
    for t in rows:
        m = t["movie_json"]
        if st.is_shotstack(m):
            print(f"= {t['id']} {t['name']}: already Shotstack")
            continue
        if t["name"] in PACK:
            print(f"· {t['id']} {t['name']}: Birthday pack / starter, re-seed it with scripts.seed_birthday_pack")
            continue
        compact = any(isinstance(e, dict) and "box" in e for sc in m.get("scenes") or [] for e in sc.get("elements") or [])
        if compact:
            print(f"! {t['id']} {t['name']} ({t['status']}): old compact format, cannot be converted -> set to draft")
            if apply:
                db().table("templates").update({"status": "draft"}).eq("id", t["id"]).execute()
            continue
        try:
            new, notes = convert(m)
        except Exception as e:  # noqa: BLE001
            print(f"x {t['id']} {t['name']}: conversion failed: {e}")
            continue
        errs = st.validate(new, photos_min=t["photos_min"], photos_max=t["photos_max"])
        if errs:
            print(f"x {t['id']} {t['name']}: converted design is not valid: {errs[:3]}")
            continue
        print(f"+ {t['id']} {t['name']}: converted ({len(st._clips(new))} clips)" + "".join(f"\n    - {n}" for n in notes))
        if apply:
            db().table("templates").update({"movie_json": new, "preview_status": "queued", "preview_error": None}).eq("id", t["id"]).execute()
    if not apply:
        print("\nDry run. Add --apply to save.")


if __name__ == "__main__":
    main("--apply" in sys.argv)
