"""
Geetzy promo v2 — compositor (1080x1920, 30 fps, 55 s). Script: "Turn memories into a gift" (9 scenes).

Real material only: phone screen recordings of the app (device/*.mp4, Priya/Aman demo), the real finished gift
(assets/gift/priya-hd.mp4, made in the app with a real AI song), real template previews (assets/previews/),
Unsplash photos for the S1 gifting moments (assets/s1/, credits.json). Reuses v1's phone, logo, headline and caption code.

  python render.py --prep                       -> frames/gift_*, frames/prev/* (one time)
  python render.py --stills 3,12,...            -> frames/still_<t>.png + frames/storyboard.jpg
  python render.py --video out.mp4 [--nocaps]   -> H.264 (no audio)
"""
from __future__ import annotations

import argparse, json, math, os, pathlib, subprocess, sys
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[1]                # marketing/promo-v2
V1 = ROOT.parent / "promo-v1"
sys.path.insert(0, str(V1 / "script"))
import render as R                                                  # v1 helpers
R.SW, R.SH = 380, 802                                               # phone screen = 1080x2280 recordings (9:19)
from render import (p, lerp, clamp, ease_out, ease_in, ease_io, SLIDE, over, warp, blur, font, gradient, text_layer,
                    to_premul, over_np, glow_sprite, light_sweep, draw_phone, push, crossfade, logo, bars_reveal, beat,
                    wordmark, rich_line, PINK, MAGENTA, VIOLET, GOLD, BG)

FF = R.FF
W, H, FPS, DUR = 1080, 1920, 30, 55.0
PH_Y, PH_S = 950, 1.2
R.CAPTION_Y = 1600
TAKES = json.load(open(ROOT / "frames/takes/index.json"))
SCR_W, SCR_H = 760, 1604                                            # working screen size (2x phone px)
DEV = SCR_W / 1080                                                  # device px -> working px

PREVIEWS = [("TPL-BI-6853", 2.6), ("TPL-BI-1871", 0.6), ("TPL-AN-6832", 2.2), ("TPL-AN-5377", 4.2), ("TPL-AP-9921", 9.2), ("TPL-AP-8452", 2.4)]

# ----------------------------------------------------------------------------------------------- prep (once)
def prep():
    jobs = [("gift_scr", ROOT / "assets/gift/priya-hd.mp4", 0, 7, f"scale=-2:{SCR_H}:flags=lanczos,crop={SCR_W}:{SCR_H}"),
            ("gift_big", ROOT / "assets/gift/priya-hd.mp4", 0, 7, "scale=720:1280:flags=lanczos")]
    for pid, a in PREVIEWS:
        jobs.append((f"prev/{pid}", ROOT / f"assets/previews/{pid}.mp4", a, 6.5, "scale=540:960:flags=lanczos"))
    for name, src, a, n, vf in jobs:
        d = ROOT / "frames" / name; d.mkdir(parents=True, exist_ok=True)
        if any(d.iterdir()): continue
        subprocess.run([FF, "-v", "error", "-ss", str(a), "-t", str(n), "-i", str(src), "-vf", f"fps=30,{vf}", "-q:v", "2",
                        "-start_number", "0", str(d / "%05d.jpg")], check=True)
        print("prep", name)

# ----------------------------------------------------------------------------------------------- frame sources
@lru_cache(maxsize=96)
def _jpg(path: str) -> Image.Image:
    return Image.open(path).convert("RGB")

def take(name: str, t_src: float) -> Image.Image:
    info = TAKES[name]; i = int(round((t_src - info["offset"]) * 30))
    i = max(0, min(info["frames"] - 1, i))
    f = str(ROOT / f"frames/takes/{name}/{i:05d}.jpg")
    if name == "r4_making" and 6.0 <= t_src <= 46.5: return _no_eta(f)
    return _jpg(f)

@lru_cache(maxsize=64)
def _no_eta(f: str) -> Image.Image:
    """Making screen: paint out the "About 1 min left" line (the promo makes no speed claims)."""
    a = np.asarray(_jpg(f).convert("RGB")).copy()
    m = np.zeros(a.shape[:2], np.uint8); m[700:744, 200:560] = 255
    a = cv2.inpaint(a, m, 6, cv2.INPAINT_TELEA)
    a[700:744, 200:560] = cv2.GaussianBlur(a[690:754, 190:570], (0, 0), 6)[10:54, 10:370]
    return Image.fromarray(a)

def seq(folder: str, t_src: float) -> Image.Image:
    d = ROOT / "frames" / folder; n = len(list(d.glob("*.jpg"))) if folder not in _N else _N[folder]
    _N[folder] = n
    return _jpg(str(d / f"{max(0, min(n - 1, int(t_src * 30))):05d}.jpg"))
_N: dict = {}

def ripple(img: Image.Image, t, t0, x, y, r=60):
    """Touch feedback at device px (x, y) — the recordings don't show taps."""
    k = (t - t0) / 0.45
    if not 0 <= k <= 1: return img
    img = img.copy().convert("RGBA"); ov = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    X, Y = x * DEV, y * DEV; rr = r * 2 * DEV * ease_out(k); a = int(120 * (1 - k))
    d.ellipse((X - rr, Y - rr, X + rr, Y + rr), fill=(255, 255, 255, a))
    s = 26 * DEV; d.ellipse((X - s, Y - s, X + s, Y + s), fill=(255, 255, 255, int(160 * (1 - k) ** 2)))
    return Image.alpha_composite(img, ov).convert("RGB")

# ----------------------------------------------------------------------------------------------- assets
class Assets:
    def __init__(self):
        self.grain = [(np.random.default_rng(i).random((H // 2, W // 2), np.float32) - 0.5) for i in range(6)]
        self.s1 = {}
        for n in ("cake_1", "flowers_2", "gift_2", "bags_1", "card_1", "scroll_1", "gift_1"):
            im = Image.open(ROOT / f"assets/s1/{n}.jpg").convert("RGB")
            bw, bh = int(W * 1.3), int(H * 1.3); s = max(bw / im.width, bh / im.height)
            im = im.resize((int(im.width * s + 1), int(im.height * s + 1)), Image.LANCZOS)
            l, tp = (im.width - bw) // 2, (im.height - bh) // 2
            self.s1[n] = np.asarray(im.crop((l, tp, l + bw, tp + bh)), np.float32) / 255
        self.photos = [Image.open(V1 / f"assets/photos/p{i}.jpg").convert("RGB") for i in range(1, 9)]
        cw, ch = SCR_W // 2, SCR_H // 4                              # montage cells (working px)
        self.cells = [self._cover(ph, cw, ch) for ph in self.photos]
        self.montage = Image.new("RGB", (SCR_W, SCR_H), BG)
        for i, c in enumerate(self.cells): self.montage.paste(c, ((i % 2) * cw, (i // 2) * ch))
        badge = Image.open(V1 / "assets/badge/en_badge_web_generic.png").convert("RGBA"); self.badge = badge.crop(badge.getbbox())
        # details screen with the 8 photo tiles emptied (they pop back in one by one)
        base = take("r2_details", 0.3)
        self.det_full = base
        a = np.asarray(base); empty = a[int(930 * DEV):int(1120 * DEV), int(800 * DEV):int(970 * DEV)].reshape(-1, 3).mean(0)
        e = base.copy(); d = ImageDraw.Draw(e)
        for x0, y0, x1, y1 in TILES:
            d.rounded_rectangle([v * DEV for v in (x0 - 3, y0 - 3, x1 + 3, y1 + 3)], 34 * DEV, fill=tuple(int(v) for v in empty))
        self.det_empty = e

    @staticmethod
    def _cover(im, w, h):
        s = max(w / im.width, h / im.height); im = im.resize((int(im.width * s + 1), int(im.height * s + 1)), Image.LANCZOS)
        l, t = (im.width - w) // 2, (im.height - h) // 2
        return im.crop((l, t, l + w, t + h))

TILES = [(98, 388, 532, 882), (554, 388, 758, 624), (781, 388, 986, 624), (554, 647, 758, 883), (781, 647, 986, 883),
         (98, 905, 304, 1141), (326, 905, 532, 1141), (554, 905, 758, 1141)]
A: Assets | None = None

def finish(c, t):
    R.A = A
    return R.finish(c, t)

# ----------------------------------------------------------------------------------------------- text helpers
def fit_size(lines, size, maxw=980):
    f = font("baloo", size)
    wmax = max(sum(f.getlength(w) for w, _ in ln) + f.getlength(" ") * (len(ln) - 1) for ln in lines)
    return size if wmax <= maxw else int(size * maxw / wmax)

def head(c, t, lines, t_in, t_out, y=170, size=96, stagger=0.14):
    R.draw_headline(c, t, lines, t_in, t_out, y=y, size=fit_size(lines, size), stagger=stagger)

@lru_cache(None)
def label_pill(text: str, icon: str) -> np.ndarray:
    f = font("inter700", 34); tw = f.getlength(text); h = 78; w = int(tw + h + 40)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), h / 2, fill=(20, 18, 30, 225), outline=(255, 255, 255, 50), width=2)
    g = Image.fromarray((gradient(h - 16, h - 16) * 255).astype(np.uint8)).convert("RGBA")
    m = Image.new("L", g.size, 0); ImageDraw.Draw(m).ellipse((0, 0, h - 17, h - 17), fill=255); g.putalpha(m); im.alpha_composite(g, (8, 8))
    cx, cy = 8 + (h - 16) / 2, h / 2; dd = ImageDraw.Draw(im)
    if icon == "spark":                                  # 4-point sparkle
        r1, r2 = 17, 5
        pts = [(cx + (r1 if i % 2 == 0 else r2) * math.cos(math.pi / 4 * i - math.pi / 2),
                cy + (r1 if i % 2 == 0 else r2) * math.sin(math.pi / 4 * i - math.pi / 2)) for i in range(8)]
        dd.polygon(pts, fill=(255, 255, 255, 255))
    else:                                                # upload arrow
        dd.line((cx, cy + 12, cx, cy - 12), fill=(255, 255, 255, 255), width=5)
        dd.line((cx - 10, cy - 2, cx, cy - 13, cx + 10, cy - 2), fill=(255, 255, 255, 255), width=5, joint="curve")
        dd.line((cx - 13, cy + 16, cx + 13, cy + 16), fill=(255, 255, 255, 255), width=4)
    d.text((h + 6, h / 2 - 21), text, font=f, fill=(255, 255, 255, 255))
    return to_premul(im)

def draw_pill(c, lay, t, t_in, t_out, x, y):
    kin = p(t, t_in, t_in + 0.35); kout = p(t, t_out, t_out + 0.25, ease_in)
    if kin <= 0 or kout >= 1: return
    over(c, lay, int(x - lay.shape[1] / 2), int(y + (1 - kin) * 18 - kout * 14), kin * (1 - kout))

@lru_cache(None)
def _round_mask(w, h, r):
    w, h = max(2, w), max(2, h); r = max(0, min(r, w // 2, h // 2))
    m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), r * 2, fill=255)
    return np.asarray(m.resize((w, h), Image.LANCZOS), np.float32)[..., None] / 255

def card(img: Image.Image, w: int, h: int, r: int = 40) -> np.ndarray:
    """A video frame as a rounded card with a thin light border (premultiplied)."""
    a = np.asarray(img.resize((w, h), Image.BILINEAR), np.float32) / 255
    m = _round_mask(w, h, r)
    inner = _round_mask(w - 4, h - 4, max(0, r - 2)); edge = m.copy(); edge[2:-2, 2:-2] -= inner
    rgb = a * m + np.clip(edge, 0, 1) * 0.22
    return np.concatenate([rgb, m], -1)

def draw_card(c, img, cx, cy, w, h, opacity=1.0, rot_y=0.0, glow=0.6):
    if opacity <= 0.01: return
    g = glow_sprite(900, (180, 76, 240), 0.5 * glow)
    over(c, cv2.resize(g, (int(w * 1.7), int(h * 0.9))), int(cx - w * 0.85), int(cy - h * 0.2), opacity)
    lay = card(img, int(w), int(h), int(max(18, w * 0.06)))
    if abs(rot_y) > 0.2:
        lay, x, y = warp(lay, cx, cy, 1.0, rot_y, 0)
    else:
        x, y = int(cx - lay.shape[1] / 2), int(cy - lay.shape[0] / 2)
    over(c, lay, x, y, opacity)

# ----------------------------------------------------------------------------------------------- S1 photos
def kb(name, z, ox=0.0, oy=0.0):
    b = A.s1[name]; bh, bw = b.shape[:2]
    cw, ch = bw / z, bh / z
    x0 = (bw - cw) / 2 + ox * (bw - cw) / 2; y0 = (bh - ch) / 2 + oy * (bh - ch) / 2
    crop = b[int(y0):int(y0 + ch), int(x0):int(x0 + cw)]
    return cv2.resize(crop, (W, H), interpolation=cv2.INTER_LINEAR)

def grade(img, bright=0.8, sat=0.7):
    g = img.mean(-1, keepdims=True)
    return (g + (img - g) * sat) * bright

S1_CUTS = [  # (start, photo, z0, z1, ox, oy)
    (0.0, "cake_1", 1.0, 1.12, 0.0, 0.2), (1.1, "flowers_2", 1.04, 1.16, 0.2, 0.0), (2.32, "gift_2", 1.0, 1.1, 0.0, 0.0),
    (2.85, "bags_1", 1.02, 1.12, 0.0, 0.0), (3.35, "card_1", 1.0, 1.1, 0.0, 0.0), (3.85, "scroll_1", 1.0, 1.22, 0.1, -0.2),
    (6.45, "gift_1", 1.05, 1.28, 0.0, 0.1)]

def s1_frame(t):
    i = max(k for k, cu in enumerate(S1_CUTS) if t >= cu[0])
    a, name, z0, z1, ox, oy = S1_CUTS[i]
    b = S1_CUTS[i + 1][0] if i + 1 < len(S1_CUTS) else 10.2
    k = clamp((t - a) / (b - a))
    img = kb(name, lerp(z0, z1, ease_io(k) if i >= 5 else k), ox, oy)
    bright = 0.62 if i < 5 else lerp(0.66, 0.42, p(t, 6.45, 9.6, ease_io)) if i == 6 else 0.62
    img = grade(img, bright, 0.75)
    if i == 6 and t > 6.45:                                         # soft cross-dissolve into the slow last shot
        kk = p(t, 6.45, 6.85, ease_io)
        if kk < 1:
            prev = grade(kb("scroll_1", 1.22, 0.1, -0.2), 0.62, 0.75)
            img = prev * (1 - kk) + img * kk
    if i <= 4 and t - a < 0.07 and i > 0:                           # tiny flash on each quick cut
        img = img + 0.12
    return img

# ----------------------------------------------------------------------------------------------- S2 gift box
@lru_cache(None)
def gift_parts():
    s = 2; bw, bh = 400 * s, 300 * s
    body = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    g = Image.fromarray((gradient(bw, bh, (PINK, MAGENTA, VIOLET), 75) * 255).astype(np.uint8)).convert("RGBA")
    m = Image.new("L", (bw, bh), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, bw - 1, bh - 1), 26 * s, fill=255); g.putalpha(m)
    body.alpha_composite(g)
    d = ImageDraw.Draw(body)
    d.rectangle((bw / 2 - 30 * s, 0, bw / 2 + 30 * s, bh), fill=GOLD + (255,))
    d.rectangle((0, 0, bw, 34 * s), fill=(0, 0, 0, 55))                                  # shade under the lid
    lw, lh = 440 * s, 96 * s
    lid = Image.new("RGBA", (lw, lh + 130 * s), (0, 0, 0, 0)); dl = ImageDraw.Draw(lid)
    gl = Image.fromarray((gradient(lw, lh, (PINK, MAGENTA), 10) * 255).astype(np.uint8)).convert("RGBA")
    ml = Image.new("L", (lw, lh), 0); ImageDraw.Draw(ml).rounded_rectangle((0, 0, lw - 1, lh - 1), 22 * s, fill=255); gl.putalpha(ml)
    lid.alpha_composite(gl, (0, 130 * s))
    dl.rectangle((lw / 2 - 30 * s, 130 * s, lw / 2 + 30 * s, 130 * s + lh), fill=GOLD + (255,))
    for sx in (-1, 1):                                                                    # bow loops
        cx = lw / 2 + sx * 62 * s
        dl.ellipse((cx - 62 * s, 40 * s, cx + 62 * s, 132 * s), outline=GOLD + (255,), width=22 * s)
    dl.ellipse((lw / 2 - 24 * s, 104 * s, lw / 2 + 24 * s, 146 * s), fill=(235, 176, 64, 255))
    hl = Image.new("RGBA", (lw, lh + 130 * s), (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle((10 * s, 136 * s, lw - 10 * s, 150 * s), 7 * s, fill=(255, 255, 255, 60))
    lid.alpha_composite(hl)
    tobig = lambda im: cv2.resize(to_premul(im), (im.width // s, im.height // s), interpolation=cv2.INTER_AREA)
    return tobig(body), tobig(lid)

BOX_X, BOX_Y = 540, 1120                                     # centre of the box body

def montage_cell(i):
    """Final position (frame px) of montage cell i = the phone screen at PH_Y, PH_S."""
    sw, sh = R.SW * PH_S, R.SH * PH_S
    x0, y0 = 540 - sw / 2, PH_Y - sh / 2
    cw, ch = sw / 2, sh / 4
    return x0 + (i % 2 + 0.5) * cw, y0 + (i // 2 + 0.5) * ch, cw, ch

def s2(c, t):
    body, lid = gift_parts()
    pop = p(t, 10.25, 10.75, SLIDE); out = p(t, 12.6, 13.2, ease_in)
    bob = 8 * math.sin((t - 10.2) * 2.2)
    if pop > 0 and out < 1:
        g = glow_sprite(1100, (192, 76, 240), 0.55 * pop + 0.5 * p(t, 11.3, 11.6) * (1 - p(t, 11.9, 12.8)))
        over(c, g, BOX_X - 550, BOX_Y - 640)
        sc = lerp(0.7, 1.0, pop)
        by = BOX_Y + (1 - pop) * 120 + bob + out * 420
        bl = cv2.resize(body, (int(body.shape[1] * sc), int(body.shape[0] * sc)))
        over(c, bl, int(BOX_X - bl.shape[1] / 2), int(by - bl.shape[0] / 2), pop * (1 - out))
        lk = p(t, 11.3, 11.85, ease_out)                                     # lid lifts and tumbles away
        ll = cv2.resize(lid, (int(lid.shape[1] * sc), int(lid.shape[0] * sc)))
        ly = by - bl.shape[0] / 2 - ll.shape[0] / 2 + 30 * sc - lk * 230 + p(t, 11.6, 12.0, ease_in) * 260   # up a little, then off to the right and down (never over the headline)
        lw_, lx, lyy = warp(ll, BOX_X + lk * 380, ly, 1.0, 0, lk * 34)
        over(c, lw_, lx, lyy, pop * (1 - p(t, 11.55, 11.85)))
        # light from the open box
        lb = p(t, 11.35, 11.6) * (1 - p(t, 12.2, 12.9))
        if lb > 0:
            beam = glow_sprite(700, GOLD, 0.8 * lb); over(c, cv2.resize(beam, (520, 900)), BOX_X - 260, int(by - bl.shape[0] / 2 - 700))
    # photos fly out (arc) and settle into the montage
    for i in range(8):
        t0 = 11.5 + i * 0.12; k = p(t, t0, t0 + 1.0, SLIDE)
        if k <= 0 or t >= 13.45: continue
        tx, ty, cw, ch = montage_cell(i)
        sx, sy = BOX_X + (i - 3.5) * 14, BOX_Y - 150
        mx, my = (sx + tx) / 2 + (i % 2 - 0.5) * 520, max(560, min(sy, ty) - 200)   # arc stays under the headline
        x = (1 - k) ** 2 * sx + 2 * (1 - k) * k * mx + k * k * tx
        y = (1 - k) ** 2 * sy + 2 * (1 - k) * k * my + k * k * ty
        gap = 10 * (1 - p(t, 13.0, 13.4, ease_io))
        sc = lerp(0.25, 1.0, k)
        tile = A.cells[i].resize((int(cw - gap * 2), int(ch - gap * 2)), Image.BILINEAR)
        lay = card(tile, tile.width, tile.height, int(16 * (1 - p(t, 13.0, 13.4)) + 1))
        wl, wx, wy = warp(lay, x, y, sc, 0, (1 - k) * (i % 3 - 1) * 24)
        over(c, wl, wx, wy, min(1, k * 3))
    # the montage becomes the phone, and the finished gift starts playing on it
    if t >= 13.4:
        k = p(t, 13.4, 13.9); kv = p(t, 13.75, 14.25)
        kout = p(t, 15.85, 16.25, ease_in)
        scr = A.montage if kv <= 0 else crossfade(A.montage, seq("gift_scr", max(0, t - 13.75) + 0.2), kv)
        draw_phone(c, scr, 540, PH_Y - 60 * kout, PH_S * (1 - 0.35 * kout), rot_y=-6 * p(t, 13.9, 15.9, ease_io) * (1 - kout),
                   opacity=1 - kout, glow=k, blur_r=8 * kout)
    head(c, t, [[("Not", "w"), ("just", "w")], [("another", "w"), ("gift.", "w")]], 10.4, 12.35, y=170, size=104, stagger=0.16)
    head(c, t, [[("A", "w"), ("gift", "w"), ("made", "w"), ("from", "w")], [("your", "w"), ("memories.", "grad")]], 12.5, 15.8, y=170, size=96, stagger=0.16)

# ----------------------------------------------------------------------------------------------- phone screen timeline
# (t0, t1, take, src_t0, speed, transition_in)   transition: cut | fade | push
MAIN = [
    (18.40, 19.25, "r1_template", 2.75, 2.4, "cut"),          # Explore, browsing
    (19.25, 19.85, "r1_template", 14.75, 1.0, "push"),        # template screen
    (19.85, 20.62, "r1_template", 19.35, 1.2, "fade"),        # its preview plays full screen
    (20.62, 21.65, "pop", 0, 0, "push"),                      # photos pop into the mosaic
    (21.65, 22.25, "r2_details", 2.75, 1.0, "fade"),          # tap a photo -> cover
    (22.25, 24.35, "r2_details", 7.55, 2.2, "fade"),          # type "Priya"
    (24.35, 25.15, "r2b_chip", 2.2, 1.0, "fade"),             # fun fact chip
    (25.15, 25.75, "r2b_chip", 5.6, 1.0, "fade"),             # Continue -> the song screen
    (25.75, 26.75, "r3_song", 7.6, 1.0, "fade"),              # step 1 filled -> Next
    (26.75, 27.55, "r3_song", 11.2, 1.0, "fade"),             # Bollywood pop
    (27.55, 28.6, "r3_song", 35.8, 1.0, "fade"),              # Make my song
    (28.6, 29.5, "r3_song", 37.2, 1.0, "fade"),               # writing + singing
    (29.5, 30.4, "r3_song", 48.95, 1.0, "fade"),              # song ready
    (30.4, 34.0, "r4_making", 1.4, 1.0, "fade"),              # play it (waveform moves)
    (34.0, 35.4, "r4_making", 15.6, 1.0, "fade"),             # making the video
    (35.4, 36.9, "r4_making", 44.9, 1.0, "fade"),             # 100% + "ready" notification
    (46.8, 48.75, "r4_making", 47.6, 1.0, "cut"),             # preview playing
    (48.75, 50.8, "r5_share", 36.5, 1.0, "fade"),             # gift ready: save / share
]
SIDE = [(28.9, 34.0, "r6_mysong", 1.6, 1.0, "cut")]           # own-song option on a shared-song template
TAPS = [  # (output time, device x, y)
    (19.72, 540, 750), (21.92, 656, 1022), (24.75, 262, 1797), (25.3, 540, 2128), (26.35, 540, 2128), (27.15, 277, 1662),
    (28.1, 632, 2128), (30.7, 160, 577), (49.15, 420, 1573), (49.6, 653, 1573)]
SIDE_TAPS = [(30.25, 775, 362)]

def _seg_img(seg, t):
    t0, t1, name, s0, sp, _ = seg
    if name == "pop": return details_pop(t, t0)
    return take(name, s0 + (t - t0) * sp)

def screen_at(t, segs=MAIN, taps=TAPS):
    i = next((k for k, s in enumerate(segs) if s[0] <= t < s[1]), None)
    if i is None:
        i = max((k for k, s in enumerate(segs) if s[1] <= t), default=0); t = min(t, segs[i][1] - 1e-3)
    seg = segs[i]; img = _seg_img(seg, t)
    tr = seg[5]; dt = 0.3 if tr == "push" else 0.14
    if i > 0 and tr != "cut" and t < seg[0] + dt and segs[i - 1][1] >= seg[0] - 1e-3:
        prev = _seg_img(segs[i - 1], segs[i - 1][1] - 1e-3)
        img = push(prev, img, (t - seg[0]) / dt) if tr == "push" else crossfade(prev, img, (t - seg[0]) / dt)
    for tt, x, y in taps: img = ripple(img, t, tt, x, y)
    return img

def details_pop(t, t0):
    img = A.det_empty.copy().convert("RGBA")
    full = A.det_full
    for i, (x0, y0, x1, y1) in enumerate(TILES):
        k = p(t, t0 + 0.12 + i * 0.1, t0 + 0.42 + i * 0.1, SLIDE)
        if k <= 0: continue
        box = [int(v * DEV) for v in (x0, y0, x1, y1)]
        tile = full.crop(box).convert("RGBA")
        m = Image.fromarray((_round_mask(tile.width, tile.height, int(34 * DEV))[..., 0] * 255 * k).astype(np.uint8)); tile.putalpha(m)
        sc = 0.6 + 0.4 * k; tw, th = max(1, int(tile.width * sc)), max(1, int(tile.height * sc))
        tile = tile.resize((tw, th), Image.BILINEAR)
        img.alpha_composite(tile, ((box[0] + box[2] - tw) // 2, (box[1] + box[3] - th) // 2))
    return img.convert("RGB")

# ----------------------------------------------------------------------------------------------- S7 carousel
FOCUS = [(41.4, 0.0), (41.75, 0.0), (42.2, 1.0), (42.85, 1.0), (43.25, 2.0), (43.8, 2.0), (44.2, 3.0), (44.75, 3.0), (45.15, 4.0), (45.75, 4.0), (46.15, 5.0)]

def focus(t):
    if t <= FOCUS[0][0]: return FOCUS[0][1]
    for (a, fa), (b, fb) in zip(FOCUS, FOCUS[1:]):
        if t <= b: return lerp(fa, fb, SLIDE(clamp((t - a) / (b - a))))
    return FOCUS[-1][1]

def s7(c, t):
    f = focus(t); kin = p(t, 41.15, 41.6, SLIDE); kout = p(t, 46.45, 46.85, ease_in)
    items = []
    for i, (pid, _) in enumerate(PREVIEWS):
        d = i - f; ad = abs(d); sg = 1 if d > 0 else -1
        x = 540 + sg * (min(ad, 1) * 400 + max(0, ad - 1) * 150)
        sc = 1 - 0.3 * min(ad, 1) - 0.08 * max(0, min(ad - 1, 1))
        op = clamp(1 - (ad - 1.6)) * kin * (1 - kout)
        items.append((ad, i, pid, x, sc, -sg * min(ad, 1) * 38, op))
    for ad, i, pid, x, sc, ry, op in sorted(items, reverse=True):
        if op <= 0.01: continue
        img = seq(f"prev/{pid}", (t - 41.2) % 6.4)
        w, h = 600 * sc * lerp(0.85, 1, kin), 1067 * sc * lerp(0.85, 1, kin)
        dim = 1 - 0.45 * min(ad, 1)
        draw_card(c, img.point(lambda v, dm=dim: int(v * dm)), x, 930 + (1 - kin) * 80, w, h, op, ry, glow=0.7 * (1 - min(ad, 1)))
    head(c, t, [[("Birthdays.", "w")]], 41.8, 42.75, y=150, size=112)
    head(c, t, [[("Anniversaries.", "w")]], 42.85, 44.3, y=150, size=112)
    head(c, t, [[("Every", "w"), ("special", "w"), ("moment.", "grad")]], 44.4, 46.6, y=150, size=104)

# ----------------------------------------------------------------------------------------------- social bubbles (S8)
_ICONS: dict = {}
def social_icon(kind: str, size: int = 132) -> np.ndarray:
    """The app's own share marks (SocialGlyph.tsx), rendered by icons.cjs."""
    if kind not in _ICONS:
        _ICONS[kind] = to_premul(Image.open(ROOT / "assets/icons" / f"{kind}.png").convert("RGBA"))
    return cv2.resize(_ICONS[kind], (size, size), interpolation=cv2.INTER_AREA)

def phone_xy(dx, dy, cx=540, cy=PH_Y, scale=PH_S):
    """Frame position of a device pixel on the resting phone."""
    return cx + (dx / 1080 - 0.5) * R.SW * scale, cy + (dy / 2280 - 0.5) * R.SH * scale

# ----------------------------------------------------------------------------------------------- scenes
CAPS: list = []

def scene_frame(t: float, caps: bool = True) -> np.ndarray:
    energy = 1.0 + 0.3 * p(t, 16.0, 16.6) * (1 - p(t, 18.0, 18.6)) + 0.3 * p(t, 50.6, 51.2)
    if t < 10.2:
        c = s1_frame(t)
        c *= R.vignette() ** 1.5
        dark = p(t, 9.55, 10.0)                                           # the pause before the answer
        c *= 1 - 0.85 * dark
    else:
        c = R.background(t, energy)

    # ---- S1 0-10.2 the gifting problem (no logo, no app)
    if t < 10.2:
        head(c, t, [[("Another", "soft")], [("birthday?", "w")]], 0.12, 1.0, y=700, size=124, stagger=0.1)
        head(c, t, [[("Another", "soft")], [("anniversary?", "w")]], 1.14, 2.22, y=700, size=124, stagger=0.1)
        head(c, t, [[("Another", "soft")], [("ordinary", "w"), ("gift?", "w")]], 2.36, 3.7, y=700, size=124, stagger=0.1)
        head(c, t, [[("What", "w"), ("makes", "w"), ("a", "w"), ("gift", "w")], [("unforgettable?", "grad")]], 6.65, 9.6, y=700, size=110, stagger=0.45)

    # ---- S2 10.2-16.0 memories -> a gift
    if 10.2 <= t < 16.3:
        s2(c, t)

    # ---- S3 16.0-18.6 Meet Geetzy
    if 16.0 <= t < 18.7:
        T0 = 16.25
        ring = p(t, T0, T0 + 0.6); bars = bars_reveal(t, T0); spark = p(t, T0 + 1.0, T0 + 1.28)
        k_out = p(t, 18.15, 18.5, ease_in)
        size = int(360 * (1 - 0.2 * k_out))
        over(c, logo(size, ring, tuple(bars), spark), 540 - size // 2, 700 - size // 2 - int(160 * k_out), 1 - k_out)
        wm_k = p(t, 16.95, 17.3); wm = wordmark(150)
        over(c, wm, 540 - wm.shape[1] // 2, int(940 + (1 - wm_k) * 14 - 160 * k_out), wm_k * (1 - k_out))
        light_sweep(c, t, 17.0, 17.7, 0.35, angle=-25)

    # ---- S4-S6 the app on the phone (18.4-36.9)
    if 18.4 <= t < 36.95:
        rise = p(t, 18.4, 18.95, SLIDE)
        split = p(t, 28.9, 29.45, SLIDE) * (1 - p(t, 32.45, 33.1, SLIDE))
        big = p(t, 36.35, 36.9, ease_in)
        cx = lerp(540, 300, split)
        sc = lerp(PH_S, 0.92, split) * (1 + 0.6 * big)
        cy = lerp(1900, PH_Y, rise) + 40 * split
        if 28.9 <= t < 33.2:                                               # own-song phone (behind)
            k2 = p(t, 28.9, 29.45, SLIDE)
            x2 = lerp(1400, 780, k2) if t < 32.45 else lerp(780, 560, p(t, 32.45, 33.1, SLIDE))
            op2 = 1 - p(t, 32.6, 33.1)
            draw_phone(c, screen_at(t, SIDE, SIDE_TAPS), x2, PH_Y + 40, 0.92, rot_y=lerp(-22, -6, k2), opacity=op2, glow=0.5)
        draw_phone(c, screen_at(t), cx, cy, sc, rot_y=lerp(-10, 0, rise) + 3 * math.sin((t - 18) * 0.35) + 6 * split,
                   opacity=1 - big, glow=1 - big)
        # steps
        draw_pill(c, R.step_pill("01", "Choose a template"), t, 18.75, 20.5, 540, 250)
        draw_pill(c, R.step_pill("02", "Add your photos"), t, 20.6, 22.15, 540, 250)
        draw_pill(c, R.step_pill("03", "Make it personal"), t, 22.25, 25.5, 540, 250)
        # music: both options, clearly labelled
        draw_pill(c, label_pill("Create a song with AI", "spark"), t, 25.85, 28.85, 540, 250)
        draw_pill(c, label_pill("Create a song with AI", "spark"), t, 29.0, 32.35, 300, 330)
        draw_pill(c, label_pill("Use your own song", "upload"), t, 29.2, 32.35, 780, 330)
        head(c, t, [[("Your", "w"), ("memories.", "grad")], [("Your", "w"), ("music.", "grad")], [("Your", "w"), ("choice.", "grad")]],
             32.45, 33.85, y=110, size=84, stagger=0.22)
        if 34.0 <= t < 36.5:
            head(c, t, [[("Photos", "w"), ("+", "soft"), ("music", "w")], [("=", "soft"), ("one", "w"), ("gift", "grad")]], 34.1, 36.2, y=150, size=92, stagger=0.2)

    # ---- S6 the finished gift, large
    if 36.35 <= t < 41.7:
        k = p(t, 36.35, 36.95, SLIDE); kout = p(t, 41.15, 41.6, ease_in)
        w = lerp(R.SW * PH_S * 1.6, 664, k) * lerp(1, 0.86, kout); h = w * 16 / 9   # 664 wide: clear of the headline and the caption
        img = seq("gift_big", max(0, t - 36.6) + 0.3)
        draw_card(c, img, 540, lerp(PH_Y, 912, k) + 30 * kout, w * (1 + 0.03 * p(t, 36.9, 41.2, ease_io)), h * (1 + 0.03 * p(t, 36.9, 41.2, ease_io)),
                  k * (1 - kout), glow=1.0)
        light_sweep(c, t, 36.6, 37.5, 0.3, angle=-20)
        head(c, t, [[("Made", "w"), ("with", "w"), ("love.", "grad")]], 37.0, 38.9, y=110, size=96)
        head(c, t, [[("Made", "w"), ("just", "w"), ("for", "w"), ("them.", "grad")]], 39.05, 41.15, y=110, size=96)

    # ---- S7 every occasion (real template previews)
    if 41.15 <= t < 46.9:
        s7(c, t)

    # ---- S8 preview -> save -> share
    if 46.75 <= t < 50.9:
        kin = p(t, 46.75, 47.1); z = 1 - p(t, 48.55, 49.0, SLIDE); kout = p(t, 50.45, 50.85, ease_in)
        sc = lerp(PH_S, 2.35, z) * (1 - 0.3 * kout)
        cy = lerp(PH_Y, 1360, z) - 140 * kout
        draw_phone(c, screen_at(t), 540, cy, sc, rot_y=-3 * z, opacity=kin * (1 - kout), glow=1 - z, blur_r=6 * kout)
        if z > 0.01:                                                     # framing: keep only the preview part in view
            yy = np.arange(H, dtype=np.float32)[:, None, None]
            m = np.clip((yy - 1300) / 220, 0, 1) * z
            bgc = R.background(t, energy)
            c[:] = c * (1 - m) + bgc * m
        for j, kind in enumerate(("whatsapp", "instagram")):
            k = p(t, 49.72 + j * 0.12, 50.1 + j * 0.12, SLIDE) * (1 - kout)
            if k <= 0: continue
            x0, y0 = phone_xy(653, 1573)
            x, y = lerp(x0, 150 + j * 780, k), lerp(y0, 1180, k)   # beside the phone, clear of the caption
            ic = social_icon(kind); s_ = 0.4 + 0.6 * k
            ic = cv2.resize(ic, (int(ic.shape[1] * s_), int(ic.shape[0] * s_)))
            over(c, glow_sprite(400, (37, 211, 102) if j == 0 else (214, 41, 118), 0.35 * k), int(x - 200), int(y - 200))
            over(c, ic, int(x - ic.shape[1] / 2), int(y - ic.shape[0] / 2), k)
        head(c, t, [[("Create.", "w"), ("Preview.", "w"), ("Share.", "grad")]], 48.9, 50.45, y=150, size=96, stagger=0.0)

    # ---- S9 end card
    if t >= 50.6:
        T0 = 50.75
        ring = p(t, T0, T0 + 0.5); bars = bars_reveal(t, T0 - 0.15) if t < 53.4 else beat(t, 53.5)
        spark = p(t, T0 + 0.95, T0 + 1.2)
        over(c, logo(300, ring, tuple(bars), spark), 390, 430)
        wk = p(t, 51.0, 51.4); wm = wordmark(140)
        over(c, wm, 540 - wm.shape[1] // 2, int(760 + (1 - wk) * 14), wk)
        f = font("baloo", 92); words = [("Make", "w", 52.05), ("memories", "grad", 52.42), ("a", "w", 52.9), ("gift.", "w", 53.0)]
        lays = [rich_line([(w_, st)], f) for w_, st, _ in words]; sp = f.getlength(" ")
        total = sum(l.shape[1] - 8 for l in lays) + sp * (len(lays) - 1); x = 540 - total / 2
        for lay, (_, _, t0) in zip(lays, words):
            k = p(t, t0 - 0.05, t0 + 0.3)
            if k > 0: over(c, lay, int(x), int(960 + (1 - k) * 16), k)
            x += lay.shape[1] - 8 + sp
        k = p(t, 53.4, 53.8)
        if k > 0:
            sub = text_layer("Create your personalised video today.", font("inter600", 44), fill=(201, 195, 218))
            over(c, sub, 540 - sub.shape[1] // 2, int(1105 + (1 - k) * 12), k)
        bk = p(t, 53.7, 54.1)
        if bk > 0:
            b = A.badge; bw = 400; bh = int(b.height * bw / b.width)
            bl = to_premul(b.resize((bw, bh), Image.LANCZOS)); over(c, bl, 540 - bw // 2, int(1240 + (1 - bk) * 12), bk)
            tm = text_layer("Google Play and the Google Play logo are trademarks of Google LLC.", font("inter500", 22), fill=(125, 119, 144))
            over(c, tm, 540 - tm.shape[1] // 2, 1470, bk)
        light_sweep(c, t, 50.85, 51.7, 0.3, angle=-25)

    if caps: R.draw_captions(c, t, CAPS)
    return finish(c, t)

# ----------------------------------------------------------------------------------------------- captions
GROUPS = [  # word groups in order; None = spoken but not captioned (logo + end card speak for themselves)
    [("Birthday.", "w")], [("Anniversary.", "w")], [("A", "w"), ("special", "w"), ("day.", "w")],
    [("You", "w"), ("want", "w"), ("to", "w"), ("make", "w"), ("it", "w")], [("unforgettable...", "w")],
    [("but", "w"), ("what", "w"), ("do", "w"), ("you", "w"), ("gift", "w")], [("someone", "w"), ("who", "w")], [("means", "w"), ("everything?", "w")],
    [("Turn", "w"), ("your", "w"), ("favourite", "w"), ("memories", "grad")], [("into", "w"), ("something", "w"), ("personal,", "grad")],
    [("made", "w"), ("just", "w"), ("for", "w"), ("them.", "w")],
    None,  # Meet Geetzy.
    [("Choose", "w"), ("a", "w"), ("video", "w"), ("template,", "grad")], [("add", "w"), ("your", "w"), ("photos,", "grad")],
    [("and", "w"), ("personalise", "w"), ("it", "w")], [("for", "w"), ("someone", "w"), ("you", "w"), ("love.", "w")],
    [("Choose", "w"), ("an", "w")], [("AI-generated", "grad"), ("song", "grad")], [("made", "w"), ("for", "w"), ("them,", "w")],
    [("or", "w"), ("add", "w"), ("a", "w"), ("song", "gold")], [("that", "w"), ("already", "w"), ("means", "w")],
    [("something", "w"), ("to", "w"), ("you", "w"), ("both.", "w")],
    [("Geetzy", "w"), ("brings", "w"), ("your", "w"), ("photos,", "w")], [("video", "w"), ("and", "w"), ("music", "w")],
    [("together", "w"), ("as", "w"), ("one", "w")], [("thoughtful", "w"), ("gift.", "grad")],
    [("For", "w"), ("birthdays,", "w")], [("anniversaries,", "w")], [("and", "w"), ("all", "w"), ("the", "w"), ("moments", "w")],
    [("worth", "w"), ("celebrating.", "grad")],
    [("Preview", "w"), ("it,", "w")], [("save", "w"), ("it,", "w")], [("and", "w"), ("share", "w"), ("the", "w"), ("feeling.", "grad")],
    None,  # Geetzy. Make memories a gift.
]
SKIP_N = {11: 2, 33: 5}

def build_captions():
    words = json.load(open(ROOT / "audio/words-timeline.json", encoding="utf-8"))
    out, wi = [], 0
    for gi, g in enumerate(GROUPS):
        if g is None: wi += SKIP_N[gi]; continue
        ws = words[wi:wi + len(g)]
        assert [w["word"] for w in ws] == [x[0] for x in g], ([w["word"] for w in ws], g)
        wi += len(g)
        out.append([ws[0]["start"] - 0.06, ws[-1]["end"] + 0.3, [(x[0], x[1], w["start"]) for x, w in zip(g, ws)]])
        f = font("inter800", R.CAP_SIZE); wd = sum(f.getlength(x[0]) for x in g) + R.CAP_SPACE * (len(g) - 1) + 76
        if wd > 1000: print("caption too wide:", g, int(wd))
    assert wi == len(words), (wi, len(words))
    for i in range(len(out) - 1):
        out[i][1] = min(out[i][1], out[i + 1][0] - 0.02)
    return out

# ----------------------------------------------------------------------------------------------- main
def _init():
    global A, CAPS
    A = Assets(); R.A = A; CAPS = build_captions()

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
