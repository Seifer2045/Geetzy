"""Find the real video inside the uploaded file: a 9:16 picture in a 16:9 (or any other) frame.

Reference videos are often re-uploads: a vertical 9:16 video placed in the middle of a 16:9 frame. The sides can be
  - bars of any colour or a gradient (black, white, brand colour), maybe with a logo / watermark / "subscribe" text;
  - a blurred, zoomed copy of the video itself (the usual Reels -> YouTube look);
  - something else, with only a clear border between it and the video.
Everything after this step (shots, pop-ins, overlays, contact sheets) must look ONLY at the inner picture.

Two signals per column, each taken over ~40 frames spread over the whole video and combined with a MEDIAN over time,
so a short full-width intro or title card cannot break it:
  static  share of the column's pixels whose colour hardly changes          -> bars (any colour, logo included)
  sharp   fine detail (Laplacian)                                         -> a blurred copy is far softer than the video
Each column gets a "side-ness" from them. The box that best splits side columns (outside) from video columns (inside)
wins: 9:16 first, at every x, so off-centre strips are found; another shape only when clearly better. Its borders are then
set to the exact pixel on full-size frames, where detail + motion step from side to video. Letterbox bars (above and
below) are removed only when they are flat, equal, the same colour and leave a standard shape. No AI, no network.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

TARGET = 9 / 16
SAMPLE_W = 320                 # analysis width of the sampled frames
MIN_CONFIDENCE = 0.35          # below this the whole frame is the video
SURE = 0.6                     # at or above this the analyzer goes on without asking the admin
STATIC_MAD = 3.0               # gray levels: a pixel this steady over time is "static"
MIN_SIDE_FRAC = 0.03           # a side narrower than this (share of the width) is not a side
OTHER_ASPECTS = (1.0, 4 / 5, 3 / 4, 2 / 3)


@dataclass(frozen=True)
class Frame:
    box: tuple[int, int, int, int]   # x, y, w, h in source pixels
    method: str                      # full | bars | blurred | edges | manual
    confidence: float                # 0..1
    inner_aspect: float              # w / h of the box

    @property
    def cropped(self) -> bool:
        return self.method not in ("full",)


def _clip(v: float) -> float:
    return float(min(1.0, max(0.0, v)))


def _gray_stack(frames: list[np.ndarray]) -> np.ndarray:
    return np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) if f.ndim == 3 else f for f in frames]).astype(np.float32)


def _profiles(gray: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per-column (static share, sharpness) of a (T, H, W) stack. Medians over time, so short intros do not count."""
    med = np.median(gray, axis=0)
    mad = np.median(np.abs(gray - med), axis=0)
    static = (mad < STATIC_MAD).mean(axis=0)
    lap = np.stack([np.abs(cv2.Laplacian(g, cv2.CV_32F, ksize=3)).mean(axis=0) for g in gray])
    sharp = np.median(lap, axis=0)
    return static, sharp


def _sideness(static: np.ndarray, sharp: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """How much each column looks like a SIDE (0 = video, 1 = side), and its two reasons: bar-like, blur-like."""
    bar = np.clip((static - 0.8) / 0.15, 0, 1)
    ref = float(np.percentile(sharp, 90)) + 1e-3          # the sharpest columns are the real video
    blur = np.clip((0.45 - sharp / ref) / 0.3, 0, 1)
    return np.maximum(bar, blur), bar, blur


def _segment(side: np.ndarray, widths: list[int] | None) -> tuple[int, int, float]:
    """The column range [x0, x1) that best splits 'side' columns (outside) from 'video' columns (inside).

    Cost = side-ness inside + video-ness outside; `widths` limits the box widths (None = any width)."""
    w = len(side)
    c = np.concatenate([[0.0], np.cumsum(side)])
    total = c[-1]
    best = (0, w, float("inf"))
    rng = widths if widths is not None else range(max(2, round(w * 0.2)), round(w * 0.95) + 1)
    for bw in rng:
        if bw < 2 or bw > w:
            continue
        x0 = np.arange(0, w - bw + 1)
        inside = c[x0 + bw] - c[x0]
        outside_video = (w - bw) - (total - inside)
        cost = inside + outside_video
        k = int(np.argmin(cost))
        if cost[k] < best[2]:
            best = (int(x0[k]), int(x0[k] + bw), float(cost[k]))
    return best[0], best[1], best[2] / w


def _best_columns(gray: np.ndarray, height: int) -> tuple[int, int, float, str]:
    """Best (x0, x1, confidence, method) for a picture with sides in a (T, H, W) stack. Prefers a 9:16 box."""
    static, sharp = _profiles(gray)
    side, bar, blur = _sideness(static, sharp)
    w = len(side)
    base = height * TARGET
    x0, x1, cost = _segment(side, sorted({round(base * f) for f in np.linspace(0.97, 1.03, 7)}))
    fx0, fx1, fcost = _segment(side, None)                 # any shape (square, 4:5 …): only when clearly better
    if fcost < cost - 0.03:
        x0, x1, cost = fx0, fx1, fcost
    min_side = max(2, round(w * MIN_SIDE_FRAC))
    sides = ([(0, x0)] if x0 >= min_side else []) + ([(x1, w)] if w - x1 >= min_side else [])
    if not sides:
        return 0, w, 0.0, "full"
    m = max(1, round((x1 - x0) * 0.03))                     # ignore the soft columns right at the border
    inside = float(side[x0 + m:x1 - m].mean()) if x1 - x0 > 2 * m + 1 else 1.0
    out = [float(side[a:b].mean()) for a, b in sides]
    confidence = _clip(min(out) - inside) * _clip(1 - cost * 2)  # every side must look like a side
    out_bar = min(float(bar[a:b].mean()) for a, b in sides)
    out_blur = min(float(blur[a:b].mean()) for a, b in sides)
    method = "bars" if out_bar >= out_blur else "blurred"
    if min(out) < 0.5:
        method = "edges"
    return x0, x1, confidence, method


LETTERBOX_SHAPES = (16 / 9, 9 / 16, 4 / 5, 1.0, 4 / 3, 3 / 4, 2.0, 2.35)


def _rows_trim(gray: np.ndarray) -> tuple[int, int]:
    """(top, bottom) rows of letterbox bars above / below the picture, in the stack's own rows. (0, h) = none.

    Strict on purpose: template videos often have steady flat backgrounds (a gradient, a colour card), which must NOT be
    cut off. Real letterbox bars are steady AND flat along the whole row, equally tall above and below, the same colour
    on both sides, and leave a standard picture shape behind."""
    med = np.median(gray, axis=0)
    mad = np.median(np.abs(gray - med), axis=0)
    row_static = (mad < STATIC_MAD).mean(axis=1)
    row_flat = med.std(axis=1) < 6
    h, w = med.shape
    bar = (row_static >= 0.97) & row_flat
    top = 0
    while top < h * 0.4 and bar[top]:
        top += 1
    bottom = h
    while bottom > h * 0.6 and bar[bottom - 1]:
        bottom -= 1
    min_bar = max(2, round(h * 0.02))
    if top < min_bar or h - bottom < min_bar:
        return 0, h
    if abs(top - (h - bottom)) > max(2, round(h * 0.03)):          # letterboxing is centred
        return 0, h
    if abs(float(med[:top].mean()) - float(med[bottom:].mean())) > 12:  # same colour above and below
        return 0, h
    shape = w / (bottom - top)
    if not any(abs(shape - s) / s < 0.04 for s in LETTERBOX_SHAPES):  # a standard picture shape is left
        return 0, h
    return top, bottom


def _refine(full: list[np.ndarray], x: int, size: int, axis: int) -> int:
    """The exact border near x (source px) on full-size frames: where detail + motion step from 'side' to 'video'.

    axis=1 looks for a column, axis=0 for a row. A strong texture inside the video cannot pull it away, because it
    fits ONE step over the whole window instead of taking the strongest local edge."""
    if len(full) < 2 or x <= 0 or x >= size:
        return x
    reach = max(6, round(size * 0.015))
    lo, hi = max(0, x - reach), min(size, x + reach)
    if hi - lo < 6:
        return x
    grays = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) for f in full]
    win = [g[:, lo:hi] if axis == 1 else g[lo:hi, :].T for g in grays]
    stack = np.stack(win)
    motion = np.abs(stack - np.median(stack, axis=0)).mean(axis=(0, 1))
    detail = np.stack([np.abs(cv2.Laplacian(g, cv2.CV_32F, ksize=3)).mean(axis=0) for g in win]).mean(axis=0)
    f = motion / (motion.max() + 1e-3) + detail / (detail.max() + 1e-3)
    n = len(f)
    c = np.concatenate([[0.0], np.cumsum(f)])
    best_k, best_v = None, 0.0
    for k in range(2, n - 1):
        left, right = c[k] / k, (c[n] - c[k]) / (n - k)
        v = (left - right) ** 2 * k * (n - k) / n ** 2
        if v > best_v:
            best_k, best_v = k, v
    if best_k is None or best_v < 0.005:                  # no clear step: keep the estimate
        return x
    return lo + best_k


def _snap_916(x: int, y: int, w: int, h: int, src_w: int, src_h: int) -> tuple[int, int, int, int]:
    """A box within 2% of 9:16 becomes exactly 9:16, around the same centre."""
    if h > 0 and abs(w / h - TARGET) / TARGET < 0.02:
        cx, nw = x + w / 2, min(src_w, round(h * TARGET))
        x = min(max(0, round(cx - nw / 2)), src_w - nw)
        w = nw
    return x, y, w, h


def detect_frame(samples: list[np.ndarray], full: list[np.ndarray], src_w: int, src_h: int) -> Frame:
    """Where the real video sits in the file. `samples`: frames spread over the video (any size, same shape);
    `full`: a few frames at source size for the exact borders."""
    whole = Frame((0, 0, src_w, src_h), "full", 1.0, src_w / src_h)
    if len(samples) < 3:
        return whole
    sh, sw = samples[0].shape[:2]
    gray = _gray_stack(samples)
    sx, sy = src_w / sw, src_h / sh

    # bars above / below first (also a 9:16 file with a letterboxed picture), then the sides inside them
    top, bottom = _rows_trim(gray)
    inner = gray[:, top:bottom]
    x0, x1, score, method = _best_columns(inner, bottom - top) if (bottom - top) / sw < 1 / TARGET * 0.96 else (0, sw, 0.0, "full")

    if score < MIN_CONFIDENCE:
        x0, x1, method = 0, sw, "full"
    if method == "full" and top == 0 and bottom == sh:
        return whole

    bx0, bx1 = round(x0 * sx), round(x1 * sx)
    by0, by1 = round(top * sy), round(bottom * sy)
    if method != "full":
        bx0, bx1 = _refine(full, bx0, src_w, 1), _refine(full, bx1, src_w, 1)
    if top or bottom != sh:
        by0 = _refine(full, by0, src_h, 0) if top else 0
        by1 = _refine(full, by1, src_h, 0) if bottom != sh else src_h
        if method == "full":
            method, score = "bars", 0.9
    x, y, w, h = _snap_916(bx0, by0, max(1, bx1 - bx0), max(1, by1 - by0), src_w, src_h)
    return Frame((x, y, w, h), method, round(float(score), 2), round(w / h, 3))


def manual(box: list[int] | tuple[int, ...], src_w: int, src_h: int) -> Frame:
    """The admin's own area (source px), clipped to the file."""
    x, y, w, h = (int(v) for v in box)
    x, y = min(max(0, x), src_w - 1), min(max(0, y), src_h - 1)
    w, h = max(1, min(w, src_w - x)), max(1, min(h, src_h - y))
    return Frame((x, y, w, h), "manual", 1.0, round(w / h, 3))
