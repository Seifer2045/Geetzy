"""
Geetzy promo v5 - "Camera Love Story: some moments deserve more than a photo" (Hinglish, 45 s, 1080x1920, 30 fps).

Real material only:
  new phone recordings of the app (device/*.mp4): a_browse (Home -> Couple -> Camera Love Story -> its preview -> Continue),
  b_photos (picker search "love_", 10 photos selected, they fill the details mosaic), c_making (template song, Use this song,
  the real making screen 2% -> 44%; the ETA line is painted out).
  The hero = the REAL Camera Love Story template preview (Shotstack render of TPL-AP-8452 with sample photos,
  promo-v2/assets/previews/TPL-AP-8452.mp4 -> assets/hero/). The gift render for Riya did not finish (Shotstack: no credits),
  so the hero is labelled "template preview" on screen.
  S1 gallery = a drawn, unbranded gallery screen. Photos = Unsplash (assets/photos/credits.json).
Reuses v2's helpers (phone screens, cards, pills) and through them v1's phone, logo, headline and caption code.

  python render.py --prep                       -> frames/hero_* (one time)
  python render.py --stills 1.5,6.2,...         -> frames/still_<t>.png + frames/storyboard.jpg
  python render.py --video out.mp4 [--nocaps]   -> H.264 (no audio)
"""
from __future__ import annotations

import argparse, importlib.util, json, math, os, pathlib, subprocess
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parents[1]                 # marketing/promo-v5
V2ROOT = ROOT.parent / "promo-v2"
_spec = importlib.util.spec_from_file_location("render_v2", V2ROOT / "script/render.py")
V = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(V)   # v2 (it imports v1 as `render`)
R = V.R
from render import (p, lerp, clamp, ease_out, ease_in, ease_io, SLIDE, over, warp, font, gradient, text_layer,  # noqa: E402  (v1)
                    to_premul, glow_sprite, light_sweep, draw_phone, crossfade, logo, bars_reveal, beat, wordmark, rich_line,
                    PINK, MAGENTA, VIOLET, GOLD, BG)

FF = R.FF
W, H, FPS, DUR = 1080, 1920, 30, 45.0
PH_Y, PH_S = 960, 1.2
R.CAPTION_Y = 1500                                                  # above the Reels / Shorts bottom UI
HEAD_Y = 200
DEV = V.DEV
HERO = ROOT / "assets/hero/camera-love-story-preview.mp4"          # real template preview (13 s, 540x960, 25 fps)

# ----------------------------------------------------------------------------------------------- frame sources
TAKES5 = json.load(open(ROOT / "frames/takes/index.json"))
_take_v2 = V.take

@lru_cache(maxsize=96)
def _painted(f: str, boxes: tuple) -> Image.Image:
    """Paint out app text that states a time ("About 1 min left"): the promo makes no speed claims."""
    a = np.asarray(V._jpg(f)).copy()
    for x0, y0, x1, y1 in boxes:
        m = np.zeros(a.shape[:2], np.uint8); m[y0:y1, x0:x1] = 255
        a = cv2.inpaint(a, m, 6, cv2.INPAINT_TELEA)
        pad = 10
        a[y0:y1, x0:x1] = cv2.GaussianBlur(a[y0 - pad:y1 + pad, x0 - pad:x1 + pad], (0, 0), 6)[pad:-pad, pad:-pad]
    return Image.fromarray(a)

PAINT = {"c_making": [(17.2, 30.0, ((250, 698, 512, 746),))]}       # take: [(src t0, src t1, boxes in working px)]

def take(name: str, t_src: float) -> Image.Image:
    if name in TAKES5:
        info = TAKES5[name]; i = max(0, min(info["frames"] - 1, int(round(t_src * 30))))
        f = str(ROOT / f"frames/takes/{name}/{i:05d}.jpg")
        for a, b, boxes in PAINT.get(name, []):
            if a <= t_src <= b: return _painted(f, boxes)
        return V._jpg(f)
    return _take_v2(name, t_src)
V.take = take

def prep():
    jobs = [("hero_scr", f"scale=-2:{V.SCR_H}:flags=lanczos,crop={V.SCR_W}:{V.SCR_H}"),
            ("hero_big", "scale=720:1280:flags=lanczos")]
    for name, vf in jobs:
        d = ROOT / "frames" / name; d.mkdir(parents=True, exist_ok=True)
        if any(d.iterdir()): continue
        subprocess.run([FF, "-v", "error", "-i", str(HERO), "-vf", f"fps=30,{vf}", "-q:v", "2",
                        "-start_number", "0", str(d / "%05d.jpg")], check=True)
        print("prep", name)

_N: dict = {}
def seq(folder: str, t_src: float) -> Image.Image:
    d = ROOT / "frames" / folder
    if folder not in _N: _N[folder] = len(list(d.glob("*.jpg")))
    return V._jpg(str(d / f"{max(0, min(_N[folder] - 1, int(t_src * 30))):05d}.jpg"))

# ----------------------------------------------------------------------------------------------- assets
S1_NAMES = ["dance", "cake", "highfive", "party", "selfie", "lights2", "lights1"]
GALLERY = ["laugh1", "dance", "lights1", "x_fairy", "selfie", "cake", "party", "highfive", "x_hug", "lights2", "laugh2", "kiss",
           "dance", "party", "laugh1"]
LOVE = {"laugh1": 0, "dance": 1, "lights1": 2, "selfie": 3, "cake": 4, "party": 5, "highfive": 6, "lights2": 7, "laugh2": 8, "kiss": 9}

class Assets(V.Assets):
    def __init__(self):
        super().__init__()
        self.raw = {n: Image.open(ROOT / f"assets/photos/{n}.jpg").convert("RGB") for n in set(GALLERY) | set(S1_NAMES)}
        self.ph = {}
        for n in S1_NAMES:
            im = self.raw[n]; bw, bh = int(W * 1.25), int(H * 1.25)
            self.ph[n] = np.asarray(V.Assets._cover(im, bw, bh), np.float32) / 255
        bg = self.raw["lights1"].resize((W // 4, H // 4), Image.BILINEAR)
        bg = cv2.GaussianBlur(np.asarray(bg, np.float32) / 255, (0, 0), 7)
        self.party_bg = cv2.resize(bg, (int(W * 1.25), int(H * 1.25)), interpolation=cv2.INTER_LINEAR)
        self.love = [Image.open(ROOT / f"assets/gift_photos/love_{i:02d}.jpg").convert("RGB") for i in range(1, 11)]
        self.pol = [self._polaroid(ph) for ph in self.love]
        cw, ch = 360, 384                                              # 9:16 collage (720 x 1280) of the 10 photos, 2 x 5 (last row 3)
        self.collage = Image.new("RGB", (720, 1280), (12, 11, 18))
        for i, ph in enumerate(self.love[:8]):
            self.collage.paste(V.Assets._cover(ph, cw - 6, 256 - 6), ((i % 2) * cw + 3, (i // 2) * 256 + 3))
        for j, ph in enumerate(self.love[8:]):
            self.collage.paste(V.Assets._cover(ph, cw - 6, 256 - 6), (j * cw + 3, 4 * 256 + 3))
        self.gallery = self._gallery()

    @staticmethod
    def _polaroid(ph: Image.Image) -> np.ndarray:
        w, h, b = 300, 360, 14
        im = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle((20, 24, 20 + w, 24 + h), 10, fill=(0, 0, 0, 90))
        sh = to_premul(im); sh = cv2.GaussianBlur(sh, (0, 0), 8)
        card = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(card)
        d.rounded_rectangle((20, 20, 20 + w, 20 + h), 10, fill=(250, 248, 252, 255))
        card.paste(V.Assets._cover(ph, w - 2 * b, h - 2 * b - 34), (20 + b, 20 + b))
        lay = to_premul(card)
        return sh * (1 - lay[..., 3:4]) + lay

    def _gallery(self) -> Image.Image:
        """A drawn, unbranded phone gallery (taller than the screen, it scrolls)."""
        u = DEV; w = V.SCR_W; cols, gap = 3, int(6 * u); cell = (w - gap * (cols + 1)) // cols
        top = int(420 * u); rows = (len(GALLERY) + cols - 1) // cols
        im = Image.new("RGB", (w, top + rows * (cell + gap) + int(300 * u)), (12, 12, 16)); d = ImageDraw.Draw(im)
        d.text((int(50 * u), int(30 * u)), "9:41", font=font("inter600", int(40 * u)), fill=(235, 235, 245))
        d.text((int(50 * u), int(150 * u)), "Gallery", font=font("inter800", int(84 * u)), fill=(245, 245, 250))
        d.text((int(50 * u), int(300 * u)), "Saturday night", font=font("inter600", int(40 * u)), fill=(170, 166, 190))
        for i, n in enumerate(GALLERY):
            x = gap + (i % cols) * (cell + gap); y = top + (i // cols) * (cell + gap)
            im.paste(V.Assets._cover(self.raw[n], cell, cell), (x, y))
        return im

A: Assets | None = None

def finish(c, t):
    R.A = A
    return R.finish(c, t)

def head(c, t, lines, t_in, t_out, y=HEAD_Y, size=96, stagger=0.14):
    V.head(c, t, lines, t_in, t_out, y=y, size=size, stagger=stagger)

def photo(name, z, ox=0.0, oy=0.0):
    b = A.ph[name]; bh, bw = b.shape[:2]; cw, ch = bw / z, bh / z
    x0 = (bw - cw) / 2 + ox * (bw - cw) / 2; y0 = (bh - ch) / 2 + oy * (bh - ch) / 2
    return cv2.resize(b[int(y0):int(y0 + ch), int(x0):int(x0 + cw)], (W, H), interpolation=cv2.INTER_LINEAR)

def grade(img, bright=0.85, sat=0.95):
    g = img.mean(-1, keepdims=True)
    return (g + (img - g) * sat) * bright

def party_lights(c, t, k):
    if k <= 0: return
    for col, sz, ph in ((PINK, 900, 0.0), (VIOLET, 1000, 2.1), (MAGENTA, 800, 1.3)):
        x = 540 + 420 * math.sin(t * 0.9 + ph); y = 960 + 620 * math.cos(t * 0.7 + ph * 1.3)
        over(c, glow_sprite(sz, col, 0.32 * k), int(x - sz / 2), int(y - sz / 2))

def flash(c, t, t0, dur=0.16, amt=0.85):
    """Camera flash: a white pop that fades fast."""
    k = (t - t0) / dur
    if 0 <= k <= 1: c[:] = c + (1 - c) * amt * (1 - k) ** 2

def _sparkles(seed, n=26):
    rng = np.random.default_rng(seed)
    return [(rng.uniform(80, 1000), rng.uniform(300, 1700), rng.uniform(0, 6.28), rng.uniform(8, 20)) for _ in range(n)]
SPARK = _sparkles(7)

def sparkles(c, t, k):
    """Small 4-point sparkles twinkling (drawn, not emoji)."""
    if k <= 0: return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for x, y, ph, r in SPARK:
        v = max(0.0, math.sin(t * 2.4 + ph)) ** 3
        if v < 0.05: continue
        rr = r * (0.6 + 0.6 * v); y2 = y - (t * 30) % 60
        pts = [(x + (rr if i % 2 == 0 else rr * 0.28) * math.cos(math.pi / 4 * i - math.pi / 2),
                y2 + (rr if i % 2 == 0 else rr * 0.28) * math.sin(math.pi / 4 * i - math.pi / 2)) for i in range(8)]
        d.polygon(pts, fill=(255, 236, 250, int(230 * v * k)))
    over(c, to_premul(lay), 0, 0)

# ----------------------------------------------------------------------------------------------- S1 gallery hook
S1_CUTS = [  # (start, photo, z0, z1, ox, oy)
    (1.3, "dance", 1.04, 1.14, 0.0, -0.1), (1.78, "cake", 1.02, 1.12, 0.0, 0.0), (2.24, "highfive", 1.04, 1.15, 0.0, -0.1),
    (2.7, "party", 1.02, 1.12, 0.0, -0.1), (3.16, "selfie", 1.03, 1.14, 0.0, -0.1), (3.62, "lights2", 1.05, 1.22, 0.0, -0.2)]
FREEZE = 4.3

def gallery_screen(t):
    g = A.gallery; scroll = int(lerp(0, 330 * DEV, p(t, 0.0, 1.15, ease_io)))
    im = g.crop((0, scroll, V.SCR_W, scroll + V.SCR_H))
    im.paste(g.crop((0, 0, V.SCR_W, int(100 * DEV))), (0, 0))         # status bar stays
    return V.ripple(im, t, 1.0, 540, 1150)

def s1(t):
    if t < 1.3:
        bh, bw = A.party_bg.shape[:2]; z = 1.05 + 0.04 * t; cw, ch = bw / z, bh / z; x0, y0 = (bw - cw) / 2, (bh - ch) / 2
        c = grade(cv2.resize(A.party_bg[int(y0):int(y0 + ch), int(x0):int(x0 + cw)], (W, H)), 0.45, 0.9)
        rise = p(t, 0.0, 0.4, SLIDE); zin = p(t, 1.0, 1.3, ease_in)
        draw_phone(c, gallery_screen(t), 540, lerp(1250, 980, rise), (1.6 + 0.06 * t) * (1 + 1.4 * zin), rot_y=lerp(-12, -3, rise) * (1 - zin),
                   rot_z=-2 * (1 - zin), glow=0.8)
        return c
    tt = min(t, FREEZE)
    i = max(k for k, cu in enumerate(S1_CUTS) if tt >= cu[0])
    a, name, z0, z1, ox, oy = S1_CUTS[i]
    b = S1_CUTS[i + 1][0] if i + 1 < len(S1_CUTS) else FREEZE
    img = grade(photo(name, lerp(z0, z1, clamp((tt - a) / (b - a))), ox, oy), 0.92, 1.0)
    if t <= FREEZE:
        flash(img, t, a, 0.14, 0.7)
        return img * R.vignette() ** 1.3
    # freeze frame: the shot becomes a printed photo that tilts back, the room goes dark around it
    k = p(t, FREEZE, FREEZE + 0.45, SLIDE)
    c = R.background(t) * k + grade(img, 0.5, 0.8) * (1 - k)
    pw = int(lerp(W, 590, k)); ph_ = int(pw * H / W)
    pic = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).resize((pw, ph_), Image.BILINEAR)
    bd = int(lerp(0, 26, k)); bot = int(lerp(0, 90, k))
    card = Image.new("RGBA", (pw + 2 * bd, ph_ + bd + bot), (250, 248, 252, 255)); card.paste(pic, (bd, bd))
    lay, lx, ly = warp(to_premul(card), 540, lerp(960, 1060, k), 1.0, 0, lerp(0, -4, k))
    over(c, lay, lx, ly)
    flash(c, t, FREEZE, 0.2, 0.9)
    return c

# ----------------------------------------------------------------------------------------------- S2 moments -> story
FLOAT = [  # love photo index, rest x, y, rotation
    (0, 300, 700, -10), (1, 790, 640, 8), (2, 230, 1150, 7), (3, 830, 1120, -9), (9, 540, 900, 3),
    (6, 200, 1500, -6), (5, 880, 1520, 10), (4, 520, 1330, -4), (7, 600, 520, 5), (8, 450, 1700, 9)]

def s2(c, t):
    kin = p(t, 4.9, 5.3)
    party_lights(c, t, kin * 0.9)
    CX, CY, CW, CH = 540, 1000, 560, 996
    snap = p(t, 6.75, 7.3, SLIDE)
    for j, (i, px, py, rz) in enumerate(FLOAT):
        t0 = 5.0 + j * 0.09
        k = p(t, t0, t0 + 0.55, SLIDE)
        if k <= 0 or t >= 7.5: continue
        ang = j * 2.399; sx, sy = 540 + 1300 * math.cos(ang), 960 + 1500 * math.sin(ang)
        bob = 14 * math.sin(t * 2.2 + j)
        cell_x = CX + ((i % 2) - 0.5) * CW / 2 if i < 8 else CX + (i - 8 - 0.5) * CW / 2
        cell_y = CY - CH / 2 + (min(i // 2, 4) + 0.5) * CH / 5
        x = lerp(lerp(sx, px, k), cell_x, snap); y = lerp(lerp(sy, py, k) + bob, cell_y, snap)
        sc = lerp(lerp(0.5, 0.78, k), (CW / 2) / 300 * 0.98, snap)
        lay, lx, ly = warp(A.pol[i], x, y, sc, 0, lerp(rz * k + (1 - k) * 25, 0, snap))
        over(c, lay, lx, ly, min(1, k * 2) * (1 - p(t, 7.2, 7.5)))
    if t >= 7.15:
        k = p(t, 7.15, 7.45); kv = p(t, 7.7, 8.1); kout = p(t, 8.75, 9.05, ease_in)
        img = A.collage if kv <= 0 else crossfade(A.collage, seq("hero_big", 2.6 + max(0, t - 7.7)), kv)
        grow = 1 + 0.04 * p(t, 7.45, 8.75, ease_io)
        V.draw_card(c, img, CX, CY - 40 * kout, CW * grow * (1 - 0.3 * kout), CH * grow * (1 - 0.3 * kout), k * (1 - kout), glow=1.0)
        light_sweep(c, t, 7.7, 8.5, 0.3, angle=-20)
        flash(c, t, 7.7, 0.16, 0.35)
    head(c, t, [[("Your", "w"), ("moments.", "grad")]], 5.25, 6.85, size=108)
    head(c, t, [[("Your", "w"), ("story.", "grad")]], 7.05, 8.75, y=150, size=108)

# ----------------------------------------------------------------------------------------------- S3 meet Geetzy
def s3(c, t):
    T0 = 9.15
    ring = p(t, T0, T0 + 0.6); bars = bars_reveal(t, T0); spark = p(t, T0 + 0.95, T0 + 1.2)
    up = p(t, 10.45, 10.95, SLIDE); kout = p(t, 11.75, 12.05, ease_in)
    size = int(lerp(330, 128, up)); cy = lerp(800, 250, up)
    over(c, logo(size, ring, tuple(bars), spark), int(540 - size / 2 - lerp(0, 120, up)), int(cy - size / 2), 1 - kout)
    wk = p(t, 9.75, 10.1); wsz = int(lerp(150, 84, up)); wm = wordmark(wsz)
    wx = lerp(540 - wm.shape[1] / 2, 540 - 120 + 128 / 2 + 22, up); wy = lerp(1035 + (1 - wk) * 14, 250 - wm.shape[0] / 2, up)
    over(c, wm, int(wx), int(wy), wk * (1 - kout))
    head(c, t, [[("Meet", "w"), ("Geetzy!", "grad")]], 9.45, 10.3, y=420, size=110)
    light_sweep(c, t, 9.8, 10.5, 0.35, angle=-25)
    if t >= 10.4:                                                         # the phone rises with the real template preview playing in the app
        rise = p(t, 10.45, 11.05, SLIDE)
        draw_phone(c, screen_at(t), 540, lerp(2300, PH_Y + 20, rise), PH_S * 0.98, rot_y=lerp(-14, 0, rise), glow=rise)
        k = p(t, 10.85, 11.2) * (1 - p(t, 11.8, 12.0, ease_in))
        if k > 0:
            lay = rich_line([("Make", "w"), ("Memories", "grad"), ("Come", "w"), ("Alive.", "grad")], font("baloo", 78), shadow=0.6)
            over(c, lay, 540 - lay.shape[1] // 2, int(1535 + (1 - k) * 14), k)

# ----------------------------------------------------------------------------------------------- phone timeline
# (t0, t1, take, src_t0, speed, transition_in)   transition: cut | fade | push
MAIN = [
    (10.45, 12.0, "a_browse", 20.5, 1.0, "cut"),               # S3: the real Camera Love Story preview inside the app
    (12.0, 12.85, "a_browse", 2.25, 1.0, "fade"),              # Home: tap Couple
    (12.85, 13.55, "a_browse", 3.5, 1.0, "push"),              # Couple templates
    (13.55, 14.15, "a_browse", 6.15, 1.6, "fade"),             # scroll
    (14.15, 15.05, "a_browse", 7.6, 1.0, "fade"),              # long-press: the card plays its preview
    (15.05, 16.55, "a_browse", 15.3, 1.0, "push"),             # Camera Love Story (name readable)
    (16.55, 17.45, "a_browse", 20.9, 1.0, "fade"),             # its preview, full screen
    (17.45, 18.15, "a_browse", 27.0, 1.0, "fade"),             # Continue
    (18.15, 18.6, "a_browse", 27.95, 1.0, "push"),             # details: Add photos
    (18.6, 19.6, "b_photos", 2.6, 1.0, "fade"),                # picker search "love_" (grid view): first photo
    (19.6, 20.6, "b_photos", 3.6, 8.0, "fade"),                # the other 9 (time-lapse)
    (20.6, 21.0, "b_photos", 11.8, 1.0, "fade"),               # 10 selected -> Select
    (21.0, 22.4, "b_photos", 12.9, 1.15, "fade"),              # S5: the photos fill the mosaic
    (22.4, 27.0, "b_photos", 14.5, 1.0, "fade"),               # all 10 in, "All set"
    (27.0, 27.6, "c_making", 2.6, 1.0, "fade"),                # S6: Continue
    (27.6, 28.5, "c_making", 5.6, 1.0, "fade"),                # the template's song plays
    (28.5, 29.2, "c_making", 12.2, 1.0, "fade"),               # Use this song
    (29.2, 29.9, "c_making", 13.3, 1.0, "fade"),               # uploading photos
    (29.9, 31.75, "c_making", 17.8, 5.8, "fade"),              # making Riya's video 2% -> 44% (time-lapse, ETA painted out)
]
TAPS = [(12.8, 657, 720), (14.2, 789, 1230), (16.5, 540, 750), (18.0, 540, 2110), (18.5, 540, 1000), (19.0, 216, 684),
        (20.9, 843, 147), (27.3, 540, 2110), (27.65, 160, 768), (29.05, 540, 2110)]
ZOOMS = [(15.25, 16.5, 540, 1330, 0.32), (18.6, 19.6, 540, 900, 0.18)]

def screen_at(t, segs=None, taps=None):
    return V.screen_at(t, MAIN if segs is None else segs, TAPS if taps is None else taps)

def zoom_at(t):
    for a, b, x, y, amt in ZOOMS:
        if a <= t <= b:
            k = p(t, a, a + 0.35, SLIDE) * (1 - p(t, b - 0.35, b, ease_io))
            return 1 + amt * k, x, y
    return 1.0, 540, 1140

def phone_zoomed(c, scr, cx, cy, sc, t, **kw):
    z, dx, dy = zoom_at(t)
    ox, oy = (dx / 1080 - 0.5) * R.SW, (dy / 2280 - 0.5) * R.SH
    px, py = cx + ox * sc, cy + oy * sc
    sc2 = sc * z
    nx, ny = px - ox * sc2, py - oy * sc2
    pull = (z - 1) / 0.32
    nx = lerp(nx, nx + (540 - px) * 0.5, pull); ny = lerp(ny, ny + (PH_Y - py) * 0.5, pull)
    ny = max(ny, 420 + R.SH * sc2 / 2) if z > 1.001 else ny
    draw_phone(c, scr, nx, ny, sc2, **kw)

def phone_xy(dx, dy, cx=540, cy=PH_Y, scale=PH_S):
    return cx + (dx / 1080 - 0.5) * R.SW * scale, cy + (dy / 2280 - 0.5) * R.SH * scale

# ----------------------------------------------------------------------------------------------- S4 + S5 the app
POPS = [  # (time, love photo, rest x, y, rotation)  - synced to "candid smiles", "crazy dance", "saath bitaye", "special pal"
    (22.05, 0, 205, 820, -9), (23.1, 1, 875, 900, 8), (24.2, 3, 190, 1270, 6), (25.15, 9, 890, 1330, -7)]

def s4_s5(c, t):
    kout = p(t, 26.85, 27.0)
    s5 = p(t, 21.1, 21.6, SLIDE) * (1 - p(t, 26.5, 26.95, SLIDE))
    phone_zoomed(c, screen_at(t), 540, PH_Y + 30 * s5, PH_S * (1 - 0.1 * s5), t, rot_y=3 * math.sin((t - 12) * 0.35), glow=1.0)
    V.draw_pill(c, R.step_pill("01", "Couple Templates"), t, 12.1, 14.95, 540, 300)
    V.draw_pill(c, R.step_pill("02", "Camera Love Story"), t, 15.05, 17.75, 540, 300)
    V.draw_pill(c, R.step_pill("03", "Add Your Favourite Photos"), t, 17.85, 20.85, 540, 300)
    for t0, i, x, y, rz in POPS:                                          # S5: favourite moments pop out of the mosaic
        k = p(t, t0, t0 + 0.45, SLIDE); ko = p(t, 26.4, 26.8, ease_in)
        if k <= 0 or ko >= 1: continue
        lay, lx, ly = warp(A.pol[i], lerp(540, x, k), lerp(1000, y, k) + 10 * math.sin(t * 2 + i), lerp(0.3, 0.72, k) * (1 - 0.3 * ko), 0, rz * k)
        over(c, lay, lx, ly, min(1, k * 1.6) * (1 - ko))
        flash(c, t, t0, 0.12, 0.18)
    head(c, t, [[("Every", "w"), ("Photo", "grad")], [("Has", "w"), ("a", "w"), ("Story.", "grad")]], 21.25, 26.6, y=95, size=100, stagger=0.12)

# ----------------------------------------------------------------------------------------------- S6 no editing hassle
def s6(c, t):
    grow = p(t, 31.3, 31.9, ease_in)
    draw_phone(c, screen_at(t), 540, PH_Y, PH_S * (1 + 0.55 * grow), rot_y=3 * math.sin((t - 12) * 0.35),
               opacity=1 - p(t, 31.55, 31.9), glow=1 - grow)
    head(c, t, [[("No", "w"), ("Complicated", "grad")], [("Editing", "w")]], 27.15, 29.45, y=95, size=100, stagger=0.12)
    head(c, t, [[("Just", "w"), ("a", "w"), ("Few", "w"), ("Taps", "grad")]], 29.6, 31.55, y=130, size=104, stagger=0.12)

# ----------------------------------------------------------------------------------------------- S7 the hero
HERO_AT = 31.6                                                          # preview second 1.0 is on screen at this time (real speed)

def hero_t(t):
    return 1.7 + (t - HERO_AT)

def s7(c, t):
    CX, CY, CW = 540, 950, 610; CH = CW * 16 / 9
    k = p(t, 31.8, 32.35, SLIDE); kend = p(t, 39.75, 40.05, ease_in)
    pulse = math.exp(-(((t - 32.0) * 118 / 60) % 1) * 6) if t >= 36.6 else 0.0
    party_lights(c, t, k * (1 - kend) * (0.7 + 0.3 * pulse))
    sparkles(c, t, k * (1 - kend))
    w = lerp(R.SW * PH_S * 1.5, CW, k) * (1 + 0.035 * p(t, 32.3, 39.7, ease_io))
    V.draw_card(c, seq("hero_big", hero_t(t)), CX, CY, w, w * 16 / 9, k * (1 - kend), glow=1.0 + 0.3 * pulse)
    light_sweep(c, t, 32.3, 33.1, 0.32, angle=-20)
    flash(c, t, 32.25, 0.18, 0.55)
    head(c, t, [[("Your", "w"), ("Memories.", "grad")], [("Beautifully", "w"), ("Captured.", "grad")]], 32.55, 39.6, y=40, size=88, stagger=0.16)
    kl = p(t, 36.9, 37.3) * (1 - kend)                                   # honest label: this is the template's own preview
    if kl > 0:
        lay = text_layer("Camera Love Story  ·  template preview", font("inter600", 30), fill=(201, 195, 218))
        over(c, lay, 540 - lay.shape[1] // 2, int(CY + CH / 2 + 46), kl)

# ----------------------------------------------------------------------------------------------- S8 preview, save, share
SHARE_SEGS = [(39.8, 42.3, "a_browse", 21.3, 0.6, "cut")]               # the real full-screen preview in the app

@lru_cache(None)
def save_icon(size: int = 132) -> np.ndarray:
    s = 2 * size; im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    g = Image.fromarray((gradient(s, s) * 255).astype(np.uint8)).convert("RGBA")
    m = Image.new("L", (s, s), 0); ImageDraw.Draw(m).ellipse((0, 0, s - 1, s - 1), fill=255); g.putalpha(m); im.alpha_composite(g)
    d = ImageDraw.Draw(im); cx = s / 2; lw = int(s * 0.07)
    d.line((cx, s * 0.24, cx, s * 0.6), fill=(255, 255, 255, 255), width=lw)
    d.line((cx - s * 0.16, s * 0.45, cx, s * 0.61, cx + s * 0.16, s * 0.45), fill=(255, 255, 255, 255), width=lw, joint="curve")
    d.line((s * 0.28, s * 0.74, s * 0.72, s * 0.74), fill=(255, 255, 255, 255), width=lw)
    return to_premul(im.resize((size, size), Image.LANCZOS))

def s8(c, t):
    kin = p(t, 39.8, 40.25, SLIDE); kout = p(t, 42.0, 42.3, ease_in)
    draw_phone(c, screen_at(t, SHARE_SEGS, []), 540, lerp(1700, 850, kin) - 120 * kout, 0.95, rot_y=lerp(-12, -2, kin),
               opacity=kin * (1 - kout), glow=1.0, blur_r=6 * kout)
    icons = [("save", (255, 77, 141)), ("whatsapp", (37, 211, 102)), ("instagram", (214, 41, 118))]
    for j, (kind, col) in enumerate(icons):
        k = p(t, 40.55 + j * 0.12, 40.9 + j * 0.12, SLIDE) * (1 - kout)
        if k <= 0: continue
        x, y = lerp(540, 250 + j * 290, k), lerp(1050, 1335, k)
        ic = save_icon() if kind == "save" else V.social_icon(kind); s_ = 0.4 + 0.6 * k
        ic = cv2.resize(ic, (int(ic.shape[1] * s_), int(ic.shape[0] * s_)))
        over(c, glow_sprite(360, col, 0.3 * k), int(x - 180), int(y - 180))
        over(c, ic, int(x - ic.shape[1] / 2), int(y - ic.shape[0] / 2), k)
    head(c, t, [[("Preview.", "w"), ("Save.", "w"), ("Share.", "grad")]], 39.95, 42.0, y=150, size=92, stagger=0.1)

# ----------------------------------------------------------------------------------------------- S9 end card
def s9(c, t):
    T0 = 42.1
    ring = p(t, T0, T0 + 0.5); bars = bars_reveal(t, T0 - 0.15) if t < 44.2 else beat(t, 44.2)
    spark = p(t, T0 + 0.8, T0 + 1.05)
    over(c, logo(260, ring, tuple(bars), spark), 540 - 130, 300)
    wk = p(t, 42.4, 42.75); wm = wordmark(130)
    over(c, wm, 540 - wm.shape[1] // 2, int(600 + (1 - wk) * 14), wk)
    f = font("baloo", 84)
    for line, y0, words in ((0, 785, [("Every", "w", 42.8), ("Moment", "grad", 42.95)]),
                            (1, 880, [("Deserves", "w", 43.1), ("a", "w", 43.22), ("Story.", "grad", 43.34)])):
        lays = [rich_line([(w_, st)], f) for w_, st, _ in words]; sp = f.getlength(" ")
        total = sum(l.shape[1] - 8 for l in lays) + sp * (len(lays) - 1); x = 540 - total / 2
        for lay, (_, _, t0) in zip(lays, words):
            k = p(t, t0 - 0.05, t0 + 0.25)
            if k > 0: over(c, lay, int(x), int(y0 + (1 - k) * 16), k)
            x += lay.shape[1] - 8 + sp
    k = p(t, 43.55, 43.9)
    if k > 0:
        sub = text_layer("Create Yours Today.", font("inter700", 50), fill=(201, 195, 218))
        over(c, sub, 540 - sub.shape[1] // 2, int(1010 + (1 - k) * 12), k)
    bk = p(t, 43.8, 44.15)
    if bk > 0:
        b = A.badge; bw = 380; bh = int(b.height * bw / b.width)
        over(c, to_premul(b.resize((bw, bh), Image.LANCZOS)), 540 - bw // 2, int(1120 + (1 - bk) * 12), bk)
        tm = text_layer("Google Play and the Google Play logo are trademarks of Google LLC.", font("inter500", 22), fill=(125, 119, 144))
        over(c, tm, 540 - tm.shape[1] // 2, 1140 + bh + 26, bk)
    light_sweep(c, t, 42.2, 43.0, 0.3, angle=-25)
    sparkles(c, t, p(t, 42.3, 42.9))

# ----------------------------------------------------------------------------------------------- frame
CAPS: list = []

def scene_frame(t: float, caps: bool = True) -> np.ndarray:
    pulse = math.exp(-(((t - 32.0) * 118 / 60) % 1) * 6) if 36.6 <= t < 39.8 else 0.0
    energy = 1.0 + 0.25 * p(t, 9.0, 9.6) * (1 - p(t, 11.2, 11.8)) + 0.25 * pulse + 0.3 * p(t, 42.0, 42.6)
    if t < 4.95:
        c = s1(t)
    else:
        c = R.background(t, energy)
        if t < 5.25: c = c * p(t, 4.95, 5.25) + s1(4.95) * (1 - p(t, 4.95, 5.25))
    if 1.4 <= t < 5.0:                                                        # S1 text
        head(c, t, [[("Just", "w"), ("another", "w"), ("photo?", "grad")]], 1.4, 2.9, y=HEAD_Y, size=100, stagger=0.1)
        head(c, t, [[("Or", "w"), ("a", "w"), ("memory", "grad")], [("worth", "w"), ("replaying?", "grad")]], 3.0, 4.8,
             y=150, size=100, stagger=0.12)
    if 4.95 <= t < 9.1:  s2(c, t)
    if 9.0 <= t < 12.1:  s3(c, t)
    if 12.0 <= t < 27.0: s4_s5(c, t)
    if 27.0 <= t < 32.3: s6(c, t)
    if 31.7 <= t < 40.1: s7(c, t)
    if 39.8 <= t < 42.35: s8(c, t)
    if t >= 42.05:       s9(c, t)
    if caps: R.draw_captions(c, t, CAPS)
    return finish(c, t)

# ----------------------------------------------------------------------------------------------- captions
GROUPS = [  # word groups in order with their highlight style (w = white, grad = pink -> magenta -> violet)
    [("Party", "grad"), ("ke", "w"), ("best", "w"), ("moments...", "w")], [("bas", "w"), ("gallery", "grad"), ("mein", "w"), ("pade", "w")],
    [("rehne", "w"), ("ke", "w"), ("liye", "w"), ("hain?", "w")],
    [("Unhe", "w"), ("ek", "w"), ("beautiful", "w"), ("story", "grad")], [("bana", "w"), ("do,", "w"), ("jo", "w"), ("baar-baar", "grad")],
    [("dekhne", "w"), ("ka", "w"), ("mann", "w"), ("kare.", "w")],
    [("Meet", "w"), ("Geetzy!", "grad")],
    [("Geetzy", "grad"), ("par", "w"), ("Couple", "grad"), ("templates", "w")], [("mein", "w"), ("jao,", "w")],
    [("Camera", "grad"), ("Love", "grad"), ("Story", "grad"), ("chuno,", "w")],
    [("aur", "w"), ("apni", "w"), ("favourite", "w")], [("photos", "grad"), ("add", "w"), ("karo.", "w")],
    [("Woh", "w"), ("candid", "grad"), ("smiles,", "grad")], [("crazy", "w"), ("dance", "grad"), ("moments,", "w")],
    [("aur", "w"), ("saath", "w"), ("bitaye", "w")], [("har", "w"), ("special", "grad"), ("pal...", "w")],
    [("Editing", "grad"), ("ka", "w"), ("koi", "w")], [("jhanjhat", "w"), ("nahi.", "w")],
    [("Bas", "w"), ("kuch", "w"), ("taps,", "grad")], [("aur", "w"), ("video", "w"), ("ready!", "grad")],
    [("Aur", "w"), ("dekho...", "w")], [("tumhari", "w"), ("photos", "grad")], [("ab", "w"), ("ek", "w"), ("beautiful", "w")],
    [("Camera", "grad"), ("Love", "grad"), ("Story", "grad")], [("ban", "w"), ("gayi!", "w")],
    [("Preview", "grad"), ("karo,", "w")], [("aur", "w"), ("apni", "w"), ("story", "grad")], [("share", "grad"), ("kar", "w"), ("do!", "w")],
    [("Geetzy.", "grad")], [("Har", "w"), ("moment", "grad"), ("ki", "w")], [("apni", "w"), ("ek", "w"), ("story!", "grad")],
]

def build_captions():
    words = json.load(open(ROOT / "audio/words-timeline.json", encoding="utf-8"))
    out, wi = [], 0
    for g in GROUPS:
        ws = words[wi:wi + len(g)]
        assert [w["word"] for w in ws] == [x[0] for x in g], ([w["word"] for w in ws], g)
        wi += len(g)
        out.append([ws[0]["start"] - 0.06, ws[-1]["end"] + 0.35, [(x[0], x[1], w["start"]) for x, w in zip(g, ws)]])
        f = font("inter800", R.CAP_SIZE); wd = sum(f.getlength(x[0]) for x in g) + R.CAP_SPACE * (len(g) - 1) + 76
        if wd > 1000: print("caption too wide:", g, int(wd))
    assert wi == len(words), (wi, len(words))
    for i in range(len(out) - 1):
        out[i][1] = min(out[i][1], out[i + 1][0] - 0.02)
    return out

# ----------------------------------------------------------------------------------------------- main
def _init():
    global A, CAPS
    A = Assets(); V.A = A; R.A = A; CAPS = build_captions()

def _render(args):
    t, caps = args
    return scene_frame(t, caps).tobytes()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", action="store_true"); ap.add_argument("--stills"); ap.add_argument("--video"); ap.add_argument("--nocaps", action="store_true")
    ap.add_argument("--workers", type=int, default=6); ap.add_argument("--start", type=float, default=0); ap.add_argument("--end", type=float, default=DUR)
    a = ap.parse_args()
    if a.prep: prep()
    if a.stills:
        _init()
        out = ROOT / "frames"; out.mkdir(exist_ok=True); ims = []
        for s in a.stills.split(","):
            t = float(s); im = Image.fromarray(scene_frame(t, not a.nocaps)); im.save(out / f"still_{t:05.2f}.png"); ims.append(im)
            print("still", t, flush=True)
        cols = min(8, len(ims)); rows = (len(ims) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * 280, rows * 490), (255, 255, 255))
        for i, im in enumerate(ims): sheet.paste(im.resize((270, 480), Image.LANCZOS), ((i % cols) * 280 + 5, (i // cols) * 490 + 5))
        sheet.save(out / "storyboard.jpg", quality=88)
    if a.video:
        from multiprocessing import Pool
        n0, n1 = int(a.start * FPS), int(round(a.end * FPS))
        enc = subprocess.Popen([FF, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                "-c:v", "libx264", "-preset", os.environ.get("X264_PRESET", "slow"), "-crf", os.environ.get("X264_CRF", "14"),
                                "-pix_fmt", "yuv420p", a.video], stdin=subprocess.PIPE)
        with Pool(a.workers, initializer=_init) as pool:
            for i, buf in enumerate(pool.imap(_render, [(n / FPS, not a.nocaps) for n in range(n0, n1)], chunksize=4)):
                enc.stdin.write(buf)
                if i % 60 == 0: print(f"frame {n0 + i}/{n1}", flush=True)
        enc.stdin.close(); enc.wait()
        print("done", a.video)
