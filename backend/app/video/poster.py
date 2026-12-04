"""Poster frame for a rendered MP4: a JPEG the app shows on template and library cards (before / instead of the video).

The clearest of a few sampled frames is used: black or white flashes and soft, empty frames are skipped, so a call screen
or a fade between shots does not become the picture of the template."""
import logging
import os
import tempfile

import cv2

log = logging.getLogger(__name__)

POSTER_WIDTH = 540  # cards are at most ~200 dp wide; 540 px stays sharp on 3x screens
SAMPLE_AT = (0.35, 0.5, 0.2, 0.65, 0.8)  # share of the video length, best guesses first (ties keep the earlier one)
JPEG_QUALITY = 82


def _score(frame) -> float:
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    mean = float(gray.mean())
    if mean < 25 or mean > 235:  # a dip to black or a light flash
        return 0.0
    # detail (sharp edges) plus contrast: a full photo with text beats a plain colour screen
    return float(cv2.Laplacian(gray, cv2.CV_64F).var()) + 10 * float(gray.std())


def poster_jpg(video: bytes, width: int = POSTER_WIDTH) -> bytes | None:
    """JPEG bytes of the best sampled frame, or None if the video cannot be read (never raises)."""
    fd, path = tempfile.mkstemp(suffix=".mp4")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(video)
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            return None
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        best, best_score = None, -1.0
        for share in SAMPLE_AT if frames > 0 else (0.0,):
            if frames > 0:
                cap.set(cv2.CAP_PROP_POS_FRAMES, min(frames - 1, int(frames * share)))
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            score = _score(frame)
            if score > best_score:
                best, best_score = frame, score
        cap.release()
        if best is None:
            return None
        h, w = best.shape[:2]
        if w > width:
            best = cv2.resize(best, (width, round(h * width / w)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", best, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
        return buf.tobytes() if ok else None
    except Exception:  # noqa: BLE001 - a missing poster must never break saving the video
        log.exception("poster frame failed")
        return None
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
