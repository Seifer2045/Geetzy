"""Step 1 of the video analyzer: measure a reference video with OpenCV. No AI, no network, no cost.

What it finds (all times in seconds, all boxes in pixels of OUR 1080 x 1920 canvas):
- the picture area inside black bars (a 9:16 template exported into a 16:9 frame has bars left and right);
- a one-frame cover at the start (template thumbnails), ignored;
- shots and how they change: hard cut, dip through black (fade out + fade in, with both durations), or a gradual change
  (dissolve / slide / wipe: Grok names it from the pictures);
- pop-ins inside a shot: an element that appears in one frame (grid cells, stickers, text boxes), with its box;
- camera / photo motion during the hold of each shot: zoom in or out (%) and pan (px);
- overlays that stay while the pictures change (a title, a frame): bright pixels that are the same in every shot;
- a QR code (template-app promo end card), so the design leaves that shot out.

It also draws the contact sheets Grok looks at: one row per shot (first / middle / last frame + pop-ins), plus a close-up of
the overlay text so the fonts can be read.

Two passes over the file: pass 1 keeps tiny frames for the signals, pass 2 grabs only the key frames at a readable size.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np

CANVAS_W, CANVAS_H = 1080, 1920
MAX_SECONDS = 31.0             # the admin allows 30 s; a little slack for rounding
SMALL_W = 96                   # pass-1 analysis width (height follows the aspect)
TILE_W, TILE_H = 180, 320      # contact sheet tile (9:16)
ROWS_PER_SHEET = 6
MAX_SHEETS = 3
MAX_POP_TILES = 4              # pop-in frames shown per shot, spread over all of them (the rest are only listed)
MIN_SHOT_SEC = 0.25


class AnalysisError(RuntimeError):
    """A plain-English reason the video cannot be analysed (shown to the admin)."""


@dataclass
class Result:
    measurements: dict[str, Any]
    images: list[tuple[str, bytes]] = field(default_factory=list)  # (file name, JPEG bytes)


# ───────────────────────────────────────────────────────────── helpers
def _r(x: float, n: int = 2) -> float:
    return round(float(x), n)


def _hist(small_bgr: np.ndarray) -> np.ndarray:
    h = cv2.calcHist([small_bgr], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
    return cv2.normalize(h, h).flatten()


def _local_median(x: np.ndarray, i: int, half: int) -> float:
    lo, hi = max(0, i - half), min(len(x), i + half + 1)
    return float(np.median(x[lo:hi]))


def _content_box(maxes: np.ndarray) -> tuple[int, int, int, int]:
    """Bounding box (small-frame coords) of everything that is not a black bar. `maxes` = per-pixel max gray over time."""
    h, w = maxes.shape
    cols = np.where(maxes.max(axis=0) > 28)[0]
    rows = np.where(maxes.max(axis=1) > 28)[0]
    if len(cols) == 0 or len(rows) == 0:
        return 0, 0, w, h
    x0, x1, y0, y1 = int(cols[0]), int(cols[-1]) + 1, int(rows[0]), int(rows[-1]) + 1
    # ignore tiny trims (compression noise at the edge) and absurd ones
    if (x1 - x0) < 0.3 * w or (y1 - y0) < 0.3 * h:
        return 0, 0, w, h
    if x0 <= 1 and x1 >= w - 1:
        x0, x1 = 0, w
    if y0 <= 1 and y1 >= h - 1:
        y0, y1 = 0, h
    return x0, y0, x1 - x0, y1 - y0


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


# ───────────────────────────────────────────────────────────── main
def analyze(path: str) -> Result:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise AnalysisError("Could not open the video. Use an MP4 (H.264) file.")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if not (5 <= fps <= 120):
        fps = 30.0
    src_w, src_h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    # ── pass 1: tiny frames for the signals
    small: list[np.ndarray] = []
    max_frames = int(MAX_SECONDS * fps) + 2
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if not small:
            src_h, src_w = frame.shape[:2]
        sh = max(8, round(SMALL_W * src_h / src_w))
        small.append(cv2.resize(frame, (SMALL_W, sh), interpolation=cv2.INTER_AREA))
        if len(small) > max_frames:
            cap.release()
            raise AnalysisError(f"The video is longer than {int(MAX_SECONDS) - 1} seconds. Trim it first.")
    cap.release()
    n = len(small)
    if n < 10:
        raise AnalysisError("Could not read the video frames. Use an MP4 (H.264) file.")
    duration = n / fps

    gray_full = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in small])
    bx, by, bw, bh = _content_box(gray_full.max(axis=0))
    scale = src_w / SMALL_W
    box_src = [round(bx * scale), round(by * scale), round(bw * scale), round(bh * scale)]
    # The tiny pass measures bars to ~1/96 of the width. A box close to 9:16 is a 9:16 picture: snap it exactly.
    target = CANVAS_W / CANVAS_H
    if box_src[2] < src_w - 4 and abs(box_src[2] / box_src[3] - target) / target < 0.08:
        cx, w916 = box_src[0] + box_src[2] / 2, round(box_src[3] * target)
        box_src[0], box_src[2] = max(0, round(cx - w916 / 2)), min(w916, src_w)
    elif box_src[3] < src_h - 4 and abs(box_src[2] / box_src[3] - target) / target < 0.08:
        cy, h916 = box_src[1] + box_src[3] / 2, round(box_src[2] / target)
        box_src[1], box_src[3] = max(0, round(cy - h916 / 2)), min(h916, src_h)
    bx, by = round(box_src[0] / scale), round(box_src[1] / scale)
    bw, bh = max(8, round(box_src[2] / scale)), max(8, round(box_src[3] / scale))
    mapper = _Mapper(box_src[2], box_src[3])
    crop = [f[by:by + bh, bx:bx + bw] for f in small]
    gray = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in crop]).astype(np.float32)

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
            left = float(Y[max(start, i - win):i + 1].max())
            right = float(Y[j:min(n, j + win + 1)].max())
            edge_l, edge_r = i - win <= start, j + win >= n - 1
            level = min(left if not edge_l else right, right if not edge_r else left)
            if level - Y[i] > 12 and Y[i] < 0.6 * level:
                a = i
                while a - 1 > start and Y[a - 1] >= Y[a] - 0.3 and Y[a - 1] < left - 0.5:
                    a -= 1
                b = j
                while b + 1 < n and Y[b + 1] >= Y[b] - 0.3 and Y[b + 1] < right - 0.5:
                    b += 1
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

    # ── shots
    bounds: list[tuple[int, str]] = [(d["bottom"], "dip") for d in dips if not d["end_of_video"] and not d["start_of_video"]]
    bounds += [(c, "cut") for c in cuts] + [(g, "gradual") for g in gradual]
    bounds.sort()
    clean: list[tuple[int, str]] = []
    rank = {"dip": 3, "cut": 2, "gradual": 1}
    for b in bounds:
        if b[0] - start < MIN_SHOT_SEC * fps or (n - b[0]) < MIN_SHOT_SEC * fps:
            continue
        if clean and (b[0] - clean[-1][0]) < MIN_SHOT_SEC * fps:
            if rank[b[1]] > rank[clean[-1][1]]:
                clean[-1] = b
            continue
        clean.append(b)
    edges = [start] + [b[0] for b in clean] + [n]
    kinds = ["start"] + [b[1] for b in clean] + ["end"]
    dip_at = {d["bottom"]: d for d in dips}
    first_dip = next((d for d in dips if d["start_of_video"]), None)
    last_dip = next((d for d in dips if d["end_of_video"]), None)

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
        shown = shot_pops if len(shot_pops) <= MAX_POP_TILES else \
            [shot_pops[round(k * (len(shot_pops) - 1) / (MAX_POP_TILES - 1))] for k in range(MAX_POP_TILES)]
        shots.append({
            "n": s + 1, "a": a, "b": b, "hold": (hold_a, hold_b),
            "start": _r(a / fps), "end": _r(b / fps), "duration": _r((b - a) / fps),
            "enter": enter, "exit": exit_, "fade_in": _r(fade_in), "fade_out": _r(fade_out),
            "brightness": round(float(Y[hold_a:hold_b + 1].mean())) if hold_b >= hold_a else round(float(Y[a:b].mean())),
            "pops": [{"t": _r(p["frame"] / fps), "t_in_shot": _r((p["frame"] - a) / fps), "box": p["box"], "area_pct": p["area_pct"]}
                     for p in shot_pops],
            "_pop_frames": [p["frame"] for p in shown],
        })

    # ── pass 2: key frames at a readable size (content area only)
    want: dict[int, None] = {}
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
        else:
            sh["motion"] = {"kind": "static", "zoom_pct": 0.0, "pan_x": 0, "pan_y": 0, "per_sec_pct": 0.0}

    # QR code -> template-app promo card, left out of the design
    for sh in shots:
        ha, hb = sh["hold"]
        text = _qr_text([big.get(f) for f in ((ha + hb) // 2, hb)])
        sh["qr_code"] = bool(text)
        if text:
            sh["qr_text"] = text[:80]
        sh["promo"] = bool(text) and sh["n"] >= len(shots) - 1

    # overlays that stay while the picture changes: bright, same in (nearly) every shot
    overlays: list[dict[str, Any]] = []
    mids = [big.get((sh["hold"][0] + sh["hold"][1]) // 2) for sh in shots if not sh["promo"]]
    mids = [m for m in mids if m is not None]
    if len(mids) >= 3:
        ow = 270
        oh = max(8, round(ow * mids[0].shape[0] / mids[0].shape[1]))
        stack = np.stack([cv2.cvtColor(cv2.resize(m, (ow, oh), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for m in mids]).astype(np.float32)
        med = np.median(stack, axis=0)
        same = (np.abs(stack - med) < 14).mean(axis=0)
        raw = (same >= 0.8) & (med > 165)
        mask = cv2.morphologyEx(raw.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        colour = np.median(np.stack([cv2.resize(m, (ow, oh)) for m in mids]), axis=0)
        for c in range(1, count):
            x, y, w, h, area = stats[c]
            if area < 0.0015 * ow * oh or w * h > 0.6 * ow * oh:
                continue
            sel = (labels == c) & raw
            if not sel.any():
                continue
            bgr = colour[sel].mean(axis=0)
            overlays.append({"box": mapper.box(x / ow, y / oh, w / ow, h / oh),
                             "colour": "#{:02X}{:02X}{:02X}".format(int(bgr[2]), int(bgr[1]), int(bgr[0])),
                             "in_shots_pct": round(float(same[sel].mean()) * 100)})
        # one box around all overlay pieces that sit close together (a multi-line title)
        overlays.sort(key=lambda o: o["box"][1])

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
                f"out:{sh['exit']} {sh['fade_out']:.2f}s  motion:{motion['kind']} {motion['zoom_pct']:+.1f}%  pops:{len(sh['pops'])}"
                + ("  QR/PROMO" if sh["qr_code"] else ""))
        cv2.putText(head, text, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (90, 220, 255), 1, cv2.LINE_AA)
        body = np.hstack([np.pad(t, ((0, 0), (0, 4), (0, 0))) for t in row_tiles])
        rows.append(np.vstack([head, body, np.zeros((6, body.shape[1], 3), np.uint8)]))
    for s in range(0, min(len(rows), ROWS_PER_SHEET * MAX_SHEETS), ROWS_PER_SHEET):
        images.append((f"sheet_{s // ROWS_PER_SHEET + 1}.jpg", _jpeg(np.vstack(rows[s:s + ROWS_PER_SHEET]))))

    # close-up of the overlay (title) over the darkest-background shot, so Grok can read the fonts
    if overlays and mids:
        xs = [o["box"][0] for o in overlays] + [o["box"][0] + o["box"][2] for o in overlays]
        ys = [o["box"][1] for o in overlays] + [o["box"][1] + o["box"][3] for o in overlays]
        pad = 60
        cx0, cy0, cx1, cy1 = max(0, min(xs) - pad), max(0, min(ys) - pad), min(CANVAS_W, max(xs) + pad), min(CANVAS_H, max(ys) + pad)
        best = min(mids, key=lambda m: float(m.mean()))
        canvas = _to_canvas(best, mapper)
        images.append(("overlay_closeup.jpg", _jpeg(canvas[cy0:cy1, cx0:cx1], 90)))
    # one full frame at canvas size, for layout and colours
    full = max((sh for sh in shots if not sh["promo"]), key=lambda s: s["duration"], default=None)
    if full:
        f = big.get((full["hold"][0] + full["hold"][1]) // 2)
        if f is not None:
            images.append((f"frame_shot{full['n']}.jpg", _jpeg(cv2.resize(_to_canvas(f, mapper), (540, 960), interpolation=cv2.INTER_AREA))))

    for sh in shots:
        for key in ("a", "b", "hold", "_pop_frames"):
            sh.pop(key, None)
    measurements = {
        "version": 1,
        "source": {"width": src_w, "height": src_h, "fps": _r(fps, 3), "frames": n, "duration": _r(duration)},
        "content_box": {"x": box_src[0], "y": box_src[1], "w": box_src[2], "h": box_src[3], "aspect": _r(mapper.aspect, 3),
                        "fills_canvas": "exactly (9:16)" if mapper.exact else "scaled to cover 9:16 (edges cropped)",
                        "black_bars": box_src[2] < src_w - 4 or box_src[3] < src_h - 4},
        "cover_frame_skipped": start > 0,
        "shots": shots,
        "overlays": overlays,
        "usable_duration": _r(sum(s["duration"] for s in shots if not s["promo"])),
    }
    return Result(measurements=measurements, images=images)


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
