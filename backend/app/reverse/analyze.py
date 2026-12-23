"""Step 1 of the video analyzer: measure a reference video with OpenCV. No AI, no network, no cost.

What it finds (all times in seconds, all boxes in pixels of OUR 1080 x 1920 canvas):
- the picture area (frame.py): a 9:16 video inside a 16:9 file, whatever the sides are (bars of any colour, logos, a
  blurred copy of the video), or the admin's own area;
- a one-frame cover at the start (template thumbnails), ignored;
- shots and how they change: hard cut, dip through black (fade out + fade in, with both durations), or a gradual change
  (dissolve / slide / wipe: Claude names it from the pictures);
- pop-ins inside a shot: an element that appears in one frame (grid cells, stickers, text boxes), with its box;
- camera / photo motion during the hold of each shot: zoom in or out (%) and pan (px);
- overlays that stay while the pictures change (a title, a frame): bright pixels that are the same in every shot;
- a QR code (template-app promo end card), so the design leaves that shot out.

It also draws the contact sheets Claude looks at: one row per shot (first / middle / last frame + pop-ins), plus a close-up of
the overlay text so the fonts can be read.

Two passes over the file: pass 1 keeps tiny frames for the signals, pass 2 grabs only the key frames at a readable size.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np

from . import frame as frame_mod

CANVAS_W, CANVAS_H = 1080, 1920
# 2 (2026-12-07): beat flashes taken out, collage build-ups, time-grid sheets. Stored measurements of an older version are
# measured again on Retry (service.run), so an old analysis gets the new pictures without a new upload.
MEASURE_VERSION = 2
MAX_SECONDS = 31.0             # the admin allows 30 s; a little slack for rounding
SMALL_H = 170                  # pass-1 analysis HEIGHT (width follows the aspect): a 9:16 picture inside a 16:9 file is
                               # then still ~96 px wide after the crop (sizing by width left it ~30 px wide)
TILE_W, TILE_H = 180, 320      # contact sheet tile (9:16)
ROWS_PER_SHEET = 6
MAX_SHEETS = 3
MAX_POP_TILES = 4              # pop-in frames shown per shot, spread over all of them (the rest are only listed)
MIN_SHOT_SEC = 0.25
REVEAL_DIFF = 22               # gray levels a pixel must differ from its final look to count as "not there yet"
REVEAL_MIN_AREA = 0.012        # a revealed box covers at least this share of the picture
MAX_REVEALS = 24             # a 3 x 5 photo grid built tile by tile has 15
OVERLAY_TOL = 28               # colour levels a still layer may vary between shots (thin text blends into each photo)
FRAME_SAMPLES = 40               # frames spread over the video for finding the picture area (frame.py)
FULL_SAMPLES = 5                # full-size frames for its exact borders
MAX_SHOT_FRAMES = 4             # full canvas frames sent to Claude (one per shot, longest shots first)
FLASH_RISE = 40                 # a flash is this much brighter (gray levels) than both shots around the cut ...
FLASH_MIN_Y = 140               # ... and at least this bright
FLASH_WINDOW_SEC = 0.3          # looked for this long on each side of a cut
PLAIN_EDGE_SHARE = 0.08         # a frame with fewer strong edges than this is a plain screen (title card, fake app screen)
MAX_LAYOUT_BOXES = 16
SAME_SCENE_HIST = 0.25          # colour-histogram distance below which two shots show the same screen ...
SAME_SCENE_DIFF = 18            # ... and mean gray difference below this
# Beat flashes / light-leak bursts (a CapCut "flash on the beat"): the whole picture brightens in one frame and comes back a
# few frames later, while every outline stays where it was. They are NOT cuts or pop-ins (measured 2026-12-07: a 1-per-
# second flash split a photo collage into 1 s "shots" and its light sweeps were reported as giant photo boxes).
LIGHT_KEEP = 0.8               # share of the old outlines still there after the change (a cut keeps ~0.5)
LIGHT_NEW = 0.15               # share of outlines that are new
LIGHT_RESID = 0.45             # share of the change that is fine detail (a smooth wash of light is ~0.1-0.3)
PULSE_RISE = 15                # gray levels the picture brightens in ONE frame when a flash starts
PULSE_MAX_SEC = 0.45           # a flash is over (back to the level before it) within this time
REVEAL_MIN_EDGES = 0.02        # a revealed box with fewer outlines than this inside is a soft glow, not a photo / text box
PHOTO_AREA_PLAIN = 0.12        # a frame with more photo-like (textured, blocky) area than this is not a plain screen
TIMELINE_TILE_W, TIMELINE_TILE_H = 135, 240   # the time-grid sheets (the whole video every ~0.15 s, like rea-video's survey)
TIMELINE_COLS, TIMELINE_ROWS, TIMELINE_SHEETS = 8, 4, 3
TIMELINE_MIN_STEP = 0.1


class AnalysisError(RuntimeError):
    """A plain-English reason the video cannot be analysed (shown to the admin)."""


@dataclass
class Result:
    measurements: dict[str, Any]
    images: list[tuple[str, bytes]] = field(default_factory=list)  # (file name, JPEG bytes) — what Claude looks at
    # (file name, PNG bytes): small graphics that stay over the photos (a heart, a sparkle), cut out of the reference with a
    # transparent background; the service stores them in the public template bucket and the design uses them as images
    stickers: list[tuple[str, bytes]] = field(default_factory=list)
    source_frame: bytes | None = None  # one uncropped frame (JPEG) for the admin's area editor; never sent to Claude


# ───────────────────────────────────────────────────────────── helpers
def _r(x: float, n: int = 2) -> float:
    return round(float(x), n)


def _hist(small_bgr: np.ndarray) -> np.ndarray:
    h = cv2.calcHist([small_bgr], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
    return cv2.normalize(h, h).flatten()


def _local_median(x: np.ndarray, i: int, half: int) -> float:
    lo, hi = max(0, i - half), min(len(x), i + half + 1)
    return float(np.median(x[lo:hi]))


class _Mapper:
    """Content-area coords (0..1) -> canvas pixels. A 9:16 picture maps 1:1; any other shape is scaled to COVER the canvas."""

    def __init__(self, cw: float, ch: float):
        self.aspect = cw / ch
        target = CANVAS_W / CANVAS_H
        self.exact = abs(self.aspect - target) / target < 0.04
        if self.exact:
            self.sx, self.sy, self.ox, self.oy = CANVAS_W, CANVAS_H, 0.0, 0.0
        elif self.aspect > target:  # wider: fit height, crop the sides
            self.sy = CANVAS_H
            self.sx = CANVAS_H * self.aspect
            self.ox, self.oy = (CANVAS_W - self.sx) / 2, 0.0
        else:  # taller: fit width, crop top and bottom
            self.sx = CANVAS_W
            self.sy = CANVAS_W / self.aspect
            self.ox, self.oy = 0.0, (CANVAS_H - self.sy) / 2

    def box(self, x: float, y: float, w: float, h: float) -> list[int]:
        """(x, y, w, h) in 0..1 of the content area -> [x, y, w, h] canvas px, clipped to the canvas."""
        x0, y0 = self.ox + x * self.sx, self.oy + y * self.sy
        x1, y1 = x0 + w * self.sx, y0 + h * self.sy
        x0, y0 = max(0.0, x0), max(0.0, y0)
        x1, y1 = min(float(CANVAS_W), x1), min(float(CANVAS_H), y1)
        return [round(x0), round(y0), max(0, round(x1 - x0)), max(0, round(y1 - y0))]


def _fit_tile(img: np.ndarray, w: int = TILE_W, h: int = TILE_H) -> np.ndarray:
    """Letterbox any picture into a w x h tile (black padding), keeping its shape."""
    ih, iw = img.shape[:2]
    s = min(w / iw, h / ih)
    nw, nh = max(1, int(iw * s)), max(1, int(ih * s))
    out = np.zeros((h, w, 3), np.uint8)
    x, y = (w - nw) // 2, (h - nh) // 2
    out[y:y + nh, x:x + nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    return out


def _label(img: np.ndarray, text: str, *, scale: float = 0.45) -> None:
    cv2.rectangle(img, (0, 0), (img.shape[1], 18), (0, 0, 0), -1)
    cv2.putText(img, text, (4, 13), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 1, cv2.LINE_AA)


def _jpeg(img: np.ndarray, quality: int = 82) -> bytes:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise AnalysisError("Could not draw the contact sheet.")
    return buf.tobytes()


def _qr_text(frames: list[np.ndarray | None]) -> str:
    """Text of a QR code that really decodes (template-app promo cards). Plain detection also fires on busy photos."""
    for f in frames:
        if f is None:
            continue
        for det in (cv2.QRCodeDetectorAruco(), cv2.QRCodeDetector()):
            for scale in (1, 2):
                img = f if scale == 1 else cv2.resize(f, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
                try:
                    text, _pts, _ = det.detectAndDecode(img)
                except cv2.error:
                    continue
                if text:
                    return text
    return ""


def _motion(a: np.ndarray, b: np.ndarray) -> dict[str, Any]:
    """Zoom (%) and pan (canvas px per content width) between two gray frames of the same shot, from dense optical flow."""
    h, w = a.shape
    flow = cv2.calcOpticalFlowFarneback(a, b, None, 0.5, 4, 21, 3, 5, 1.1, 0)
    ys, xs = np.mgrid[0:h:6, 0:w:6]
    fx, fy = flow[ys, xs, 0].ravel(), flow[ys, xs, 1].ravel()
    cx, cy = (xs.ravel() - w / 2), (ys.ravel() - h / 2)
    # similarity model: d = t + (s-1) * r  (no rotation), least squares
    A = np.zeros((2 * len(fx), 3))
    A[0::2, 0], A[0::2, 2] = 1, cx
    A[1::2, 1], A[1::2, 2] = 1, cy
    d = np.empty(2 * len(fx))
    d[0::2], d[1::2] = fx, fy
    (tx, ty, k), *_ = np.linalg.lstsq(A, d, rcond=None)
    zoom_pct = k * 100
    pan_x, pan_y = tx / w * CANVAS_W, ty / h * CANVAS_H
    if abs(zoom_pct) < 1.5 and math.hypot(pan_x, pan_y) < 12:
        kind = "static"
    elif abs(zoom_pct) >= 1.5 and abs(zoom_pct) * 6 >= math.hypot(pan_x, pan_y) / 10:
        kind = "zoom_in" if zoom_pct > 0 else "zoom_out"
    else:
        kind = "pan"
    return {"kind": kind, "zoom_pct": _r(zoom_pct, 1), "pan_x": round(pan_x), "pan_y": round(pan_y)}


def _iou(p: list[int], q: list[int]) -> float:
    ax, ay, aw, ah = p
    bx, by, bw, bh = q
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    inter = ix * iy
    return inter / max(1, aw * ah + bw * bh - inter)


_K3 = np.ones((3, 3), np.uint8)


def _edges(g: np.ndarray) -> np.ndarray:
    return cv2.Canny(g.astype(np.uint8), 40, 120) > 0


def _light_change(prev: np.ndarray, cur: np.ndarray, e_prev: np.ndarray, e_cur: np.ndarray, *, strict: bool = True) -> bool:
    """True when the change from `prev` to `cur` is only light (a flash, a light leak, a brightness pulse): the outlines stay
    where they were and the change is smooth. A cut or a new photo brings new outlines. `strict=False` (comparing the frame
    before a flash with the one after it) allows a few new outlines: a photo may land during the flash."""
    d = cur - prev
    mag = float(np.abs(d).mean())
    if mag < 0.5:
        return True
    if e_prev.sum() < 20:  # nothing on screen before (black): that is a fade from black or a first picture, not a flash
        return False
    keep = float((e_prev & (cv2.dilate(e_cur.astype(np.uint8), _K3) > 0)).sum()) / float(e_prev.sum())
    if not strict:
        return keep >= LIGHT_KEEP
    new = float((e_cur & ~(cv2.dilate(e_prev.astype(np.uint8), _K3) > 0)).sum()) / max(1.0, float(e_cur.sum()))
    resid = float(np.abs(d - cv2.GaussianBlur(d, (0, 0), 6)).mean()) / mag
    return keep >= LIGHT_KEEP and new <= LIGHT_NEW and resid <= LIGHT_RESID


def _pulses(gray: np.ndarray, colour: list[np.ndarray], fps: float) -> list[dict[str, Any]]:
    """Beat flashes: a one-frame brightening of the whole picture that is only light (outlines kept) and is back to the level
    before it within PULSE_MAX_SEC. Returns [{"a": first flash frame, "b": first frame after it, "rise", "color", "side"}]."""
    n = len(gray)
    Y = gray.mean(axis=(1, 2))
    E = [_edges(g) for g in gray]
    longest = max(2, int(round(PULSE_MAX_SEC * fps)))
    out: list[dict[str, Any]] = []
    i = 1
    while i < n - 1:
        rise = float(Y[i] - Y[i - 1])
        if rise < PULSE_RISE or not _light_change(gray[i - 1], gray[i], E[i - 1], E[i]):
            i += 1
            continue
        base = float(Y[i - 1])
        top = i + int(np.argmax(Y[i:min(n, i + longest)]))
        peak = float(Y[top])
        back = base + max(6.0, 0.5 * (peak - base))
        j = next((k for k in range(top + 1, min(n, i + longest + 1)) if Y[k] <= back), None)
        if j is None:
            i += 1
            continue
        # the light often goes in two or three steps (a big drop, a flat frame, a smaller drop): the flash ends when the
        # brightness stops falling, else its tail is measured as a giant "pop-in"
        while j + 1 < n and j < i + longest + 4 and (Y[j] - Y[j + 1] > 1.5 or (j + 2 < n and Y[j + 1] - Y[j + 2] > 3)):
            j += 1
        if not _light_change(gray[i - 1], gray[j], E[i - 1], E[j], strict=False):
            i += 1
            continue
        # the colour and the place of the added light (warm leak from the left, white flash all over ...)
        added = np.mean([np.clip(colour[k].astype(np.float32) - colour[i - 1].astype(np.float32), 0, None)
                         for k in range(i, j)], axis=0)
        rgb = added.reshape(-1, 3).mean(axis=0)[::-1]
        rgb = rgb / max(1.0, float(rgb.max())) * 255
        strength = added.sum(axis=2)
        h, w = strength.shape
        thirds = {"left": strength[:, : w // 3].mean(), "right": strength[:, -w // 3:].mean(),
                  "top": strength[: h // 3].mean(), "bottom": strength[-h // 3:].mean()}
        side = max(thirds, key=thirds.get)
        if thirds[side] < 1.3 * float(strength.mean()):
            side = "all"
        out.append({"a": i, "b": j, "rise": round(peak - base), "color": "#{:02X}{:02X}{:02X}".format(*(int(v) for v in rgb)),
                    "side": side})
        i = j
    return out


def _photo_area(canvas: np.ndarray) -> float:
    """Share of a frame covered by photo-like content: textured areas in big blocks. Text strokes and flat panels on a plain
    screen are thin or smooth and do not count. Used so a photo collage on black is never read as a 'plain screen'."""
    small = cv2.resize(canvas, (270, 480), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
    mean = cv2.blur(g, (5, 5))
    std = np.sqrt(np.maximum(cv2.blur(g * g, (5, 5)) - mean * mean, 0))
    tex = (std > 6).astype(np.uint8)
    tex = cv2.morphologyEx(tex, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    tex = cv2.morphologyEx(tex, cv2.MORPH_OPEN, np.ones((11, 11), np.uint8))  # thin text bands go, photo blocks stay
    return float(tex.mean())


def _reveals(gray: np.ndarray, ha: int, hb: int, a: int, fps: float, mapper: "_Mapper") -> list[dict[str, Any]]:
    """Boxes that come into view during a shot and then stay: photos that fade / slide / pop into the slots of a
    collage, photo strip or grid, stickers, text boxes. A one-frame jump is caught by the pop-in check too; this one
    also sees animated entries (a 0.3 s fade changes only a little per frame, so the jump check misses it).
    For every pixel: the last frame it still differed from how it looks at the end of the shot. Pixels that settle
    well inside the hold and in a compact block = one reveal. A zoom / pan moves every pixel until the end: skipped."""
    seg = gray[ha:hb + 1]
    L = len(seg)
    if L < 8:
        return []
    final = seg[-1]
    dev = np.abs(seg - final) > REVEAL_DIFF
    # index of the last differing frame + 1 (0 = always looked like the end)
    settle = np.where(dev.any(axis=0), L - np.argmax(dev[::-1], axis=0), 0)
    # only pixels that END UP different from how they started: a photo that slides into its slot passes over its
    # neighbours (they look the same again afterwards) and must not make its box taller
    changed = (settle >= 3) & (settle <= L - 3) & dev[0]
    if not changed.any():
        return []
    # Most of the picture changing usually means a zoom / pan. Not when it starts on an EMPTY screen (black / one flat
    # colour) that fills up: a collage or grid built tile by tile changes almost every pixel too.
    start = seg[0][changed]
    building = float((np.abs(start - np.median(start)) < 20).mean()) > 0.8
    if changed.mean() > 0.6 and not building:
        return []
    # group by when a pixel FIRST leaves its starting look: a later photo that slides in over an earlier one touches
    # it again for a moment, which would move that pixel's "last change" into the later group
    away = np.abs(seg - seg[0]) > REVEAL_DIFF
    depart = np.argmax(away, axis=0)
    h, w = final.shape
    found: list[dict[str, Any]] = []
    # entries = peaks of "how many pixels leave their start look at frame t" (a few noisy pixels leave on every frame,
    # so plain "close times" would chain everything into one); each changed pixel joins the nearest peak, so
    # neighbouring cells that arrive at different times stay apart
    hist = np.bincount(depart[changed], minlength=L).astype(np.float32)
    smooth = np.convolve(hist, np.ones(5, np.float32), mode="same")
    need = 0.3 * REVEAL_MIN_AREA * h * w
    peaks = [t for t in range(L) if smooth[t] >= need and smooth[t] == smooth[max(0, t - 6):t + 7].max()
             and not (t and smooth[t - 1] == smooth[t])]
    if not peaks:
        return []
    pk = np.array(peaks)
    nearest = pk[np.abs(depart[..., None] - pk).argmin(axis=-1)]
    final_edges = _edges(final)
    for t0 in peaks:
        mask = (changed & (nearest == t0)).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        for c in range(1, count):
            x, y, bw, bh, area = (int(v) for v in stats[c])
            if area < REVEAL_MIN_AREA * h * w or area < 0.45 * bw * bh or bw * bh > 0.7 * h * w:
                continue  # speckles, thin strokes, or most of the picture (that is a picture change, not a box)
            sel = (labels == c) & changed
            if not sel.any():
                continue
            begin = int(np.median(depart[sel]))
            end = max(begin, int(np.median(settle[sel])))
            before = seg[0][sel]
            if float(final[sel].mean()) < float(before.mean()) - 15:
                continue  # something dimming / fading OUT (a title card going dark) is not an entry
            if float(final_edges[y:y + bh, x:x + bw].mean()) < REVEAL_MIN_EDGES:
                continue  # a soft glow (light leak) drifting in: no outlines, so not a photo, sticker or text box
            found.append({
                "t_in_shot": _r((ha + max(0, begin - 1) - a) / fps), "settled_in_shot": _r((ha + end - a) / fps),
                "box": mapper.box(x / w, y / h, bw / w, bh / h), "area_pct": _r(area / (h * w) * 100, 1),
                # empty slot = most of it was one flat colour (a black / white placeholder) before the photo came
                "before": "empty" if float((np.abs(before - np.median(before)) < 20).mean()) > 0.7 else "other picture",
                "_frame": ha + min(L - 1, end + 1),
            })
    found.sort(key=lambda r: (r["t_in_shot"], r["box"][1], r["box"][0]))
    return found[:MAX_REVEALS]


BUILD_EMPTY_SHARE = 0.5        # a shot that starts with at least this much empty (flat) screen may be a collage filling up
BUILD_MIN_AREA = 0.008         # a piece of a collage covers at least this share of the picture
BUILD_STAY_SEC = 0.2           # a pixel counts as arrived when it stays picture for this long


def _builds(gray: np.ndarray, ha: int, hb: int, a: int, fps: float, mapper: "_Mapper") -> list[dict[str, Any]]:
    """A collage / photo pile built piece by piece on an empty screen (photos popping, fading or growing in one after
    another), measured by when each area FIRST becomes picture and stays picture. Unlike `_reveals` this does not compare
    with the shot's last frame, so it still works when the finished collage is covered later in the same shot (bands
    sliding over it). Same result format as `_reveals`; [] when the shot does not start on an empty screen."""
    seg = gray[ha:hb + 1]
    L = len(seg)
    if L < 8:
        return []
    bg = float(np.median(seg[0]))
    if float((np.abs(seg[0] - bg) < 12).mean()) < BUILD_EMPTY_SHARE:
        return []
    k5 = np.ones((5, 5), np.uint8)

    def picture(f: np.ndarray) -> np.ndarray:
        m = cv2.blur(f, (3, 3))
        std = np.sqrt(np.maximum(cv2.blur(f * f, (3, 3)) - m * m, 0))
        tex = cv2.morphologyEx((std > 5).astype(np.uint8), cv2.MORPH_CLOSE, k5) > 0  # a photo's smooth sky still counts
        return tex & (np.abs(f - bg) > 12)  # a soft glow over the empty screen has no texture

    pic = np.stack([picture(f) for f in seg])
    stay = max(3, int(round(BUILD_STAY_SEC * fps)))
    run = np.cumsum(np.vstack([np.zeros((1, *pic.shape[1:]), np.int32), pic.astype(np.int32)]), axis=0)
    end = np.minimum(np.arange(L) + stay, L)
    stays = (run[end] - run[np.arange(L)]) == (end - np.arange(L))[:, None, None]
    stays &= pic
    arrived = stays.any(axis=0) & ~pic[0]  # what was there from the first frame is not an arrival
    if not arrived.any():
        return []
    arrive = np.argmax(stays, axis=0)
    h, w = seg[0].shape
    hist = np.bincount(arrive[arrived], minlength=L).astype(np.float32)
    smooth = np.convolve(hist, np.ones(3, np.float32), mode="same")
    need = 0.4 * BUILD_MIN_AREA * h * w
    peaks = [t for t in range(L) if smooth[t] >= need and smooth[t] == smooth[max(0, t - 3):t + 4].max()
             and not (t and smooth[t - 1] == smooth[t])]
    if not peaks:
        return []
    pk = np.array(peaks)
    nearest = pk[np.abs(arrive[..., None] - pk).argmin(axis=-1)]
    first_seen = np.argmax(pic, axis=0)  # the first frame a pixel shows anything (the start of its fade / grow)
    found: list[dict[str, Any]] = []
    for t0 in peaks:
        mask = (arrived & (nearest == t0)).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        for c in range(1, count):
            x, y, bw, bh, area = (int(v) for v in stats[c])
            if area < BUILD_MIN_AREA * h * w or area < 0.55 * bw * bh or bw * bh > 0.5 * h * w:
                continue
            sel = labels == c
            begin, settle = int(np.median(first_seen[sel])), int(np.median(arrive[sel]))
            found.append({
                "t_in_shot": _r((ha + begin - a) / fps), "settled_in_shot": _r((ha + max(begin, settle) - a) / fps),
                "box": mapper.box(x / w, y / h, bw / w, bh / h), "area_pct": _r(area / (h * w) * 100, 1),
                "before": "empty", "_frame": ha + min(L - 1, settle + stay),
            })
    found.sort(key=lambda r: (r["t_in_shot"], r["box"][1], r["box"][0]))
    return found[:MAX_REVEALS]


GRID_MIN_REVEALS = 6           # a shot with this many reveals may be a photo grid / wall built tile by tile
GRID_MAX_CELLS = 30
GRID_MONO_SAT = 32             # MEDIAN HSV saturation below this = the tiles are black & white (Shotstack "greyscale");
                               # tinted b&w walls measured 0-20, colour photos 45+ (the mean is pulled up by a tint)
GRID_SAME_SHARE = 0.5          # the next shot shows the same wall when this share of pixels is about unchanged in gray


def _grid(reveals: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Snaps the reveals of a shot to a regular photo grid that fills the canvas (e.g. 3 x 5 tiles appearing one by one).
    Reveal boxes are rough (two neighbours that arrive together merge, a tile under a title is never seen), so the grid
    size comes from the median reveal size, each cell takes the earliest reveal whose box covers the cell's centre, and a
    cell nobody saw gets a time between its neighbours in reading order. None when the reveals are not a grid."""
    if len(reveals) < GRID_MIN_REVEALS:
        return None
    ws = float(np.median([r["box"][2] for r in reveals]))
    hs = float(np.median([r["box"][3] for r in reveals]))
    cols, rows = max(1, round(CANVAS_W / max(ws, 1))), max(1, round(CANVAS_H / max(hs, 1)))
    if cols * rows > GRID_MAX_CELLS or cols * rows < GRID_MIN_REVEALS:
        return None
    # the reveals must cover most of the canvas: a strip or a small collage in the middle is left to Claude
    cover = np.zeros((rows * 4, cols * 4), bool)
    for r in reveals:
        x, y, w, h = r["box"]
        cover[int(y / CANVAS_H * rows * 4):int(np.ceil((y + h) / CANVAS_H * rows * 4)),
              int(x / CANVAS_W * cols * 4):int(np.ceil((x + w) / CANVAS_W * cols * 4))] = True
    if cover.mean() < 0.6:
        return None
    cw, ch = CANVAS_W / cols, CANVAS_H / rows
    cells: list[dict[str, Any]] = []
    for rr in range(rows):
        for c in range(cols):
            cx, cy = (c + 0.5) * cw, (rr + 0.5) * ch
            hit = [r for r in reveals if r["box"][0] <= cx <= r["box"][0] + r["box"][2] and r["box"][1] <= cy <= r["box"][1] + r["box"][3]]
            first = min(hit, key=lambda r: r["t_in_shot"]) if hit else None
            cells.append({"row": rr + 1, "col": c + 1, "box": [round(c * cw), round(rr * ch), round(cw), round(ch)],
                          "t_in_shot": first["t_in_shot"] if first else None,
                          "fade": bool(first and first["settled_in_shot"] - first["t_in_shot"] >= 0.2),
                          "seen": bool(first)})
    if sum(c["seen"] for c in cells) < 0.6 * len(cells):
        return None
    known = [i for i, c in enumerate(cells) if c["seen"]]
    for i, c in enumerate(cells):
        if c["seen"]:
            continue
        prev = max((k for k in known if k < i), default=None)
        nxt = min((k for k in known if k > i), default=None)
        times = [cells[k]["t_in_shot"] for k in (prev, nxt) if k is not None]
        c["t_in_shot"] = _r(sum(times) / len(times)) if times else 0.0
        c["fade"] = any(cells[k]["fade"] for k in (prev, nxt) if k is not None)
    return {"cols": cols, "rows": rows, "cell": [round(cw), round(ch)], "cells": cells}


def _wall_texts(canvas: np.ndarray) -> list[dict[str, Any]]:
    """Text lines over a black & white photo wall: their letters are the only coloured (gold, pink) or bright white pixels.
    One box per line (letters joined sideways) with its ink colour, so the design can size the text to the measured box."""
    hsv = cv2.cvtColor(canvas, cv2.COLOR_BGR2HSV)
    sat, val = hsv[..., 1].astype(np.int16), hsv[..., 2].astype(np.int16)
    ink = ((sat > 70) & (val > 120)) | ((val > 225) & (sat < 40))
    m = cv2.morphologyEx(ink.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (41, 15)))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(m)
    out = []
    for c in range(1, count):
        x, y, w, h, area = (int(v) for v in stats[c])
        sel = (labels == c) & ink
        fill = float(sel.sum()) / max(1, w * h)
        # letters: a wide-ish line, partly inked (a solid coloured block is a photo or a panel, not text)
        # (a line of letters is wide: a white shirt or a bright patch in a photo is not)
        if w < 80 or h < 30 or area < 1500 or h > 400 or w < 1.8 * h or not 0.05 <= fill <= 0.6:
            continue
        col = np.median(canvas[sel], axis=0)
        out.append({"box": [x, y, w, h], "color": "#{:02X}{:02X}{:02X}".format(int(col[2]), int(col[1]), int(col[0]))})
    return sorted(out, key=lambda t: t["box"][1])[:6]


def _saturation(img: np.ndarray | None) -> float | None:
    if img is None:
        return None
    small = cv2.resize(img, (90, max(8, round(90 * img.shape[0] / img.shape[1]))), interpolation=cv2.INTER_AREA)
    return float(np.median(cv2.cvtColor(small, cv2.COLOR_BGR2HSV)[..., 1]))


def _overlap_small(p: list[int], q: list[int]) -> float:
    """Overlap as a share of the smaller box (1.0 = one box sits inside the other)."""
    ix = max(0, min(p[0] + p[2], q[0] + q[2]) - max(p[0], q[0]))
    iy = max(0, min(p[1] + p[3], q[1] + q[3]) - max(p[1], q[1]))
    return ix * iy / max(1, min(p[2] * p[3], q[2] * q[3]))


def _merge_boxes(boxes: list[list[int]], gap: int = 80) -> list[list[int]]:
    """Joins pieces that sit close together (the words / lines of one title) into one box."""
    out = [list(b) for b in boxes]
    merged = True
    while merged:
        merged = False
        for i in range(len(out)):
            for j in range(i + 1, len(out)):
                ax, ay, aw, ah = out[i]
                bx, by, bw, bh = out[j]
                if bx <= ax + aw + gap and ax <= bx + bw + gap and by <= ay + ah + gap and ay <= by + bh + gap:
                    x0, y0 = min(ax, bx), min(ay, by)
                    out[i] = [x0, y0, max(ax + aw, bx + bw) - x0, max(ay + ah, by + bh) - y0]
                    out.pop(j)
                    merged = True
                    break
            if merged:
                break
    return out


def _overlays(shots: list[dict[str, Any]], big: dict[int, np.ndarray], mapper: "_Mapper") \
        -> tuple[list[dict[str, Any]], np.ndarray | None]:
    """Layers that stay unchanged over two or more shots in a row while the pictures under them change: a title for the
    whole video, a caption over the last photos, a frame. Any colour (gold script text included): what counts is that
    the pixels are frozen and have edges (text / graphics), as rea-video does it; a large flat frozen area is ignored.
    Returns the overlays (with the shots and times they cover) and the frame to draw the font close-up from."""
    items = []
    for sh in shots:
        if sh["promo"]:
            continue
        ha, hb = sh["hold"]
        m = big.get((ha + hb) // 2)
        if m is not None:
            # first / middle / last of the hold: a layer must stay put in all of them (a zooming photo moves, so two
            # photos that look alike in one spot by chance do not pass)
            frames = [f for f in (big.get(ha), m, big.get(hb)) if f is not None]
            items.append((sh, m, frames))
    if len(items) < 2:
        return [], None
    ow = 270
    oh = max(8, round(ow * items[0][1].shape[0] / items[0][1].shape[1]))

    def small(img: np.ndarray) -> np.ndarray:
        return cv2.resize(img, (ow, oh), interpolation=cv2.INTER_AREA).astype(np.float32)

    def edge_map(c: np.ndarray) -> np.ndarray:
        g = cv2.cvtColor(c.astype(np.uint8), cv2.COLOR_BGR2GRAY)
        return cv2.dilate((cv2.Canny(g, 60, 160) > 0).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0

    bgr = [cv2.resize(m, (ow, oh), interpolation=cv2.INTER_AREA) for _, m, _ in items]
    gray = [cv2.cvtColor(b, cv2.COLOR_BGR2GRAY).astype(np.float32) for b in bgr]
    # compared in COLOUR: two photos can have the same gray in a spot by chance, rarely the same colour
    samples = [[small(f) for f in fr] for _, _, fr in items]
    # share of a shot's frames with an edge at each pixel (a layer's outline can vanish where a photo has its colour)
    edges = [np.mean([edge_map(c) for c in s], axis=0) for s in samples]
    k = len(items)
    # the pictures must really change between neighbours, else "frozen" means nothing
    differs = [float(np.abs(gray[i + 1] - gray[i]).mean()) > 10 for i in range(k - 1)]
    runs = []
    for p in range(k):
        q = p
        while q + 1 < k and differs[q]:
            q += 1
            runs.append((p, q))
    runs.sort(key=lambda r: r[0] - r[1])  # longest first: a title over shots 2-7 is reported once, not again for 3-7
    first_n, last_n = items[0][0]["n"], items[-1][0]["n"]
    found: list[dict[str, Any]] = []
    for p, q in runs:
        frozen = np.ones((oh, ow), bool)
        ref = samples[p][0]
        for j in range(p, q + 1):
            for c in samples[j]:
                frozen &= np.abs(c - ref).max(axis=2) < OVERLAY_TOL
        # over 2 shots there is little evidence: edges in every frame; over 3+ shots, in most of them
        edged = np.mean([edges[j] for j in range(p, q + 1)], axis=0) >= (0.999 if q - p == 1 else 0.6)
        raw = frozen & edged
        mask = cv2.morphologyEx(raw.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        pieces = []
        for c in range(1, count):
            x, y, w, h, area = (int(v) for v in stats[c])
            if area < 0.0015 * ow * oh or w * h > 0.6 * ow * oh:
                continue
            # text / graphics are edge-rich; a solid bar or frame has edges only on its outline but is frozen inside
            if raw[y:y + h, x:x + w].mean() < 0.06 and frozen[y:y + h, x:x + w].mean() < 0.5:
                continue
            # a layer sits on pictures that CHANGE around it; when the surroundings are frozen too, two pictures just
            # look alike there (dark corners, the same pink dress)
            m = max(6, round(0.25 * max(w, h)))
            rx0, ry0, rx1, ry1 = max(0, x - m), max(0, y - m), min(ow, x + w + m), min(oh, y + h + m)
            ring = np.ones((ry1 - ry0, rx1 - rx0), bool)
            ring[y - ry0:y - ry0 + h, x - rx0:x - rx0 + w] = False
            if ring.any() and frozen[ry0:ry1, rx0:rx1][ring].mean() > 0.5:
                continue
            pieces.append(mapper.box(x / ow, y / oh, w / ow, h / oh))
        for box in _merge_boxes(pieces):
            twin = next((o for o in found if _overlap_small(box, o["box"]) > 0.3), None)
            if twin:  # the same layer seen over fewer shots (or a part of it): widen the box, keep the longer time
                x0, y0 = min(box[0], twin["box"][0]), min(box[1], twin["box"][1])
                x1 = max(box[0] + box[2], twin["box"][0] + twin["box"][2])
                y1 = max(box[1] + box[3], twin["box"][1] + twin["box"][3])
                twin["box"] = [x0, y0, x1 - x0, y1 - y0]
                continue
            # colour of the frozen pixels inside the box (for text on a photo: the letters, not the photo)
            x0, y0 = int((box[0] - mapper.ox) / mapper.sx * ow), int((box[1] - mapper.oy) / mapper.sy * oh)
            x1, y1 = int((box[0] + box[2] - mapper.ox) / mapper.sx * ow) + 1, int((box[1] + box[3] - mapper.oy) / mapper.sy * oh) + 1
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(ow, x1), min(oh, y1)
            sel = frozen[y0:y1, x0:x1]
            if not sel.any():
                continue
            col = np.median(np.stack([b[y0:y1, x0:x1][sel] for b in bgr[p:q + 1]]), axis=0).mean(axis=0)
            a_sh, b_sh = items[p][0], items[q][0]
            found.append({"box": box, "colour": "#{:02X}{:02X}{:02X}".format(int(col[2]), int(col[1]), int(col[0])),
                          "from_shot": a_sh["n"], "to_shot": b_sh["n"], "start": a_sh["start"], "end": b_sh["end"],
                          "whole_video": a_sh["n"] == first_n and b_sh["n"] == last_n, "_run": (p, q)})
    # a box grown by a later run can now cover a piece kept on its own earlier: fold such pieces into it
    kept: list[dict[str, Any]] = []
    for o in found:  # longest runs come first
        if any(_overlap_small(o["box"], k["box"]) > 0.3 and k["_run"][0] <= o["_run"][0] and o["_run"][1] <= k["_run"][1]
               for k in kept):
            continue
        kept.append(o)
    found = sorted(kept, key=lambda o: (o["start"], o["box"][1]))
    closeup = None
    if found:
        p, q = found[0]["_run"]
        closeup = min((items[j][1] for j in range(p, q + 1)), key=lambda m: float(m.mean()))
    found = found[:8]
    for i, o in enumerate(found):
        p, q = o.pop("_run")
        png = _sticker(o["box"], [items[j][1] for j in range(p, q + 1)], mapper)
        if png is not None:
            o["_sticker_png"] = png
            o["sticker"] = f"sticker_{i + 1}.png"
    return found, closeup


STICKER_MAX_AREA = 0.03        # share of the canvas: bigger frozen layers are titles / frames (rebuilt as text / shapes)


def _sticker(box: list[int], frames: list[np.ndarray], mapper: "_Mapper") -> bytes | None:
    """A small, roughly square overlay (a heart, a star, a sparkle) as a transparent PNG: the pixels that stay the same in
    every shot of its run, over photos that change. Text titles are left to Claude (they must stay editable text)."""
    x, y, w, h = box
    if len(frames) < 3 or w * h > STICKER_MAX_AREA * CANVAS_W * CANVAS_H or not 0.4 <= w / max(h, 1) <= 2.5:
        return None
    pad = 12
    x0, y0 = max(0, x - pad), max(0, y - pad)
    x1, y1 = min(CANVAS_W, x + w + pad), min(CANVAS_H, y + h + pad)
    crops = np.stack([_to_canvas(f, mapper)[y0:y1, x0:x1].astype(np.float32) for f in frames])
    spread = (crops.max(axis=0) - crops.min(axis=0)).max(axis=2)
    mask = (spread < OVERLAY_TOL * 1.3).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    keep = np.zeros_like(mask)
    for c in range(1, count):
        if stats[c][4] >= 0.01 * mask.size:
            keep[labels == c] = 1
    share = float(keep.mean())
    if not 0.05 <= share <= 0.9:
        return None
    alpha = cv2.GaussianBlur(keep.astype(np.float32) * 255, (5, 5), 0)
    colour = np.median(crops, axis=0).astype(np.uint8)
    ok, buf = cv2.imencode(".png", np.dstack([colour, alpha.clip(0, 255).astype(np.uint8)]))
    return buf.tobytes() if ok else None


# ───────────────────────────────────────────────────────────── main
def analyze(path: str, crop: list[int] | None = None, start: float | None = None, end: float | None = None) -> Result:
    """Measure the video. `crop` = the admin's own picture area [x, y, w, h] in source px (else it is detected).
    `start` / `end` = the part the admin chose (seconds in the file). Only that part is read, and every time in the result
    is counted from `start` (Claude sees 0..N s)."""
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise AnalysisError("Could not open the video. Use an MP4 (H.264) file.")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if not (5 <= fps <= 120):
        fps = 30.0
    src_w, src_h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    # the trim window as frame numbers. Frames before it are decoded and dropped (exact, unlike a keyframe seek; cheap for
    # the 60 s files the admin allows)
    skip = max(0, int(round((start or 0) * fps)))
    stop = int(round(end * fps)) if end else None
    if stop is not None and stop - skip > MAX_SECONDS * fps:
        raise AnalysisError(f"The chosen part is longer than {int(MAX_SECONDS) - 1} seconds. Trim it shorter.")
    if count > 0:
        count = max(0, min(count, stop if stop is not None else count) - skip)
    elif stop is not None:
        count = stop - skip
    for _ in range(skip):
        if not cap.grab():
            break

    # ── pass 1: tiny frames for the signals, plus ~40 medium frames and 5 full-size ones to find the picture area
    small: list[np.ndarray] = []
    samples: list[np.ndarray] = []
    full: list[np.ndarray] = []
    max_frames = int(MAX_SECONDS * fps) + 2
    sample_every = max(1, count // FRAME_SAMPLES) if count > 0 else max(1, round(fps / 2))
    full_every = max(1, count // (FULL_SAMPLES + 1)) if count > 0 else max(1, round(fps * 2))
    while stop is None or len(small) < stop - skip:
        ok, frame = cap.read()
        if not ok:
            break
        if not small:
            src_h, src_w = frame.shape[:2]
        k = len(small)
        small.append(cv2.resize(frame, (max(8, round(SMALL_H * src_w / src_h)), SMALL_H), interpolation=cv2.INTER_AREA))
        if k % sample_every == 0:
            samples.append(cv2.resize(frame, (frame_mod.SAMPLE_W, max(8, round(frame_mod.SAMPLE_W * src_h / src_w))),
                                      interpolation=cv2.INTER_AREA))
        if k and k % full_every == 0 and len(full) < FULL_SAMPLES:
            full.append(frame)
        if len(small) > max_frames:
            cap.release()
            raise AnalysisError(f"The video is longer than {int(MAX_SECONDS) - 1} seconds. Trim it first.")
    cap.release()
    n = len(small)
    if n < 10:
        raise AnalysisError("Could not read the video frames. Use an MP4 (H.264) file.")
    duration = n / fps

    # ── where the real video sits in the file (a 9:16 picture inside a 16:9 frame, with any kind of sides)
    found = frame_mod.manual(crop, src_w, src_h) if crop else frame_mod.detect_frame(samples, full, src_w, src_h)
    box_src = list(found.box)
    source_frame = None
    if full:
        pick = full[len(full) // 2]
        source_frame = _jpeg(cv2.resize(pick, (960, max(8, round(960 * src_h / src_w))), interpolation=cv2.INTER_AREA), 85)
    del samples, full
    sh_small, sw_small = small[0].shape[:2]
    kx, ky = src_w / sw_small, src_h / sh_small
    bx, by = min(sw_small - 8, round(box_src[0] / kx)), min(sh_small - 8, round(box_src[1] / ky))
    bw, bh = max(8, round(box_src[2] / kx)), max(8, round(box_src[3] / ky))
    bw, bh = min(bw, sw_small - bx), min(bh, sh_small - by)
    mapper = _Mapper(box_src[2], box_src[3])
    crop = [f[by:by + bh, bx:bx + bw] for f in small]
    gray = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in crop]).astype(np.float32)

    # ── beat flashes / light-leak bursts: measured, then taken OUT of the signal (the flash frames become a blend of the
    # frames just before and just after it), so they are neither cuts nor pop-ins nor reveals, and a flash during a fade-in
    # is no dip to black. The design adds them back as light (design.add_pulses)
    pulses = _pulses(gray, crop, fps)
    flash_ends = {p["b"] for p in pulses} | {p["b"] + 1 for p in pulses}
    for p in pulses:
        a0, b0 = p["a"] - 1, p["b"]
        for k in range(p["a"], p["b"]):
            wgt = (k - a0) / (b0 - a0)
            gray[k] = gray[a0] * (1 - wgt) + gray[b0] * wgt
            crop[k] = (crop[a0].astype(np.float32) * (1 - wgt) + crop[b0].astype(np.float32) * wgt).astype(np.uint8)

    Y = gray.mean(axis=(1, 2))
    D = np.zeros(n, np.float32)
    C = np.zeros(n, np.float32)
    H = np.zeros(n, np.float32)
    hists = [_hist(f) for f in crop]
    for i in range(1, n):
        diff = np.abs(gray[i] - gray[i - 1])
        D[i] = diff.mean()
        C[i] = (diff > 24).mean()
        H[i] = cv2.compareHist(hists[i - 1], hists[i], cv2.HISTCMP_BHATTACHARYYA)

    # ── a cover frame at the very start (template thumbnail): one or two frames unlike what follows
    start = 0
    for k in (1, 2):
        if n > k + 3 and H[k] > 0.45 and C[k] > 0.4 and H[k + 1] < 0.2 and C[k + 1] < 0.2:
            start = k
            break

    # ── dips through black: a low valley between two brighter levels
    floor = float(np.percentile(Y[start:], 2))
    win = int(round(fps * 1.0))
    dips: list[dict[str, Any]] = []
    i = start + 1
    while i < n - 1:
        if Y[i] <= Y[i - 1] and Y[i] <= Y[i + 1] and Y[i] <= floor + 14:
            j = i
            while j + 1 < n and abs(Y[j + 1] - Y[i]) < 1.0:   # flat bottom
                j += 1
            bottom = (i + j) // 2
            # the level on each side, but never looking past a DEEPER valley: a dark title card before a real dip
            # through black must not borrow the brightness of the shot after that dip
            lo = max(start, i - win)
            for k in range(i - 1, lo - 1, -1):
                if Y[k] < Y[i] - 1.0:
                    lo = k + 1
                    break
            hi = min(n, j + win + 1)
            for k in range(j + 1, hi):
                if Y[k] < Y[i] - 1.0:
                    hi = k
                    break
            left = float(Y[lo:i + 1].max())
            right = float(Y[j:hi].max())
            edge_l, edge_r = i - win <= start, j + win >= n - 1
            level = min(left if not edge_l else right, right if not edge_r else left)
            if level - Y[i] > 12 and Y[i] < 0.6 * level:
                a = i
                while a - 1 > start and Y[a - 1] >= Y[a] - 0.3 and Y[a - 1] < left - 0.5:
                    a -= 1
                b = j
                while b + 1 < n and Y[b + 1] >= Y[b] - 0.3 and Y[b + 1] < right - 0.5:
                    b += 1
                # a fade is a smooth ramp. One frame that makes half of the change is a hard cut out of / into black;
                # the slow change after it (photos fading into slots, a picture slowly dimming) belongs to the shot,
                # not to the fade, so the fade ends at that jump
                if b > j:
                    steps = np.diff(Y[j:b + 1])
                    k = int(np.argmax(steps))
                    if steps[k] >= 0.5 * (Y[b] - Y[j]):
                        b = j + k + 1
                if i > a:
                    steps = -np.diff(Y[a:i + 1])
                    k = int(np.argmax(steps))
                    if steps[k] >= 0.5 * (Y[a] - Y[i]):
                        a = a + k
                dips.append({"bottom": bottom, "fade_out": (i - a) / fps, "fade_in": (b - j) / fps, "a": a, "b": b,
                             "end_of_video": j >= n - 2, "start_of_video": i <= start + 1})
            i = j + 1
        else:
            i += 1
    # merge dips closer than the shortest shot (noise in a long dark stretch)
    merged: list[dict[str, Any]] = []
    for d in dips:
        if merged and (d["bottom"] - merged[-1]["bottom"]) / fps < MIN_SHOT_SEC:
            if Y[d["bottom"]] < Y[merged[-1]["bottom"]]:
                merged[-1] = d
            continue
        merged.append(d)
    dips = merged
    in_ramp = np.zeros(n, bool)
    for d in dips:
        in_ramp[d["a"]:d["b"] + 1] = True

    # ── hard cuts and pop-ins
    half = int(round(fps * 0.5))
    cuts: list[int] = []
    pops: list[dict[str, Any]] = []
    for i in range(start + 1, n):
        base = _local_median(D, i, half)
        spike = D[i] > 3 * base + 3
        if not spike:
            continue
        # a cut changes most of the picture; a fixed title or frame on top keeps part of it the same, so ~35% is enough
        # when the colours change too
        if ((H[i] > 0.3 and C[i] >= 0.35) or C[i] >= 0.6) and not in_ramp[i]:
            cuts.append(i)
        elif 0.015 <= C[i] < 0.6 and not in_ramp[i] and not in_ramp[i - 1]:
            mask = (np.abs(gray[i] - gray[i - 1]) > 24).astype(np.uint8)
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
            ys, xs = np.nonzero(mask)
            if len(xs) == 0:
                continue
            fh, fw = mask.shape
            x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
            if i in flash_ends and (x1 - x0) * (y1 - y0) > 0.4 * fw * fh:
                continue  # the frame right after a flash: what changed during the flash, plus leftover light
            # (several things at once, measured as one giant box)
            pops.append({"frame": i, "box": mapper.box(x0 / fw, y0 / fh, (x1 - x0) / fw, (y1 - y0) / fh),
                         "area_pct": _r(C[i] * 100, 1)})

    # ── gradual changes (dissolve, slide, wipe): steady change for a while that ends somewhere else, without a dip
    gradual: list[int] = []
    thr = max(2.0, float(np.median(D[start + 1:])) * 2.5)
    i = start + 1
    while i < n:
        if D[i] > thr and not in_ramp[i] and i not in cuts:
            j = i
            while j + 1 < n and D[j + 1] > thr and not in_ramp[j + 1]:
                j += 1
            if j - i + 1 >= 4:
                before, after = max(start, i - 2), min(n - 1, j + 2)
                if cv2.compareHist(hists[before], hists[after], cv2.HISTCMP_BHATTACHARYYA) > 0.45:
                    gradual.append((i + j) // 2)
            i = j + 1
        else:
            i += 1

    # ── a hard cut just before the end (the admin's trim stopped a few frames into the next picture): end the video at
    # that cut, otherwise the last shot would hold two different pictures
    end_n = n
    tail = [c for c in cuts if n - c < MIN_SHOT_SEC * fps and c - start >= MIN_SHOT_SEC * fps]
    if tail:
        end_n = tail[0]
    # ── shots
    bounds: list[tuple[int, str]] = [(d["bottom"], "dip") for d in dips
                                     if not d["end_of_video"] and not d["start_of_video"] and d["bottom"] < end_n]
    bounds += [(c, "cut") for c in cuts if c < end_n] + [(g, "gradual") for g in gradual if g < end_n]
    bounds.sort()
    clean: list[tuple[int, str]] = []
    rank = {"dip": 3, "cut": 2, "gradual": 1}
    for b in bounds:
        if b[0] - start < MIN_SHOT_SEC * fps or (end_n - b[0]) < MIN_SHOT_SEC * fps:
            continue
        if clean and (b[0] - clean[-1][0]) < MIN_SHOT_SEC * fps:
            if rank[b[1]] > rank[clean[-1][1]]:
                clean[-1] = b
            continue
        clean.append(b)
    edges = [start] + [b[0] for b in clean] + [end_n]
    kinds = ["start"] + [b[1] for b in clean] + ["end"]
    dip_at = {d["bottom"]: d for d in dips}
    first_dip = next((d for d in dips if d["start_of_video"]), None)
    last_dip = next((d for d in dips if d["end_of_video"]), None) if end_n == n else None

    shots: list[dict[str, Any]] = []
    for s in range(len(edges) - 1):
        a, b = edges[s], edges[s + 1]
        enter = {"start": "start", "dip": "from_black", "cut": "cut", "gradual": "gradual"}[kinds[s]]
        exit_ = {"end": "end", "dip": "to_black", "cut": "cut", "gradual": "gradual"}[kinds[s + 1]]
        fade_in = dip_at[a]["fade_in"] if kinds[s] == "dip" else 0.0
        fade_out = dip_at[b]["fade_out"] if kinds[s + 1] == "dip" else 0.0
        if s == 0 and first_dip and first_dip["b"] < b:
            enter, fade_in = "from_black", first_dip["fade_in"] + (first_dip["bottom"] - a) / fps
        if s == len(edges) - 2 and last_dip and last_dip["a"] > a:
            exit_, fade_out = "to_black", (b - last_dip["a"]) / fps
        hold_a = min(b - 1, a + int(round(fade_in * fps)))
        hold_b = max(hold_a, b - 1 - int(round(fade_out * fps)))
        shot_pops = [p for p in pops if a < p["frame"] < b]
        found_reveals = _reveals(gray, hold_a, hold_b, a, fps, mapper)
        built = _builds(gray, hold_a, hold_b, a, fps, mapper)
        if len(built) > len(found_reveals):  # a collage filling up an empty screen (and maybe covered later)
            found_reveals = built
        reveals = [r for r in found_reveals
                   # a one-frame pop-in of the same box is already listed under pops
                   if not any(_iou(r["box"], p["box"]) > 0.5 and abs((p["frame"] - a) / fps - r["t_in_shot"]) < 0.25
                              for p in shot_pops)]
        entries = sorted([{"frame": p["frame"]} for p in shot_pops] + [{"frame": r["_frame"]} for r in reveals],
                         key=lambda e: e["frame"])
        shown = entries if len(entries) <= MAX_POP_TILES else \
            [entries[round(k * (len(entries) - 1) / (MAX_POP_TILES - 1))] for k in range(MAX_POP_TILES)]
        shots.append({
            "n": s + 1, "a": a, "b": b, "hold": (hold_a, hold_b),
            "start": _r(a / fps), "end": _r(b / fps), "duration": _r((b - a) / fps),
            "enter": enter, "exit": exit_, "fade_in": _r(fade_in), "fade_out": _r(fade_out),
            "brightness": round(float(Y[hold_a:hold_b + 1].mean())) if hold_b >= hold_a else round(float(Y[a:b].mean())),
            "pops": [{"t": _r(p["frame"] / fps), "t_in_shot": _r((p["frame"] - a) / fps), "box": p["box"], "area_pct": p["area_pct"]}
                     for p in shot_pops],
            "reveals": [{k: v for k, v in r.items() if not k.startswith("_")} for r in reveals],
            "_pop_frames": [p["frame"] for p in shown],
            "_reveal_frames": {r["_frame"] for r in reveals},
        })

    # ── same scene: a short dip or blink measured as a cut while the screen stays the same (a call screen whose date
    # re-animates). Layers on that screen continue across such a boundary
    for k in range(1, len(shots)):
        pa, pb = shots[k - 1]["hold"]
        ca, cb = shots[k]["hold"]
        fp, fc = (pa + pb) // 2, (ca + cb) // 2
        dist = cv2.compareHist(hists[fp], hists[fc], cv2.HISTCMP_BHATTACHARYYA)
        diff = float(np.abs(gray[fp] - gray[fc]).mean())
        if dist < SAME_SCENE_HIST and diff < SAME_SCENE_DIFF:
            shots[k]["same_scene"] = True

    # ── flashes: a burst of light at a cut (white / orange light leak). It is a TRANSITION, not part of either picture,
    # so the key frames skip it (Claude read a flash frame as "a yellow panel with the date that stays")
    for k in range(len(shots) - 1):
        cur, nxt = shots[k], shots[k + 1]
        c = cur["b"]
        lo, hi = max(cur["a"], c - int(round(FLASH_WINDOW_SEC * fps))), min(nxt["b"], c + int(round(FLASH_WINDOW_SEC * fps)))
        if hi - lo < 2:
            continue
        base = max(float(np.median(Y[cur["a"]:c])), float(np.median(Y[c:nxt["b"]])))
        bright = [i for i in range(lo, hi) if Y[i] > base + FLASH_RISE and Y[i] > FLASH_MIN_Y]
        # the frames just before the cut that already turn bright / coloured belong to the flash too
        warm = [i for i in range(lo, c) if Y[i] > float(np.median(Y[cur["a"]:c])) + FLASH_RISE / 2]
        if not bright:
            continue
        fa, fb = min(bright + warm), max(bright)
        mid = crop[(fa + fb) // 2] if fb < len(crop) else crop[fb]
        b_, g_, r_ = (int(v) for v in mid.reshape(-1, 3).mean(axis=0))
        flash = {"at": _r(c / fps), "from": _r(fa / fps), "to": _r((fb + 1) / fps), "color": f"#{r_:02X}{g_:02X}{b_:02X}"}
        cur["flash_out"] = flash
        nxt["flash_in"] = flash
        ha, hb = cur["hold"]
        if fa > ha:
            cur["hold"] = (ha, max(ha, fa - 1))
        ha, hb = nxt["hold"]
        if fb + 1 < hb:
            nxt["hold"] = (fb + 1, hb)

    # ── pass 2: key frames at a readable size (content area only)
    want: dict[int, None] = {}
    # the time grid: the whole video every `step` s, so Claude sees the ORDER things arrive and how they move (slides,
    # wipes, a collage filling up photo by photo), not only each shot's first / middle / last frame
    slots = TIMELINE_COLS * TIMELINE_ROWS * TIMELINE_SHEETS
    step = max(TIMELINE_MIN_STEP, (end_n - start) / fps / slots)
    timeline = sorted({min(end_n - 1, start + int(round(k * step * fps))) for k in range(slots)
                       if start + k * step * fps < end_n})
    for f in timeline:
        want[f] = None
    for sh in shots:
        ha, hb = sh["hold"]
        for f in (ha, (ha + hb) // 2, hb, *sh["_pop_frames"][:MAX_POP_TILES]):
            want[f] = None
        if hb - ha >= 4:
            want[ha + 1] = None
            want[hb - 1] = None
    big: dict[int, np.ndarray] = {}
    cap = cv2.VideoCapture(path)
    x0s, y0s, ws, hs = box_src
    for _ in range(skip):
        if not cap.grab():
            break
    k = 0
    while k < n:
        ok = cap.grab()
        if not ok:
            break
        if k in want:
            ok, frame = cap.retrieve()
            if ok:
                frame = frame[y0s:y0s + hs, x0s:x0s + ws]
                big[k] = frame
        k += 1
    cap.release()

    # motion of the photo/camera during each hold
    for sh in shots:
        ha, hb = sh["hold"]
        fa, fb = big.get(ha + 1 if hb - ha >= 4 else ha), big.get(hb - 1 if hb - ha >= 4 else hb)
        if fa is not None and fb is not None and hb - ha >= 3:
            ga = cv2.cvtColor(cv2.resize(fa, (180, max(8, round(180 * fa.shape[0] / fa.shape[1])))), cv2.COLOR_BGR2GRAY)
            gb = cv2.cvtColor(cv2.resize(fb, (180, max(8, round(180 * fb.shape[0] / fb.shape[1])))), cv2.COLOR_BGR2GRAY)
            m = _motion(ga, gb)
            secs = max((hb - ha - 2) / fps, 1e-3)
            m["per_sec_pct"] = _r(m["zoom_pct"] / secs, 1)
            sh["motion"] = m
            if m["kind"] != "static" and sh["reveals"]:
                # a zoom / pan changes pixels everywhere: "reveals" there are not real entries
                sh["reveals"] = []
                sh["_pop_frames"] = [f for f in sh["_pop_frames"] if f not in sh["_reveal_frames"]]
        else:
            sh["motion"] = {"kind": "static", "zoom_pct": 0.0, "pan_x": 0, "pan_y": 0, "per_sec_pct": 0.0}

    # photo grids / walls built tile by tile (a 3 x 5 wall of black & white photos filling up), and the shots right after
    # that show the SAME wall (e.g. it turns to colour while a sticker pops on top)
    prev_grid: dict[str, Any] | None = None
    for sh in shots:
        ha, hb = sh["hold"]
        grid = _grid(sh["reveals"]) if sh["motion"]["kind"] == "static" else None
        sat = _saturation(big.get(hb))
        if grid is None and prev_grid is not None:
            # same wall as the shot before: most of the picture is unchanged in gray (colour may come back, a sticker
            # may cover part of it)
            # compared with the END of this shot: its first frames are often mid-transition (a flash, a sticker landing)
            before = gray[shots[sh["n"] - 2]["hold"][1]]
            if float((np.abs(gray[hb] - before) < 20).mean()) >= GRID_SAME_SHARE:
                grid = {**{k: v for k, v in prev_grid.items() if k != "cells"},
                        "cells": [{**c, "t_in_shot": 0.0, "fade": False} for c in prev_grid["cells"]],
                        "continues_from_shot": sh["n"] - 1}
        if grid is not None:
            grid["mono"] = sat is not None and sat < GRID_MONO_SAT
            sh["grid"] = grid
            if grid["mono"] and big.get(hb) is not None:
                texts = _wall_texts(_to_canvas(big[hb], mapper))
                if texts:
                    sh["texts"] = texts
            elif grid.get("continues_from_shot") and shots[sh["n"] - 2].get("texts"):
                sh["texts"] = shots[sh["n"] - 2]["texts"]  # the same wall keeps its title
        prev_grid = grid

    # QR code -> template-app promo card, left out of the design
    for sh in shots:
        ha, hb = sh["hold"]
        text = _qr_text([big.get(f) for f in ((ha + hb) // 2, hb)])
        sh["qr_code"] = bool(text)
        if text:
            sh["qr_text"] = text[:80]
        sh["promo"] = bool(text) and sh["n"] >= len(shots) - 1

    # overlays that stay while the pictures change (a title, a caption over several photos, a frame)
    overlays, closeup_frame = _overlays(shots, big, mapper)

    # ── contact sheets
    images: list[tuple[str, bytes]] = []
    rows: list[np.ndarray] = []
    for sh in shots:
        ha, hb = sh["hold"]
        tiles: list[tuple[str, int]] = [("first", ha), ("middle", (ha + hb) // 2), ("last", hb)]
        tiles += [("pop", f) for f in sh["_pop_frames"][:MAX_POP_TILES]]
        row_tiles = []
        for name, f in tiles:
            img = big.get(f)
            tile = _fit_tile(img) if img is not None else np.zeros((TILE_H, TILE_W, 3), np.uint8)
            _label(tile, f"{f / fps:.2f}s {name}", scale=0.38)
            row_tiles.append(tile)
        while len(row_tiles) < 3 + MAX_POP_TILES:
            row_tiles.append(np.full((TILE_H, TILE_W, 3), 24, np.uint8))
        head = np.zeros((26, len(row_tiles) * (TILE_W + 4), 3), np.uint8)
        motion = sh["motion"]
        text = (f"SHOT {sh['n']}  {sh['start']:.2f}-{sh['end']:.2f}s  in:{sh['enter']} {sh['fade_in']:.2f}s  "
                f"out:{sh['exit']} {sh['fade_out']:.2f}s  motion:{motion['kind']} {motion['zoom_pct']:+.1f}%  "
                f"pops:{len(sh['pops'])} reveals:{len(sh['reveals'])}"
                + ("  QR/PROMO" if sh["qr_code"] else "") + ("  FLASH->" if sh.get("flash_out") else ""))
        cv2.putText(head, text, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (90, 220, 255), 1, cv2.LINE_AA)
        body = np.hstack([np.pad(t, ((0, 0), (0, 4), (0, 0))) for t in row_tiles])
        rows.append(np.vstack([head, body, np.zeros((6, body.shape[1], 3), np.uint8)]))
    for s in range(0, min(len(rows), ROWS_PER_SHEET * MAX_SHEETS), ROWS_PER_SHEET):
        images.append((f"sheet_{s // ROWS_PER_SHEET + 1}.jpg", _jpeg(np.vstack(rows[s:s + ROWS_PER_SHEET]))))
    images += _timeline_sheets(timeline, big, fps)

    # close-up of the overlay (title) over the darkest-background shot it is on, so Claude can read the fonts
    if overlays and closeup_frame is not None:
        xs = [o["box"][0] for o in overlays] + [o["box"][0] + o["box"][2] for o in overlays]
        ys = [o["box"][1] for o in overlays] + [o["box"][1] + o["box"][3] for o in overlays]
        pad = 60
        cx0, cy0, cx1, cy1 = max(0, min(xs) - pad), max(0, min(ys) - pad), min(CANVAS_W, max(xs) + pad), min(CANVAS_H, max(ys) + pad)
        canvas = _to_canvas(closeup_frame, mapper)
        images.append(("overlay_closeup.jpg", _jpeg(canvas[cy0:cy1, cx0:cx1], 90)))
    # a full frame of every shot (longest first, at most MAX_SHOT_FRAMES), for layout, sizes and colours. A plain screen
    # (title card, fake phone screen) also gets measured layout boxes: where each text line / icon is and how tall
    keep = sorted((sh for sh in shots if not sh["promo"]), key=lambda s: s["duration"], reverse=True)[:MAX_SHOT_FRAMES]
    for sh in sorted(keep, key=lambda s: s["n"]):
        f = big.get((sh["hold"][0] + sh["hold"][1]) // 2)
        if f is None:
            continue
        canvas = _to_canvas(f, mapper)
        # a photo wall / collage is not a plain screen: its "panels" would only be tiles and the not-yet-filled black part
        # (Claude drew them as grey and blue rectangles over the photos)
        boxes = None if sh.get("grid") or _photo_area(canvas) > PHOTO_AREA_PLAIN else _layout_boxes(canvas)
        if boxes is not None:
            sh["layout"] = boxes
        images.append((f"frame_shot{sh['n']}.jpg", _jpeg(cv2.resize(canvas, (540, 960), interpolation=cv2.INTER_AREA))))

    for sh in shots:
        for key in ("a", "b", "hold", "_pop_frames", "_reveal_frames"):
            sh.pop(key, None)
    stickers = [(o["sticker"], o.pop("_sticker_png")) for o in overlays if "_sticker_png" in o]
    measurements = {
        "version": MEASURE_VERSION,
        "source": {"width": src_w, "height": src_h, "fps": _r(fps, 3), "frames": n, "duration": _r(duration)},
        "trim": {"start": _r(skip / fps), "end": _r((skip + n) / fps)} if skip or stop is not None else None,
        "content_box": {"x": box_src[0], "y": box_src[1], "w": box_src[2], "h": box_src[3], "aspect": _r(mapper.aspect, 3),
                        "fills_canvas": "exactly (9:16)" if mapper.exact else "scaled to cover 9:16 (edges cropped)",
                        "black_bars": box_src[2] < src_w - 4 or box_src[3] < src_h - 4,
                        # how the area was found: full | bars | blurred | edges | manual, and how sure (0..1)
                        "method": found.method, "confidence": found.confidence, "inner_aspect": found.inner_aspect,
                        "source_aspect": _r(src_w / src_h, 3)},
        "cover_frame_skipped": start > 0,
        # the trim ended a few frames into the next picture: those frames are left out
        "cut_off_tail_sec": _r((n - end_n) / fps) if end_n < n else 0.0,
        "shots": shots,
        "overlays": overlays,
        "beat_flashes": _flash_summary(pulses, start, end_n, fps),
        "usable_duration": _r(sum(s["duration"] for s in shots if not s["promo"])),
    }
    return Result(measurements=measurements, images=images, source_frame=source_frame, stickers=stickers)


def _flash_summary(pulses: list[dict[str, Any]], start: int, end_n: int, fps: float) -> list[dict[str, Any]]:
    """The beat flashes for the design: [{"t", "length", "strength" (0..1), "color", "side"}], seconds like the shots."""
    out = []
    for p in pulses:
        if start <= p["a"] < end_n:
            out.append({"t": _r(p["a"] / fps), "length": _r((p["b"] - p["a"]) / fps),
                        "strength": _r(min(1.0, p["rise"] / 110), 2), "color": p["color"], "side": p["side"]})
    return out


def _timeline_sheets(frames: list[int], big: dict[int, np.ndarray], fps: float) -> list[tuple[str, bytes]]:
    """The whole video on a fixed time grid (8 x 4 small tiles per sheet, time on every tile, read left to right, top to
    bottom), like rea-video's survey: the ORDER things appear, slides / wipes / pops and the rhythm are visible here."""
    tiles = []
    for f in frames:
        img = big.get(f)
        tile = _fit_tile(img, TIMELINE_TILE_W, TIMELINE_TILE_H) if img is not None \
            else np.zeros((TIMELINE_TILE_H, TIMELINE_TILE_W, 3), np.uint8)
        _label(tile, f"{f / fps:.2f}s", scale=0.42)
        tiles.append(np.pad(tile, ((0, 3), (0, 3), (0, 0))))
    per = TIMELINE_COLS * TIMELINE_ROWS
    out = []
    for s in range(0, len(tiles), per):
        chunk = tiles[s:s + per]
        used_rows = -(-len(chunk) // TIMELINE_COLS)
        chunk += [np.full_like(chunk[0], 24)] * (used_rows * TIMELINE_COLS - len(chunk))
        rows = [np.hstack(chunk[r * TIMELINE_COLS:(r + 1) * TIMELINE_COLS]) for r in range(used_rows)]
        out.append((f"timeline_{s // per + 1}.jpg", _jpeg(np.vstack(rows), 84)))
    return out


def _hex(bgr: np.ndarray) -> str:
    b, g, r = (int(v) for v in bgr)
    return f"#{r:02X}{g:02X}{b:02X}"


def _layout_boxes(canvas: np.ndarray) -> list[dict[str, Any]] | None:
    """Text lines and simple elements on a PLAIN screen (canvas px): [{box, color}], top to bottom, plus the screen colour
    first as {"background": "#hex"}. None when the frame is a busy photo (text there is found by the overlay pass)."""
    gray = cv2.cvtColor(canvas, cv2.COLOR_BGR2GRAY)
    grad = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    edges = (grad > 40).astype(np.uint8)
    if edges.mean() > PLAIN_EDGE_SHARE:
        return None
    bg = np.median(canvas.reshape(-1, 3), axis=0)
    # letters of one line join into one blob; separate lines (and words far apart) stay apart
    joined = cv2.morphologyEx(edges * 255, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (41, 7)))
    count, _, stats, _ = cv2.connectedComponentsWithStats(joined)
    out: list[dict[str, Any]] = []
    for i in range(1, count):
        x, y, w, h, area = (int(v) for v in stats[i])
        if h < 12 or w < 12 or h > 700 or w * h > 0.5 * CANVAS_W * CANVAS_H:
            continue
        ink = edges[y:y + h, x:x + w].mean()
        if ink < 0.04:
            continue
        part = canvas[y:y + h, x:x + w].reshape(-1, 3).astype(np.int32)
        # what is right around the line (the screen, or the grey pill a label sits on), so the letters' own colour is found
        x0, y0, x1, y1 = max(0, x - 6), max(0, y - 6), min(CANVAS_W, x + w + 6), min(CANVAS_H, y + h + 6)
        ring = np.concatenate([canvas[y0:y0 + 3, x0:x1].reshape(-1, 3), canvas[y1 - 3:y1, x0:x1].reshape(-1, 3),
                               canvas[y0:y1, x0:x0 + 3].reshape(-1, 3), canvas[y0:y1, x1 - 3:x1].reshape(-1, 3)])
        local = np.median(ring, axis=0) if len(ring) else bg
        far = part[np.abs(part - local).sum(axis=1) > 90]  # the letters' own colour, not what is behind them
        color = _hex(np.median(far, axis=0)) if len(far) > 20 else _hex(np.median(part, axis=0))
        out.append({"box": [x, y, w, h], "color": color})
    out.sort(key=lambda b: (b["box"][1], b["box"][0]))
    return [{"background": _hex(bg)}] + _panels(canvas, bg, [b["box"] for b in out]) + out[:MAX_LAYOUT_BOXES]


def _panels(canvas: np.ndarray, bg: np.ndarray, lines: list[list[int]]) -> list[dict[str, Any]]:
    """Filled shapes on a plain screen (a grey "slide to answer" pill, a round call button, a card): solid areas of one
    colour that differs from the screen. The screen is split into its main colours first (a white button touching a grey
    pill are two shapes), letter strokes are removed (an opening wider than a stroke), and a piece inside a text line
    (the chunky "D" of "December") is not a panel. [{"panel": "round" | "pill" | "box", "box": [...], "color": "#hex"}]"""
    small = cv2.resize(canvas, (CANVAS_W // 4, CANVAS_H // 4), interpolation=cv2.INTER_AREA)
    data = small.reshape(-1, 3).astype(np.float32)
    k = 6
    _, labels, centers = cv2.kmeans(data, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 2,
                                    cv2.KMEANS_PP_CENTERS)
    labels = labels.reshape(small.shape[:2])
    found: list[dict[str, Any]] = []
    for ci in range(k):
        if np.abs(centers[ci] - bg).sum() < 45:  # the screen itself
            continue
        mask = cv2.resize((labels == ci).astype(np.uint8), (CANVAS_W, CANVAS_H), interpolation=cv2.INTER_NEAREST)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
        count, comp, stats, _ = cv2.connectedComponentsWithStats(mask)
        for i in range(1, count):
            x, y, w, h, area = (int(v) for v in stats[i])
            if area < 8000 or w * h > 0.6 * CANVAS_W * CANVAS_H:
                continue
            fill = area / float(w * h)
            if fill < 0.6:
                continue
            # inside a much wider text line: part of a word, not a shape
            if any(lx <= x + 5 and ly <= y + 5 and x + w <= lx + lw + 5 and y + h <= ly + lh + 5 and lw > 1.8 * w
                   for lx, ly, lw, lh in lines):
                continue
            aspect = w / max(1, h)
            kind = "round" if 0.8 <= aspect <= 1.25 and fill < 0.9 else "pill" if aspect > 1.8 and fill < 0.97 else "box"
            found.append({"panel": kind, "box": [x, y, w, h], "color": _hex(centers[ci])})
    # a round button on the end of a pill sits ON it: the pill runs under the button (the pixels hidden by the button were
    # not measured as pill colour)
    for pl in (f for f in found if f["panel"] == "pill"):
        px, py, pw, ph = pl["box"]
        for rd in (f for f in found if f["panel"] == "round"):
            rx, ry, rw, rh = rd["box"]
            if ry < py + ph and py < ry + rh and rx < px + pw and px < rx + rw:
                x0, x1 = min(px, rx - 14), max(px + pw, rx + rw + 14)
                px, pw = x0, x1 - x0
        pl["box"] = [px, py, pw, ph]
    return sorted(found, key=lambda b: (b["box"][1], b["box"][0]))[:6]


def _to_canvas(img: np.ndarray, mapper: _Mapper) -> np.ndarray:
    """A content-area frame drawn on the 1080 x 1920 canvas the same way the measurements are mapped."""
    out = np.zeros((CANVAS_H, CANVAS_W, 3), np.uint8)
    sw, sh = max(1, round(mapper.sx)), max(1, round(mapper.sy))
    scaled = cv2.resize(img, (sw, sh), interpolation=cv2.INTER_AREA)
    ox, oy = round(mapper.ox), round(mapper.oy)
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(CANVAS_W, ox + sw), min(CANVAS_H, oy + sh)
    out[y0:y1, x0:x1] = scaled[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    return out
