"""
Geetzy promo v4 - "The gift nobody else is giving" (Hinglish, 45 s, 1080x1920, 30 fps).

Real material only:
  new phone recordings of the app (device/*.mp4: browse -> Birthday Pop Collage, Priya's photos + name, AI song steps,
  the real ElevenLabs song, the real making screen, own-song upload + trim on Favourite Person Birthday),
  the real finished HD gift from promo v2/v3 (promo-v2/assets/gift/priya-hd.mp4, Birthday Pop Collage TPL-BI-1871,
  "Priya", made with promo-v1/assets/photos p1-p8; the v4 HD render got stuck on the server, so the earlier real one is reused),
  the v2 share-screen take (r5_share) and preview take (r4_making), real birthday template previews for the glimpses,
  Unsplash photos (assets/photos/credits.json).
The group chat in S1 is a drawn, unbranded chat (not any real messaging app).
Reuses v2's helpers (phone screens, cards, pills) and through them v1's phone, logo, headline and caption code.

  python render.py --prep                       -> frames/gift_*, frames/prev/* (one time)
  python render.py --stills 1.5,6.2,...         -> frames/still_<t>.png + frames/storyboard.jpg
  python render.py --video out.mp4 [--nocaps]   -> H.264 (no audio)
"""
from __future__ import annotations

import argparse, importlib.util, json, math, os, pathlib, subprocess, sys
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[1]                 # marketing/promo-v4
V2ROOT = ROOT.parent / "promo-v2"
_spec = importlib.util.spec_from_file_location("render_v2", V2ROOT / "script/render.py")
V = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(V)   # v2 (it imports v1 as `render`)
R = V.R
from render import (p, lerp, clamp, ease_out, ease_in, ease_io, SLIDE, over, warp, font, gradient, text_layer,  # noqa: E402  (v1)
                    to_premul, glow_sprite, light_sweep, draw_phone, crossfade, push, logo, bars_reveal, beat, wordmark, rich_line,
                    PINK, MAGENTA, VIOLET, GOLD, BG)

FF = R.FF
W, H, FPS, DUR = 1080, 1920, 30, 45.0
PH_Y, PH_S = 960, 1.2
R.CAPTION_Y = 1500                                                  # above the Reels / Shorts bottom UI
HEAD_Y = 200                                                        # below the top UI
DEV = V.DEV
GIFT = V2ROOT / "assets/gift/priya-hd.mp4"                          # the real HD gift (24 s, Birthday Pop Collage)

# ----------------------------------------------------------------------------------------------- frame sources
TAKES4 = json.load(open(ROOT / "frames/takes/index.json"))
_take_v2 = V.take

@lru_cache(maxsize=96)
def _painted(f: str, boxes: tuple) -> Image.Image:
    """Paint out app text that states a time ("about 30 seconds", "About 1 min left"): the promo makes no speed claims."""
    a = np.asarray(V._jpg(f)).copy()
    for x0, y0, x1, y1 in boxes:
        m = np.zeros(a.shape[:2], np.uint8); m[y0:y1, x0:x1] = 255
        a = cv2.inpaint(a, m, 6, cv2.INPAINT_TELEA)
        pad = 10
        a[y0:y1, x0:x1] = cv2.GaussianBlur(a[y0 - pad:y1 + pad, x0 - pad:x1 + pad], (0, 0), 6)[pad:-pad, pad:-pad]
    return Image.fromarray(a)

PAINT = {  # take: [(src t0, src t1, boxes in working px)]
    "c2_make": [(15.3, 24.45, ((574, 358, 664, 392), (150, 392, 304, 426)))],
    "d_making": [(14.7, 46.0, ((200, 700, 560, 744),))],
}

def take(name: str, t_src: float) -> Image.Image:
    if name in TAKES4:
        info = TAKES4[name]; i = max(0, min(info["frames"] - 1, int(round(t_src * 30))))
        f = str(ROOT / f"frames/takes/{name}/{i:05d}.jpg")
        for a, b, boxes in PAINT.get(name, []):
            if a <= t_src <= b: return _painted(f, boxes)
        return V._jpg(f)
    return _take_v2(name, t_src)
V.take = take                                                       # v2's screen_at / _seg_img now read the v4 takes

PREVIEWS = [("TPL-BI-4446", 3.8), ("TPL-BI-9584", 5.6), ("TPL-BI-1871", 0.6), ("TPL-BI-3450", 0.2)]   # other real birthday templates

def prep():
    jobs = [("gift_scr", GIFT, 0, 15, f"scale=-2:{V.SCR_H}:flags=lanczos,crop={V.SCR_W}:{V.SCR_H}"),
            ("gift_big", GIFT, 0, 15, "scale=720:1280:flags=lanczos")]
    for pid, a in PREVIEWS:
        jobs.append((f"prev/{pid}", V2ROOT / f"assets/previews/{pid}.mp4", a, 3.5, "scale=540:960:flags=lanczos"))
    for name, src, a, n, vf in jobs:
        d = ROOT / "frames" / name; d.mkdir(parents=True, exist_ok=True)
        if any(d.iterdir()): continue
        subprocess.run([FF, "-v", "error", "-ss", str(a), "-t", str(n), "-i", str(src), "-vf", f"fps=30,{vf}", "-q:v", "2",
                        "-start_number", "0", str(d / "%05d.jpg")], check=True)
        print("prep", name)

_N: dict = {}
def seq(folder: str, t_src: float) -> Image.Image:
    d = ROOT / "frames" / folder
    if folder not in _N: _N[folder] = len(list(d.glob("*.jpg")))
    return V._jpg(str(d / f"{max(0, min(_N[folder] - 1, int(t_src * 30))):05d}.jpg"))

# ----------------------------------------------------------------------------------------------- assets
S1_NAMES = ["confused_5", "confused_3", "boxes_2", "flowers_0", "watch_0", "bags_3", "bday_3"]

class Assets(V.Assets):
    def __init__(self):
        super().__init__()
        self.ph = {}
        for n in S1_NAMES:
            im = Image.open(ROOT / f"assets/photos/{n}.jpg").convert("RGB")
            bw, bh = int(W * 1.25), int(H * 1.25); s = max(bw / im.width, bh / im.height)
            im = im.resize((int(im.width * s + 1), int(im.height * s + 1)), Image.LANCZOS)
            l, tp = (im.width - bw) // 2, (im.height - bh) // 2
            self.ph[n] = np.asarray(im.crop((l, tp, l + bw, tp + bh)), np.float32) / 255
        bg = Image.fromarray((self.ph["bday_3"] * 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
        bg = cv2.GaussianBlur(np.asarray(bg, np.float32) / 255, (0, 0), 7)
        self.party_bg = cv2.resize(bg, (int(W * 1.25), int(H * 1.25)), interpolation=cv2.INTER_LINEAR)
        self.polaroids = [self._polaroid(ph) for ph in self.photos]   # the gift's own 8 photos (v2 Assets: promo-v1 p1-p8)
        self.pmontage = self.montage
        self.det_full = take("b_details", 0.3)                       # Priya's 8 photos in the details mosaic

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
CONF = {s: _confetti_set(s) for s in (1, 2, 3, 4, 5)}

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

def waveform(c, t, cx, cy, width, k, bpm=125.0, n=34):
    """Music bars that move with the beat (graphic)."""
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

def party_lights(c, t, k):
    """Pink / purple / gold stage lights drifting (S2, S7)."""
    if k <= 0: return
    for i, (col, sz, ph) in enumerate(((PINK, 900, 0.0), (VIOLET, 1000, 2.1), (GOLD, 700, 4.2), (MAGENTA, 800, 1.3))):
        x = 540 + 420 * math.sin(t * 0.9 + ph); y = 960 + 620 * math.cos(t * 0.7 + ph * 1.3)
        over(c, glow_sprite(sz, col, 0.32 * k), int(x - sz / 2), int(y - sz / 2))

# ----------------------------------------------------------------------------------------------- S1 group chat (drawn, unbranded)
CHAT = [  # (time it appears, sender, colour, text)
    (0.25, "Rohan", (255, 140, 180), "Gift kya le rahe ho?"),
    (0.8, "Sneha", (150, 190, 255), "Maine toh decide kar liya!"),
    (1.35, "Kabir", (255, 200, 87), "Bhai, tu kya de raha hai?"),
]

@lru_cache(None)
def chat_base() -> Image.Image:
    w, h = V.SCR_W, V.SCR_H; u = DEV
    im = Image.new("RGB", (w, h), (14, 13, 22)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, int(250 * u)), fill=(24, 22, 36))
    d.text((int(50 * u), int(30 * u)), "9:41", font=font("inter600", int(40 * u)), fill=(235, 235, 245))
    d.line((int(50 * u), int(160 * u), int(78 * u), int(132 * u)), fill=(230, 230, 240), width=int(7 * u))   # back arrow
    d.line((int(50 * u), int(160 * u), int(78 * u), int(188 * u)), fill=(230, 230, 240), width=int(7 * u))
    av = Image.fromarray((gradient(int(110 * u), int(110 * u)) * 255).astype(np.uint8)).convert("RGBA")
    m = Image.new("L", av.size, 0); ImageDraw.Draw(m).ellipse((0, 0, av.width - 1, av.height - 1), fill=255); av.putalpha(m)
    im.paste(av, (int(110 * u), int(105 * u)), av)
    fi = font("inter800", int(40 * u)); d.text((int(165 * u) - fi.getlength("PB") / 2, int(132 * u)), "PB", font=fi, fill=(255, 255, 255))
    d.text((int(250 * u), int(112 * u)), "Priya's Birthday Squad", font=font("inter700", int(46 * u)), fill=(245, 245, 250))
    d.text((int(250 * u), int(172 * u)), "Rohan, Sneha, Kabir, You", font=font("inter500", int(34 * u)), fill=(150, 146, 170))
    d.rounded_rectangle((int(40 * u), int(2110 * u), int(1040 * u), int(2220 * u)), int(55 * u), fill=(30, 28, 44))
    d.text((int(90 * u), int(2140 * u)), "Message", font=font("inter500", int(40 * u)), fill=(120, 116, 140))
    d.rounded_rectangle((int(420 * u), int(320 * u), int(660 * u), int(380 * u)), int(30 * u), fill=(30, 28, 44))
    fd = font("inter600", int(30 * u)); d.text((int(540 * u) - fd.getlength("Today") / 2, int(332 * u)), "Today", font=fd, fill=(150, 146, 170))
    return im

@lru_cache(None)
def bubble(sender: str, col: tuple, text: str) -> Image.Image:
    u = DEV; fs, ft = font("inter700", int(40 * u)), font("inter500", int(58 * u))
    tw = max(fs.getlength(sender), ft.getlength(text)) + int(90 * u); th = int(185 * u)
    im = Image.new("RGBA", (int(tw), th), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, tw - 1, th - 1), int(40 * u), fill=(34, 32, 50, 255))
    d.text((int(45 * u), int(24 * u)), sender, font=fs, fill=col + (255,))
    d.text((int(45 * u), int(78 * u)), text, font=ft, fill=(240, 240, 248, 255))
    return im

def chat_screen(t: float) -> Image.Image:
    im = chat_base().copy(); u = DEV; y = int(430 * u)
    for t0, who, col, text in CHAT:
        k = p(t, t0, t0 + 0.28, SLIDE)
        if k <= 0: break
        b = bubble(who, col, text); s = 0.85 + 0.15 * k
        bb = b.resize((max(1, int(b.width * s)), max(1, int(b.height * s))), Image.BILINEAR)
        a = np.asarray(bb).copy(); a[..., 3] = (a[..., 3] * k).astype(np.uint8); bb = Image.fromarray(a)
        im.paste(bb, (int(40 * u), int(y + (1 - k) * 30 * u)), bb)
        y += b.height + int(34 * u)
    k = p(t, 1.65, 1.8)                                                 # "You" start typing ... then stop
    if k > 0 and t < 1.95:
        d = ImageDraw.Draw(im)
        for i in range(3):
            v = 0.5 + 0.5 * math.sin(t * 12 - i * 0.9)
            r = int(11 * u); cx = int((960 - i * 40) * u); cy = int(2040 * u)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(int(120 + 110 * v),) * 3)
    return im

S1_CUTS = [  # (start, photo, z0, z1, ox, oy)
    (1.95, "confused_5", 1.05, 1.2, 0.0, -0.2), (2.45, "boxes_2", 1.0, 1.12, 0.0, 0.0), (2.75, "flowers_0", 1.04, 1.16, 0.0, 0.0),
    (3.05, "watch_0", 1.0, 1.14, 0.0, 0.1), (3.35, "bags_3", 1.02, 1.14, 0.0, -0.1), (3.65, "confused_3", 1.05, 1.28, 0.0, -0.3)]
FREEZE = 4.88                                                           # the record-scratch stop

def s1(t):
    tt = min(t, FREEZE)
    if tt < 1.95:                                                       # the chat on a phone over a blurred party
        bh, bw = A.party_bg.shape[:2]; z = 1.05 + 0.04 * tt; cw, ch = bw / z, bh / z; x0, y0 = (bw - cw) / 2, (bh - ch) / 2
        c = grade(cv2.resize(A.party_bg[int(y0):int(y0 + ch), int(x0):int(x0 + cw)], (W, H)), 0.4, 0.8)
        rise = p(tt, 0.0, 0.35, SLIDE)
        draw_phone(c, chat_screen(tt), 540, lerp(1250, 1000, rise), 1.85 + 0.08 * tt, rot_y=lerp(-12, -4, rise), rot_z=-2, glow=0.8)
        return c
    i = max(k for k, cu in enumerate(S1_CUTS) if tt >= cu[0])
    a, name, z0, z1, ox, oy = S1_CUTS[i]
    b = S1_CUTS[i + 1][0] if i + 1 < len(S1_CUTS) else FREEZE
    k = clamp((tt - a) / (b - a))
    img = grade(photo(name, lerp(z0, z1, ease_io(k) if i == 5 else k), ox, oy), 0.9, 1.0)
    if tt - a < 0.07: img = img + 0.14                                  # tiny flash on each cut
    if i == 5 and tt > 4.15:                                            # comic frustration: a quick shake
        sh = 14 * math.sin(tt * 70) * (1 - p(tt, 4.15, 4.6))
        img = np.roll(img, int(sh), axis=1)
    if t > FREEZE:                                                      # freeze frame: colour drains, slight punch-in
        k2 = p(t, FREEZE, FREEZE + 0.12); g = img.mean(-1, keepdims=True)
        img = img * (1 - 0.85 * k2) + g * 0.85 * k2
        z = 1 + 0.04 * p(t, FREEZE, FREEZE + 0.15, SLIDE)
        img = cv2.resize(img[int(H * (1 - 1 / z) / 2):int(H * (1 + 1 / z) / 2), int(W * (1 - 1 / z) / 2):int(W * (1 + 1 / z) / 2)], (W, H))
    return img * R.vignette() ** 1.4

def question_marks(c, t):
    """Little '?' marks pop around the head (drawn text, not emoji)."""
    for j, (t0, x, y, rot) in enumerate(((4.05, 290, 720, -14), (4.2, 820, 640, 12), (4.35, 850, 900, -4))):
        k = p(t, t0, t0 + 0.22, SLIDE) * (1 - p(t, FREEZE + 0.35, FREEZE + 0.5))
        if k <= 0: continue
        lay = rich_line([("?", "gold" if j == 1 else "w")], font("baloo", 150), shadow=0.5)
        wl, wx, wy = warp(lay, x, y + (1 - k) * 30, 0.5 + 0.5 * k, 0, rot)
        over(c, wl, wx, wy, k)

# ----------------------------------------------------------------------------------------------- S2 the twist
def s2(c, t):
    """Ruko! A colourful photo pops in, more personal photos join, they snap into a montage = the real birthday video."""
    kin = p(t, 5.3, 5.75)
    bh, bw = A.party_bg.shape[:2]; z = 1.05 + 0.06 * p(t, 5.0, 9.0, lambda x: x)
    cw, ch = bw / z, bh / z; x0, y0 = (bw - cw) / 2, (bh - ch) / 2
    bg = cv2.resize(A.party_bg[int(y0):int(y0 + ch), int(x0):int(x0 + cw)], (W, H))
    c[:] = c * (1 - kin) + grade(bg, 0.36, 0.9) * kin
    party_lights(c, t, kin)
    CX, CY, CW, CH = 540, 960, 560, 996
    snap = p(t, 6.55, 7.1, SLIDE)
    order = [6, 0, 1, 2, 3, 4, 5, 7]                                   # photo 7 (blowing the candles) comes first, big
    for j, i in enumerate(order):
        t0 = 5.32 if j == 0 else 5.75 + (j - 1) * 0.1
        k = p(t, t0, t0 + 0.5, SLIDE)
        if k <= 0 or t >= 7.35: continue
        if j == 0:
            sx, sy, px, py, rz, s0, s1_ = 540, 1000, 540, 930, -4, 0.3, 1.55
        else:
            ang = j * 2.399; sx, sy = 540 + 1300 * math.cos(ang), 960 + 1500 * math.sin(ang)
            px, py = 540 + [0, -260, 250, -220, 270, -270, 230, 0][j], 960 + [0, -360, -320, 330, 300, -20, 20, 420][j]
            rz, s0, s1_ = [0, -12, 9, 8, -9, 10, -6, 4][j], 0.5, 0.9
        shrink = p(t, 5.75, 6.2, SLIDE) if j == 0 else 0
        cxx, cyy = (i % 2 - 0.5) * CW / 2 + CX, (i // 2 - 1.5) * CH / 4 + CY
        x, y = lerp(lerp(sx, px, k), cxx, snap), lerp(lerp(sy, py, k), cyy, snap)
        sc = lerp(lerp(s0, lerp(s1_, 0.95, shrink), k), (CW / 2) / 300 * 1.05, snap)
        lay, lx, ly = warp(A.polaroids[i], x, y, sc, 0, lerp(rz * k + (1 - k) * 25, 0, snap))
        if j == 0 and k > 0: over(c, glow_sprite(900, GOLD, 0.45 * k * (1 - snap)), int(x - 450), int(y - 450))
        over(c, lay, lx, ly, min(1, k * 2) * (1 - p(t, 7.05, 7.35)))
    if t >= 7.0:
        k = p(t, 7.0, 7.3); kv = p(t, 7.35, 7.75); kout = p(t, 8.75, 9.05, ease_in)
        scr = A.pmontage if kv <= 0 else crossfade(A.pmontage, seq("gift_scr", max(0, t - 7.35) + 0.4), kv)
        grow = 1 + 0.04 * p(t, 7.3, 8.75, ease_io)
        V.draw_card(c, scr, CX, CY - 40 * kout, CW * grow * (1 - 0.3 * kout), CH * grow * (1 - 0.3 * kout), k * (1 - kout), glow=1.0)
        light_sweep(c, t, 7.4, 8.2, 0.3, angle=-20)
    confetti(c, t, 7.35, 540, 1300, seed=1)
    head(c, t, [[("Not", "w"), ("just", "w"), ("a", "w"), ("gift.", "w")]], 5.6, 6.95, size=104)
    head(c, t, [[("Something", "grad")], [("personal!", "gold")]], 7.05, 8.75, y=120, size=104, stagger=0.16)

# ----------------------------------------------------------------------------------------------- S3 meet Geetzy
def s3(c, t):
    T0 = 9.05
    ring = p(t, T0, T0 + 0.6); bars = bars_reveal(t, T0); spark = p(t, T0 + 0.95, T0 + 1.2)
    up = p(t, 10.45, 10.95, SLIDE); kout = p(t, 11.75, 12.05, ease_in)
    size = int(lerp(330, 128, up)); cy = lerp(800, 250, up)
    over(c, logo(size, ring, tuple(bars), spark), int(540 - size / 2 - lerp(0, 120, up)), int(cy - size / 2), 1 - kout)
    wk = p(t, 9.75, 10.1); wsz = int(lerp(150, 84, up)); wm = wordmark(wsz)
    wx = lerp(540 - wm.shape[1] / 2, 540 - 120 + 128 / 2 + 22, up); wy = lerp(1035 + (1 - wk) * 14, 250 - wm.shape[0] / 2, up)
    over(c, wm, int(wx), int(wy), wk * (1 - kout))
    head(c, t, [[("Meet", "w"), ("Geetzy", "grad")]], 9.2, 9.95, y=420, size=110)
    light_sweep(c, t, 9.8, 10.5, 0.35, angle=-25)
    if t >= 10.4:                                                         # the phone rises with the REAL finished video
        rise = p(t, 10.45, 11.05, SLIDE)
        draw_phone(c, screen_at(t), 540, lerp(2300, PH_Y + 40, rise), PH_S, rot_y=lerp(-14, 0, rise), glow=rise)

# ----------------------------------------------------------------------------------------------- phone timeline
# (t0, t1, take, src_t0, speed, transition_in)   transition: cut | fade | push
MAIN = [
    (10.45, 12.0, "gift", 0.6, 1.0, "cut"),                    # S3: the finished gift plays on the phone
    (12.0, 12.55, "a_browse", 0.85, 1.0, "fade"),              # Home: tap Birthday
    (12.55, 13.2, "a_browse", 3.45, 1.0, "push"),              # Birthday templates
    (13.2, 13.85, "a_browse", 5.85, 1.3, "fade"),              # scroll
    (13.85, 14.4, "a_browse", 7.1, 1.0, "fade"),               # long-press: the card plays its preview
    (14.4, 15.3, "a_browse", 14.55, 1.0, "push"),              # Birthday Pop Collage
    (15.3, 16.45, "pop", 0, 0, "push"),                        # photos pop into the mosaic
    (16.45, 17.25, "b_details", 2.3, 1.0, "fade"),             # tap a photo -> cover
    (17.25, 18.85, "b_details", 12.5, 3.6, "fade"),            # type "Priya"
    (18.85, 19.9, "b_details", 23.4, 1.0, "fade"),             # fun-fact chip
    (19.9, 20.75, "c_song", 5.1, 1.0, "fade"),                 # AI song: who is Priya -> Friend
    (20.75, 21.45, "c_song", 24.9, 1.0, "fade"),               # music style -> Bollywood pop
    (21.45, 22.2, "c2_make", 14.9, 1.0, "fade"),               # Make my song
    (22.2, 23.0, "c2_make", 17.0, 1.0, "fade"),                # writing + singing (time text painted out)
    (23.0, 25.3, "c2_make", 24.5, 1.0, "fade"),                # song ready: made from your choices
    (25.3, 28.0, "d_making", 0.9, 1.0, "fade"),                # play it (waveform moves)
    (29.55, 30.35, "d_making", 10.2, 1.0, "cut"),              # Use this song
    (30.35, 30.95, "d_making", 11.4, 1.0, "fade"),             # uploading photos
    (30.95, 32.0, "d_making", 15.4, 28.0, "fade"),             # making the video (time-lapse, time text painted out)
    (32.0, 33.15, "d_making", 44.75, 1.0, "fade"),             # 100%  (ends before the notification + price)
]
SIDE = [  # own song on a "Template song" template (Favourite Person Birthday): My song -> pick a file -> trim
    (23.75, 24.9, "f1_mysong", 2.3, 1.0, "cut"),
    (24.9, 25.7, "f2_trim", 0.6, 1.0, "fade"),                 # Our Party Song.mp3 selected (picker not shown)
    (25.7, 26.45, "f2_trim", 5.8, 1.0, "fade"),                # I own this song
    (26.45, 27.55, "f3_chorus", 0.9, 1.0, "push"),             # trim to the video length, auto-pick chorus
]
TAPS = [(12.35, 165, 740), (13.85, 291, 1750), (16.65, 654, 870), (19.35, 273, 2000), (20.4, 205, 1365), (21.3, 284, 1660),
        (21.95, 540, 2110), (25.6, 160, 577), (29.95, 540, 2110)]
SIDE_TAPS = [(24.72, 775, 361), (26.03, 120, 1987), (26.75, 540, 1731)]
ZOOMS = [(17.25, 18.85, 540, 1290, 0.3)]

V_seg = V._seg_img
def _seg_img(seg, t):
    if seg[2] == "gift": return seq("gift_scr", seg[3] + (t - seg[0]))
    if seg[2] == "pop": return details_pop(t, seg[0])
    return V_seg(seg, t)
V._seg_img = _seg_img

TILES = [(99, 756, 531, 1248), (555, 756, 756, 990), (780, 756, 984, 990), (555, 1014, 756, 1248), (780, 1014, 984, 1248),
         (99, 1275, 300, 1506), (327, 1275, 531, 1506), (555, 1275, 756, 1506)]          # device px of the 8 photo tiles

@lru_cache(None)
def det_empty() -> Image.Image:
    base = A.det_full; a = np.asarray(base)
    empty = a[int(1300 * DEV):int(1480 * DEV), int(800 * DEV):int(960 * DEV)].reshape(-1, 3).mean(0)
    e = base.copy(); d = ImageDraw.Draw(e)
    for x0, y0, x1, y1 in TILES:
        d.rounded_rectangle([v * DEV for v in (x0 - 3, y0 - 3, x1 + 3, y1 + 3)], 30 * DEV, fill=tuple(int(v) for v in empty))
    return e

def details_pop(t, t0):
    img = det_empty().copy().convert("RGBA"); full = A.det_full
    for i, (x0, y0, x1, y1) in enumerate(TILES):
        k = p(t, t0 + 0.12 + i * 0.09, t0 + 0.4 + i * 0.09, SLIDE)
        if k <= 0: continue
        box = [int(v * DEV) for v in (x0, y0, x1, y1)]
        tile = full.crop(box).convert("RGBA")
        m = Image.fromarray((V._round_mask(tile.width, tile.height, int(30 * DEV))[..., 0] * 255 * k).astype(np.uint8)); tile.putalpha(m)
        sc = 0.6 + 0.4 * k; tw, th = max(1, int(tile.width * sc)), max(1, int(tile.height * sc))
        tile = tile.resize((tw, th), Image.BILINEAR)
        img.alpha_composite(tile, ((box[0] + box[2] - tw) // 2, (box[1] + box[3] - th) // 2))
    return img.convert("RGB")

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
SPLIT = (23.75, 27.55)                                                  # AI song | own song side by side

def s4_s5(c, t):
    a, b = SPLIT
    split = p(t, a, a + 0.5, SLIDE) * (1 - p(t, b - 0.45, b, SLIDE))
    kout = p(t, 27.6, 28.0, ease_in)
    cx = lerp(540, 300, split); sc = lerp(PH_S, 0.92, split); cy = PH_Y + 40 * split + 900 * kout
    if a <= t < b and SIDE:
        k2 = p(t, a, a + 0.55, SLIDE) * (1 - p(t, b - 0.45, b, ease_in))
        draw_phone(c, screen_at(t, SIDE, SIDE_TAPS), lerp(1400, 780, k2), PH_Y + 40, 0.92, rot_y=lerp(-22, -5, k2), opacity=k2, glow=0.5)
    phone_zoomed(c, screen_at(t), cx, cy, sc, t, rot_y=3 * math.sin((t - 12) * 0.35) + 6 * split, opacity=1 - kout, glow=1.0)
    V.draw_pill(c, R.step_pill("01", "Choose your template"), t, 12.1, 15.25, 540, 300)
    V.draw_pill(c, R.step_pill("02", "Add your memories"), t, 15.35, 17.15, 540, 300)
    V.draw_pill(c, R.step_pill("03", "Personalise it"), t, 17.25, 19.85, 540, 300)
    V.draw_pill(c, V.label_pill("AI Song — Made for them", "spark"), t, 20.05, a - 0.1, 540, 300)
    V.draw_pill(c, V.label_pill("AI Song", "spark"), t, a + 0.1, b - 0.35, 300, 330)
    V.draw_pill(c, V.label_pill("Your Song", "upload"), t, a + 0.3, b - 0.35, 780, 330)
    if a + 0.5 <= t < b:
        k = p(t, a + 0.5, a + 0.85) * (1 - p(t, b - 0.4, b - 0.15))
        lay = text_layer("Your Song — Your Memories", font("inter700", 40), fill=(255, 214, 120))
        over(c, lay, 540 - lay.shape[1] // 2, 1690, k)

# ----------------------------------------------------------------------------------------------- S6 no editing hassle
def s6(c, t):
    """Your photos + the name + the song fly into one card, and it becomes the finished video; then the real making screen."""
    CX, CY, CW = 540, 860, 440; CH = CW * 16 / 9
    kin = p(t, 27.85, 28.25, SLIDE); kout = p(t, 29.55, 29.85, ease_in)
    if kin > 0 and kout < 1:
        conv = p(t, 28.5, 28.92, ease_in)                                  # inputs fly into the card
        if conv < 1:
            for j, (i, x, y, rz) in enumerate(((0, 230, 840, -11), (6, 330, 770, 4), (3, 430, 820, 13))):
                k = p(t, 27.85 + j * 0.08, 28.25 + j * 0.08, SLIDE)
                if k <= 0: continue
                lay, lx, ly = warp(A.polaroids[i], lerp(lerp(-200, x, k), CX, conv), lerp(y, CY, conv), 0.9 * (1 - 0.8 * conv), 0, rz * (1 - conv))
                over(c, lay, lx, ly, min(1, k * 1.5) * (1 - p(t, 28.8, 28.92)))
            k = p(t, 28.05, 28.4, SLIDE)
            if k > 0:
                lay = V.label_pill("Priya", "spark")
                lay, lx, ly = warp(lay, lerp(lerp(1300, 800, k), CX, conv), lerp(640, CY, conv), 1.7 * (1 - 0.75 * conv), 0, 0)
                over(c, lay, lx, ly, k * (1 - p(t, 28.8, 28.92)))
            k = p(t, 28.15, 28.45, SLIDE)
            waveform(c, t, lerp(700, CX, conv), lerp(lerp(1400, 1150, k), CY, conv), 560 * (1 - 0.7 * conv), k * (1 - p(t, 28.8, 28.92)))
        kc = p(t, 28.78, 29.1, SLIDE)
        if kc > 0:
            over(c, glow_sprite(1000, GOLD, 0.5 * (1 - p(t, 29.0, 29.5))), CX - 500, int(CY - 500))
            img = seq("gift_big", 0.4 + max(0, t - 28.78))
            sc = lerp(0.35, 1.0, kc) * (1 - 0.3 * kout)
            V.draw_card(c, img, CX, CY - 80 * kout, CW * sc, CH * sc, kc * (1 - kout), glow=0.9)
            V.draw_pill(c, V.label_pill("Priya's video", "spark"), t, 29.0, 29.45, 540, CY + CH / 2 + 30)
        light_sweep(c, t, 28.85, 29.4, 0.3, angle=-20)
    head(c, t, [[("NO", "w"), ("EDITING", "grad")], [("HASSLE", "w")]], 28.0, 30.35, y=90, size=104, stagger=0.12)
    if 29.55 <= t < 33.15:                                              # the real app: use this song -> making -> ready
        rise = p(t, 29.55, 30.0, SLIDE); grow = p(t, 32.45, 33.0, ease_in)
        draw_phone(c, screen_at(t), 540, lerp(2200, PH_Y + 60, rise), PH_S * (1 + 0.75 * grow), rot_y=lerp(-10, 0, rise),
                   opacity=1 - p(t, 32.7, 33.0), glow=1 - grow)
        head(c, t, [[("JUST", "w"), ("A", "w"), ("FEW", "w")], [("CLICKS", "gold")]], 30.45, 32.4, y=90, size=104, stagger=0.12)

# ----------------------------------------------------------------------------------------------- S7 the big reveal
HERO_T0 = 0.3                                                           # gift time shown at 33.0 s
SONG_AT, SONG_SRC = 37.05, 2.1                                          # = audio_master: the gift's own song plays from here

def hero_t(t):
    """Gift time for the hero card: a little slower until SONG_AT, then real time, so picture and song stay in sync."""
    if t < SONG_AT: return HERO_T0 + max(0.0, t - 33.0) * (SONG_SRC - HERO_T0) / (SONG_AT - 33.0)
    return SONG_SRC + (t - SONG_AT)

def s7(c, t):
    CX, CY, CW = 540, 960, 600; CH = CW * 16 / 9
    k = p(t, 32.6, 33.1, SLIDE)
    f = sum(SLIDE(p(t, s, s + 0.36, lambda x: x)) for s in (38.3, 38.75, 39.2, 39.6))
    kend = p(t, 39.8, 40.05, ease_in)
    party_lights(c, t, k * (1 - kend) * 0.8)
    items = [("gift", None)] + PREVIEWS
    for ad, i, x, sc, ry, op in sorted([(abs(i - f), i, *_carousel(i - f)) for i in range(len(items))], reverse=True):
        if op <= 0.01: continue
        if i == 0:
            img = seq("gift_big", hero_t(t))
            w = lerp(R.SW * PH_S * 1.75, CW, k) * sc
        else:
            img = seq(f"prev/{items[i][0]}", max(0, t - 38.0)); w = CW * sc
        dim = 1 - 0.45 * min(ad, 1)
        if dim < 0.99: img = img.point(lambda v, dm=dim: int(v * dm))
        push_in = 1 + 0.03 * p(t, 33.0, 38.3, ease_io) if i == 0 else 1
        V.draw_card(c, img, x, CY, w * push_in, w * 16 / 9 * push_in, op * (1 - kend) * (k if i == 0 else 1), rot_y=ry, glow=1.0 * (1 - min(ad, 1)))
    light_sweep(c, t, 33.1, 33.9, 0.32, angle=-20)
    confetti(c, t, 32.9, 200, 1750, seed=2, life=2.2); confetti(c, t, 32.95, 880, 1750, seed=3, life=2.2)
    head(c, t, [[("Your", "w"), ("Birthday", "grad"), ("Gift", "grad")], [("Is", "w"), ("Ready!", "gold")]], 33.3, 36.55, y=60, size=92, stagger=0.16)
    if t >= 38.3:
        V.draw_pill(c, R.step_pill("+", "More birthday templates"), t, 38.35, 39.75, 540, 120)

def _carousel(d):
    ad = abs(d); sg = 1 if d > 0 else -1
    x = 540 + sg * (min(ad, 1) * 420 + max(0, ad - 1) * 150)
    sc = 1 - 0.3 * min(ad, 1) - 0.08 * max(0, min(ad - 1, 1))
    return x, sc, -sg * min(ad, 1) * 38, clamp(1 - (ad - 1.6))

# ----------------------------------------------------------------------------------------------- S8 share
SHARE_SEGS = [
    (39.95, 40.6, "r4_making", 47.6, 1.0, "cut"),              # v2 take: the preview of this gift playing (price kept out of frame)
    (40.6, 42.2, "r5_share", 36.6, 1.0, "fade"),               # v2 take: gift ready -> Save / More
]
SHARE_TAPS = [(41.15, 420, 1573), (41.5, 653, 1573)]

def s8(c, t, energy):
    kin = p(t, 39.95, 40.2); z = 1 - p(t, 40.5, 40.95, SLIDE); kout = p(t, 41.85, 42.15, ease_in)
    sc = lerp(PH_S, 2.35, z) * (1 - 0.3 * kout); cy = lerp(PH_Y, 1380, z) - 140 * kout
    draw_phone(c, screen_at(t, SHARE_SEGS, SHARE_TAPS), 540, cy, sc, rot_y=-3 * z, opacity=kin * (1 - kout), glow=1 - z, blur_r=6 * kout)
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
    head(c, t, [[("Create.", "w"), ("Preview.", "w"), ("Share.", "grad")]], 40.1, 41.85, y=120, size=92, stagger=0.0)

# ----------------------------------------------------------------------------------------------- S9 end card
def s9(c, t):
    T0 = 42.05
    ring = p(t, T0, T0 + 0.5); bars = bars_reveal(t, T0 - 0.15) if t < 44.2 else beat(t, 44.2)
    spark = p(t, T0 + 0.8, T0 + 1.05)
    over(c, logo(260, ring, tuple(bars), spark), 540 - 130, 300)
    wk = p(t, 42.4, 42.75); wm = wordmark(130)
    over(c, wm, 540 - wm.shape[1] // 2, int(600 + (1 - wk) * 14), wk)
    f = font("baloo", 92); words = [("Make", "w", 42.75), ("Memories", "grad", 42.95), ("a", "w", 43.12), ("Gift.", "gold", 43.3)]
    lays = [rich_line([(w_, st)], f) for w_, st, _ in words]; sp = f.getlength(" ")
    total = sum(l.shape[1] - 8 for l in lays) + sp * (len(lays) - 1); x = 540 - total / 2
    for lay, (_, _, t0) in zip(lays, words):
        k = p(t, t0 - 0.05, t0 + 0.25)
        if k > 0: over(c, lay, int(x), int(790 + (1 - k) * 16), k)
        x += lay.shape[1] - 8 + sp
    k = p(t, 43.5, 43.85)
    if k > 0:
        sub = text_layer("Create Yours Today.", font("inter700", 50), fill=(201, 195, 218))
        over(c, sub, 540 - sub.shape[1] // 2, int(930 + (1 - k) * 12), k)
    bk = p(t, 43.75, 44.1)
    if bk > 0:
        b = A.badge; bw = 380; bh = int(b.height * bw / b.width)
        over(c, to_premul(b.resize((bw, bh), Image.LANCZOS)), 540 - bw // 2, int(1060 + (1 - bk) * 12), bk)
        tm = text_layer("Google Play and the Google Play logo are trademarks of Google LLC.", font("inter500", 22), fill=(125, 119, 144))
        over(c, tm, 540 - tm.shape[1] // 2, 1080 + bh + 26, bk)
    light_sweep(c, t, 42.2, 43.0, 0.3, angle=-25)
    confetti(c, t, 43.3, 540, 1100, seed=4, life=1.7)

# ----------------------------------------------------------------------------------------------- frame
CAPS: list = []

def scene_frame(t: float, caps: bool = True) -> np.ndarray:
    beat_k = math.exp(-(((t - 33.0) * 125 / 60) % 1) * 6) if 33.0 <= t < 40.0 else 0.0
    energy = 1.0 + 0.25 * p(t, 9.0, 9.6) * (1 - p(t, 11.2, 11.8)) + 0.25 * beat_k + 0.3 * p(t, 42.0, 42.6)
    if t < 5.32:
        c = s1(t)
        if t >= 5.2: c = c * (1 - 0.6 * p(t, 5.2, 5.32))
    else:
        c = R.background(t, energy)
    if 2.45 <= t < 5.3:                                                    # S1 text
        head(c, t, [[("GIFT", "w"), ("IDEA", "w")], [("=", "w"), ("ZERO?", "gold")]], 2.5, FREEZE + 0.25, y=230, size=150, stagger=0.1)
        question_marks(c, t)
    if 5.2 <= t < 9.1:   s2(c, t)
    if 9.0 <= t < 12.1:  s3(c, t)
    if 12.0 <= t < 28.1: s4_s5(c, t)
    if 27.8 <= t < 33.2: s6(c, t)
    if 32.6 <= t < 40.1: s7(c, t)
    if 39.95 <= t < 42.2: s8(c, t, energy)
    if t >= 42.0:        s9(c, t)
    if caps: R.draw_captions(c, t, CAPS)
    return finish(c, t)

# ----------------------------------------------------------------------------------------------- captions
GROUPS = [  # word groups in order with their highlight style (w = white, grad = brand gradient, gold)
    [("Birthday", "grad"), ("party", "w"), ("aa", "w"), ("rahi", "w"), ("hai...", "w")],
    [("par", "w"), ("gift", "gold"), ("kya", "w"), ("dena", "w"), ("hai,", "w")],
    [("abhi", "w"), ("tak", "w"), ("decide", "w"), ("nahi", "w"), ("hua?", "w")],
    [("Ruko!", "gold")], [("Is", "w"), ("baar", "w"), ("kuch", "w"), ("aisa", "w"), ("do,", "w")],
    [("jo", "w"), ("sirf", "w"), ("tumhari", "grad"), ("taraf", "grad"), ("se", "w"), ("ho.", "w")],
    [("Create", "w"), ("karo", "w"), ("Geetzy", "grad"), ("ke", "w"), ("saath!", "w")],
    [("Bas", "w"), ("apna", "w"), ("favourite", "w")], [("birthday", "w"), ("template", "grad"), ("chuno,", "w")],
    [("photos", "grad"), ("add", "w"), ("karo", "w")], [("aur", "w"), ("naam", "gold"), ("personalise", "w"), ("karo.", "w")],
    [("AI", "grad"), ("se", "w"), ("ek", "w"), ("personalised", "w")], [("birthday", "w"), ("song", "grad"), ("banao,", "w")],
    [("ya", "w"), ("phir", "w"), ("apna", "w"), ("favourite", "gold")], [("gaana", "gold"), ("add", "w"), ("karo!", "w")],
    [("Na", "w"), ("editing", "grad"), ("ka", "w"), ("tension,", "w")], [("na", "w"), ("complicated", "w"), ("software.", "w")],
    [("Bas", "w"), ("kuch", "w"), ("clicks!", "gold")],
    [("Aur", "w"), ("bas!", "w")], [("Tumhara", "w"), ("personalised", "w")], [("birthday", "grad"), ("video-song", "grad")],
    [("gift", "w"), ("bilkul", "w"), ("ready!", "gold")],
    [("Preview", "grad"), ("karo,", "w")], [("aur", "w"), ("share", "grad"), ("kar", "w"), ("do!", "w")],
    [("Geetzy.", "grad")], [("Gift", "w"), ("karo", "w"), ("ek", "w"), ("memory!", "gold")],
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
