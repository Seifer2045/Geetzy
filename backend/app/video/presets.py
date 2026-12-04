"""Starter templates in Shotstack JSON (1080 x 1920), so the admin can begin without Shotstack Studio.

Each one is a full design: an animated intro, photo scenes with different layouts and transitions, captions, a closing card,
and the placeholders the backend swaps for every gift (see shotstack_template.py):
  {{photo_1}}…  {{name}} {{sender}} {{fun_fact}} {{occasion}}  {{audio}}

The designs are written as SCENES (a few seconds each, with layers and a z order) because that is how a designer thinks.
`_movie` lays the scenes one after another and turns the layers into Shotstack tracks (higher z = earlier track = on top).
A template written for 5 photos also works with 3: Shotstack has no scenes to drop, so photos 4 and 5 reuse photos 1 and 2.

Only what a real Shotstack render draws well (tested on stage, 2026-11-27):
- text assets with Google Fonts loaded through `timeline.fonts`; text entrances are clip transitions (reveal, slideUp, fade, zoom);
- photos: in a box (`fit: cover` + width/height) they stay still, because a zoom effect grows the whole box past its frame;
  full-width photos zoom in / out;
- decorations are `shape` clips (rectangles, circles, rotated strips) with colour + opacity: frames, glows, rays, sparkles,
  confetti, balloons, polaroid cards. Never with a slide effect: Shotstack slide effects drop the clip's own position. html is NOT used: Shotstack's html does not draw CSS gradients or boxes.
"""
import random
import re
from typing import Any

from .shotstack import box

W, H = 1080, 1920
SHADOW = ""  # Shotstack text has no shadow; kept so the scene code below stays readable

# Text entrances (the old text styles): 002 fade, 003 word by word, 004 letters, 005 jumping letters, 006 revealing letters.
FADE, WORDS, LETTERS, JUMP, REVEAL = "002", "003", "004", "005", "006"
_TEXT_IN = {FADE: "fade", WORDS: "fade", LETTERS: "reveal", JUMP: "slideUp", REVEAL: "reveal"}

# Google Fonts used by the starters (one file each; the TTF is loaded by Shotstack from timeline.fonts).
_GF = "https://github.com/google/fonts/raw/main/ofl/"
FONT_FILES = {
    "Playfair Display": _GF + "playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf",
    "Dancing Script": _GF + "dancingscript/DancingScript%5Bwght%5D.ttf",
    "Great Vibes": _GF + "greatvibes/GreatVibes-Regular.ttf",
    "Cormorant Garamond": _GF + "cormorantgaramond/CormorantGaramond%5Bwght%5D.ttf",
    "Oswald": _GF + "oswald/Oswald%5Bwght%5D.ttf",
    "Poppins": _GF + "poppins/Poppins-ExtraBold.ttf",
}
BUILTIN_FONTS = {"Montserrat": "Montserrat ExtraBold"}

_RGBA = re.compile(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)")


def _color(c: str) -> tuple[str, float]:
    """'#AABBCC' or 'rgba(r,g,b,a)' -> ('#AABBCC', opacity)."""
    m = _RGBA.fullmatch(c.strip())
    if m:
        r, g, b, a = m.groups()
        return f"#{int(r):02X}{int(g):02X}{int(b):02X}", round(float(a) if a is not None else 1.0, 3)
    return c, 1.0


# ───────────────────────────────────────────────────────────── layers
# A layer = {"clip": <Shotstack clip without start/length>, "z": number, "start": seconds into the scene, "dur": seconds or None}

def _layer(clip: dict, z: float, *, start: float = 0.0, dur: float | None = None) -> dict[str, Any]:
    return {"clip": clip, "z": z, "start": start, "dur": dur}


def _shape_clip(kind: str, w: float, h: float, color: str, *, opacity: float | None = None, radius: float = 0,
                stroke: tuple[str, float] | None = None) -> dict:
    hexc, alpha = _color(color)
    asset: dict[str, Any] = {"type": "shape", "shape": kind, "width": round(w), "height": round(h),
                             "fill": {"color": hexc, "opacity": round(alpha if opacity is None else opacity, 3)}}
    if kind == "circle":
        asset["circle"] = {"radius": round(min(w, h) / 2)}
    else:
        asset["rectangle"] = {"width": round(w), "height": round(h), "cornerRadius": round(radius)}
    if stroke:
        sc, sa = _color(stroke[0])
        asset["stroke"] = {"color": sc, "width": round(stroke[1])}
        if sa < 1:
            asset["fill"]["opacity"] = 0
    return {"asset": asset}


def _rect(x: float, y: float, w: float, h: float, color: str, z: float, *, radius: float = 0, opacity: float | None = None,
          angle: float = 0, **extra: Any) -> dict[str, Any]:
    clip = {**_shape_clip("rectangle", w, h, color, opacity=opacity, radius=radius), **_pos(x, y, w, h), **extra}
    if angle:
        clip["transform"] = {"rotate": {"angle": angle}}
    return _layer(clip, z)


def _circle(cx: float, cy: float, r: float, color: str, z: float, *, opacity: float | None = None, **extra: Any) -> dict[str, Any]:
    clip = {**_shape_clip("circle", 2 * r, 2 * r, color, opacity=opacity), **_pos(cx - r, cy - r, 2 * r, 2 * r), **extra}
    return _layer(clip, z)


def _pos(x: float, y: float, w: float, h: float) -> dict:
    b = box(x, y, w, h)
    return {"position": b["position"], "offset": b["offset"]}


def _text(text: str, y: int, h: int, size_vw: float, color: str, *, font: str = "Poppins", weight: str = "800", style: str = WORDS,
          x: int = 40, w: int = 1000, fade_in: float = 0.4, fade_out: float = 0.3, start: float | None = None,
          shadow: str = SHADOW, z: int = 20, spacing: str | None = None) -> dict[str, Any]:
    family = BUILTIN_FONTS.get(font, font if font in FONT_FILES else "Montserrat ExtraBold")
    hexc, alpha = _color(color)
    asset = {"type": "text", "text": text,
             "font": {"family": family, "size": round(size_vw * W / 100), "color": hexc, "weight": int(weight), "lineHeight": 1.0},
             "alignment": {"horizontal": "center", "vertical": "center"}, "width": w, "height": h}
    clip: dict[str, Any] = {"asset": asset, **_pos(x, y, w, h)}
    if alpha < 1:
        clip["opacity"] = alpha
    tr: dict[str, str] = {}
    if style in _TEXT_IN and fade_in:
        tr["in"] = _TEXT_IN[style]
    if fade_out:
        tr["out"] = "fade"
    if tr:
        clip["transition"] = tr
    # a staggered entrance: the text comes in a moment after the scene starts
    return _layer(clip, z, start=start if start is not None else (max(0.0, fade_in - 0.3) if fade_in > 0.45 else 0.0))


def _photo(k: int, x: int, y: int, w: int, h: int, *, zoom: int = 3, fade_in: float = 0.3) -> list[dict[str, Any]]:
    """A user photo in a box. Only a full-width photo moves (zoom > 0 pushes in, < 0 pulls back): a zoom grows the whole box."""
    clip: dict[str, Any] = {"asset": {"type": "image", "src": f"{{{{photo_{k}}}}}"}, "fit": "cover"}
    if (x, y, w, h) != (0, 0, W, H):
        clip.update(box(x, y, w, h))
    if w >= W and zoom:
        clip["effect"] = ("zoomIn" if zoom >= 4 else "zoomInSlow") if zoom > 0 else ("zoomOut" if zoom <= -4 else "zoomOutSlow")
    if fade_in >= 0.2:
        clip["transition"] = {"in": "fade"}
    return [_layer(clip, 1)]


def _frame(x: int, y: int, w: int, h: int, color: str, glow: str, *, radius: int = 28, border: int = 12) -> list[dict[str, Any]]:
    """A coloured border with a soft glow, drawn BEHIND the photo box (the photo covers the middle)."""
    pad = 26
    return [
        _rect(x - border - pad, y - border - pad, w + 2 * (border + pad), h + 2 * (border + pad), glow, 0.3,
              radius=radius + pad, opacity=_color(glow)[1] * 0.45),
        _rect(x - border, y - border, w + 2 * border, h + 2 * border, color, 0.5, radius=radius),
    ]


def _round(x: int, y: int, w: int, h: int, bg: str, ring: str, glow: str, *, border: int = 10) -> list[dict[str, Any]]:
    """Turns a photo box into a circle: a thick ring in the scene colour covers the corners, a glowing ring sits on the edge."""
    cx, cy, r = x + w / 2, y + h / 2, min(w, h) / 2
    cover = ((w / 2) ** 2 + (h / 2) ** 2) ** 0.5 - r + 40  # how far the corners reach past the circle
    mask_r = r + cover / 2
    mask = {**_shape_clip("circle", 2 * (mask_r + cover / 2), 2 * (mask_r + cover / 2), bg, opacity=0, stroke=(bg, cover)),
            **_pos(cx - mask_r - cover / 2, cy - mask_r - cover / 2, 2 * (mask_r + cover / 2), 2 * (mask_r + cover / 2))}
    mask["asset"]["circle"] = {"radius": round(mask_r)}
    ring_clip = {**_shape_clip("circle", 2 * r, 2 * r, ring, opacity=0, stroke=(ring, border)), **_pos(cx - r, cy - r, 2 * r, 2 * r)}
    ring_clip["asset"]["fill"]["opacity"] = 0
    halo_r = r + border
    halo = {**_shape_clip("circle", 2 * halo_r, 2 * halo_r, glow, opacity=0, stroke=(glow, 22)), **_pos(cx - halo_r, cy - halo_r, 2 * halo_r, 2 * halo_r)}
    halo["asset"]["fill"]["opacity"] = 0
    return [_layer(mask, 4), _layer(halo, 4.5), _layer(ring_clip, 5)]


def _glow(top: str, bottom: str, at: str = "50% 38%", *, zoom: int = 0) -> list[dict[str, Any]]:
    """A soft light on a dark scene: three see-through circles of the light colour, biggest first. `zoom` makes it breathe."""
    px, py = (float(v.strip("%")) / 100 for v in at.split())
    cx, cy = px * W, py * H
    hexc, alpha = _color(top)
    extra = {"effect": "zoomInSlow"} if zoom else {}
    rings = ((1000, 0.10), (820, 0.10), (640, 0.12), (470, 0.14), (310, 0.16))  # many faint circles = a soft edge
    return [_circle(cx, cy, r, hexc, 0, opacity=round(alpha * a, 3), **extra) for r, a in rings]


def _rays(color: str, *, cy: int = 760, z: int = 1) -> list[dict[str, Any]]:
    """Soft light rays bursting from behind a title: thin strips through one point, turned at even angles."""
    hexc, alpha = _color(color)
    return [_rect(W / 2 - 1300, cy - 9, 2600, 18, hexc, 0.2, opacity=round(min(1.0, alpha * 0.7), 3), angle=a,
                  transition={"in": "fade"}) for a in range(0, 180, 30)]


def _sparkles(color: str, *, seed: int, n: int = 24, avoid: tuple[int, int, int, int] | None = None, z: int = 8,
              zoom: int = 2, fade_in: float = 0.5) -> list[dict[str, Any]]:
    """Dust: glowing dots and diamond stars scattered over the canvas (never over `avoid`, the photo box).

    Positions come from a fixed seed, so a preset is always the same JSON. Half as many pieces as the old html version
    (every piece is a clip)."""
    rnd = random.Random(seed)
    hexc, alpha = _color(color)
    out: list[dict[str, Any]] = []
    count = max(4, n // 2)
    while len(out) < count:
        px, py = rnd.randint(20, W - 60), rnd.randint(20, H - 60)
        if avoid:
            ax, ay, aw, ah = avoid
            if ax - 40 < px < ax + aw + 10 and ay - 40 < py < ay + ah + 10:
                continue
        if len(out) % 4 == 0:
            s = rnd.randint(22, 36)
            out.append(_rect(px, py, s, s, hexc, z, opacity=alpha, angle=45, transition={"in": "fade", "out": "fade"}))
        else:
            s = rnd.randint(6, 16)
            out.append(_circle(px, py, s / 2, hexc, z, opacity=round(alpha * rnd.choice((0.45, 0.7, 0.95)), 3),
                               transition={"in": "fade"}))
    return out


def _shade(color_rgb: str, *, y: int = 1100, h: int = 820, strength: float = 0.95) -> list[dict[str, Any]]:
    """A dark fade at the bottom of a photo so the caption is readable: sixteen faint strips stacked, darker towards the bottom."""
    r, g, b = (int(v) for v in color_rgb.split(","))
    hexc = f"#{r:02X}{g:02X}{b:02X}"
    return [_rect(0, y + i * h / 16, W, h - i * h / 16, hexc, 4, opacity=round(strength * 0.1, 3)) for i in range(16)]


def _card(x: int, y: int, w: int, h: int, *, color: str = "#FFFFFF", border: int = 18, bottom: int = 0, radius: int = 6,
          shadow: str = "rgba(0,0,0,0.35)") -> list[dict[str, Any]]:
    """A paper card / polaroid behind a photo box (a thicker bottom for a polaroid), with a soft drop shadow."""
    sc, sa = _color(shadow) if shadow.startswith("rgb") else ("#000000", 0.3)
    return [
        _rect(x - border + 6, y - border + 16, w + 2 * border, h + 2 * border + bottom, sc, 0.2, radius=radius, opacity=sa * 0.8),
        _rect(x - border, y - border, w + 2 * border, h + 2 * border + bottom, color, 0.5, radius=radius, transition={"in": "fade"}),
    ]


def _tape(x: int, y: int, *, angle: int, color: str = "rgba(255,240,200,0.75)") -> dict[str, Any]:
    """A strip of washi tape holding a polaroid."""
    return _rect(x, y, 220, 60, color, 6, angle=angle)


def _dim(strength: float = 0.22, *, z: int = 2) -> dict[str, Any]:
    """A see-through black layer over a full-screen photo (keeps a white title readable)."""
    return _rect(0, 0, W, H, "#000000", z, opacity=strength)


def _paper(rust: str = "#C0825A") -> list[dict[str, Any]]:
    """Old paper: a warm vignette and a pale light in the middle."""
    return [_rect(0, 0, W, H, rust, 0, opacity=0.14), *_glow("rgba(255,255,255,0.9)", "", "50% 40%")]


def _balloons(colors: list[str], *, seed: int, n: int = 7, z: int = 3,
              avoid: tuple[int, int, int, int] | None = None) -> list[dict[str, Any]]:
    """Balloons on strings along the bottom and sides, fading in. Never over `avoid` (the photo box)."""
    rnd = random.Random(seed)
    out: list[dict[str, Any]] = []
    made, tries = 0, 0
    while made < n and tries < 400:
        tries += 1
        c = colors[made % len(colors)]
        bw = rnd.randint(110, 170)
        bx = rnd.choice((rnd.randint(-20, 200), rnd.randint(W - 340, W - 100))) if made % 3 else rnd.randint(-20, W - 150)
        by = rnd.randint(1380, 1780) if made % 3 == 0 else rnd.randint(120, 1700)
        if avoid:
            ax, ay, aw, ah = avoid
            if bx < ax + aw + 20 and bx + bw > ax - 20 and by < ay + ah + 20 and by + bw + 180 > ay - 20:
                continue
        made += 1
        rise = {"transition": {"in": "fade"}}  # no slide effect: Shotstack slide effects drop the clip's own position
        r = bw / 2
        out += [
            _rect(bx + r - 1, by + bw - 6, 3, 180, "#FFFFFF", z, opacity=0.7, **rise),
            _circle(bx + r, by + r, r, c, z + 0.01, **rise),
            _circle(bx + r * 0.62, by + r * 0.56, r * 0.18, "#FFFFFF", z + 0.02, opacity=0.8, **rise),
        ]
    return out


def _confetti(colors: list[str], *, seed: int, n: int = 46, avoid: tuple[int, int, int, int] | None = None,
              z: int = 8) -> list[dict[str, Any]]:
    """Paper confetti: small tilted strips and dots in party colours (never over `avoid`, the photo box)."""
    rnd = random.Random(seed)
    out: list[dict[str, Any]] = []
    count = max(6, n // 2)
    while len(out) < count:
        px, py = rnd.randint(0, W - 30), rnd.randint(0, H - 30)
        if avoid:
            ax, ay, aw, ah = avoid
            if ax - 30 < px < ax + aw and ay - 30 < py < ay + ah:
                continue
        c = rnd.choice(colors)
        fall = {"transition": {"in": "fade", "out": "fade"}}  # no slide effect (it would drop the position)
        if len(out) % 3:
            out.append(_rect(px, py, rnd.randint(12, 20), rnd.randint(30, 46), c, z, radius=3, angle=rnd.randint(-70, 70), **fall))
        else:
            s = rnd.randint(12, 22)
            out.append(_circle(px + s / 2, py + s / 2, s / 2, c, z, **fall))
    return out


def _cake(x: int, y: int) -> list[dict[str, Any]]:
    """A layered cake with three glowing candles (520 x 520 box, top-left at x, y)."""
    out = [
        _rect(x + 60, y + 300, 400, 180, "#5A2F16", 4, radius=24),
        _rect(x + 60, y + 300, 400, 34, "#F7E3C0", 4.1, radius=14),
        _rect(x + 120, y + 190, 280, 130, "#6A3A1C", 4, radius=20),
        _rect(x + 120, y + 190, 280, 28, "#F7E3C0", 4.1, radius=12),
    ]
    for cx, c in ((188, "#F2C14E"), (260, "#FF8FA3"), (332, "#9AD8FF")):
        out += [
            _rect(x + cx - 8, y + 110, 16, 84, c, 4.2, radius=6),
            _circle(x + cx, y + 86, 46, "#FFAA3C", 4.3, opacity=0.3),
            _circle(x + cx, y + 88, 18, "#FFB23F", 4.4),
            _circle(x + cx, y + 94, 9, "#FFF6C8", 4.5),
        ]
    return out


# ───────────────────────────────────────────────────────────── scenes -> Shotstack timeline
_TRANSITION = {  # the old scene transition names -> Shotstack clip transitions
    "fade": "fade", "dissolve": "fade", "fadeblack": "fade", "fadewhite": "fade", "fadegrays": "fade",
    "slideleft": "slideLeft", "slideright": "slideRight", "slideup": "slideUp", "slidedown": "slideDown",
    "wipeleft": "wipeLeft", "wiperight": "wipeRight", "circleopen": "zoom", "radial": "zoom", "hlslice": "carouselLeft",
    "pixelize": "fade", "smoothleft": "carouselLeft", "smoothright": "carouselRight",
}


def _flat(items: list) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for it in items:
        out += _flat(it) if isinstance(it, list) else [it]
    return out


def _scene(duration: float, elements: list, *, bg: str, transition: str | None = None, tr_sec: float = 0.7) -> dict[str, Any]:
    layers = [_rect(0, 0, W, H, bg, -100)] + _flat(elements)
    return {"duration": duration, "layers": layers, "transition": _TRANSITION.get(transition or "", "fade" if transition else None)}


def _movie(scenes: list[dict[str, Any]], *, background: str | None = None) -> dict[str, Any]:
    """Scenes one after another -> {"timeline": {...}}. Layers become clips; one track per z level (higher z first = on top).
    Clips of one z level may overlap in time on their track."""
    by_z: dict[float, list[dict]] = {}
    fonts: set[str] = set()
    t = 0.0
    for sc in scenes:
        for ly in sc["layers"]:
            clip = dict(ly["clip"])
            start = round(t + ly["start"], 3)
            length = round(ly["dur"] if ly["dur"] is not None else sc["duration"] - ly["start"], 3)
            clip = {**clip, "start": start, "length": max(0.1, length)}
            if sc["transition"] and ly["start"] == 0 and "in" not in (clip.get("transition") or {}):
                clip["transition"] = {**(clip.get("transition") or {}), "in": sc["transition"]}
            by_z.setdefault(ly["z"], []).append(clip)
            fam = clip["asset"].get("font", {}).get("family") if clip["asset"].get("type") == "text" else None
            if fam in FONT_FILES:
                fonts.add(fam)
        t += sc["duration"]
    tracks = [{"clips": sorted(by_z[z], key=lambda c: c["start"])} for z in sorted(by_z, reverse=True)]
    tracks.append({"clips": [{"asset": {"type": "audio", "src": "{{audio}}"}, "start": 0, "length": round(t, 3)}]})
    timeline: dict[str, Any] = {"background": background or scenes[0]["layers"][0]["clip"]["asset"]["fill"]["color"], "tracks": tracks}
    if fonts:
        timeline["fonts"] = [{"src": FONT_FILES[f]} for f in sorted(fonts)]
    return {"timeline": timeline}


# ───────────────────────────────────────────────────────────── 1. Royal Birthday (gold / maroon, Bollywood)
def _royal_birthday() -> dict[str, Any]:
    bg, gold, cream, glow = "#3A0A12", "#F6D27A", "#FFF2CC", "rgba(246,210,122,0.55)"
    light = "rgba(246,196,90,0.38)"
    return _movie([
        _scene(3.0, [
            _glow(light, bg, zoom=2), _rays("rgba(246,210,122,0.16)", cy=780), _sparkles(gold, seed=11),
            _text("HAPPY", 560, 150, 9, gold, font="Playfair Display", weight="700", style=REVEAL, fade_in=0.2, spacing="0.3em"),
            _text("BIRTHDAY", 700, 190, 13, cream, font="Playfair Display", weight="800", style=JUMP, fade_in=0.4),
            _text("{{name}}", 930, 170, 9.5, gold, font="Dancing Script", weight="700", style=JUMP, fade_in=0.9),
        ], bg=bg),
        _scene(2.5, [
            _glow("rgba(246,196,90,0.22)", bg, "50% 30%"),
            _photo(1, 110, 230, 860, 1020, zoom=3), _frame(110, 230, 860, 1020, gold, glow),
            _sparkles(gold, seed=12, n=14, avoid=(110, 230, 860, 1020)),
            _text("{{fun_fact}}", 1370, 230, 5.2, "#FFFFFF", font="Playfair Display", weight="600", style=WORDS, fade_in=0.5),
        ], bg=bg, transition="fadewhite"),
        _scene(2.5, [
            _photo(2, 0, 0, W, 1500, zoom=-4, fade_in=0.1), _shade("58,10,18"),
            _sparkles(gold, seed=13, n=12, avoid=(0, 0, W, 1300)),
            _text("Many happy returns,", 1500, 110, 6, gold, font="Playfair Display", weight="600", style=WORDS, fade_in=0.3),
            _text("{{name}}!", 1610, 150, 9.5, cream, font="Dancing Script", weight="700", style=JUMP, fade_in=0.6),
        ], bg=bg, transition="slideleft"),
        _scene(2.5, [
            _photo(3, 190, 320, 700, 900, zoom=4), _round(190, 320, 700, 900, bg, gold, glow),
            _sparkles(gold, seed=14, n=16, avoid=(190, 320, 700, 900), z=6),
            _text("{{occasion}}", 1340, 140, 6.5, gold, font="Playfair Display", weight="700", style=REVEAL, fade_in=0.3),
            _text("{{fun_fact}}", 1470, 220, 4.6, "#FFFFFF", font="Poppins", weight="500", style=WORDS, fade_in=0.7),
        ], bg=bg, transition="circleopen"),
        _scene(2.5, [
            _glow("rgba(246,196,90,0.22)", bg, "50% 30%"),
            _photo(4, 110, 260, 860, 980, zoom=-3), _frame(110, 260, 860, 980, gold, glow),
            _sparkles(gold, seed=15, n=14, avoid=(110, 260, 860, 980)),
            _text("Celebrate big!", 1340, 150, 8.5, cream, font="Dancing Script", weight="700", style=JUMP, fade_in=0.3),
        ], bg=bg, transition="radial"),
        _scene(2.6, [
            _glow("rgba(246,196,90,0.30)", bg, "50% 50%", zoom=2), _rays("rgba(246,210,122,0.14)", cy=880), _sparkles(gold, seed=16),
            _text("With love,", 740, 130, 6, gold, font="Playfair Display", weight="600", style=WORDS, fade_in=0.3, fade_out=0),
            _text("{{sender}}", 880, 190, 11, cream, font="Dancing Script", weight="700", style=JUMP, fade_in=0.7, fade_out=0),
        ], bg=bg, transition="fade"),
    ])


# ───────────────────────────────────────────────────────────── 2. Romantic Anniversary (rose gold)
def _romantic_anniversary() -> dict[str, Any]:
    bg, rose, cream, glow = "#2B0B1D", "#F4C6B8", "#FFF3E8", "rgba(244,198,184,0.5)"
    petal = "#F7A8B8"
    return _movie([
        _scene(3.2, [
            _glow("rgba(244,150,170,0.32)", bg, "50% 45%", zoom=2), _rays("rgba(244,198,184,0.12)", cy=820),
            _sparkles(petal, seed=21),
            _text("Happy", 600, 140, 8, rose, font="Dancing Script", weight="700", style=REVEAL, fade_in=0.3),
            _text("ANNIVERSARY", 730, 170, 10.5, cream, font="Playfair Display", weight="700", style=JUMP, fade_in=0.6, spacing="0.12em"),
            _text("{{name}}", 930, 160, 8.5, rose, font="Dancing Script", weight="700", style=JUMP, fade_in=1.2),
        ], bg=bg),
        _scene(2.8, [
            _glow("rgba(244,150,170,0.18)", bg, "50% 30%"),
            _photo(1, 150, 300, 780, 940, zoom=3),
            _card(150, 300, 780, 940, color="#FFF3E8", border=16, radius=4, shadow="rgba(0,0,0,0.55)"),
            _sparkles(petal, seed=22, n=12, avoid=(150, 300, 780, 940)),
            _text("{{fun_fact}}", 1340, 220, 5.2, cream, font="Dancing Script", weight="600", style=WORDS, fade_in=0.6),
        ], bg=bg, transition="dissolve", tr_sec=0.9),
        _scene(2.8, [
            _photo(2, 0, 0, W, 1920, zoom=-4, fade_in=0.3), _shade("43,11,29", y=960, h=960, strength=0.92),
            _text("Every moment with you", 1450, 150, 6, cream, font="Dancing Script", weight="700", style=WORDS, fade_in=0.5),
            _text("is my favourite", 1580, 150, 6.5, rose, font="Dancing Script", weight="700", style=REVEAL, fade_in=1.0),
        ], bg=bg, transition="dissolve", tr_sec=0.9),
        _scene(2.8, [
            _glow("rgba(244,150,170,0.18)", bg, "50% 35%"),
            _photo(3, 150, 360, 780, 840, zoom=3), _frame(150, 360, 780, 840, rose, glow, radius=40, border=8),
            _sparkles(petal, seed=23, n=12, avoid=(150, 360, 780, 840)),
            _text("{{occasion}}", 1290, 130, 6, rose, font="Playfair Display", weight="600", style=REVEAL, fade_in=0.4),
            _text("{{name}}", 1410, 150, 7.5, cream, font="Dancing Script", weight="700", style=JUMP, fade_in=0.8),
        ], bg=bg, transition="fade", tr_sec=0.9),
        _scene(2.6, [
            _photo(4, 140, 280, 800, 980, zoom=-3), _round(140, 280, 800, 980, bg, rose, glow, border=8),
            _sparkles(petal, seed=24, n=14, avoid=(140, 280, 800, 980), z=6),
            _text("Forever together", 1360, 150, 7.5, cream, font="Dancing Script", weight="700", style=JUMP, fade_in=0.4),
        ], bg=bg, transition="circleopen", tr_sec=0.9),
        _scene(2.6, [
            _glow("rgba(244,150,170,0.28)", bg, "50% 50%", zoom=2), _sparkles(petal, seed=25),
            _text("Thank you,", 720, 130, 7, rose, font="Dancing Script", weight="700", style=REVEAL, fade_in=0.3, fade_out=0),
            _text("{{name}}", 850, 180, 11, cream, font="Dancing Script", weight="700", style=JUMP, fade_in=0.7, fade_out=0),
            _text("With love, {{sender}}", 1060, 120, 5, rose, font="Playfair Display", weight="500", style=WORDS, fade_in=1.3, fade_out=0),
        ], bg=bg, transition="fadeblack", tr_sec=0.9),
    ])


# ───────────────────────────────────────────────────────────── 3. Neon Party (Gen Z)
def _neon_party() -> dict[str, Any]:
    bg, pink, cyan = "#0A0A1F", "#FF2E93", "#2EF2FF"
    glow_p, glow_c = "rgba(255,46,147,0.75)", "rgba(46,242,255,0.75)"
    return _movie([
        _scene(2.6, [
            _glow("rgba(255,46,147,0.45)", bg, "30% 30%", zoom=3), _rays("rgba(46,242,255,0.10)", cy=800), _sparkles(cyan, seed=31),
            _text("IT'S", 560, 150, 9, cyan, font="Oswald", weight="700", style=REVEAL, fade_in=0.1, shadow=f"0 0 24px {glow_c}"),
            _text("PARTY", 690, 260, 20, "#FFFFFF", font="Oswald", weight="800", style=JUMP, fade_in=0.2, shadow=f"0 0 32px {glow_p}"),
            _text("TIME", 940, 260, 20, pink, font="Oswald", weight="800", style=JUMP, fade_in=0.5, shadow=f"0 0 32px {glow_p}"),
            _text("{{name}}", 1250, 160, 9, "#FFFFFF", font="Montserrat", weight="800", style=JUMP, fade_in=0.9,
                  shadow=f"0 0 24px {glow_c}"),
        ], bg=bg),
        _scene(2.3, [
            _photo(1, 0, 0, W, 1920, zoom=5, fade_in=0.1), _shade("10,10,31", y=1000, h=920, strength=0.9),
            _frame(30, 30, 1020, 1860, pink, glow_p, radius=12, border=8),
            _text("{{occasion}}", 1560, 140, 8, "#FFFFFF", font="Oswald", weight="800", style=JUMP, fade_in=0.2, shadow=f"0 0 24px {glow_p}"),
        ], bg=bg, transition="slideleft", tr_sec=0.45),
        _scene(2.3, [
            _glow("rgba(46,242,255,0.25)", bg, "70% 20%"),
            _photo(2, 90, 280, 900, 1000, zoom=-4, fade_in=0.1), _frame(90, 280, 900, 1000, cyan, glow_c, radius=18, border=10),
            _sparkles(cyan, seed=32, n=14, avoid=(90, 280, 900, 1000)),
            _text("{{fun_fact}}", 1380, 260, 5.4, "#FFFFFF", font="Montserrat", weight="700", style=WORDS, fade_in=0.2,
                  shadow=f"0 0 20px {glow_c}"),
        ], bg=bg, transition="slideup", tr_sec=0.45),
        _scene(2.3, [
            _photo(3, 0, 0, W, 1920, zoom=5, fade_in=0.1), _shade("10,10,31", y=1000, h=920, strength=0.9),
            _frame(30, 30, 1020, 1860, cyan, glow_c, radius=12, border=8),
            _text("LEVEL UP!", 1560, 160, 10, pink, font="Oswald", weight="800", style=JUMP, fade_in=0.2, shadow=f"0 0 28px {glow_p}"),
        ], bg=bg, transition="wipeleft", tr_sec=0.45),
        _scene(2.3, [
            _glow("rgba(255,46,147,0.25)", bg, "30% 20%"),
            _photo(4, 120, 300, 840, 960, zoom=-4, fade_in=0.1), _frame(120, 300, 840, 960, pink, glow_p, radius=18, border=10),
            _sparkles(pink, seed=33, n=14, avoid=(120, 300, 840, 960)),
            _text("{{name}}", 1360, 160, 9, "#FFFFFF", font="Oswald", weight="800", style=JUMP, fade_in=0.2, shadow=f"0 0 24px {glow_p}"),
        ], bg=bg, transition="slideright", tr_sec=0.45),
        _scene(2.4, [
            _glow("rgba(46,242,255,0.35)", bg, "70% 70%", zoom=3), _rays("rgba(255,46,147,0.10)", cy=900), _sparkles(pink, seed=34),
            _text("BIG LOVE FROM", 740, 130, 6, cyan, font="Montserrat", weight="700", style=REVEAL, fade_in=0.2, fade_out=0,
                  shadow=f"0 0 20px {glow_c}"),
            _text("{{sender}}", 880, 220, 13, "#FFFFFF", font="Oswald", weight="800", style=JUMP, fade_in=0.5, fade_out=0,
                  shadow=f"0 0 30px {glow_p}"),
        ], bg=bg, transition="hlslice", tr_sec=0.45),
    ])


# ───────────────────────────────────────────────────────────── 4. Sweet Couple (id soft-apology, kept for saved designs)
def _soft_apology() -> dict[str, Any]:
    bg, ink, accent = "#F7E9EE", "#4A2A3A", "#B5546F"
    soft = "rgba(181,84,111,0.55)"
    return _movie([
        _scene(3.2, [
            _glow("rgba(255,255,255,0.9)", bg, "50% 42%", zoom=2), _sparkles(soft, seed=41, n=18),
            _text("My love,", 640, 170, 11, ink, font="Dancing Script", weight="700", style=REVEAL, fade_in=0.4, shadow="none"),
            _text("{{name}}", 840, 200, 12, accent, font="Dancing Script", weight="700", style=JUMP, fade_in=1.0, shadow="none"),
            _text("you make every day better", 1100, 120, 4.6, ink, font="Playfair Display", weight="500", style=WORDS, fade_in=1.6,
                  shadow="none"),
        ], bg=bg),
        _scene(3.0, [
            _photo(1, 150, 280, 780, 960, zoom=3), _card(150, 280, 780, 960, border=14, radius=4, shadow="rgba(74,42,58,0.35)"),
            _sparkles(soft, seed=42, n=10, avoid=(150, 280, 780, 960)),
            _text("{{fun_fact}}", 1350, 220, 5, ink, font="Playfair Display", weight="600", style=WORDS, fade_in=0.6, shadow="none"),
        ], bg=bg, transition="dissolve", tr_sec=1.0),
        _scene(3.0, [
            _photo(2, 110, 320, 860, 860, zoom=-3), _round(110, 320, 860, 860, bg, accent, "rgba(181,84,111,0.35)", border=8),
            _text("All our best moments", 1290, 150, 6, accent, font="Dancing Script", weight="700", style=WORDS, fade_in=0.6,
                  shadow="none"),
        ], bg=bg, transition="fade", tr_sec=1.0),
        _scene(3.0, [
            _photo(3, 150, 300, 780, 940, zoom=3), _card(150, 300, 780, 940, border=14, radius=4, shadow="rgba(74,42,58,0.35)"),
            _sparkles(soft, seed=43, n=10, avoid=(150, 300, 780, 940)),
            _text("Always us", 1340, 150, 7, ink, font="Dancing Script", weight="700", style=REVEAL, fade_in=0.6, shadow="none"),
        ], bg=bg, transition="dissolve", tr_sec=1.0),
        _scene(3.0, [
            _glow("rgba(255,255,255,0.9)", bg, "50% 50%", zoom=2), _sparkles(soft, seed=44, n=18),
            _text("Yours,", 740, 130, 7, ink, font="Dancing Script", weight="700", style=REVEAL, fade_in=0.3, fade_out=0, shadow="none"),
            _text("{{sender}}", 880, 190, 12, accent, font="Dancing Script", weight="700", style=JUMP, fade_in=0.8, fade_out=0,
                  shadow="none"),
        ], bg=bg, transition="fade", tr_sec=1.0),
    ])


# ───────────────────────────────────────────────────────────── 5. Festival (Diwali-style, saffron and gold)
def _festival() -> dict[str, Any]:
    bg, gold, saffron, cream, glow = "#2A0F00", "#FFD166", "#FF8A1F", "#FFF1D0", "rgba(255,170,40,0.6)"
    return _movie([
        _scene(3.0, [
            _glow("rgba(255,138,31,0.5)", bg, "50% 40%", zoom=2), _rays("rgba(255,209,102,0.16)", cy=800), _sparkles(gold, seed=51),
            _text("Shubh", 560, 160, 9, gold, font="Dancing Script", weight="700", style=REVEAL, fade_in=0.2),
            _text("{{occasion}}", 700, 200, 12, cream, font="Playfair Display", weight="800", style=JUMP, fade_in=0.5),
            _text("{{name}} & family", 930, 150, 7.5, saffron, font="Poppins", weight="700", style=WORDS, fade_in=1.1),
        ], bg=bg),
        _scene(2.6, [
            _glow("rgba(255,138,31,0.25)", bg, "50% 30%"),
            _photo(1, 120, 250, 840, 1000, zoom=3), _frame(120, 250, 840, 1000, gold, glow, radius=30),
            _sparkles(gold, seed=52, n=14, avoid=(120, 250, 840, 1000)),
            _text("{{fun_fact}}", 1360, 230, 5, "#FFFFFF", font="Poppins", weight="600", style=WORDS, fade_in=0.5),
        ], bg=bg, transition="fadewhite"),
        _scene(2.6, [
            _photo(2, 0, 0, W, 1500, zoom=-4, fade_in=0.2), _shade("42,15,0"),
            _sparkles(gold, seed=53, n=12, avoid=(0, 0, W, 1300)),
            _text("May your home glow with joy", 1500, 200, 6, gold, font="Playfair Display", weight="600", style=WORDS, fade_in=0.4),
        ], bg=bg, transition="slideleft"),
        _scene(2.6, [
            _photo(3, 160, 330, 760, 900, zoom=4), _round(160, 330, 760, 900, bg, saffron, glow),
            _sparkles(gold, seed=54, n=16, avoid=(160, 330, 760, 900), z=6),
            _text("Happy {{occasion}}", 1330, 150, 7, gold, font="Playfair Display", weight="700", style=REVEAL, fade_in=0.4),
        ], bg=bg, transition="circleopen"),
        _scene(2.6, [
            _glow("rgba(255,138,31,0.25)", bg, "50% 30%"),
            _photo(4, 120, 260, 840, 980, zoom=-3), _frame(120, 260, 840, 980, gold, glow, radius=30),
            _sparkles(gold, seed=55, n=14, avoid=(120, 260, 840, 980)),
            _text("Light, love and laughter", 1350, 150, 6.4, cream, font="Dancing Script", weight="700", style=JUMP, fade_in=0.4),
        ], bg=bg, transition="radial"),
        _scene(2.6, [
            _glow("rgba(255,138,31,0.42)", bg, "50% 50%", zoom=2), _rays("rgba(255,209,102,0.14)", cy=880), _sparkles(gold, seed=56),
            _text("With warm wishes,", 740, 130, 6, gold, font="Playfair Display", weight="600", style=WORDS, fade_in=0.3, fade_out=0),
            _text("{{sender}}", 880, 190, 11, cream, font="Dancing Script", weight="700", style=JUMP, fade_in=0.7, fade_out=0),
        ], bg=bg, transition="fade"),
    ])


# ───────────────────────────────────────────────────────────── 6. Photo Wall Birthday (reverse engineered from a VN template)
# Beat grid of the design: 104 BPM -> one beat = 0.5769 s. Ask the song for ~104 BPM so the cuts land on the beat.
_BEAT = 60 / 104
# 3 x 3 grid of 360 x 640 cells (same 9:16 shape as the canvas), in the order the cells pop in, with the beat they pop on.
# The centre cell fades in with the title; the rest appear with a hard pop (no fade, no slide), speeding up at the end.
_WALL = [  # (photo, column, row, beat)
    (1, 1, 1, 0), (2, 0, 2, 0), (3, 2, 0, 2), (4, 0, 0, 3), (5, 1, 0, 4),
    (6, 0, 1, 5), (7, 2, 1, 5.5), (8, 1, 2, 6), (9, 2, 2, 6.5),
]
_WALL_BEATS = 8          # grid scene: 8 beats (~4.6 s), then a hard cut on the downbeat
_SLIDE_BEATS = 2         # each full-screen photo: 2 beats (~1.15 s)
_SLIDE_ORDER = [2, 5, 7, 3, 9, 4, 6, 8, 1]  # not the grid order, so the slideshow feels new


def _wish_title(*, fade_in: float = 0.0) -> list[dict[str, Any]]:
    """'Happy / Birthday / {{name}} / wish you all the best' in white, centred. Written into every scene with no fade
    (except the first), so it reads as one title that never moves while the photos change under it."""
    shadow = ""
    wish = _text("wish you all the best", 1125, 70, 3.9, "#FFFFFF", font="Playfair Display", weight="400", style="001",
                 fade_in=fade_in, fade_out=0, shadow=shadow, z=20)
    return [
        _text("Happy", 810, 120, 6.2, "#FFFFFF", font="Cormorant Garamond", weight="500", style="001", fade_in=fade_in, fade_out=0,
              shadow=shadow, z=20),
        _text("Birthday", 885, 150, 9.2, "#FFFFFF", font="Playfair Display", weight="600", style="001", fade_in=fade_in, fade_out=0,
              shadow=shadow, z=20),
        _text("{{name}}", 1003, 130, 7.6, "#FFFFFF", font="Great Vibes", weight="400", style="001", fade_in=fade_in, fade_out=0,
              shadow=shadow, z=20),
        wish,
    ]


def _photo_wall_birthday() -> dict[str, Any]:
    bg, cw, ch = "#000000", W // 3, H // 3
    wall: list[dict[str, Any]] = []
    for k, col, row, beat in _WALL:
        clip: dict[str, Any] = {"asset": {"type": "image", "src": f"{{{{photo_{k}}}}}"}, "fit": "cover", **box(col * cw, row * ch, cw, ch)}
        if k == 1:
            clip["transition"] = {"in": "fadeSlow"}  # the centre photo comes up with the title
        wall.append(_layer(clip, 1, start=round(beat * _BEAT, 3)))  # hard pop on the beat
    scenes = [_scene(round(_WALL_BEATS * _BEAT, 3), [*wall, *_wish_title(fade_in=round(2 * _BEAT, 2))], bg=bg)]

    for i, k in enumerate(_SLIDE_ORDER):
        # Up from black, hold, down to black: a dip through black every two beats (the first one cuts in hard on the downbeat).
        tr = {"out": "fadeFast"} if i == 0 else {"in": "fadeFast", "out": "fadeFast"}
        photo = _layer({"asset": {"type": "image", "src": f"{{{{photo_{k}}}}}"}, "fit": "cover", "transition": tr}, 1)
        scenes.append(_scene(round(_SLIDE_BEATS * _BEAT, 3), [photo, _dim(0.22), *_wish_title()], bg=bg))
    # The title never moves: one clip per line for the whole video (instead of one per scene).
    movie = _movie(scenes)
    return movie


# ───────────────────────────────────────────────────────────── Birthday pack (2026-11-27): 5 designs for 3-5 photos
# Same shape for all five: intro card (2.4 s) · one scene per photo (photo 1-5, ~2 s each) · "with love" card (2.4 s) = 15 s.
# With 3 photos the scenes for photos 4 and 5 drop out and the rest are stretched back to 15 s by the renderer.

def _pastel_balloon_party() -> dict[str, Any]:
    bg, pink, mint, ink = "#FFF1F6", "#FF8FBF", "#7ED9C3", "#5B2A4A"
    balloons = ["#FF9EC7", "#8FE3CF", "#FFD38A", "#B9A6FF"]
    soft = "0 3px 14px rgba(91,42,74,0.18)"
    return _movie([
        _scene(2.4, [
            _glow("rgba(255,255,255,0.95)", bg, "50% 40%", zoom=2), _balloons(balloons, seed=61, n=9),
            _text("Happy", 620, 170, 10, ink, font="Dancing Script", weight="700", style=REVEAL, fade_in=0.2, shadow=soft),
            _text("BIRTHDAY", 790, 190, 12.5, pink, font="Poppins", weight="800", style=JUMP, fade_in=0.5, shadow=soft),
            _text("{{name}}", 1000, 190, 11, mint, font="Dancing Script", weight="700", style=JUMP, fade_in=0.9, shadow=soft),
        ], bg=bg),
        _scene(2.2, [
            _glow("rgba(255,255,255,0.9)", bg, "50% 30%"), _balloons(balloons, seed=62, n=5, z=6, avoid=(150, 300, 780, 980)),
            _photo(1, 150, 300, 780, 980, zoom=3), _card(150, 300, 780, 980, radius=36, border=16),
            _text("{{fun_fact}}", 1360, 230, 5.2, ink, font="Poppins", weight="600", style=WORDS, fade_in=0.4, shadow=soft),
        ], bg=bg, transition="fade", tr_sec=0.6),
        _scene(2.0, [
            _photo(2, 0, 0, W, 1500, zoom=-4, fade_in=0.1), _shade("255,241,246", y=1050, h=870, strength=1.0),
            _text("Sweet like cake", 1500, 160, 8, pink, font="Dancing Script", weight="700", style=JUMP, fade_in=0.3, shadow=soft),
        ], bg=bg, transition="slideup", tr_sec=0.5),
        _scene(2.0, [
            _glow("rgba(255,255,255,0.9)", bg, "50% 40%"),
            _photo(3, 170, 330, 740, 940, zoom=4), _round(170, 330, 740, 940, bg, mint, "rgba(126,217,195,0.5)"),
            _balloons(balloons, seed=63, n=4, z=6, avoid=(170, 330, 740, 940)),
            _text("Smile always, {{name}}", 1360, 170, 6.4, ink, font="Dancing Script", weight="700", style=WORDS, fade_in=0.3, shadow=soft),
        ], bg=bg, transition="circleopen", tr_sec=0.6),
        _scene(2.0, [
            _photo(4, 150, 300, 780, 980, zoom=-3), _card(150, 300, 780, 980, radius=36, border=16),
            _text("Best day ever!", 1360, 170, 8.5, pink, font="Poppins", weight="800", style=JUMP, fade_in=0.3, shadow=soft),
        ], bg=bg, transition="slideleft", tr_sec=0.5),
        _scene(2.0, [
            _photo(5, 0, 0, W, 1500, zoom=4, fade_in=0.1), _shade("255,241,246", y=1050, h=870, strength=1.0),
            _text("Keep shining", 1500, 160, 8, mint, font="Dancing Script", weight="700", style=JUMP, fade_in=0.3, shadow=soft),
        ], bg=bg, transition="slideright", tr_sec=0.5),
        _scene(2.4, [
            _glow("rgba(255,255,255,0.95)", bg, "50% 50%", zoom=2), _balloons(balloons, seed=64, n=9),
            _text("With love,", 760, 130, 7, ink, font="Dancing Script", weight="700", style=REVEAL, fade_in=0.2, fade_out=0, shadow=soft),
            _text("{{sender}}", 900, 200, 12, pink, font="Dancing Script", weight="700", style=JUMP, fade_in=0.6, fade_out=0, shadow=soft),
        ], bg=bg, transition="fade", tr_sec=0.6),
    ])


def _golden_cake_night() -> dict[str, Any]:
    bg, gold, cream, glow = "#1E0F05", "#F2C14E", "#FFEFD2", "rgba(242,193,78,0.55)"
    candle = "rgba(255,170,60,0.45)"
    return _movie([
        _scene(2.4, [
            _glow(candle, bg, "50% 62%", zoom=2), _rays("rgba(242,193,78,0.12)", cy=1250), _sparkles(gold, seed=71, n=20),
            _cake(280, 1020),
            _text("Make a wish,", 380, 150, 8, gold, font="Playfair Display", weight="600", style=REVEAL, fade_in=0.2),
            _text("{{name}}", 540, 220, 12, cream, font="Great Vibes", weight="400", style=JUMP, fade_in=0.6),
        ], bg=bg),
        _scene(2.2, [
            _glow("rgba(242,193,78,0.22)", bg, "50% 30%"),
            _photo(1, 140, 260, 800, 1000, zoom=3), _frame(140, 260, 800, 1000, gold, glow, radius=20),
            _sparkles(gold, seed=72, n=14, avoid=(140, 260, 800, 1000)),
            _text("{{fun_fact}}", 1370, 230, 5, cream, font="Playfair Display", weight="600", style=WORDS, fade_in=0.4),
        ], bg=bg, transition="fadewhite", tr_sec=0.6),
        _scene(2.0, [
            _photo(2, 170, 330, 740, 940, zoom=-4), _round(170, 330, 740, 940, bg, gold, glow),
            _sparkles(gold, seed=73, n=16, avoid=(170, 330, 740, 940), z=6),
            _text("Another year of magic", 1350, 160, 6.4, gold, font="Playfair Display", weight="700", style=REVEAL, fade_in=0.3),
        ], bg=bg, transition="circleopen", tr_sec=0.6),
        _scene(2.0, [
            _photo(3, 0, 0, W, 1500, zoom=4, fade_in=0.1), _shade("30,15,5"),
            _sparkles(gold, seed=74, n=10, avoid=(0, 0, W, 1300)),
            _text("Sweetest wishes, {{name}}", 1500, 180, 7, cream, font="Great Vibes", weight="400", style=JUMP, fade_in=0.3),
        ], bg=bg, transition="slideleft", tr_sec=0.5),
        _scene(2.0, [
            _glow("rgba(242,193,78,0.22)", bg, "50% 30%"),
            _photo(4, 140, 260, 800, 1000, zoom=-3), _frame(140, 260, 800, 1000, gold, glow, radius=20),
            _sparkles(gold, seed=75, n=14, avoid=(140, 260, 800, 1000)),
            _text("Light up the night!", 1370, 160, 7.5, gold, font="Playfair Display", weight="700", style=JUMP, fade_in=0.3),
        ], bg=bg, transition="radial", tr_sec=0.6),
        _scene(2.0, [
            _photo(5, 0, 0, W, 1500, zoom=-4, fade_in=0.1), _shade("30,15,5"),
            _text("Cheers to you!", 1500, 170, 8.5, cream, font="Great Vibes", weight="400", style=JUMP, fade_in=0.3),
        ], bg=bg, transition="slideright", tr_sec=0.5),
        _scene(2.4, [
            _glow(candle, bg, "50% 50%", zoom=2), _rays("rgba(242,193,78,0.12)", cy=900), _sparkles(gold, seed=76),
            _text("With love,", 740, 130, 6.5, gold, font="Playfair Display", weight="600", style=WORDS, fade_in=0.2, fade_out=0),
            _text("{{sender}}", 880, 210, 12, cream, font="Great Vibes", weight="400", style=JUMP, fade_in=0.6, fade_out=0),
        ], bg=bg, transition="fade", tr_sec=0.6),
    ])


def _retro_polaroid_memories() -> dict[str, Any]:
    bg, ink, rust, paper = "#F3E3C3", "#4A3222", "#C0825A", "#FFFDF7"
    no_shadow = "none"
    return _movie([
        _scene(2.4, [
            _paper(rust),
            _text("~ memories of ~", 600, 110, 5, rust, font="Cormorant Garamond", weight="600", style=REVEAL, fade_in=0.2,
                  shadow=no_shadow, spacing="0.2em"),
            _text("Happy Birthday", 720, 200, 11, ink, font="Playfair Display", weight="700", style=JUMP, fade_in=0.5, shadow=no_shadow),
            _text("{{name}}", 930, 190, 11, rust, font="Dancing Script", weight="700", style=JUMP, fade_in=1.0, shadow=no_shadow),
        ], bg=bg),
        _scene(2.2, [
            _paper(rust), _photo(1, 170, 250, 740, 860, zoom=3), _card(170, 250, 740, 860, color=paper, border=24, bottom=110),
            _tape(430, 200, angle=-6),
            _text("{{fun_fact}}", 1260, 120, 4.6, ink, font="Dancing Script", weight="700", style=WORDS, fade_in=0.4, shadow=no_shadow),
            _text("chapter one", 1430, 100, 4.4, rust, font="Cormorant Garamond", weight="600", style=REVEAL, fade_in=0.6, shadow=no_shadow),
        ], bg=bg, transition="dissolve", tr_sec=0.7),
        _scene(2.0, [
            _paper(rust), _photo(2, 170, 300, 740, 860, zoom=-3), _card(170, 300, 740, 860, color=paper, border=24, bottom=110),
            _tape(150, 260, angle=-28), _tape(720, 260, angle=24),
            _text("the good old days", 1320, 110, 5.6, ink, font="Dancing Script", weight="700", style=WORDS, fade_in=0.3, shadow=no_shadow),
        ], bg=bg, transition="fade", tr_sec=0.7),
        _scene(2.0, [
            _paper(rust), _photo(3, 170, 250, 740, 860, zoom=3), _card(170, 250, 740, 860, color=paper, border=24, bottom=110),
            _tape(430, 200, angle=5),
            _text("still my favourite, {{name}}", 1260, 120, 5, ink, font="Dancing Script", weight="700", style=WORDS, fade_in=0.3,
                  shadow=no_shadow),
        ], bg=bg, transition="dissolve", tr_sec=0.7),
        _scene(2.0, [
            _paper(rust), _photo(4, 170, 300, 740, 860, zoom=-3), _card(170, 300, 740, 860, color=paper, border=24, bottom=110),
            _tape(150, 260, angle=-28),
            _text("laughs we shared", 1320, 110, 5.6, ink, font="Dancing Script", weight="700", style=WORDS, fade_in=0.3, shadow=no_shadow),
        ], bg=bg, transition="fade", tr_sec=0.7),
        _scene(2.0, [
            _paper(rust), _photo(5, 170, 250, 740, 860, zoom=3), _card(170, 250, 740, 860, color=paper, border=24, bottom=110),
            _tape(720, 210, angle=22),
            _text("and many more to come", 1260, 120, 5, ink, font="Dancing Script", weight="700", style=WORDS, fade_in=0.3,
                  shadow=no_shadow),
        ], bg=bg, transition="dissolve", tr_sec=0.7),
        _scene(2.4, [
            _paper(rust),
            _text("forever yours,", 740, 130, 6.5, rust, font="Cormorant Garamond", weight="600", style=REVEAL, fade_in=0.2, fade_out=0,
                  shadow=no_shadow),
            _text("{{sender}}", 880, 200, 12, ink, font="Dancing Script", weight="700", style=JUMP, fade_in=0.6, fade_out=0, shadow=no_shadow),
        ], bg=bg, transition="fade", tr_sec=0.7),
    ])


def _confetti_pop() -> dict[str, Any]:
    bg, violet, yellow, pink = "#2A1A6E", "#7C5CFF", "#FFD84D", "#FF5FA2"
    party = [yellow, pink, "#4DE1FF", "#FFFFFF", "#9DFF6B"]
    pop = "0 6px 0 rgba(0,0,0,0.25)"
    return _movie([
        _scene(2.4, [
            _glow("rgba(124,92,255,0.75)", bg, "50% 40%", zoom=3), _confetti(party, seed=81),
            _text("IT'S YOUR", 560, 140, 8, yellow, font="Oswald", weight="700", style=REVEAL, fade_in=0.1, shadow=pop),
            _text("BIRTHDAY", 700, 240, 17, "#FFFFFF", font="Oswald", weight="800", style=JUMP, fade_in=0.3, shadow=pop),
            _text("{{name}}!", 960, 200, 11, pink, font="Montserrat", weight="800", style=JUMP, fade_in=0.8, shadow=pop),
        ], bg=bg),
        _scene(2.2, [
            _glow("rgba(124,92,255,0.5)", bg, "50% 30%"),
            _photo(1, 110, 260, 860, 1040, zoom=5, fade_in=0.1), _card(110, 260, 860, 1040, color=yellow, border=14, radius=28),
            _confetti(party, seed=82, n=30, avoid=(110, 260, 860, 1040)),
            _text("{{fun_fact}}", 1380, 230, 5.4, "#FFFFFF", font="Montserrat", weight="700", style=WORDS, fade_in=0.2, shadow=pop),
        ], bg=bg, transition="slideleft", tr_sec=0.4),
        _scene(2.0, [
            _photo(2, 0, 0, W, H, zoom=-5, fade_in=0.1), _shade("42,26,110", y=1000, h=920),
            _confetti(party, seed=83, n=26, avoid=(0, 0, W, 1200)),
            _text("PARTY MODE: ON", 1560, 160, 9, yellow, font="Oswald", weight="800", style=JUMP, fade_in=0.2, shadow=pop),
        ], bg=bg, transition="slideup", tr_sec=0.4),
        _scene(2.0, [
            _glow("rgba(255,95,162,0.45)", bg, "50% 30%"),
            _photo(3, 110, 260, 860, 1040, zoom=5, fade_in=0.1), _card(110, 260, 860, 1040, color=pink, border=14, radius=28),
            _confetti(party, seed=84, n=30, avoid=(110, 260, 860, 1040)),
            _text("Cake time!", 1380, 170, 10, "#FFFFFF", font="Oswald", weight="800", style=JUMP, fade_in=0.2, shadow=pop),
        ], bg=bg, transition="wipeleft", tr_sec=0.4),
        _scene(2.0, [
            _photo(4, 0, 0, W, H, zoom=-5, fade_in=0.1), _shade("42,26,110", y=1000, h=920),
            _confetti(party, seed=85, n=26, avoid=(0, 0, W, 1200)),
            _text("Legend since day one", 1560, 160, 7.5, "#FFFFFF", font="Montserrat", weight="800", style=JUMP, fade_in=0.2, shadow=pop),
        ], bg=bg, transition="slideright", tr_sec=0.4),
        _scene(2.0, [
            _glow("rgba(255,216,77,0.35)", bg, "50% 30%"),
            _photo(5, 110, 260, 860, 1040, zoom=5, fade_in=0.1), _card(110, 260, 860, 1040, color="#4DE1FF", border=14, radius=28),
            _confetti(party, seed=86, n=30, avoid=(110, 260, 860, 1040)),
            _text("Turn it up, {{name}}!", 1380, 170, 7.5, yellow, font="Oswald", weight="800", style=JUMP, fade_in=0.2, shadow=pop),
        ], bg=bg, transition="slideleft", tr_sec=0.4),
        _scene(2.4, [
            _glow("rgba(124,92,255,0.75)", bg, "50% 55%", zoom=3), _confetti(party, seed=87),
            _text("HUGS FROM", 740, 130, 7, yellow, font="Oswald", weight="700", style=REVEAL, fade_in=0.2, fade_out=0, shadow=pop),
            _text("{{sender}}", 880, 220, 13, "#FFFFFF", font="Montserrat", weight="800", style=JUMP, fade_in=0.5, fade_out=0, shadow=pop),
        ], bg=bg, transition="hlslice", tr_sec=0.4),
    ])


def _starry_royal_wish() -> dict[str, Any]:
    bg, silver, ice, glow = "#0B1640", "#DCE6FF", "#9FB8FF", "rgba(201,214,255,0.55)"
    night = "rgba(80,110,220,0.45)"
    return _movie([
        _scene(2.4, [
            _glow(night, bg, "50% 35%", zoom=2), _rays("rgba(201,214,255,0.10)", cy=820), _sparkles(silver, seed=91, n=30),
            _text("A STAR IS BORN", 560, 130, 6.5, ice, font="Cormorant Garamond", weight="700", style=REVEAL, fade_in=0.2, spacing="0.25em"),
            _text("Happy Birthday", 700, 200, 11.5, "#FFFFFF", font="Playfair Display", weight="700", style=JUMP, fade_in=0.5),
            _text("{{name}}", 920, 200, 11, silver, font="Great Vibes", weight="400", style=JUMP, fade_in=1.0),
        ], bg=bg),
        _scene(2.2, [
            _glow("rgba(80,110,220,0.3)", bg, "50% 30%"),
            _photo(1, 120, 250, 840, 1020, zoom=3), _frame(120, 250, 840, 1020, silver, glow, radius=10, border=10),
            _sparkles(silver, seed=92, n=16, avoid=(120, 250, 840, 1020)),
            _text("{{fun_fact}}", 1380, 230, 5, "#FFFFFF", font="Playfair Display", weight="600", style=WORDS, fade_in=0.4),
        ], bg=bg, transition="fadewhite", tr_sec=0.7),
        _scene(2.0, [
            _photo(2, 0, 0, W, 1500, zoom=-4, fade_in=0.1), _shade("11,22,64"),
            _sparkles(silver, seed=93, n=12, avoid=(0, 0, W, 1300)),
            _text("Shine bright, {{name}}", 1500, 170, 7, silver, font="Great Vibes", weight="400", style=JUMP, fade_in=0.3),
        ], bg=bg, transition="slideleft", tr_sec=0.6),
        _scene(2.0, [
            _photo(3, 170, 330, 740, 940, zoom=4), _round(170, 330, 740, 940, bg, silver, glow, border=8),
            _sparkles(silver, seed=94, n=18, avoid=(170, 330, 740, 940), z=6),
            _text("The world is brighter with you", 1340, 200, 5.8, "#FFFFFF", font="Playfair Display", weight="600", style=REVEAL,
                  fade_in=0.3),
        ], bg=bg, transition="circleopen", tr_sec=0.7),
        _scene(2.0, [
            _glow("rgba(80,110,220,0.3)", bg, "50% 30%"),
            _photo(4, 120, 250, 840, 1020, zoom=-3), _frame(120, 250, 840, 1020, silver, glow, radius=10, border=10),
            _sparkles(silver, seed=95, n=16, avoid=(120, 250, 840, 1020)),
            _text("Reach for the stars", 1380, 160, 7.5, ice, font="Great Vibes", weight="400", style=JUMP, fade_in=0.3),
        ], bg=bg, transition="radial", tr_sec=0.7),
        _scene(2.0, [
            _photo(5, 0, 0, W, 1500, zoom=4, fade_in=0.1), _shade("11,22,64"),
            _sparkles(silver, seed=96, n=12, avoid=(0, 0, W, 1300)),
            _text("Royal wishes to you", 1500, 170, 7.5, "#FFFFFF", font="Playfair Display", weight="700", style=JUMP, fade_in=0.3),
        ], bg=bg, transition="slideright", tr_sec=0.6),
        _scene(2.4, [
            _glow(night, bg, "50% 50%", zoom=2), _rays("rgba(201,214,255,0.10)", cy=900), _sparkles(silver, seed=97, n=30),
            _text("With all my love,", 740, 130, 6.2, ice, font="Playfair Display", weight="600", style=WORDS, fade_in=0.2, fade_out=0),
            _text("{{sender}}", 880, 210, 12, "#FFFFFF", font="Great Vibes", weight="400", style=JUMP, fade_in=0.6, fade_out=0),
        ], bg=bg, transition="fade", tr_sec=0.7),
    ])


PRESETS: list[dict[str, Any]] = [
    {"id": "royal-birthday", "name": "Royal Birthday", "style": "bollywood", "occasion": "birthday", "photos_min": 3, "photos_max": 4,
     "description": "Gold on maroon with light rays and gold dust, bouncing titles, framed photos, a warm wish at the end.",
     "build": _royal_birthday},
    {"id": "romantic-anniversary", "name": "Romantic Anniversary", "style": "bollywood", "occasion": "anniversary", "photos_min": 3, "photos_max": 4,
     "description": "Rose gold with floating petals, slow dissolves, polaroid and round frames, thank-you ending.",
     "build": _romantic_anniversary},
    {"id": "neon-party", "name": "Neon Party", "style": "genz", "occasion": "birthday", "photos_min": 3, "photos_max": 4,
     "description": "Dark with pink and cyan neon, jumping titles, fast slides, punchy zooms on full-screen photos.", "build": _neon_party},
    {"id": "soft-apology", "name": "Sweet Couple", "style": "retro", "occasion": "apology", "photos_min": 3, "photos_max": 3,
     "description": "A gentle pastel love card with handwritten text that writes itself and white photo borders.", "build": _soft_apology},
    {"id": "festival-glow", "name": "Festival Glow", "style": "bollywood", "occasion": "festival", "photos_min": 3, "photos_max": 4,
     "description": "Saffron and gold festive card (Diwali style) with light rays, sparkles and glowing frames.", "build": _festival},
    {"id": "photo-wall-birthday", "name": "Photo Wall Birthday", "style": "genz", "occasion": "birthday", "photos_min": 9, "photos_max": 9,
     "description": "Nine photos pop into a 3x3 wall under an elegant white 'Happy Birthday {name}' title, then each photo dips "
                    "through black on the beat (2 beats each, made for a ~104 BPM song). Still photos, no zoom: calm and classy.",
     "build": _photo_wall_birthday, "lively": False},
    # Birthday pack (2026-11-27): 3-5 photos, 15 s, made for a shared instrumental song with the name spoken over it
    {"id": "pastel-balloon-party", "name": "Pastel Balloon Party", "style": "genz", "occasion": "birthday", "photos_min": 3, "photos_max": 5,
     "description": "Soft pink and mint with glossy balloons, rounded photo cards, a circle photo and handwritten wishes.",
     "build": _pastel_balloon_party},
    {"id": "golden-cake-night", "name": "Golden Cake Night", "style": "bollywood", "occasion": "birthday", "photos_min": 3, "photos_max": 5,
     "description": "Chocolate and gold with a glowing candle cake, light rays, gold dust and framed photos.", "build": _golden_cake_night},
    {"id": "retro-polaroid-memories", "name": "Retro Polaroid Memories", "style": "retro", "occasion": "birthday", "photos_min": 3,
     "photos_max": 5, "description": "Cream paper with polaroids held by washi tape and handwritten captions that write themselves.",
     "build": _retro_polaroid_memories},
    {"id": "confetti-pop", "name": "Confetti Pop", "style": "genz", "occasion": "birthday", "photos_min": 3, "photos_max": 5,
     "description": "Violet and yellow party with paper confetti, bold jumping titles, fast slides and punchy zooms.", "build": _confetti_pop},
    {"id": "starry-royal-wish", "name": "Starry Royal Wish", "style": "bollywood", "occasion": "birthday", "photos_min": 3, "photos_max": 5,
     "description": "Midnight blue and silver with star dust and light rays, silver frames and an elegant script name.",
     "build": _starry_royal_wish},
]


def summaries() -> list[dict[str, Any]]:
    return [{k: p[k] for k in ("id", "name", "style", "occasion", "photos_min", "photos_max", "description")} for p in PRESETS]


def get(preset_id: str) -> dict[str, Any] | None:
    for p in PRESETS:
        if p["id"] == preset_id:
            return {**{k: p[k] for k in ("id", "name", "style", "occasion", "photos_min", "photos_max", "description")}, "movie": p["build"]()}
    return None
