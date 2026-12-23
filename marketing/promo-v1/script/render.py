"""
Geetzy promo v1 — motion renderer (1080x1920, 30 fps, 37.8 s).

Visual design = Desigma page "Promo v1 – 9:16" (app screens exported to assets/screens/ at 3x).
This file only does the MOTION: phone mockup + 3D tilt, screen transitions, logo reveal (the GWave.tsx storyboard),
kinetic headlines + captions, light sweeps, confetti. Timings come from timeline.json + audio/words-timeline.json.

  python render.py --stills 1.8,5.6,...      -> frames/still_<t>.png  (+ frames/storyboard.jpg)
  python render.py --video out.mp4 [--nocaps] -> H.264 intermediate (no audio)
"""
from __future__ import annotations

import argparse, json, math, os, pathlib, subprocess, sys
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1]          # marketing/promo-v1
REPO = ROOT.parents[1]
FF = str(REPO / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
FONTS = REPO / "mobile/node_modules/@expo-google-fonts"
W, H, FPS, DUR = 1080, 1920, 30, 37.8
PH_Y, PH_S = 1035, 1.22          # resting phone centre + scale (screen 464 x 1030 px)

PINK, MAGENTA, VIOLET, GOLD = (255, 77, 141), (192, 76, 240), (124, 92, 255), (255, 200, 87)
BG = (10, 10, 15)

# ----------------------------------------------------------------------------------------------- easing / time
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def lerp(a, b, t): return a + (b - a) * t
def ease_out(t): return 1 - (1 - t) ** 3
def ease_in(t): return t ** 3
def ease_io(t): return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2

def bezier(x1, y1, x2, y2):
    def f(t):
        lo, hi = 0.0, 1.0
        for _ in range(28):                      # solve x(u) = t
            u = (lo + hi) / 2
            x = 3 * (1 - u) ** 2 * u * x1 + 3 * (1 - u) * u ** 2 * x2 + u ** 3
            lo, hi = (u, hi) if x < t else (lo, u)
        u = (lo + hi) / 2
        return 3 * (1 - u) ** 2 * u * y1 + 3 * (1 - u) * u ** 2 * y2 + u ** 3
    return f
SLIDE = bezier(0.32, 0.72, 0, 1)                 # motion.slideMs curve from the app

def p(t, a, b, ease=ease_out):
    """Progress of t between a and b, eased."""
    if b <= a: return 1.0 if t >= a else 0.0
    return ease(clamp((t - a) / (b - a)))

# ----------------------------------------------------------------------------------------------- compositing
def to_premul(img: Image.Image) -> np.ndarray:
    a = np.asarray(img.convert("RGBA"), np.float32) / 255.0
    a[..., :3] *= a[..., 3:4]
    return a

def over(canvas: np.ndarray, layer: np.ndarray, x: int, y: int, opacity: float = 1.0):
    """Premultiplied 'over' of layer (h,w,4) onto canvas (H,W,3) at (x,y)."""
    if opacity <= 0.002: return
    h, w = layer.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, canvas.shape[1]), min(y + h, canvas.shape[0])
    if x0 >= x1 or y0 >= y1: return
    l = layer[y0 - y:y1 - y, x0 - x:x1 - x]
    a = l[..., 3:4] * opacity
    canvas[y0:y1, x0:x1] = l[..., :3] * opacity + canvas[y0:y1, x0:x1] * (1 - a)

def add(canvas: np.ndarray, layer_rgb: np.ndarray, x: int, y: int, k: float = 1.0):
    h, w = layer_rgb.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, canvas.shape[1]), min(y + h, canvas.shape[0])
    if x0 >= x1 or y0 >= y1: return
    canvas[y0:y1, x0:x1] += layer_rgb[y0 - y:y1 - y, x0 - x:x1 - x] * k

def warp(layer: np.ndarray, cx: float, cy: float, scale=1.0, rot_y=0.0, rot_z=0.0, f=2400.0):
    """Place a premultiplied layer centred at (cx,cy) with scale, Y rotation (3D, degrees) and Z rotation.
    Returns (warped, x, y)."""
    h, w = layer.shape[:2]
    pts = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]], np.float32)
    ry, rz = math.radians(rot_y), math.radians(rot_z)
    out = []
    for x, y in pts:
        x, y = x * scale, y * scale
        z = x * math.sin(ry); x = x * math.cos(ry)
        k = f / (f + z); x, y = x * k, y * k
        x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
        out.append([cx + x, cy + y])
    out = np.array(out, np.float32)
    bx0, by0 = np.floor(out.min(0)).astype(int) - 2
    bx1, by1 = np.ceil(out.max(0)).astype(int) + 2
    M = cv2.getPerspectiveTransform((pts + [w / 2, h / 2]).astype(np.float32), (out - [bx0, by0]).astype(np.float32))
    res = cv2.warpPerspective(layer, M, (int(bx1 - bx0), int(by1 - by0)), flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    return res, int(bx0), int(by0)

def blur(layer: np.ndarray, r: float) -> np.ndarray:
    if r < 0.5: return layer
    k = int(r * 3) | 1
    pad = k
    big = cv2.copyMakeBorder(layer, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    return cv2.GaussianBlur(big, (k, k), r)

# ----------------------------------------------------------------------------------------------- fonts + text
@lru_cache(None)
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    files = {"baloo": "baloo-2/800ExtraBold/Baloo2_800ExtraBold.ttf", "inter800": "inter/800ExtraBold/Inter_800ExtraBold.ttf",
             "inter700": "inter/700Bold/Inter_700Bold.ttf", "inter600": "inter/600SemiBold/Inter_600SemiBold.ttf",
             "inter500": "inter/500Medium/Inter_500Medium.ttf"}
    return ImageFont.truetype(str(FONTS / files[name]), size)

def gradient(w, h, stops=(PINK, MAGENTA, VIOLET), angle=20) -> np.ndarray:
    xs = np.linspace(0, 1, w)[None, :]; ys = np.linspace(0, 1, h)[:, None]
    a = math.radians(angle)
    t = clamp_arr((xs * math.cos(a) + ys * math.sin(a)) / (math.cos(a) + math.sin(a)))
    n = len(stops) - 1
    idx = np.minimum((t * n).astype(int), n - 1); f = (t * n - idx)[..., None]
    s = np.array(stops, np.float32) / 255.0
    return s[idx] * (1 - f) + s[np.minimum(idx + 1, n)] * f

def clamp_arr(a): return np.clip(a, 0, 1)

def text_layer(text: str, fnt, fill=(255, 255, 255), tracking=0.0, grad=None, shadow=0.0) -> np.ndarray:
    """Premultiplied RGBA of one line. fill = colour, or grad = gradient stops. tracking in px per letter."""
    asc, desc = fnt.getmetrics()
    width = int(fnt.getlength(text) + max(0, len(text) - 1) * tracking) + 8
    hgt = asc + desc + 8
    m = Image.new("L", (width, hgt), 0); d = ImageDraw.Draw(m)
    if tracking:
        for i, ch in enumerate(text):
            d.text((4 + fnt.getlength(text[:i]) + i * tracking, 4), ch, font=fnt, fill=255)
    else:
        d.text((4, 4), text, font=fnt, fill=255)
    mask = np.asarray(m, np.float32)[..., None] / 255.0
    col = gradient(width, hgt, grad) if grad else np.broadcast_to(np.array(fill, np.float32) / 255.0, (hgt, width, 3))
    lay = np.concatenate([col * mask, mask], -1).astype(np.float32)
    if shadow:
        sh = np.zeros_like(lay); sh[..., 3:4] = mask * shadow
        sh = blur(np.roll(sh, 6, 0), 10)
        pad = (sh.shape[0] - hgt) // 2
        base = sh.copy(); over_np(base, lay, pad, pad)
        return base
    return lay

def over_np(dst: np.ndarray, src: np.ndarray, x: int, y: int):
    """over for RGBA premul dst."""
    h, w = src.shape[:2]
    a = src[..., 3:4]
    dst[y:y + h, x:x + w] = src + dst[y:y + h, x:x + w] * (1 - a)

def rich_line(words: list[tuple[str, str]], fnt, space=None, shadow=0.0) -> np.ndarray:
    """One line made of (word, style) where style in white|grad|gold|soft."""
    space = space or fnt.getlength(" ")
    parts = []
    for w_, st in words:
        if st == "grad": parts.append(text_layer(w_, fnt, grad=(PINK, MAGENTA, VIOLET)))
        elif st == "gold": parts.append(text_layer(w_, fnt, fill=GOLD))
        elif st == "soft": parts.append(text_layer(w_, fnt, fill=(201, 195, 218)))
        else: parts.append(text_layer(w_, fnt))
    width = int(sum(pp.shape[1] - 8 for pp in parts) + space * (len(parts) - 1) + 8)
    hgt = max(pp.shape[0] for pp in parts)
    out = np.zeros((hgt, width, 4), np.float32); x = 0
    for pp in parts:
        over_np(out, pp, int(x), 0); x += pp.shape[1] - 8 + space
    if shadow:
        sh = np.zeros_like(out); sh[..., 3] = out[..., 3] * shadow
        sh = blur(np.roll(sh, 6, 0), 12); pad = (sh.shape[0] - hgt) // 2
        over_np(sh, out, pad, pad); return sh
    return out

# ----------------------------------------------------------------------------------------------- assets
SCR = ROOT / "assets/screens"
U = 380 / 360                  # phone screen px per design unit (screen 380 x 844 px)
SW, SH = 380, 844
WORK = 2.0                     # screens are kept at 2x phone size, so zoom-ins stay sharp
WU = U * WORK                  # px per unit in the working images

def load_screen(name, cut=None, height=800):
    im = Image.open(SCR / f"{name}.png").convert("RGBA")
    bg = Image.new("RGBA", im.size, BG + (255,)); bg.alpha_composite(im); im = bg.convert("RGB")
    s = im.width / 360
    if cut:                                         # remove an empty horizontal band (design units)
        a, b = int(cut[0] * s), int(cut[1] * s)
        top, bot = im.crop((0, 0, im.width, a)), im.crop((0, b, im.width, im.height))
        im2 = Image.new("RGB", (im.width, top.height + bot.height)); im2.paste(top, (0, 0)); im2.paste(bot, (0, top.height)); im = im2
    if height:
        im = im.crop((0, 0, im.width, int(height * s)))
    return im.resize((int(360 * WU), int(im.height / s * WU)), Image.LANCZOS)

class Assets:
    def __init__(self):
        self.home = load_screen("P-Home", height=None)                      # 1460 units tall, scrolls
        tab = Image.open(SCR / "P-Home-tabbar.png").convert("RGBA")
        self.tab = tab.resize((int(tab.width / 3 * WU), int(tab.height / 3 * WU)), Image.LANCZOS)
        self.template = load_screen("P-Template")
        self.details = load_screen("P-Details")
        self.song1 = load_screen("P-Song1", cut=(640, 720))
        self.song4 = load_screen("P-Song4", cut=(640, 720))
        self.song_ready = load_screen("P-Song-ready", cut=(640, 720))
        self.making = load_screen("P-Making")
        self.pay = load_screen("P-Pay", cut=(680, 760))
        self.share = load_screen("P-Share", cut=(720, 800))
        sheet = Image.open(SCR / "P-LanguageSheet.png").convert("RGBA")
        self.sheet = sheet.resize((int(360 * WU), int(300 * WU)), Image.LANCZOS)
        # details: the empty look of each photo slot (so photos can pop in one by one)
        self.slots = [(36, 214, 140, 160), (184, 214, 66, 76), (258, 214, 66, 76), (184, 298, 66, 76)]
        # making: clean background where the "68%" sits, so we can count 0-100
        mk = np.array(self.making); r = [int(v * WU) for v in (138, 305, 222, 356)]
        mask = np.zeros(mk.shape[:2], np.uint8); mask[r[1]:r[3], r[0]:r[2]] = 255
        self.making_clean = Image.fromarray(cv2.inpaint(mk, mask, 9, cv2.INPAINT_TELEA))
        # hero gift video: seconds 1.2-4.8 of the real "Birthday Pop Collage" template render
        self.hero = self._video(ROOT / "assets/previews/TPL-BI-1871.mp4", 1.2, 3.8)
        badge = Image.open(ROOT / "assets/badge/en_badge_web_generic.png").convert("RGBA")
        bb = badge.getbbox(); badge = badge.crop(bb)
        self.badge = badge
        self.grain = [(np.random.default_rng(i).random((H // 2, W // 2), np.float32) - 0.5) for i in range(6)]
        self.photo_layer_cache = {}

    def _video(self, path, start, length):
        w, h = int(SW * WORK), int(SH * WORK)
        raw = subprocess.run([FF, "-v", "error", "-ss", str(start), "-t", str(length), "-i", str(path),
                              "-vf", f"fps={FPS},scale={w}:-2:flags=lanczos,crop={w}:{min(h, 9999)}:0:(ih-{h})/2" if False else
                              f"fps={FPS},scale=-2:{h}:flags=lanczos,crop={w}:{h}",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        n = len(raw) // (w * h * 3)
        return np.frombuffer(raw, np.uint8)[: n * w * h * 3].reshape(n, h, w, 3)

A: Assets | None = None

# ----------------------------------------------------------------------------------------------- background
@lru_cache(None)
def glow_sprite(size: int, color: tuple, strength: float) -> np.ndarray:
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    r = np.hypot(xx - size / 2, yy - size / 2) / (size / 2)
    a = np.clip(1 - r, 0, 1) ** 2.2 * strength
    c = np.array(color, np.float32) / 255
    return np.concatenate([c * a[..., None], a[..., None]], -1)

@lru_cache(None)
def vignette() -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.hypot((xx - W / 2) / (W * 0.75), (yy - H / 2) / (H * 0.7))
    return (1 - np.clip(r - 0.35, 0, 1) * 0.55)[..., None]

def background(t: float, energy: float = 1.0) -> np.ndarray:
    c = np.empty((H, W, 3), np.float32); c[:] = np.array(BG, np.float32) / 255
    g1 = glow_sprite(1500, (180, 76, 240), 0.30 * energy)
    g2 = glow_sprite(1200, (255, 77, 141), 0.16 * energy)
    over(c, g1, int(540 - 750 + 90 * math.sin(t * 0.35)), int(700 - 750 + 60 * math.cos(t * 0.27)))
    over(c, g2, int(700 - 600 + 70 * math.cos(t * 0.31)), int(1350 - 600 + 50 * math.sin(t * 0.22)))
    return c

def finish(c: np.ndarray, t: float) -> np.ndarray:
    c *= vignette()
    g = A.grain[int(t * FPS) % 6]
    c += cv2.resize(g, (W, H), interpolation=cv2.INTER_NEAREST)[..., None] * 0.035
    return (np.clip(c, 0, 1) * 255 + 0.5).astype(np.uint8)

def light_sweep(c: np.ndarray, t: float, a: float, b: float, strength=0.55, angle=-18):
    k = (t - a) / (b - a)
    if not 0 <= k <= 1: return
    x = lerp(-700, W + 700, ease_io(k))
    band = np.zeros((H, W), np.float32)
    xx = np.arange(W, dtype=np.float32)[None, :]; yy = np.arange(H, dtype=np.float32)[:, None]
    d = (xx - x) * math.cos(math.radians(angle)) + (yy - H / 2) * math.sin(math.radians(angle))
    band = np.exp(-(d / 180) ** 2) * strength * math.sin(math.pi * k)
    col = gradient(W, H, (PINK, MAGENTA, VIOLET), 70)
    c += col * band[..., None]

# ----------------------------------------------------------------------------------------------- phone
@lru_cache(None)
def phone_frame(scale: float = 1.0):
    """Body RGBA (premul) + screen mask, at phone size * scale."""
    s = scale * 2                                   # draw at 2x, downsample later with the screen
    bez = 11 * s; sw, sh = SW * s, SH * s
    bw, bh = int(sw + 2 * bez), int(sh + 2 * bez)
    R = 58 * s; r = R - bez
    body = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(body)
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), R, fill=(18, 18, 24, 255))
    d.rounded_rectangle((1.5 * s, 1.5 * s, bw - 1 - 1.5 * s, bh - 1 - 1.5 * s), R - 1.5 * s, outline=(70, 66, 88, 255), width=int(1.5 * s))
    d.rounded_rectangle((bez, bez, bw - bez, bh - bez), r, fill=(0, 0, 0, 0))
    # side buttons
    d.rounded_rectangle((bw - 3 * s, 190 * s, bw, 260 * s), 2 * s, fill=(40, 40, 52, 255))
    d.rounded_rectangle((bw - 3 * s, 290 * s, bw, 330 * s), 2 * s, fill=(40, 40, 52, 255))
    mask = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((bez, bez, bw - bez, bh - bez), r, fill=255)
    cam = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    ImageDraw.Draw(cam).ellipse((bw / 2 - 6 * s, bez + 5 * s, bw / 2 + 6 * s, bez + 17 * s), fill=(5, 5, 8, 255))
    return body, mask, cam, int(bez)

def phone_layer(screen: Image.Image, scale: float = 1.0) -> np.ndarray:
    """Phone with the given screen (any size, 9:20). Returns premultiplied RGBA at phone px * scale."""
    body, mask, cam, bez = phone_frame(round(scale, 2))
    bw, bh = body.size
    full = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    scr = screen.convert("RGB").resize((bw - 2 * bez, bh - 2 * bez), Image.BILINEAR if screen.width > bw else Image.LANCZOS)
    full.paste(scr, (bez, bez))
    full.putalpha(mask)
    full = Image.alpha_composite(full, body); full = Image.alpha_composite(full, cam)
    # glass reflection, very soft
    out = to_premul(full)
    h = out.shape[0]
    refl = np.linspace(0.06, 0, h, dtype=np.float32)[:, None] * (np.asarray(mask, np.float32) / 255)
    out[..., :3] += refl[..., None]
    out = cv2.resize(out, (bw // 2, bh // 2), interpolation=cv2.INTER_AREA)
    return out

def draw_phone(c, screen, cx, cy, scale=1.0, rot_y=0.0, rot_z=0.0, opacity=1.0, glow=1.0, blur_r=0.0):
    if opacity <= 0.01: return
    # shadow + brand glow under the phone
    sh = glow_sprite(900, (180, 76, 240), 0.45 * glow)
    over(c, cv2.resize(sh, (int(900 * scale), int(700 * scale))), int(cx - 450 * scale), int(cy + 120 * scale), opacity)
    dark = glow_sprite(700, (0, 0, 0), 0.0); dark = dark.copy(); dark[..., 3] = glow_sprite(700, (255, 255, 255), 0.6)[..., 3]
    over(c, cv2.resize(dark, (int(620 * scale), int(160 * scale))), int(cx - 310 * scale), int(cy + 400 * scale), opacity)
    ls = min(1.6, max(0.5, round(scale * 10) / 10))          # draw the phone near its real size (sharp), warp the rest
    lay = phone_layer(screen, ls)
    if blur_r: lay = blur(lay, blur_r)
    wl, x, y = warp(lay, cx, cy, scale / ls, rot_y, rot_z)
    over(c, wl, x, y, opacity)

# ----------------------------------------------------------------------------------------------- screen helpers (work px)
def ripple(img: Image.Image, t, t0, x_u, y_u, r_u=34):
    k = (t - t0) / 0.45
    if not 0 <= k <= 1: return img
    img = img.copy().convert("RGBA")
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    r = r_u * WU * ease_out(k); a = int(110 * (1 - k))
    x, y = x_u * WU, y_u * WU
    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, a))
    d.ellipse((x - 14 * WU, y - 14 * WU, x + 14 * WU, y + 14 * WU), fill=(255, 255, 255, int(150 * (1 - k) ** 2)))
    return Image.alpha_composite(img, ov).convert("RGB")

def push(a: Image.Image, b: Image.Image, k: float) -> Image.Image:
    """b slides in from the right over a (a shifts 30% left and dims)."""
    k = SLIDE(clamp(k))
    w = a.width
    out = Image.new("RGB", a.size, BG)
    aa = a.point(lambda v: int(v * (1 - 0.5 * k)))
    out.paste(aa, (int(-0.3 * w * k), 0))
    sh = Image.new("RGBA", (40, a.height), (0, 0, 0, 0))
    out.paste(b, (int(w * (1 - k)), 0))
    return out

def crossfade(a: Image.Image, b: Image.Image, k: float) -> Image.Image:
    return Image.blend(a.convert("RGB"), b.convert("RGB"), clamp(k))

def home_at(scroll_u: float, press: float = 0.0, t=None) -> Image.Image:
    s = int(scroll_u * WU)
    img = A.home.crop((0, s, A.home.width, s + int(800 * WU))).convert("RGBA")
    if press:                                     # card press: darken + shrink the Birthday Pop Collage card
        x0, y0, x1, y1 = [int(v * WU) for v in (20, 464 - scroll_u, 174, 738 - scroll_u)]
        card = img.crop((x0, y0, x1, y1)); sc = 1 - 0.03 * press
        cw, ch = int(card.width * sc), int(card.height * sc)
        card = card.resize((cw, ch), Image.LANCZOS)
        img.paste((10, 10, 15, 255), (x0, y0, x1, y1)); img.paste(card, (x0 + (x1 - x0 - cw) // 2, y0 + (y1 - y0 - ch) // 2))
    tab = A.tab
    img.alpha_composite(tab, ((img.width - tab.width) // 2, int(720 * WU)))
    return img.convert("RGB")

def details_at(t, t0) -> Image.Image:
    """Photos pop into the mosaic one by one from t0; the name 'Priya' types in later."""
    img = A.details.copy()
    d = ImageDraw.Draw(img)
    for i, (x, y, w, h) in enumerate(A.slots):
        k = (t - (t0 + i * 0.2)) / 0.32
        if k >= 1: continue
        photo = A.details.crop([int(v * WU) for v in (x, y, x + w, y + h)])
        d.rounded_rectangle([v * WU for v in (x, y, x + w, y + h)], 12 * WU, fill=(26, 23, 36), outline=(48, 44, 62), width=int(1 * WU))
        if k > 0:
            e = ease_out(k); sc = 0.7 + 0.3 * e
            pw, ph = max(1, int(photo.width * sc)), max(1, int(photo.height * sc))
            ph_img = photo.resize((pw, ph), Image.LANCZOS)
            m = Image.new("L", (pw, ph), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, pw - 1, ph - 1), 12 * WU * sc, fill=int(255 * e))
            img.paste(ph_img, (int(x * WU + (photo.width - pw) / 2), int(y * WU + (photo.height - ph) / 2)), m)
    # "Add 4 more photos" + count only once all four are in
    return img

def type_name(img: Image.Image, t, t0, t1) -> Image.Image:
    """Reveal 'Priya' in the name field letter by letter (clip from the right) + caret."""
    k = clamp((t - t0) / (t1 - t0))
    if k >= 1 and t > t1 + 0.6: return img
    img = img.copy(); d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = 47, 500, 140, 528
    full_w = 37                                     # width of "Priya" in units
    vis = int(round(5 * k)) / 5 * full_w
    d.rectangle([v * WU for v in (x0 + 2 + vis, y0, x1, y1)], fill=(34, 34, 39))
    if int(t * 2.5) % 2 == 0:
        d.rectangle([v * WU for v in (50 + vis + 1, 503, 51.5 + vis + 1, 523)], fill=(255, 77, 141))
    return img

def slide_steps(a: Image.Image, b: Image.Image, k: float, top=232, bottom=700) -> Image.Image:
    """The song screen's step slide: old card shrinks to 86% + fades, new card grows from 86% in from the right."""
    k = clamp(k); e = SLIDE(k)
    out = (a if k < 0.5 else b).copy()
    y0, y1 = int(top * WU), int(bottom * WU)
    region = Image.new("RGB", (a.width, y1 - y0), BG)
    for img, sx, sc, al in ((a, -0.55 * e, 1 - 0.14 * e, 1 - e), (b, 0.55 * (1 - e), 0.86 + 0.14 * e, e)):
        card = img.crop((0, y0, img.width, y1))
        cw, ch = int(card.width * sc), int(card.height * sc)
        card = card.resize((cw, ch), Image.LANCZOS)
        m = Image.new("L", (cw, ch), int(255 * al))
        region.paste(card, (int((a.width - cw) / 2 + sx * a.width), int((y1 - y0 - ch) / 2)), m)
    out.paste(region, (0, y0))
    foot = Image.blend(a.crop((0, y1, a.width, a.height)), b.crop((0, y1, b.width, b.height)), k)
    out.paste(foot, (0, y1))
    top_img = Image.blend(a.crop((0, 0, a.width, y0)), b.crop((0, 0, b.width, y0)), clamp((k - 0.3) / 0.4))
    out.paste(top_img, (0, 0))
    return out

def generating(img: Image.Image, t, t0, t1) -> Image.Image:
    """After 'Make my song': equaliser in the player card while the song is made."""
    if not t0 <= t <= t1: return img
    img = img.copy(); d = ImageDraw.Draw(img)
    d.rounded_rectangle([v * WU for v in (34, 126, 326, 150)], 6 * WU, fill=(34, 22, 52))
    for i in range(22):
        h = 4 + 9 * abs(math.sin(t * 9 + i * 0.7)) * (0.6 + 0.4 * math.sin(i))
        x = 40 + i * 13
        d.rounded_rectangle([v * WU for v in (x, 138 - h, x + 6, 138 + h)], 3 * WU, fill=(255, 77, 141) if i % 3 else (192, 76, 240))
    return img

def song_ready_at(t, t0) -> Image.Image:
    img = A.song_ready.copy(); d = ImageDraw.Draw(img)
    k = clamp((t - t0) / 6.0)
    w = 80 + (238 - 80) * k
    d.rounded_rectangle([v * WU for v in (86, 144, 86 + 238, 148)], 2 * WU, fill=(60, 52, 80))
    d.rounded_rectangle([v * WU for v in (86, 144, 86 + w, 148)], 2 * WU, fill=(255, 255, 255))
    return img

def making_at(t, t0, t1) -> Image.Image:
    k = ease_io(clamp((t - t0) / (t1 - t0)))
    img = A.making_clean.copy().convert("RGBA")
    pct = int(round(k * 100))
    f = font("inter700", int(36 * WU))
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    s = f"{pct}%"; tw = f.getlength(s)
    d.text((180 * WU - tw / 2, 309 * WU), s, font=f, fill=(255, 255, 255, 255))
    # progress ring around the record
    cx, cy, r = 180 * WU, 189 * WU, 120 * WU
    if k > 0:
        ring = Image.new("RGBA", img.size, (0, 0, 0, 0)); rd = ImageDraw.Draw(ring)
        rd.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + 360 * k, fill=(255, 200, 87, 255), width=int(4 * WU))
        lay = Image.alpha_composite(lay, ring)
    img = Image.alpha_composite(img, lay)
    return img.convert("RGB")

def shimmer(img: Image.Image, t, t0, box_u, dur=0.7) -> Image.Image:
    k = (t - t0) / dur
    if not 0 <= k <= 1: return img
    arr = np.asarray(img, np.float32)
    x0, y0, x1, y1 = [int(v * WU) for v in box_u]
    reg = arr[y0:y1, x0:x1]
    xx = np.arange(x1 - x0)[None, :] + np.arange(y1 - y0)[:, None] * 0.4
    pos = lerp(-60, (x1 - x0) + 60, k)
    band = np.exp(-((xx - pos) / 22) ** 2)[..., None]
    lum = reg.mean(-1, keepdims=True) / 255
    arr[y0:y1, x0:x1] = np.clip(reg + band * lum * 200, 0, 255)
    return Image.fromarray(arr.astype(np.uint8))

def with_sheet(img: Image.Image, k: float) -> Image.Image:
    """Language sheet slides up over a dimmed screen."""
    if k <= 0: return img
    base = img.convert("RGBA")
    dim = Image.new("RGBA", base.size, (0, 0, 0, int(150 * k))); base = Image.alpha_composite(base, dim)
    y = int(lerp(base.height, base.height - A.sheet.height + 10 * WU, ease_out(k)))
    base.alpha_composite(A.sheet, (0, y))
    return base.convert("RGB")

def tile_pulse(img: Image.Image, t, t0, box_u, color=(43, 217, 124)) -> Image.Image:
    k = (t - t0) / 0.6
    if not 0 <= k <= 1: return img
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    x0, y0, x1, y1 = [v * WU for v in box_u]; g = 6 * WU * ease_out(k)
    d.rounded_rectangle((x0 - g, y0 - g, x1 + g, y1 + g), 18 * WU, outline=color + (int(255 * (1 - k)),), width=int(2.5 * WU))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")

# ----------------------------------------------------------------------------------------------- logo (GWave.tsx storyboard)
def _arc_points():
    pts = []
    a0 = math.atan2(177.04 - 256, 343.69 - 256)
    for i in range(0, 1201):
        a = a0 - (math.radians(318)) * i / 1200 * (1)       # anticlockwise in screen coords
        a = a0 - (2 * math.pi + a0) * i / 1200
        pts.append((256 + 118 * math.cos(a), 256 + 118 * math.sin(a)))
    for i in range(1, 101):
        pts.append((374 - 44 * i / 100, 256))
    pts = np.array(pts)
    seg = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    return pts, seg
RING_PTS, RING_LEN = _arc_points()

def _spark_poly():
    import re
    d = "M392 190 C393.68 198.96 397.04 202.32 406 204 C397.04 205.68 393.68 209.04 392 218 C390.32 209.04 386.96 205.68 378 204 C386.96 202.32 390.32 198.96 392 190 Z"
    nums = list(map(float, re.findall(r"-?\d+\.?\d*", d)))
    p0 = (nums[0], nums[1]); out = [p0]; i = 2
    while i + 5 < len(nums):
        c1, c2, e = (nums[i], nums[i + 1]), (nums[i + 2], nums[i + 3]), (nums[i + 4], nums[i + 5])
        for s in np.linspace(0, 1, 16)[1:]:
            out.append(tuple((1 - s) ** 3 * np.array(p0) + 3 * (1 - s) ** 2 * s * np.array(c1) + 3 * (1 - s) * s ** 2 * np.array(c2) + s ** 3 * np.array(e)))
        p0 = e; i += 6
    return np.array(out)
SPARK = _spark_poly()

@lru_cache(None)
def ring_grad(n: int):
    xs = np.linspace(100, 412, n)
    X, Y = np.meshgrid(xs, xs)
    vx, vy = 372 - 150, 392 - 128
    tt = np.clip(((X - 150) * vx + (Y - 128) * vy) / (vx * vx + vy * vy), 0, 1)
    stops = np.array([PINK, MAGENTA, VIOLET], np.float32) / 255
    idx = np.minimum((tt * 2).astype(int), 1); f = (tt * 2 - idx)[..., None]
    return stops[idx] * (1 - f) + stops[idx + 1] * f

def logo(size: int, ring: float, bars=(1, 1, 1), spark: float = 1.0) -> np.ndarray:
    """G Wave mark (mark box 100..412) as premultiplied RGBA size x size. ring 0..1 drawn, bars scale, spark 0..1."""
    ss = 3; n = size * ss; k = n / 312.0
    tr = lambda x, y: ((x - 100) * k, (y - 100) * k)
    m = Image.new("L", (n, n), 0); d = ImageDraw.Draw(m)
    if ring > 0:
        L = RING_LEN[-1] * ring; r = 30 * k
        pts = RING_PTS[RING_LEN <= L]
        step = max(1, int(len(pts) / 900))
        for x, y in pts[::step]:
            X, Y = tr(x, y); d.ellipse((X - r, Y - r, X + r, Y + r), fill=255)
        X, Y = tr(*pts[-1]); d.ellipse((X - r, Y - r, X + r, Y + r), fill=255)
    ma = np.asarray(m, np.float32)[..., None] / 255
    rgb = ring_grad(n) * ma
    out = np.concatenate([rgb, ma], -1)
    wb = Image.new("L", (n, n), 0); dw = ImageDraw.Draw(wb)
    for (x, h0), s in zip([(262, 92), (224, 60), (186, 36)], bars):
        if s <= 0.01: continue
        h = h0 * s
        X0, Y0 = tr(x, 256 - h / 2); X1, Y1 = tr(x + 24, 256 + h / 2)
        dw.rounded_rectangle((X0, Y0, X1, Y1), min(12 * k, (Y1 - Y0) / 2), fill=255)
    wa = np.asarray(wb, np.float32)[..., None] / 255
    out = np.concatenate([np.ones((n, n, 3), np.float32) * wa, wa], -1) + out * (1 - wa)
    if spark > 0.01:
        sb = Image.new("L", (n, n), 0)
        ang = math.radians(45 * (1 - spark)); sc = spark
        pts = [(392 + ((x - 392) * math.cos(ang) - (y - 204) * math.sin(ang)) * sc,
                204 + ((x - 392) * math.sin(ang) + (y - 204) * math.cos(ang)) * sc) for x, y in SPARK]
        ImageDraw.Draw(sb).polygon([tr(x, y) for x, y in pts], fill=255)
        sa = np.asarray(sb, np.float32)[..., None] / 255
        out = np.concatenate([np.array(GOLD, np.float32) / 255 * sa, sa], -1) + out * (1 - sa)
    return cv2.resize(out, (size, size), interpolation=cv2.INTER_AREA)

def bars_reveal(t, t0):
    """Bars: pop to 1.3 one by one (90 ms apart), settle, one equaliser beat (from GWave.tsx reveal)."""
    out = []
    for i in range(3):
        s = t - (t0 + 0.65 + i * 0.09)
        if s < 0: out.append(0.0); continue
        if s < 0.2: v = lerp(0, 1.3, ease_out(s / 0.2))
        elif s < 0.36: v = lerp(1.3, 1.0, ease_io((s - 0.2) / 0.16))
        else:
            s2 = s - 0.36 - (0.42 - i * 0.09)
            if s2 < 0: v = 1.0
            elif s2 < 0.15: v = lerp(1, 0.6, ease_io(s2 / 0.15))
            elif s2 < 0.32: v = lerp(0.6, 1, ease_io((s2 - 0.15) / 0.17))
            else: v = 1.0
        out.append(v)
    return out

def beat(t, t0):
    """One equaliser beat on all bars from t0."""
    s = t - t0
    if s < 0 or s > 0.4: return [1, 1, 1]
    return [lerp(1, 0.6, ease_io(s / 0.15)) if s < 0.15 else lerp(0.6, 1, ease_io((s - 0.15) / 0.25))] * 3

def wordmark(size: int) -> np.ndarray:
    f = font("inter800", size)
    return text_layer("geetzy", f, tracking=-0.045 * size)

# ----------------------------------------------------------------------------------------------- headlines / captions
@lru_cache(None)
def headline_line(words: tuple, size: int) -> np.ndarray:
    return rich_line(list(words), font("baloo", size), shadow=0.45)

def draw_headline(c, t, lines, t_in, t_out, y=300, size=100, stagger=0.12):
    """lines = [[(word, style), ...], ...]; each line rises in (opacity + translateY), staggered."""
    for i, ln in enumerate(lines):
        a = t_in + i * stagger
        kin = p(t, a, a + 0.42); kout = p(t, t_out, t_out + 0.25, ease_in)
        if kin <= 0 or kout >= 1: continue
        lay = headline_line(tuple(ln), size)
        dy = (1 - kin) * 28 - kout * 24
        over(c, lay, int(540 - lay.shape[1] / 2), int(y + i * size * 1.02 + dy), kin * (1 - kout))

CAPTION_Y = 1430
CAP_SIZE, CAP_SPACE = 60, 17

@lru_cache(None)
def cap_word(word: str, style: str) -> np.ndarray:
    return rich_line([(word, style)], font("inter800", CAP_SIZE))

@lru_cache(None)
def cap_pill(width: int) -> np.ndarray:
    h = 104; im = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, width - 1, h - 1), h / 2, fill=(10, 10, 15, 175), outline=(255, 255, 255, 26), width=2)
    return to_premul(im)

def draw_captions(c, t, chunks):
    """Word-by-word: each word pops in (scale 0.8 -> 1, 120 ms) when it is spoken, on a dark glass pill."""
    f = font("inter800", CAP_SIZE)
    for ch in chunks:
        a, b, words = ch
        if not a <= t <= b: continue
        kout = p(t, b - 0.1, b, ease_in)
        widths = [f.getlength(w_) for w_, _, _ in words]
        total = sum(widths) + CAP_SPACE * (len(words) - 1)
        pk = p(t, a, a + 0.14)
        left = 540 - total / 2; right = left; xx = left
        for (w_, st, ws), wd in zip(words, widths):          # pill grows to the end of the word being spoken
            k = p(t, ws - 0.05, ws + 0.07)
            if k > 0: right = xx + wd * k
            xx += wd + CAP_SPACE
        pw = int((right - left + 76) / 4) * 4
        if pw > 80:
            pill = cap_pill(pw)
            over(c, pill, int(left - 38), int(CAPTION_Y - 52 + (1 - pk) * 8), pk * (1 - kout))
        x = left
        for (w_, st, ws), wd in zip(words, widths):
            k = p(t, ws - 0.05, ws + 0.07)
            if k > 0:
                lay = cap_word(w_, st); sc = 0.8 + 0.2 * k
                if sc < 0.999:
                    lay = cv2.resize(lay, (max(1, int(lay.shape[1] * sc)), max(1, int(lay.shape[0] * sc))), interpolation=cv2.INTER_AREA)
                over(c, lay, int(x + wd / 2 - lay.shape[1] / 2 - 2), int(CAPTION_Y - lay.shape[0] / 2 - 4 + (1 - k) * 6), k * (1 - kout))
            x += wd + CAP_SPACE

def build_captions():
    words = json.load(open(ROOT / "audio/words-timeline.json", encoding="utf-8"))
    groups = [  # (word indices are matched in order) chunk text with styles
        [("Turn", "w"), ("your", "w"), ("photos", "grad")],
        [("into", "w"), ("a", "w"), ("song", "grad")],
        [("they'll", "w"), ("never", "w"), ("forget.", "w")],
        [("Meet", "w"), ("Geetzy.", "grad")],
        [("Pick", "w"), ("a", "w"), ("template.", "grad")],
        [("Add", "w"), ("a", "w"), ("few", "w"), ("photos,", "grad")],
        [("and", "w"), ("their", "w"), ("name.", "grad")],
        [("Tell", "w"), ("us", "w"), ("about", "w"), ("them,", "w")],
        [("and", "w"), ("AI", "grad"), ("creates", "w"), ("a", "w"), ("song", "grad")],
        [("made", "w"), ("just", "w"), ("for", "w"), ("them.", "w")],
        [("Your", "w"), ("language,", "grad")],
        [("your", "w"), ("mood,", "grad")],
        [("your", "w"), ("style.", "grad")],
        [("Your", "w"), ("video", "w"), ("is", "w"), ("ready", "w")],
        [("in", "w"), ("about", "gold"), ("a", "gold"), ("minute.", "gold")],
        [("Starting", "w"), ("at", "w"), ("just", "w"), ("twenty-nine", "gold"), ("rupees.", "gold")],
        [("So", "w"), ("simple,", "grad")],
        [("anyone", "w"), ("can", "w"), ("make", "w"), ("one.", "w")],
        [("Share", "w"), ("it", "w"), ("straight", "w")],
        [("to", "w"), ("WhatsApp", "grad"), ("or", "w"), ("Instagram.", "grad")],
    ]
    out, wi = [], 0
    for g in groups:
        ws = words[wi:wi + len(g)]
        assert [w["word"] for w in ws] == [x[0] for x in g], ([w["word"] for w in ws], g)
        wi += len(g)
        disp = [(x[0], x[1], w["start"]) for x, w in zip(g, ws)]
        if g[3:4] == [("twenty-nine", "gold")]:                 # show the price as ₹29 on screen
            disp = disp[:3] + [("₹29", "gold", ws[3]["start"])]
        out.append([ws[0]["start"] - 0.06, ws[-1]["end"] + 0.3, disp])
    for i in range(len(out) - 1):                                # never two captions at once
        out[i][1] = min(out[i][1], out[i + 1][0] - 0.02)
    return out

# ----------------------------------------------------------------------------------------------- particles
RNG = np.random.default_rng(7)
CONF = [dict(vx=RNG.uniform(-1000, 1000), vy=RNG.uniform(-1800, -500), rot=RNG.uniform(0, 360), vr=RNG.uniform(-600, 600),
             col=[PINK, MAGENTA, VIOLET, GOLD, (255, 255, 255)][RNG.integers(0, 5)], w=RNG.uniform(8, 13), h=RNG.uniform(14, 22))
        for _ in range(90)]

def confetti(c, t, t0, x0, y0):
    s = t - t0
    if not 0 <= s <= 1.8: return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for q in CONF:
        x = x0 + q["vx"] * s; y = y0 + q["vy"] * s + 1500 * s * s
        a = int(255 * clamp(1 - (s - 1.1) / 0.7))
        ang = math.radians(q["rot"] + q["vr"] * s); w, h = q["w"], q["h"] * abs(math.cos(ang * 0.7)) + 4
        pts = [(x + dx * math.cos(ang) - dy * math.sin(ang), y + dx * math.sin(ang) + dy * math.cos(ang))
               for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
        d.polygon(pts, fill=q["col"] + (a,))
    over(c, to_premul(lay), 0, 0)

# ----------------------------------------------------------------------------------------------- floating chips
@lru_cache(None)
def chip(label: str, style: str = "pink") -> np.ndarray:
    f = font("inter700", 34); tw = f.getlength(label)
    w, h = int(tw + 64), 76
    im = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if style == "pink":
        d.rounded_rectangle((30, 30, 30 + w, 30 + h), h / 2, fill=(255, 77, 141, 255))
    else:
        d.rounded_rectangle((30, 30, 30 + w, 30 + h), h / 2, fill=(30, 26, 42, 235), outline=(255, 255, 255, 60), width=2)
    d.text((30 + 32, 30 + (h - 40) / 2 - 2), label, font=f, fill=(255, 255, 255, 255))
    lay = to_premul(im)
    glow = np.zeros_like(lay); glow[..., :3] = np.array(PINK, np.float32) / 255 * lay[..., 3:4] * 0.5; glow[..., 3] = lay[..., 3] * 0.5
    g = blur(glow, 14); pad = (g.shape[0] - lay.shape[0]) // 2
    over_np(g, lay, pad, pad)
    return g

def draw_chip(c, t, label, t0, x, y, t_out, style="pink"):
    kin = p(t, t0, t0 + 0.35); kout = p(t, t_out, t_out + 0.25, ease_in)
    if kin <= 0 or kout >= 1: return
    lay = chip(label, style)
    sc = 0.6 + 0.4 * kin
    lay = cv2.resize(lay, (int(lay.shape[1] * sc), int(lay.shape[0] * sc)), interpolation=cv2.INTER_AREA)
    bob = 6 * math.sin((t - t0) * 2.4)
    over(c, lay, int(x - lay.shape[1] / 2), int(y - lay.shape[0] / 2 + bob + (1 - kin) * 20), kin * (1 - kout))

@lru_cache(None)
def step_pill(num: str, label: str) -> np.ndarray:
    f = font("inter700", 40); tw = f.getlength(label)
    h = 84; w = int(tw + h + 44)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), h / 2, fill=(255, 255, 255, 18), outline=(255, 255, 255, 40), width=2)
    g = Image.fromarray((gradient(h - 16, h - 16) * 255).astype(np.uint8)).convert("RGBA")
    m = Image.new("L", (h - 16, h - 16), 0); ImageDraw.Draw(m).ellipse((0, 0, h - 17, h - 17), fill=255); g.putalpha(m)
    im.alpha_composite(g, (8, 8))
    fn = font("inter800", 36); nw = fn.getlength(num)
    d.text((8 + (h - 16 - nw) / 2, 8 + (h - 16) / 2 - 22), num, font=fn, fill=(255, 255, 255, 255))
    d.text((h + 10, h / 2 - 25), label, font=f, fill=(255, 255, 255, 255))
    return to_premul(im)

# ----------------------------------------------------------------------------------------------- scenes
CAPS: list = []

def scene_frame(t: float, caps: bool = True) -> np.ndarray:
    energy = 1.0 + 0.35 * p(t, 3.6, 4.3) * (1 - p(t, 6.0, 6.6)) + 0.3 * p(t, 33.0, 33.6)
    c = background(t, energy)
    if t < 0.5: c *= p(t, 0.0, 0.5)

    # ---- S1 hook 0-3.6: the finished gift video playing in a tilted phone
    if t < 4.2:
        k_in = p(t, 0.15, 1.1); k_out = p(t, 3.6, 4.1, ease_in)
        fi = min(len(A.hero) - 1, int(t * FPS))
        scr = Image.fromarray(A.hero[fi])
        scale = lerp(1.3, 1.16, k_in) * lerp(1, 0.55, k_out)
        draw_phone(c, scr, 540 + 10 * math.sin(t), lerp(1080, 1040, k_in) + lerp(0, -160, k_out), scale,
                   rot_y=lerp(24, 14, k_in) - 4 * p(t, 1, 3.6, ease_io) + 30 * k_out, rot_z=lerp(-4, -2, k_in),
                   opacity=k_in * (1 - k_out), blur_r=8 * k_out)
        draw_headline(c, t, [[("Their", "w"), ("photos.", "w")], [("Their", "w"), ("song.", "grad")]], 0.55, 3.35, y=228, size=104, stagger=0.4)
        light_sweep(c, t, 0.1, 1.0, 0.6)

    # ---- S2 logo 3.6-6.6 (ring draws 600 ms, bars pop, spark, beat)
    if 3.7 <= t < 6.8:
        T0 = 4.0
        ring = p(t, T0, T0 + 0.6)
        bars = bars_reveal(t, T0)
        spark = p(t, T0 + 1.0, T0 + 1.28)
        k_out = p(t, 6.25, 6.6, ease_in)
        size = int(380 * (1 - 0.15 * k_out))
        lay = logo(size, ring, tuple(bars), spark)
        over(c, lay, 540 - size // 2, 760 - size // 2 - int(40 * k_out), 1 - k_out)
        wm_k = p(t, 5.05, 5.4)
        wm = wordmark(150)
        over(c, wm, 540 - wm.shape[1] // 2, int(1010 + (1 - wm_k) * 14 - 40 * k_out), wm_k * (1 - k_out))
        light_sweep(c, t, 4.85, 5.6, 0.35, angle=-25)

    # ---- S3 pick + photos 6.6-11.4
    if 6.5 <= t < 11.8:
        k_in = p(t, 6.55, 7.05); k_out = p(t, 11.4, 11.75)
        if t < 7.35:
            scroll = 220 * p(t, 6.75, 7.15, ease_io)
            scr = home_at(scroll, press=p(t, 7.18, 7.28) * (1 - p(t, 7.3, 7.4)))
            scr = ripple(scr, t, 7.18, 97, 601 - 220)
        elif t < 7.6:
            scr = push(home_at(220), A.template, (t - 7.35) / 0.25)
        elif t < 8.0:
            scr = ripple(A.template, t, 7.82, 180, 748)
        elif t < 8.25:
            scr = push(A.template, details_at(t, 8.35), (t - 8.0) / 0.25)
        else:
            scr = type_name(details_at(t, 8.35), t, 9.6, 10.1)
        if t >= 11.4:
            scr = push(scr if t < 11.4 else type_name(details_at(t, 8.35), t, 9.6, 10.1), slide_base(t), (t - 11.4) / 0.3)
        draw_phone(c, scr, 540, lerp(1800, PH_Y, k_in), PH_S, rot_y=lerp(-14, -6, k_in) + 4 * p(t, 7.0, 11.4, ease_io), rot_z=0)
        for i, (n_, lab, t0) in enumerate((("1", "Pick a template", 6.85), ("2", "Add photos & name", 8.2))):
            kin = p(t, t0, t0 + 0.4); kout = p(t, 11.3, 11.55, ease_in)
            if kin <= 0 or kout >= 1: continue
            lay = step_pill(n_, lab)
            dim = 1 - 0.45 * p(t, 8.2, 8.5) if i == 0 else 1
            over(c, lay, int(540 - lay.shape[1] / 2), int(250 + i * 104 + (1 - kin) * 20), kin * (1 - kout) * dim)

    # ---- S4 AI song 11.4-19.8
    if 11.4 <= t < 20.2:
        if t < 11.7:
            pass                                                    # handled by the push in S3
        else:
            scr = song_screen(t)
            k_out = 0.0
            draw_phone(c, scr, 540, PH_Y, PH_S, rot_y=-2 + 4 * math.sin((t - 11.7) * 0.4), rot_z=0)
        draw_headline(c, t, [[("AI", "grad"), ("song,", "grad")], [("made", "w"), ("for", "w"), ("them", "w")]], 11.55, 19.6, y=222, size=94, stagger=0.15)
        draw_chip(c, t, "Hinglish", 16.2, 230, 640, 19.6)
        draw_chip(c, t, "Happy", 17.35, 880, 820, 19.6)
        draw_chip(c, t, "Bollywood pop", 18.2, 250, 1080, 19.6)

    # ---- S5 speed 19.8-24.0
    if 19.8 <= t < 24.3:
        if t < 20.15: scr = push(song_screen(t), making_at(t, 20.3, 23.3), (t - 19.8) / 0.35)
        else: scr = making_at(t, 20.3, 23.3)
        if t >= 24.0: scr = push(scr, pay_at(t), (t - 24.0) / 0.3)
        draw_phone(c, scr, 540, PH_Y, PH_S, rot_y=3 - 3 * p(t, 19.8, 24, ease_io))
        draw_headline(c, t, [[("Ready", "w"), ("in", "w")], [("about", "gold"), ("a", "gold"), ("minute", "gold")]], 20.0, 23.8, y=222, size=94, stagger=0.15)
        k = p(t, 23.3, 23.5) * (1 - p(t, 23.5, 24.0))
        if k > 0:
            g = glow_sprite(1000, GOLD, 0.35 * k); over(c, g, 40, 300)

    # ---- S6 price 24.0-27.0
    if 24.3 <= t < 27.2:
        scr = pay_at(t)
        z = p(t, 24.45, 24.9) * (1 - p(t, 26.7, 27.0, ease_in))     # the price card pops out of the phone
        if t < 27.0:
            draw_phone(c, scr, 540, PH_Y, PH_S, rot_y=0)
            if z > 0:                                                # dim + soften the phone behind the card
                veil = np.zeros((H, W, 4), np.float32); veil[..., 3] = 0.5 * z
                over(c, veil, 0, 0)
        if z > 0:
            card = price_card(scr)
            sc = 0.82 + 0.18 * z
            lay = cv2.resize(card, (int(card.shape[1] * sc), int(card.shape[0] * sc)), interpolation=cv2.INTER_AREA)
            g = glow_sprite(1100, (180, 76, 240), 0.5 * z); over(c, g, 540 - 550, 1010 - 550)
            over(c, lay, int(540 - lay.shape[1] / 2), int(1010 - lay.shape[0] / 2 + (1 - z) * 60), z)
        draw_headline(c, t, [[("From", "w"), ("just", "w"), ("₹29", "gold")]], 24.35, 26.9, y=250, size=128)

    # ---- S7 easy + share 27.0-33.0
    if 27.0 <= t < 33.4:
        fan = p(t, 27.05, 27.7, SLIDE) * (1 - p(t, 29.5, 30.0, ease_io))
        if fan > 0:
            left = home_at(0)
            right = with_sheet(home_at(0), p(t, 27.5, 28.0))
            draw_phone(c, left, lerp(540, 250, fan), PH_Y + 40 * fan, 0.86, rot_y=8 * fan, rot_z=-9 * fan, opacity=fan, glow=0.5)
            draw_phone(c, right, lerp(540, 830, fan), PH_Y + 40 * fan, 0.86, rot_y=-8 * fan, rot_z=9 * fan, opacity=fan, glow=0.5)
        center_scale = lerp(PH_S, 0.98, fan)
        scr = share_at(t)
        k_in = 1.0                                # same pay screen as S6: no fade
        k_out = p(t, 32.9, 33.22, ease_in)
        draw_phone(c, scr, 540, PH_Y + 10 * fan - 120 * k_out, center_scale * (1 - 0.3 * k_out), rot_y=0, opacity=k_in * (1 - k_out), blur_r=6 * k_out)
        draw_headline(c, t, [[("So", "w"), ("simple,", "grad")], [("anyone", "w"), ("can", "w")]], 27.15, 32.8, y=222, size=94, stagger=0.15)
        confetti(c, t, 31.0, 540 + 82 * U * PH_S, PH_Y + (550 - 400) * U * PH_S)

    # ---- S8 end card 33.0-37.8
    if t >= 33.0:
        T0 = 33.22
        ring = p(t, T0, T0 + 0.45)
        bars = bars_reveal(t, T0 - 0.2) if t < 35.8 else beat(t, 35.95)
        spark = p(t, T0 + 0.75, T0 + 1.0)
        size = 300
        over(c, logo(size, ring, tuple(bars), spark), 540 - size // 2, 520)
        wk = p(t, 33.55, 33.95)
        wm = wordmark(140)
        over(c, wm, 540 - wm.shape[1] // 2, int(850 + (1 - wk) * 14), wk)
        tag = ["Songs", "that", "say", "it", "for", "you"]
        tts = [34.4, 34.8, 34.95, 35.15, 35.27, 35.4]
        f = font("inter600", 50)
        xs, x = [], 0
        for w_ in tag: xs.append(x); x += f.getlength(w_ + " ")
        total = x - f.getlength(" ")
        for w_, x0, t0 in zip(tag, xs, tts):
            k = p(t, t0, t0 + 0.3)
            if k <= 0: continue
            lay = text_layer(w_, f, fill=(201, 195, 218))
            over(c, lay, int(540 - total / 2 + x0), int(1030 + (1 - k) * 12), k)
        bk = p(t, 35.2, 35.7)
        if bk > 0:
            b = A.badge; bw = 420; bh = int(b.height * bw / b.width)
            bl = to_premul(b.resize((bw, bh), Image.LANCZOS))
            over(c, bl, 540 - bw // 2, int(1190 + (1 - bk) * 14), bk)
            tm = text_layer("Google Play and the Google Play logo are trademarks of Google LLC.", font("inter500", 22), fill=(125, 119, 144))
            over(c, tm, 540 - tm.shape[1] // 2, 1440, bk)
        light_sweep(c, t, 33.25, 34.1, 0.3, angle=-25)

    if caps: draw_captions(c, t, CAPS)
    return finish(c, t)

# screen builders shared between scenes
def slide_base(t):
    return song_screen(max(t, 11.7))

def song_screen(t):
    if t < 13.9:
        img = A.song1
        img = ripple(img, t, 12.15, 71, 386)
        img = ripple(img, t, 12.7, 68, 492)
        return img
    if t < 14.42:
        return slide_steps(A.song1, A.song4, (t - 13.9) / 0.52)
    if t < 15.95:
        img = ripple(A.song4, t, 15.0, 213, 754)
        return generating(img, t, 15.1, 15.95)
    if t < 16.2:
        return crossfade(generating(A.song4, t, 15.1, 16.2), song_ready_at(t, 16.0), (t - 15.95) / 0.25)
    return song_ready_at(t, 16.0)

def pay_at(t):
    img = A.pay
    img = shimmer(img, t, 25.25, (232, 500, 330, 540), 0.8)
    return img

def price_card(pay_img: Image.Image, box=(20, 493, 340, 615), width=960) -> np.ndarray:
    """The real 'HD video ₹29' card cut from the pay screen, rounded, with a soft shadow."""
    x0, y0, x1, y1 = [int(v * WU) for v in box]
    card = pay_img.crop((x0, y0, x1, y1)).convert("RGBA")
    s = width / card.width; card = card.resize((width, int(card.height * s)), Image.LANCZOS)
    m = Image.new("L", card.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, card.width - 1, card.height - 1), 20 * WU * s, fill=255)
    card.putalpha(m)
    pad = 60; out = Image.new("RGBA", (card.width + 2 * pad, card.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 18, pad + card.width, pad + card.height + 18), 40, fill=(0, 0, 0, 170))
    out = Image.alpha_composite(out, sh.filter(ImageFilter.GaussianBlur(24)))
    out.alpha_composite(card, (pad, pad))
    return to_premul(out)

def share_at(t):
    if t < 29.6:
        return pay_at(t)
    if t < 29.95:
        return push(pay_at(t), A.share, (t - 29.6) / 0.35)
    img = A.share
    img = ripple(img, t, 30.9, 262, 550); img = tile_pulse(img, t, 30.95, (184, 492, 340, 608))
    img = ripple(img, t, 31.95, 98, 550); img = tile_pulse(img, t, 32.0, (20, 492, 176, 608), color=(255, 77, 141))
    return img

# ----------------------------------------------------------------------------------------------- main
def _init():
    global A, CAPS
    A = Assets(); CAPS = build_captions()

def _render(args):
    t, caps = args
    return scene_frame(t, caps).tobytes()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills"); ap.add_argument("--video"); ap.add_argument("--nocaps", action="store_true")
    ap.add_argument("--workers", type=int, default=6); ap.add_argument("--start", type=float, default=0); ap.add_argument("--end", type=float, default=DUR)
    a = ap.parse_args()
    if a.stills:
        _init()
        out = ROOT / "frames"; out.mkdir(exist_ok=True); ims = []
        for s in a.stills.split(","):
            t = float(s); im = Image.fromarray(scene_frame(t, not a.nocaps)); im.save(out / f"still_{t:05.2f}.png"); ims.append(im)
            print("still", t)
        th = [i.resize((270, 480), Image.LANCZOS) for i in ims]
        sheet = Image.new("RGB", (len(th) * 280, 490), (255, 255, 255))
        for i, im in enumerate(th): sheet.paste(im, (i * 280 + 5, 5))
        sheet.save(out / "storyboard.jpg", quality=90)
    if a.video:
        from multiprocessing import Pool
        n0, n1 = int(a.start * FPS), int(round(a.end * FPS))
        enc = subprocess.Popen([FF, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                "-c:v", "libx264", "-preset", os.environ.get("X264_PRESET", "slow"), "-crf", os.environ.get("X264_CRF", "12"), "-pix_fmt", "yuv420p", a.video], stdin=subprocess.PIPE)
        with Pool(a.workers, initializer=_init) as pool:
            for i, buf in enumerate(pool.imap(_render, [(n / FPS, not a.nocaps) for n in range(n0, n1)], chunksize=4)):
                enc.stdin.write(buf)
                if i % 60 == 0: print(f"frame {n0 + i}/{n1}", flush=True)
        enc.stdin.close(); enc.wait()
        print("done", a.video)
