"""
Geetzy promo v3 - "Is birthday, gift them a memory" (Hinglish, 45 s, 1080x1920, 30 fps).

Real material only:
  phone screen recordings of the app (promo-v2/device/*.mp4 + the new r7_birthday take: Explore -> Birthday -> Birthday Pop Collage),
  the real finished gift (promo-v2/assets/gift/priya-hd.mp4, Birthday Pop Collage, made in the app with its real AI song),
  real birthday template previews (promo-v2/assets/previews), Unsplash photos for the hook (assets/photos + promo-v2/assets/s1).
Reuses v2's helpers (phone screens, cards, pills) and through them v1's phone, logo, headline and caption code.

  python render.py --prep                       -> frames/prev/* (one time)
  python render.py --stills 1.5,6.2,...         -> frames/still_<t>.png + frames/storyboard.jpg
  python render.py --video out.mp4 [--nocaps]   -> H.264 (no audio)
"""
from __future__ import annotations

import argparse, importlib.util, json, math, os, pathlib, subprocess, sys
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[1]                 # marketing/promo-v3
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
HEAD_Y = 200                                                        # below the top UI

# ----------------------------------------------------------------------------------------------- frame sources
TAKES3 = json.load(open(ROOT / "frames/takes/index.json"))
_take_v2 = V.take

def take(name: str, t_src: float) -> Image.Image:
    if name in TAKES3:
        info = TAKES3[name]; i = max(0, min(info["frames"] - 1, int(round((t_src - info["offset"]) * 30))))
        return V._jpg(str(ROOT / f"frames/takes/{name}/{i:05d}.jpg"))
    return _take_v2(name, t_src)
V.take = take                                                       # v2's screen_at / _seg_img now also know r7

PREVIEWS = [("TPL-BI-6853", 2.6), ("TPL-BI-9584", 5.6), ("TPL-BI-4446", 3.8), ("TPL-BI-3450", 0.2)]   # real birthday previews

def prep():
    for pid, a in PREVIEWS:
        d = ROOT / "frames/prev" / pid; d.mkdir(parents=True, exist_ok=True)
        if any(d.iterdir()): continue
        subprocess.run([FF, "-v", "error", "-ss", str(a), "-t", "3.5", "-i", str(V2ROOT / f"assets/previews/{pid}.mp4"),
                        "-vf", "fps=30,scale=540:960:flags=lanczos", "-q:v", "2", "-start_number", "0", str(d / "%05d.jpg")], check=True)
        print("prep", pid)

_N3: dict = {}
def seq3(folder: str, t_src: float) -> Image.Image:
    d = ROOT / "frames" / folder
    if folder not in _N3: _N3[folder] = len(list(d.glob("*.jpg")))
    return V._jpg(str(d / f"{max(0, min(_N3[folder] - 1, int(t_src * 30))):05d}.jpg"))

seq = V.seq                                                         # v2 frames: gift_scr, gift_big

# ----------------------------------------------------------------------------------------------- assets
PHOTO_NAMES = ["present_1", "s1/flowers_2", "party_1", "s1/cake_1", "s1/scroll_1", "think_1", "party_3"]

class Assets(V.Assets):
    def __init__(self):
        super().__init__()
        self.ph = {}
        for n in PHOTO_NAMES:
            src = V2ROOT / f"assets/{n}.jpg" if n.startswith("s1/") else ROOT / f"assets/photos/{n}.jpg"
            im = Image.open(src).convert("RGB")
            bw, bh = int(W * 1.25), int(H * 1.25); s = max(bw / im.width, bh / im.height)
            im = im.resize((int(im.width * s + 1), int(im.height * s + 1)), Image.LANCZOS)
            l, tp = (im.width - bw) // 2, (im.height - bh) // 2
            self.ph[n] = np.asarray(im.crop((l, tp, l + bw, tp + bh)), np.float32) / 255
        bg = Image.fromarray((self.ph["party_3"] * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
        bg = cv2.GaussianBlur(np.asarray(bg, np.float32) / 255, (0, 0), 7)
        self.party_bg = cv2.resize(bg, (int(W * 1.25), int(H * 1.25)), interpolation=cv2.INTER_LINEAR)
        self.polaroids = [self._polaroid(ph) for ph in self.photos]

    @staticmethod
    def _polaroid(ph: Image.Image) -> np.ndarray:
        """A photo print: white border, soft shadow (premultiplied)."""
        w, h, b = 300, 360, 14
        im = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle((20, 24, 20 + w, 24 + h), 10, fill=(0, 0, 0, 90))
        sh = to_premul(im); sh = cv2.GaussianBlur(sh, (0, 0), 8)
        card = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(card)
        d.rounded_rectangle((20, 20, 20 + w, 20 + h), 10, fill=(250, 248, 252, 255))
        card.paste(V.Assets._cover(ph, w - 2 * b, h - 2 * b - 34), (20 + b, 20 + b))
        lay = to_premul(card)
        return sh * (1 - lay[..., 3:4]) + lay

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

# ----------------------------------------------------------------------------------------------- particles
def _confetti_set(seed, n=110):
    rng = np.random.default_rng(seed)
    return [dict(vx=rng.uniform(-1100, 1100), vy=rng.uniform(-2100, -700), rot=rng.uniform(0, 360), vr=rng.uniform(-700, 700),
                 col=[PINK, MAGENTA, VIOLET, GOLD, GOLD, (255, 255, 255)][rng.integers(0, 6)], w=rng.uniform(9, 15), h=rng.uniform(16, 26))
            for _ in range(n)]
CONF = {s: _confetti_set(s) for s in (1, 2, 3, 4)}

def confetti(c, t, t0, x0, y0, seed=1, life=2.0):
    s = t - t0
    if not 0 <= s <= life: return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for q in CONF[seed]:
        x = x0 + q["vx"] * s * (1 - 0.25 * s); y = y0 + q["vy"] * s + 1500 * s * s
        a = int(255 * clamp(1 - (s - life + 0.7) / 0.7))
        ang = math.radians(q["rot"] + q["vr"] * s); w, h = q["w"], q["h"] * abs(math.cos(ang * 0.7)) + 4
        pts = [(x + dx * math.cos(ang) - dy * math.sin(ang), y + dx * math.sin(ang) + dy * math.cos(ang))
               for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
        d.polygon(pts, fill=q["col"] + (a,))
    over(c, to_premul(lay), 0, 0)

def waveform(c, t, cx, cy, width, k, bpm=120.0, n=34):
    """Music bars that move with the beat (graphic, under the card)."""
    if k <= 0: return
    bw = width / n; ph = (t * bpm / 60) % 1
    hit = math.exp(-ph * 5)
    lay = Image.new("RGBA", (int(width) + 4, 90), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    g = gradient(int(width) + 4, 1, (PINK, MAGENTA, VIOLET), 0)[0]
    for i in range(n):
        v = 0.35 + 0.65 * abs(math.sin(i * 1.7 + t * 5.3)) * (0.6 + 0.4 * hit) * math.sin(math.pi * (i + 0.5) / n) ** 0.6
        hh = max(6, 80 * v * k); x = i * bw + bw * 0.2; col = tuple(int(255 * v_) for v_ in g[int(x)]) + (255,)
        d.rounded_rectangle((x, 45 - hh / 2, x + bw * 0.6, 45 + hh / 2), bw * 0.3, fill=col)
    over(c, to_premul(lay), int(cx - width / 2), int(cy - 45), k)

# ----------------------------------------------------------------------------------------------- phone timeline
# (t0, t1, take, src_t0, speed, transition_in)   transition: cut | fade | push
MAIN = [
    (9.55, 11.0, "gift", 1.2, 1.0, "cut"),                     # S3: the finished gift plays on the phone
    (11.0, 11.85, "r7_birthday", 1.55, 1.0, "push"),           # Explore -> tap "Birthday"
    (11.85, 12.55, "r7_birthday", 4.75, 1.6, "cut"),           # birthday templates scroll
    (12.55, 13.05, "r7_birthday", 7.4, 1.5, "cut"),
    (13.05, 13.85, "r7_birthday", 10.65, 1.0, "cut"),          # tap Birthday Pop Collage
    (13.85, 14.7, "r7_birthday", 12.2, 1.0, "cut"),            # its template screen
    (14.7, 15.3, "r1_template", 19.6, 1.2, "fade"),            # the preview, full screen
    (15.3, 15.75, "r1_template", 27.5, 1.0, "fade"),           # Continue
    (15.75, 16.85, "pop", 0, 0, "push"),                       # photos pop into the mosaic
    (16.85, 17.35, "r2_details", 2.75, 1.0, "fade"),           # tap a photo -> cover
    (17.35, 18.55, "r2_details", 8.6, 3.5, "fade"),            # type "Priya"
    (18.55, 19.0, "r2_details", 16.2, 1.0, "fade"),            # name done
    (19.0, 19.8, "r3_song", 11.0, 1.0, "fade"),                # AI song: language & style (Bollywood pop)
    (19.8, 20.45, "r3_song", 14.6, 1.0, "fade"),               # mood & singer
    (20.45, 21.05, "r3_song", 35.8, 1.0, "fade"),              # Make my song
    (21.05, 21.75, "r3_song", 37.2, 1.0, "fade"),              # writing + singing
    (21.75, 22.4, "r3_song", 49.0, 1.0, "fade"),               # song ready
    (22.4, 27.1, "r4_making", 1.4, 1.0, "fade"),               # play it (waveform moves)
    (29.0, 29.85, "r4_making", 10.0, 1.0, "cut"),              # Use this song
    (29.85, 30.75, "r4_making", 16.0, 1.0, "fade"),            # making the video
    (30.75, 31.9, "r4_making", 44.9, 1.0, "fade"),             # 100% + "ready" notification
    (39.95, 40.6, "r4_making", 47.6, 1.0, "cut"),              # preview playing
    (40.6, 42.1, "r5_share", 36.6, 1.0, "fade"),               # gift ready: save / share
]
SIDE = [(22.2, 27.1, "r6_mysong", 2.4, 1.0, "cut")]            # own song: Template song | My song -> upload
TAPS = [(11.6, 320, 503), (13.37, 290, 1388), (15.63, 540, 2128), (17.12, 656, 1022), (19.6, 277, 1662), (20.75, 632, 2128),
        (22.6, 160, 577), (29.5, 540, 2128), (41.15, 420, 1573), (41.5, 653, 1573)]
SIDE_TAPS = [(22.95, 775, 362)]
ZOOMS = [(11.3, 12.2, 320, 503, 0.32), (13.0, 14.0, 290, 1388, 0.28), (17.3, 19.0, 540, 1260, 0.3)]

V_seg = V._seg_img
V._seg_img = lambda seg, t: (seq("gift_scr", seg[3] + (t - seg[0])) if seg[2] == "gift" else V_seg(seg, t))

def screen_at(t, segs=MAIN, taps=TAPS):
    return V.screen_at(t, segs, taps)

def zoom_at(t):
    """Phone zoom-in around a tap: (scale factor, device x, device y)."""
    for a, b, x, y, amt in ZOOMS:
        if a <= t <= b:
            k = p(t, a, a + 0.35, SLIDE) * (1 - p(t, b - 0.35, b, ease_io))
            return 1 + amt * k, x, y
    return 1.0, 540, 1140

def phone_zoomed(c, scr, cx, cy, sc, t, **kw):
    z, dx, dy = zoom_at(t)
    ox, oy = (dx / 1080 - 0.5) * R.SW, (dy / 2280 - 0.5) * R.SH         # keep the tapped point where it was, pulled toward centre
    px, py = cx + ox * sc, cy + oy * sc
    sc2 = sc * z
    nx, ny = px - ox * sc2, py - oy * sc2
    pull = (z - 1) / 0.32
    nx = lerp(nx, nx + (540 - px) * 0.5, pull); ny = lerp(ny, ny + (PH_Y - py) * 0.5, pull)
    ny = max(ny, 420 + R.SH * sc2 / 2) if z > 1.001 else ny                # never over the step pill
    draw_phone(c, scr, nx, ny, sc2, **kw)

def phone_xy(dx, dy, cx=540, cy=PH_Y, scale=PH_S):
    return cx + (dx / 1080 - 0.5) * R.SW * scale, cy + (dy / 2280 - 0.5) * R.SH * scale

# ----------------------------------------------------------------------------------------------- scenes
S1_CUTS = [  # (start, photo, z0, z1, ox, oy)
    (0.0, "present_1", 1.0, 1.12, 0.0, 0.0), (0.55, "s1/flowers_2", 1.04, 1.16, 0.2, 0.0), (1.05, "party_1", 1.0, 1.12, 0.0, -0.1),
    (1.55, "s1/cake_1", 1.02, 1.14, 0.0, 0.1), (2.05, "s1/scroll_1", 1.0, 1.14, 0.1, -0.2), (2.6, "think_1", 1.04, 1.2, 0.0, -0.35)]

def s1(t):
    i = max(k for k, cu in enumerate(S1_CUTS) if t >= cu[0])
    a, name, z0, z1, ox, oy = S1_CUTS[i]
    b = S1_CUTS[i + 1][0] if i + 1 < len(S1_CUTS) else 4.1
    k = clamp((t - a) / (b - a))
    img = grade(photo(name, lerp(z0, z1, ease_io(k) if i == 5 else k), ox, oy), 0.9 if i < 5 else 0.82, 1.0)
    if i > 0 and t - a < 0.07: img = img + 0.14                         # tiny flash on each cut
    img = img * R.vignette() ** 1.4
    return img

def s2(c, t):
    """Memories (photo prints) fly in, snap into a vertical montage, and it becomes the real finished gift."""
    sh = p(t, 4.0, 8.0, lambda x: x)
    bgz = 1.05 + 0.08 * sh
    bh, bw = A.party_bg.shape[:2]; cw, ch = bw / bgz, bh / bgz; x0, y0 = (bw - cw) / 2, (bh - ch) / 2
    bg = cv2.resize(A.party_bg[int(y0):int(y0 + ch), int(x0):int(x0 + cw)], (W, H))
    kin = p(t, 3.85, 4.2)
    c[:] = c * (1 - kin) + grade(bg, 0.42, 0.9) * kin
    over(c, glow_sprite(1300, (192, 76, 240), 0.5 * kin), 540 - 650, 960 - 650)
    CX, CY, CW, CH = 540, 960, 560, 996
    snap = p(t, 5.55, 6.15, SLIDE)
    for i, pol in enumerate(A.polaroids):
        t0 = 4.1 + i * 0.12; k = p(t, t0, t0 + 0.55, SLIDE)
        if k <= 0 or t >= 6.35: continue
        ang = i * 2.399; sx, sy = 540 + 1300 * math.cos(ang), 960 + 1500 * math.sin(ang)
        px, py = 540 + [-250, 230, -200, 260, -270, 210, -60, 70][i], 960 + [-330, -300, -40, -10, 290, 300, -170, 170][i]
        rz = [-12, 9, 7, -8, 10, -6, 4, -3][i]
        cxx, cyy = (i % 2 - 0.5) * CW / 2 + CX, (i // 2 - 1.5) * CH / 4 + CY     # montage cell
        x, y = lerp(lerp(sx, px, k), cxx, snap), lerp(lerp(sy, py, k), cyy, snap)
        sc = lerp(lerp(0.5, 1.0, k), (CW / 2) / 300 * 1.05, snap)
        lay, lx, ly = warp(pol, x, y, sc, 0, lerp(rz * k + (1 - k) * 30, 0, snap))
        over(c, lay, lx, ly, min(1, k * 2) * (1 - p(t, 6.1, 6.35)))
    if t >= 6.05:
        k = p(t, 6.05, 6.35); kv = p(t, 6.45, 6.85); kout = p(t, 7.7, 8.05, ease_in)
        scr = A.montage if kv <= 0 else crossfade(A.montage, seq("gift_scr", max(0, t - 6.45) + 0.2), kv)
        grow = 1 + 0.04 * p(t, 6.4, 7.7, ease_io)
        V.draw_card(c, scr, CX, CY - 40 * kout, CW * grow * (1 - 0.3 * kout), CH * grow * (1 - 0.3 * kout), k * (1 - kout), glow=1.0)
        light_sweep(c, t, 6.5, 7.3, 0.3, angle=-20)
    confetti(c, t, 6.45, 540, 1250, seed=1)
    head(c, t, [[("Make", "w"), ("it", "w"), ("personal.", "grad")]], 4.4, 7.65, size=112)

def s3(c, t):
    T0 = 8.15
    ring = p(t, T0, T0 + 0.6); bars = bars_reveal(t, T0); spark = p(t, T0 + 0.95, T0 + 1.2)
    up = p(t, 9.55, 10.1, SLIDE); kout = p(t, 10.75, 11.05, ease_in)
    size = int(lerp(340, 128, up)); cy = lerp(740, 250, up)
    over(c, logo(size, ring, tuple(bars), spark), int(540 - size / 2 - lerp(0, 120, up)), int(cy - size / 2), 1 - kout)
    wk = p(t, 8.85, 9.2); wsz = int(lerp(150, 84, up)); wm = wordmark(wsz)
    wx = lerp(540 - wm.shape[1] / 2, 540 - 120 + 128 / 2 + 22, up); wy = lerp(985 + (1 - wk) * 14, 250 - wm.shape[0] / 2, up)
    over(c, wm, int(wx), int(wy), wk * (1 - kout))
    light_sweep(c, t, 8.9, 9.6, 0.35, angle=-25)
    if t >= 9.5:                                                          # the phone arrives with a REAL finished birthday video
        rise = p(t, 9.55, 10.15, SLIDE)
        draw_phone(c, screen_at(t), 540, lerp(2300, PH_Y + 40, rise), PH_S, rot_y=lerp(-14, 0, rise), glow=rise)

def s4_s5(c, t):
    rise = 1.0
    split = p(t, 22.2, 22.7, SLIDE)
    kout = p(t, 26.75, 27.15, ease_in)
    cx = lerp(540, 300, split); sc = lerp(PH_S, 0.92, split); cy = PH_Y + 40 * split + 900 * kout
    if 22.2 <= t < 27.2:                                                   # own-song phone
        k2 = p(t, 22.2, 22.75, SLIDE)
        draw_phone(c, screen_at(t, SIDE, SIDE_TAPS), lerp(1400, 780, k2), PH_Y + 40 + 900 * kout, 0.92, rot_y=lerp(-22, -5, k2),
                   opacity=1 - kout, glow=0.5)
    pulse = 0.25 * p(t, 24.2, 24.5) * (1 - p(t, 26.6, 26.9)) * (0.5 + 0.5 * math.sin(t * 2 * math.pi * 2))
    phone_zoomed(c, screen_at(t), cx, cy, sc, t, rot_y=3 * math.sin((t - 11) * 0.35) + 6 * split, opacity=1 - kout, glow=1 + pulse)
    V.draw_pill(c, R.step_pill("01", "Choose a template"), t, 11.1, 15.4, 540, 300)
    V.draw_pill(c, R.step_pill("02", "Add your photos"), t, 15.5, 16.95, 540, 300)
    V.draw_pill(c, R.step_pill("03", "Personalise it"), t, 17.05, 18.85, 540, 300)
    V.draw_pill(c, V.label_pill("Create with AI", "spark"), t, 19.05, 22.05, 540, 300)
    V.draw_pill(c, V.label_pill("Create with AI", "spark"), t, 22.3, 26.75, 300, 330)
    V.draw_pill(c, V.label_pill("Use your own song", "upload"), t, 22.5, 26.75, 780, 330)

def s6(c, t):
    """Photos go into the chosen template, the title animates (the real gift), the music comes in -> the real making screen."""
    CX, CY, CW, CH = 540, 880, 520, 924
    kout = p(t, 29.0, 29.35, ease_in)
    for i in range(8):
        t0 = 27.05 + i * 0.08; k = p(t, t0, t0 + 0.55, SLIDE)
        if k <= 0 or t >= 28.45: continue
        gap = 8 * (1 - p(t, 28.0, 28.35, ease_io))
        tx, ty = CX + (i % 2 - 0.5) * CW / 2, CY + (i // 2 - 1.5) * CH / 4
        sx, sy = 540 + (-1 if i % 2 == 0 else 1) * 900, 1500 + (i // 2) * 120
        x, y = lerp(sx, tx, k), lerp(sy, ty, k) - math.sin(math.pi * k) * 200
        tile = A.cells[i].resize((int(CW / 2 - gap * 2), int(CH / 4 - gap * 2)), Image.BILINEAR)
        lay = V.card(tile, tile.width, tile.height, int(14 * (1 - p(t, 28.0, 28.35)) + 1))
        wl, wx, wy = warp(lay, x, y, lerp(0.5, 1.0, k), 0, (1 - k) * (i % 3 - 1) * 28)
        over(c, wl, wx, wy, min(1, k * 3))
    if t >= 28.3:
        kv = p(t, 28.35, 28.7)
        scr = crossfade(A.montage, seq("gift_scr", max(0, t - 28.35)), kv) if kv < 1 else seq("gift_scr", t - 28.35)
        V.draw_card(c, scr, CX, CY - 120 * kout, CW * (1 - 0.4 * kout), CH * (1 - 0.4 * kout), 1 - kout, glow=0.8)
    waveform(c, t, 540, CY + CH / 2 + 50 - 120 * kout, 480, p(t, 28.5, 28.9) * (1 - kout))
    head(c, t, [[("No", "w"), ("complicated", "grad"), ("editing.", "w")]], 27.15, 28.95, size=92)
    # the real app: use this song -> making -> ready, then the screen opens up into the video
    if 29.0 <= t < 32.1:
        rise = p(t, 29.0, 29.45, SLIDE); grow = p(t, 31.45, 31.95, ease_in)
        draw_phone(c, screen_at(t), 540, lerp(2200, PH_Y, rise), PH_S * (1 + 0.75 * grow), rot_y=lerp(-10, 0, rise),
                   opacity=1 - p(t, 31.6, 31.95), glow=1 - grow)
        head(c, t, [[("Just", "w"), ("a", "w"), ("few", "w"), ("taps.", "gold")]], 29.4, 31.3, size=96)

def s7(c, t):
    """The finished birthday gift, big; then quick glimpses of other real birthday templates."""
    CX, CY, CW = 540, 950, 580; CH = CW * 16 / 9
    k = p(t, 31.55, 32.05, SLIDE)
    f = sum(SLIDE(p(t, s, s + 0.38, lambda x: x)) for s in (37.4, 38.05, 38.7, 39.3))     # one step per glimpse
    kend = p(t, 39.75, 40.0, ease_in)
    items = [("gift", None)] + PREVIEWS
    for ad, i, x, sc, ry, op in sorted([(abs(i - f), i, *_carousel(i - f)) for i in range(len(items))], reverse=True):
        if op <= 0.01: continue
        if i == 0:
            img = seq("gift_big", max(0, t - 31.6) + 0.3)
            w = lerp(R.SW * PH_S * 1.75, CW, k) * sc
        else:
            img = seq3(f"prev/{items[i][0]}", max(0, t - 37.1))
            w = CW * sc
        dim = 1 - 0.45 * min(ad, 1)
        if dim < 0.99: img = img.point(lambda v, dm=dim: int(v * dm))
        push_in = 1 + 0.03 * p(t, 32.0, 37.3, ease_io) if i == 0 else 1
        V.draw_card(c, img, x, lerp(PH_Y, CY, k) if i == 0 else CY, w * push_in, w * 16 / 9 * push_in, op * (1 - kend) * (k if i == 0 else 1),
                    rot_y=ry, glow=1.0 * (1 - min(ad, 1)))
    light_sweep(c, t, 32.0, 32.9, 0.32, angle=-20)
    confetti(c, t, 31.7, 200, 1700, seed=2, life=2.2); confetti(c, t, 31.75, 880, 1700, seed=3, life=2.2)
    head(c, t, [[("Your", "w"), ("personalised", "w")], [("birthday", "grad"), ("gift", "grad"), ("is", "w"), ("ready!", "gold")]],
         33.3, 37.15, y=150, size=84, stagger=0.18)
    if t >= 37.45:
        V.draw_pill(c, R.step_pill("+", "More birthday templates"), t, 37.5, 39.7, 540, 220)

def _carousel(d):
    ad = abs(d); sg = 1 if d > 0 else -1
    x = 540 + sg * (min(ad, 1) * 420 + max(0, ad - 1) * 150)
    sc = 1 - 0.3 * min(ad, 1) - 0.08 * max(0, min(ad - 1, 1))
    return x, sc, -sg * min(ad, 1) * 38, clamp(1 - (ad - 1.6))

def s8(c, t, energy):
    kin = p(t, 39.95, 40.2); z = 1 - p(t, 40.5, 40.95, SLIDE); kout = p(t, 41.85, 42.15, ease_in)
    sc = lerp(PH_S, 2.35, z) * (1 - 0.3 * kout); cy = lerp(PH_Y, 1380, z) - 140 * kout
    draw_phone(c, screen_at(t), 540, cy, sc, rot_y=-3 * z, opacity=kin * (1 - kout), glow=1 - z, blur_r=6 * kout)
    if z > 0.01:                                                         # framing: only the video part (the price stays out)
        yy = np.arange(H, dtype=np.float32)[:, None, None]
        m = np.clip((yy - 1300) / 200, 0, 1) * z
        c[:] = c * (1 - m) + R.background(t, energy) * m
    for j, kind in enumerate(("whatsapp", "instagram")):
        k = p(t, 41.55 + j * 0.1, 41.85 + j * 0.1, SLIDE) * (1 - kout)
        if k <= 0: continue
        x0, y0 = phone_xy(653, 1573)
        x, y = lerp(x0, 150 + j * 780, k), lerp(y0, 1150, k)
        ic = V.social_icon(kind); s_ = 0.4 + 0.6 * k
        ic = cv2.resize(ic, (int(ic.shape[1] * s_), int(ic.shape[0] * s_)))
        over(c, glow_sprite(400, (37, 211, 102) if j == 0 else (214, 41, 118), 0.35 * k), int(x - 200), int(y - 200))
        over(c, ic, int(x - ic.shape[1] / 2), int(y - ic.shape[0] / 2), k)
    head(c, t, [[("Preview.", "w"), ("Save.", "w"), ("Share.", "grad")]], 40.1, 41.85, size=96, stagger=0.0)

def s9(c, t):
    T0 = 42.05
    ring = p(t, T0, T0 + 0.5); bars = bars_reveal(t, T0 - 0.15) if t < 44.0 else beat(t, 44.0)
    spark = p(t, T0 + 0.8, T0 + 1.05)
    over(c, logo(260, ring, tuple(bars), spark), 540 - 130, 300)
    wk = p(t, 42.4, 42.75); wm = wordmark(130)
    over(c, wm, 540 - wm.shape[1] // 2, int(600 + (1 - wk) * 14), wk)
    f = font("baloo", 92); words = [("Make", "w", 42.75), ("memories", "grad", 42.95), ("a", "w", 43.12), ("gift.", "gold", 43.3)]
    lays = [rich_line([(w_, st)], f) for w_, st, _ in words]; sp = f.getlength(" ")
    total = sum(l.shape[1] - 8 for l in lays) + sp * (len(lays) - 1); x = 540 - total / 2
    for lay, (_, _, t0) in zip(lays, words):
        k = p(t, t0 - 0.05, t0 + 0.25)
        if k > 0: over(c, lay, int(x), int(790 + (1 - k) * 16), k)
        x += lay.shape[1] - 8 + sp
    k = p(t, 43.5, 43.85)
    if k > 0:
        sub = text_layer("Create your birthday video today.", font("inter600", 44), fill=(201, 195, 218))
        over(c, sub, 540 - sub.shape[1] // 2, int(930 + (1 - k) * 12), k)
    bk = p(t, 43.75, 44.1)
    if bk > 0:
        b = A.badge; bw = 380; bh = int(b.height * bw / b.width)
        over(c, to_premul(b.resize((bw, bh), Image.LANCZOS)), 540 - bw // 2, int(1050 + (1 - bk) * 12), bk)
        tm = text_layer("Google Play and the Google Play logo are trademarks of Google LLC.", font("inter500", 22), fill=(125, 119, 144))
        over(c, tm, 540 - tm.shape[1] // 2, 1070 + bh + 26, bk)
    light_sweep(c, t, 42.2, 43.0, 0.3, angle=-25)
    confetti(c, t, 43.3, 540, 1100, seed=4, life=1.7)

CAPS: list = []

def scene_frame(t: float, caps: bool = True) -> np.ndarray:
    beat_k = math.exp(-(((t - 31.5) * 2) % 1) * 6) if 31.5 <= t < 41.0 else 0.0      # background pulses on the drop's beat
    energy = 1.0 + 0.25 * p(t, 8.0, 8.6) * (1 - p(t, 10.2, 10.8)) + 0.25 * beat_k + 0.3 * p(t, 42.0, 42.6)
    if t < 4.05:
        c = s1(t)
        if t >= 3.85: c = c * (1 - p(t, 3.85, 4.05))                      # dip into S2
    else:
        c = R.background(t, energy)

    if t < 4.05:                                                          # S1 hook (no logo, no app)
        head(c, t, [[("Birthday", "w"), ("gift", "gold"), ("ka", "w")], [("idea", "w"), ("nahi?", "grad")]], 1.15, 3.7, y=1030, size=124, stagger=0.2)
    if 3.85 <= t < 8.1:  s2(c, t)
    if 8.0 <= t < 11.1:  s3(c, t)
    if 11.0 <= t < 27.2: s4_s5(c, t)
    if 27.0 <= t < 32.1: s6(c, t)
    if 31.5 <= t < 40.05: s7(c, t)
    if 39.95 <= t < 42.2: s8(c, t, energy)
    if t >= 42.0:        s9(c, t)
    if caps: R.draw_captions(c, t, CAPS)
    return finish(c, t)

# ----------------------------------------------------------------------------------------------- captions
GROUPS = [  # word groups in order with their highlight style (w = white, grad = brand gradient, gold)
    [("Har", "w"), ("saal", "w"), ("wahi", "w"), ("sawaal...", "w")], [("birthday", "grad"), ("pe", "w"), ("gift", "gold"), ("kya", "w"), ("dein?", "w")],
    [("Is", "w"), ("baar", "w"), ("kuch", "w"), ("aisa", "w"), ("do,", "w")], [("jo", "w"), ("sirf", "w"), ("unke", "grad"), ("liye", "grad"), ("ho.", "w")],
    [("Meet", "w"), ("Geetzy!", "grad")],
    [("Bas", "w"), ("ek", "w"), ("video", "w")], [("template", "grad"), ("chuno,", "w")],
    [("apni", "w"), ("photos", "grad")], [("aur", "w"), ("naam", "gold"), ("add", "w"), ("karo.", "w")],
    [("AI", "grad"), ("se", "w"), ("personalised", "w")], [("birthday", "w"), ("song", "grad"), ("banao,", "w")],
    [("ya", "w"), ("apna", "w"), ("favourite", "gold")], [("gaana", "gold"), ("lagao.", "w")],
    [("Editing", "w"), ("ka", "w"), ("koi", "w")], [("jhanjhat", "grad"), ("nahi.", "grad")], [("Bas", "w"), ("kuch", "w"), ("hi", "w"), ("taps...", "gold")],
    [("Aur", "w"), ("tumhara", "w"), ("personalised", "w")], [("birthday", "grad"), ("video-song", "grad")], [("gift", "w"), ("ready!", "gold")],
    [("Preview", "grad"), ("karo,", "w")], [("aur", "w"), ("share", "grad"), ("kar", "w"), ("do.", "w")],
    [("Geetzy.", "grad"), ("Is", "w"), ("birthday,", "w")], [("gift", "w"), ("them", "w"), ("a", "w"), ("memory.", "gold")],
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
