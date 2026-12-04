"""Poster frames for cards (template + library) and the library's card links."""
import os
import tempfile

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app import db as db_mod
from app import main
from app.api import gifts as gifts_api
from app.auth import AuthUser, current_user
from app.video.poster import poster_jpg


def _video(frames: list[np.ndarray], fps: int = 10) -> bytes:
    fd, path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)
    h, w = frames[0].shape[:2]
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for f in frames:
        out.write(f)
    out.release()
    data = open(path, "rb").read()
    os.remove(path)
    return data


def test_poster_skips_black_frames_and_keeps_the_detailed_one():
    black = np.zeros((320, 180, 3), np.uint8)
    rng = np.random.default_rng(1)
    busy = rng.integers(40, 220, (320, 180, 3), dtype=np.uint8)  # lots of detail = a photo with text
    data = _video([black] * 20 + [busy] * 20 + [black] * 10)
    jpg = poster_jpg(data)
    assert jpg and jpg[:2] == b"\xff\xd8"
    img = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
    assert img.shape[:2] == (320, 180)  # narrower than POSTER_WIDTH: not upscaled
    assert img.mean() > 60  # not the black frame


def test_poster_is_shrunk_to_card_size():
    frame = np.full((1920, 1080, 3), 128, np.uint8)
    cv2.putText(frame, "Happy Birthday", (100, 900), cv2.FONT_HERSHEY_SIMPLEX, 4, (255, 255, 255), 8)
    img = cv2.imdecode(np.frombuffer(poster_jpg(_video([frame] * 5)), np.uint8), cv2.IMREAD_COLOR)
    assert img.shape[:2] == (960, 540)


def test_poster_of_broken_bytes_is_none():
    assert poster_jpg(b"not a video") is None


class _Bucket:
    def __init__(self, existing: set[str]):
        self.existing = existing
        self.calls = 0

    def create_signed_urls(self, paths, seconds):
        self.calls += 1
        return [{"path": p, "error": None if p in self.existing else "not found",
                 "signedURL": f"https://s/{p}?t" if p in self.existing else None} for p in paths]


class _Db:
    def __init__(self, bucket):
        self.storage = type("S", (), {"from_": lambda _s, _b: bucket})()


def test_signed_urls_is_one_request_and_leaves_out_missing_files(monkeypatch):
    bucket = _Bucket({"u/g1/preview.mp4", "u/g1/poster.jpg"})
    monkeypatch.setattr(db_mod, "db", lambda: _Db(bucket))
    out = db_mod.signed_urls("gift-media", ["u/g1/preview.mp4", "u/g1/poster.jpg", "u/g2/poster.jpg", "u/g1/preview.mp4", ""])
    assert out == {"u/g1/preview.mp4": "https://s/u/g1/preview.mp4?t", "u/g1/poster.jpg": "https://s/u/g1/poster.jpg?t"}
    assert bucket.calls == 1
    assert db_mod.signed_urls("gift-media", []) == {}


class _Query:
    def __init__(self, rows):
        self.data = rows

    def __getattr__(self, _name):
        return lambda *a, **k: self

    def execute(self):
        return self


def _row(gid, status, *, preview=None, hd=None, output="song_video"):
    return {"id": gid, "code": gid.upper(), "user_id": "u1", "recipient_name": "Priya", "occasion": "birthday",
            "status": status, "progress": 0.5, "created_at": "2026-11-29T10:00:00Z", "preview_path": preview, "hd_path": hd,
            "templates": {"name": "Confetti Pop", "color_from": "#111111", "color_to": "#222222", "output_type": output,
                          "thumb_path": "templates/T1/poster_1.jpg"}}


def test_library_cards_get_a_picture_and_the_right_video(monkeypatch):
    rows = [
        _row("g1", "preview_ready", preview="u1/g1/preview.mp4"),             # poster exists
        _row("g2", "paid", preview="u1/g2/preview.mp4", hd="u1/g2/hd.mp4"),   # older gift: no poster
        _row("g3", "rendering"),
        _row("g4", "preview_ready", preview="u1/g4/preview.jpg", hd="u1/g4/full.jpg", output="image"),
    ]
    monkeypatch.setattr(gifts_api, "db", lambda: type("D", (), {"table": lambda _s, _t: _Query(rows)})())
    asked = []

    def fake_sign(bucket, paths):
        asked.append(paths)
        exists = {"u1/g1/preview.mp4", "u1/g1/poster.jpg", "u1/g2/preview.mp4", "u1/g2/hd.mp4", "u1/g4/preview.jpg"}
        return {p: f"https://s/{p}" for p in paths if p in exists}

    monkeypatch.setattr(gifts_api, "signed_urls", fake_sign)
    main.app.dependency_overrides[current_user] = lambda: AuthUser(id="u1", email=None)
    try:
        items = TestClient(main.app).get("/library").json()
    finally:
        main.app.dependency_overrides.clear()

    assert len(asked) == 1  # one signing request for the whole list
    by = {i["giftId"]: i for i in items}
    template_pic = "/storage/v1/object/public/template-media/templates/T1/poster_1.jpg"
    assert by["g1"]["thumbUrl"] == "https://s/u1/g1/poster.jpg" and by["g1"]["previewUrl"] == "https://s/u1/g1/preview.mp4"
    assert by["g2"]["thumbUrl"].endswith(template_pic) and by["g2"]["previewUrl"] == "https://s/u1/g2/hd.mp4"  # paid -> HD
    assert by["g3"]["thumbUrl"].endswith(template_pic) and by["g3"]["previewUrl"] is None and by["g3"]["status"] == "making"
    assert by["g4"]["thumbUrl"] == by["g4"]["previewUrl"] == "https://s/u1/g4/preview.jpg" and by["g4"]["status"] == "photo"
