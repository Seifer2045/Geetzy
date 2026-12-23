"""Ready-made graphics for the motion-graphics looks that Shotstack shapes cannot draw: light leaks, a film strip with photo
windows, a torn-paper heart photo frame and a polaroid frame (2026-12-07; the video analyzer rebuilt a reference with all four
as grey boxes).

Each graphic is a transparent PNG drawn here with Pillow (no files in the repo, nothing copied from a reference video) and
stored ONCE in the public template bucket under `overlays/` (the name carries a version, so a link never changes). The
design only holds the https link; `ensure_in(movie)` uploads the ones a design uses before it is saved (idempotent upsert).

Frames have WINDOWS (`window` / `windows`, fractions of the graphic's box): the user photo is a boxed image clip exactly
there, on the track UNDER the frame, so the photo shows only through the window (the paper / film around it is opaque).
"""
from __future__ import annotations

import io
import math
import random
from functools import lru_cache
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

FOLDER = "overlays"
VERSION = "v1"

# light colours a measured flash / leak is matched to (few files, each reused by every template)
LEAK_COLOURS = {"warm": (255, 168, 120), "gold": (255, 206, 120), "pink": (255, 150, 196), "white": (255, 250, 242),
                "purple": (190, 140, 255), "blue": (140, 190, 255)}
LEAK_SIDES = ("left", "right", "top", "bottom", "all")

FRAMES: dict[str, dict[str, Any]] = {
    # 4 photo windows side by side, sprocket holes above and below; the graphic is 3 : 1 (e.g. box [0, 700, 1080, 360])
    "film_strip": {"size": (1080, 360), "windows": [], "aspect": 3.0},
    # torn white paper with a red heart cut out; the photo shows through the heart (square graphic)
    "heart_frame": {"size": (600, 600), "window": (0.08, 0.08, 0.84, 0.84), "aspect": 1.0},
    # white polaroid, thicker bottom edge (graphic is 5 : 6)
    "polaroid": {"size": (600, 720), "window": (0.06, 0.05, 0.88, 0.733), "aspect": 600 / 720},
}

_FILM_HOLE_BAND = 62           # px of the 360 px strip above and below the windows (sprocket holes)
_FILM_GAP = 18
_win_w = (1080 - 5 * _FILM_GAP) / 4
FRAMES["film_strip"]["windows"] = [((_FILM_GAP + k * (_win_w + _FILM_GAP)) / 1080, _FILM_HOLE_BAND / 360, _win_w / 1080,
                                    (360 - 2 * _FILM_HOLE_BAND) / 360) for k in range(4)]


def nearest_colour(hex_colour: str | None) -> str:
    """The LEAK_COLOURS name closest to a measured colour (#RRGGBB); warm when unknown."""
    try:
        h = str(hex_colour or "").lstrip("#")
        rgb = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return "warm"
    # compare the light's tint (normalised to its brightest channel), not its brightness
    top = max(1, max(rgb))
    tint = [c * 255 / top for c in rgb]
    return min(LEAK_COLOURS, key=lambda k: sum((a - b) ** 2 for a, b in zip(tint, LEAK_COLOURS[k])))


def name_of(kind: str, *, side: str = "all", colour: str = "warm") -> str:
    if kind == "light_leak":
        return f"leak_{side if side in LEAK_SIDES else 'all'}_{colour if colour in LEAK_COLOURS else 'warm'}_{VERSION}.png"
    return f"{kind}_{VERSION}.png"


def url(name: str) -> str:
    from ..config import get_settings
    return f"{get_settings().supabase_url}/storage/v1/object/public/template-media/{FOLDER}/{name}"


def is_overlay_url(src: Any) -> str | None:
    """The file name when `src` is one of our overlay links."""
    marker = f"/template-media/{FOLDER}/"
    if isinstance(src, str) and marker in src:
        return src.rsplit("/", 1)[-1]
    return None


# ───────────────────────────────────────────────────────────── drawing
def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def _leak(side: str, colour: str) -> bytes:
    """A soft glow of light coming in from one side (or a wash over everything), drawn at half the canvas size (the
    clip covers the canvas). Alpha falls off smoothly; Shotstack draws it over the photos."""
    w, h = 540, 960
    r, g, b = LEAK_COLOURS.get(colour, LEAK_COLOURS["warm"])
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    centres = {"left": (-0.15 * w, 0.62 * h), "right": (1.15 * w, 0.38 * h), "top": (0.35 * w, -0.1 * h),
               "bottom": (0.4 * w, 1.1 * h), "all": (0.5 * w, 0.5 * h)}
    cx, cy = centres.get(side, centres["all"])
    reach = 0.95 * h if side == "all" else 0.75 * h
    d = np.sqrt((xs - cx) ** 2 + ((ys - cy) * 0.8) ** 2) / reach
    alpha = np.clip(1 - d, 0, 1) ** 1.6
    if side == "all":
        alpha = 0.35 + 0.65 * alpha
    # a second, smaller hot spot gives the uneven look of a real leak
    hx, hy = cx + (0.25 * w if side != "right" else -0.25 * w), cy + 0.12 * h
    alpha = np.clip(alpha + 0.22 * np.clip(1 - np.sqrt((xs - hx) ** 2 + (ys - hy) ** 2) / (0.45 * h), 0, 1) ** 3, 0, 1)
    alpha *= 0.85  # never fully opaque: a leak tints the photo, it does not hide it
    core = np.clip(alpha * 1.4 - 0.75, 0, 1)[..., None] * 0.6  # the hottest part turns towards white
    rgb = np.array([r, g, b], np.float32) * (1 - core) + 255 * core
    img = np.dstack([rgb, alpha[..., None] * 255]).astype(np.uint8)
    return _png(Image.fromarray(img, "RGBA"))


def _film_strip() -> bytes:
    w, h = FRAMES["film_strip"]["size"]
    img = Image.new("RGBA", (w, h), (18, 16, 16, 245))
    d = ImageDraw.Draw(img)
    for x, y, ww, hh in FRAMES["film_strip"]["windows"]:
        d.rectangle([round(x * w), round(y * h), round((x + ww) * w) - 1, round((y + hh) * h) - 1], fill=(0, 0, 0, 0))
    hole_w, hole_h, step = 26, 18, 54
    for x in range(14, w - hole_w, step):
        for y in ((_FILM_HOLE_BAND - hole_h) // 2, h - (_FILM_HOLE_BAND + hole_h) // 2):
            d.rounded_rectangle([x, y, x + hole_w, y + hole_h], radius=4, fill=(236, 230, 220, 235))
    # frame numbers in the bottom band, the small orange marks of real film
    for k in range(4):
        x = round((FRAMES["film_strip"]["windows"][k][0] + 0.03) * w)
        d.text((x, h - _FILM_HOLE_BAND + 4), f"{k + 2}A", fill=(232, 150, 60, 230))
    return _png(img)


def _heart_points(cx: float, cy: float, size: float, n: int = 240) -> list[tuple[float, float]]:
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * size / 34, cy - y * size / 34 - size * 0.04))
    return pts


def _torn_outline(w: int, h: int, inset: float, jag: float, seed: int) -> list[tuple[float, float]]:
    """A rectangle with torn (jagged) edges, all of it outside [inset .. 1 - inset]."""
    rnd = random.Random(seed)
    pts: list[tuple[float, float]] = []
    for side in range(4):
        for k in range(28):
            f = k / 28
            j = inset - rnd.uniform(0, jag)
            if side == 0:
                pts.append((f * w, j * h))
            elif side == 1:
                pts.append(((1 - j) * w, f * h))
            elif side == 2:
                pts.append(((1 - f) * w, (1 - j) * h))
            else:
                pts.append((j * w, (1 - f) * h))
    return pts


def _heart_frame() -> bytes:
    w, h = FRAMES["heart_frame"]["size"]
    scale = 2  # drawn big, then smoothed down
    W, H = w * scale, h * scale
    paper = Image.new("L", (W, H), 0)
    ImageDraw.Draw(paper).polygon(_torn_outline(W, H, 0.07, 0.065, seed=7), fill=255)
    hole = Image.new("L", (W, H), 0)
    heart = _heart_points(W / 2, H / 2 + H * 0.02, W * 0.84)
    ImageDraw.Draw(hole).polygon(heart, fill=255)
    ring = Image.new("L", (W, H), 0)
    ImageDraw.Draw(ring).polygon(heart, outline=255, width=round(W * 0.07))  # a closed outline (a line left a gap)
    rgb = Image.new("RGB", (W, H), (246, 243, 236))
    rgb.paste((200, 22, 44), mask=ring)
    # a darker inner edge on the ring, so it reads as folded paper
    inner = Image.new("L", (W, H), 0)
    ImageDraw.Draw(inner).polygon(heart, outline=255, width=round(W * 0.018))
    rgb.paste((130, 10, 26), mask=inner)
    alpha = np.array(paper, np.float32)
    alpha[np.array(hole) > 0] = 0
    alpha = np.maximum(alpha, np.array(ring, np.float32))
    img = Image.merge("RGBA", (*rgb.split(), Image.fromarray(alpha.astype(np.uint8))))
    # a soft shadow under the paper and the ring, never across the heart's middle (it darkened the photo there)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.putalpha(Image.fromarray(alpha.astype(np.uint8)).filter(ImageFilter.GaussianBlur(10)).point(lambda v: v * 0.35))
    out = Image.alpha_composite(shadow, img)
    return _png(out.resize((w, h), Image.LANCZOS))


def _polaroid() -> bytes:
    w, h = FRAMES["polaroid"]["size"]
    img = Image.new("RGBA", (w, h), (250, 248, 244, 255))
    x, y, ww, hh = FRAMES["polaroid"]["window"]
    ImageDraw.Draw(img).rectangle([round(x * w), round(y * h), round((x + ww) * w) - 1, round((y + hh) * h) - 1],
                                  fill=(0, 0, 0, 0))
    return _png(img)


@lru_cache(maxsize=64)
def draw(name: str) -> bytes:
    """The PNG for an overlay file name (see `name_of`)."""
    stem = name.removesuffix(f"_{VERSION}.png")
    if stem.startswith("leak_"):
        _, side, colour = stem.split("_", 2)
        return _leak(side, colour)
    return {"film_strip": _film_strip, "heart_frame": _heart_frame, "polaroid": _polaroid}[stem]()


def ensure_in(movie: Any) -> int:
    """Uploads every overlay graphic the design links to (upsert, one-year cache: the names are versioned). Returns how many."""
    import json

    from ..db import IMMUTABLE, TEMPLATE_BUCKET, upload_bytes

    names = sorted({n for n in (is_overlay_url(s) for s in _srcs(json.loads(json.dumps(movie or {})))) if n})
    for n in names:
        upload_bytes(TEMPLATE_BUCKET, f"{FOLDER}/{n}", draw(n), "image/png", IMMUTABLE)
    return len(names)


def _srcs(node: Any):
    if isinstance(node, dict):
        if isinstance(node.get("src"), str):
            yield node["src"]
        for v in node.values():
            yield from _srcs(v)
    elif isinstance(node, list):
        for v in node:
            yield from _srcs(v)
