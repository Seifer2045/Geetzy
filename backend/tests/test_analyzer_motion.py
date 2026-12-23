"""Analyzer motion graphics (2026-12-07): beat flashes measured and added back as light, collages built photo by photo,
photo-collage frames never read as plain screens, the effects library (frames + light leaks), the name fallback over the
last shot only, and the Opus fast-mode call."""
import io

import cv2
import numpy as np
import pytest
from PIL import Image

from app.reverse import analyze as an
from app.reverse import design
from app.video import overlays
from app.video import shotstack_template as st

FPS = 12.0


def _texture(seed: int, h: int = 160, w: int = 90) -> np.ndarray:
    """A photo-like gray picture: smooth blobs with clear outlines, values 40..160 (room to brighten)."""
    rng = np.random.default_rng(seed)
    small = rng.uniform(40, 160, (h // 10, w // 10)).astype(np.float32)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)


def _photo(seed: int, h: int, w: int) -> np.ndarray:
    """Textured everywhere (a real photo's grain), not flat blocks."""
    rng = np.random.default_rng(seed)
    return np.clip(_texture(seed, h, w) + rng.normal(0, 12, (h, w)), 30, 230).astype(np.float32)


def _bgr(g: np.ndarray, tint=(1.0, 1.0, 1.0)) -> np.ndarray:
    return np.clip(np.stack([g * tint[0], g * tint[1], g * tint[2]], axis=-1), 0, 255).astype(np.uint8)


# ───────────────────────────────────────────────────────────── measuring


def test_a_one_frame_burst_of_light_is_a_beat_flash_but_a_cut_is_not():
    pic = _texture(1)
    frames = [pic] * 6
    frames[3] = pic + 50                                          # same outlines, brighter for one frame
    colour = [_bgr(f) for f in frames]
    colour[3] = _bgr(pic + 50, tint=(0.75, 0.9, 1.0))              # BGR: the added light is warm (more red)
    found = an._pulses(np.stack(frames), colour, FPS)
    assert len(found) == 1 and found[0]["a"] == 3 and found[0]["b"] == 4 and found[0]["rise"] >= 40
    r, g, b = (int(found[0]["color"][i:i + 2], 16) for i in (1, 3, 5))
    assert r > b                                                   # warm light, matched to a warm leak later
    assert overlays.nearest_colour(found[0]["color"]) in ("warm", "gold", "white")

    cut = [pic] * 3 + [_texture(2) + 50] + [pic] * 2               # brighter AND new outlines = a different picture
    assert an._pulses(np.stack(cut), [_bgr(f) for f in cut], FPS) == []
    lasting = [pic] * 3 + [pic + 50] * 8                           # brighter and stays: a fade / a new look, not a flash
    assert an._pulses(np.stack(lasting), [_bgr(f) for f in lasting], FPS) == []


def test_a_flash_from_one_side_reports_that_side():
    pic = _texture(3)
    lit = pic.copy()
    lit[:, :30] += 60                                              # only the left third lights up
    frames = [pic, pic, pic, lit, pic, pic]
    found = an._pulses(np.stack(frames), [_bgr(f) for f in frames], FPS)
    assert len(found) == 1 and found[0]["side"] == "left"


def test_photo_collage_counts_as_photos_but_text_on_a_plain_screen_does_not():
    collage = np.zeros((1920, 1080, 3), np.uint8)
    rng = np.random.default_rng(4)
    collage[100:1000, 60:1020] = rng.integers(0, 255, (900, 960, 3), dtype=np.uint8)
    assert an._photo_area(collage) > an.PHOTO_AREA_PLAIN
    plain = np.full((1920, 1080, 3), 20, np.uint8)
    for y in (300, 700, 1100):
        cv2.putText(plain, "Happy Birthday", (120, y), cv2.FONT_HERSHEY_SIMPLEX, 3, (255, 255, 255), 6)
    cv2.rectangle(plain, (200, 1400), (880, 1600), (200, 60, 120), -1)   # a flat panel is not a photo either
    assert an._photo_area(plain) < an.PHOTO_AREA_PLAIN


def test_a_collage_filling_an_empty_screen_is_measured_piece_by_piece_even_when_covered_later():
    h, w = 160, 90
    empty = np.full((h, w), 10, np.float32)
    pieces = [(10, 10, 35, 40), (50, 10, 35, 40), (10, 60, 35, 40), (50, 60, 35, 40)]   # x, y, w, h: a 2 x 2 collage
    frames = []
    for k in range(36):
        f = empty.copy()
        for n, (x, y, bw, bh) in enumerate(pieces):
            if k >= 4 + 5 * n:                                     # a new photo every 5 frames
                f[y:y + bh, x:x + bw] = _photo(10 + n, bh, bw)
        if k >= 30:
            f[:, :] = 200                                          # a band slides over everything at the end
        frames.append(f)
    gray = np.stack(frames)
    found = an._builds(gray, 0, len(gray) - 1, 0, FPS, an._Mapper(9, 16))
    assert len(found) == 4 and all(r["before"] == "empty" for r in found)
    times = [r["t_in_shot"] for r in found]
    assert times == sorted(times) and times[1] - times[0] == pytest.approx(5 / FPS, abs=0.1)
    first = found[0]["box"]                                        # canvas px of the top-left piece
    assert abs(first[0] - 10 / w * 1080) < 40 and abs(first[1] - 10 / h * 1920) < 60
    # a shot that does not START on an empty screen is no build
    busy = np.stack([_texture(20)] * 12)
    assert an._builds(busy, 0, 11, 0, FPS, an._Mapper(9, 16)) == []


# ───────────────────────────────────────────────────────────── design: effects, pulses, name


def _movie(*clips) -> dict:
    return {"timeline": {"tracks": [{"clips": list(clips)}]}}


PHOTO = {"asset": {"type": "image", "src": "{{photo_1}}"}, "start": 0, "length": 15}


def test_heart_frame_puts_the_photo_exactly_in_its_window_under_the_graphic():
    title = design.text_clip("Happy Birthday", start=0, length=15, top=200, height=150, size=90, font="Montserrat")
    movie = {"timeline": {"tracks": [{"clips": [title]}, {"clips": [dict(PHOTO)]}]}}
    n = design.expand_effects(movie, [{"fx": "heart_frame", "start": 2, "length": 4, "box": [140, 500, 800, 600],
                                       "photo": "{{photo_2}}"}])
    tracks = movie["timeline"]["tracks"]
    assert n == 1 and tracks[0]["clips"][0] is title               # the text stays on top
    frame, photo = tracks[1]["clips"][0], tracks[2]["clips"][0]
    assert overlays.is_overlay_url(frame["asset"]["src"]) == "heart_frame_v1.png" and frame["fit"] == "contain"
    fx, fy, fw, fh = design._clip_box(frame)
    assert (round(fx), round(fw), round(fh)) == (140, 800, 800)   # square graphic: same width, height from its shape
    assert round(fy) == 400                                        # ... centred on the box Claude gave
    wx, wy, ww, wh = overlays.FRAMES["heart_frame"]["window"]
    px, py, pw, ph = design._clip_box(photo)
    assert photo["asset"]["src"] == "{{photo_2}}" and photo["fit"] == "cover"
    assert (round(px), round(py), round(pw), round(ph)) == (round(140 + wx * 800), round(400 + wy * 800), round(ww * 800),
                                                            round(wh * 800))
    assert (photo["start"], photo["length"]) == (2, 4) and photo.get("transition") == frame.get("transition") == {"in": "fade"}
    assert st.validate(movie, photos_min=1, photos_max=5) == []


def test_film_strip_fills_its_windows_one_photo_after_another():
    movie = _movie(dict(PHOTO))
    design.expand_effects(movie, [{"fx": "film_strip", "start": 8, "length": 3, "box": [0, 780, 1080, 360],
                                   "photos": [{"photo": 1, "start": 8}, {"photo": 2, "start": 8.4},
                                              {"photo": 3, "start": 8.8}, {"photo": 4, "start": 9.2},
                                              {"photo": 5, "start": 9.6}]}])     # 5 asked, the strip has 4 windows
    tracks = movie["timeline"]["tracks"]
    frame, photos = tracks[0]["clips"][0], [t["clips"][0] for t in tracks[1:5]]
    assert overlays.is_overlay_url(frame["asset"]["src"]) == "film_strip_v1.png" and len(tracks) == 6
    assert [p["asset"]["src"] for p in photos] == ["{{photo_%d}}" % k for k in (1, 2, 3, 4)]
    assert [p["start"] for p in photos] == [8, 8.4, 8.8, 9.2] and all(p["start"] + p["length"] == 11 for p in photos)
    assert all(p["transition"] == {"in": "fadeFast"} for p in photos)
    lefts = [design._clip_box(p)[0] for p in photos]
    assert lefts == sorted(lefts)                                  # left to right
    assert st.validate(movie, photos_min=1, photos_max=5) == []


def test_light_leak_effect_and_bad_effects():
    movie = _movie(dict(PHOTO))
    n = design.expand_effects(movie, [
        {"fx": "light_leak", "start": 5, "length": 1.5, "side": "right", "color": "#FF66AA", "opacity": 0.5},
        {"fx": "light_leak", "start": 7, "length": 0.3},                    # short: no fade
        {"fx": "polaroid", "start": 1},                                     # no box: skipped
        {"fx": "spaceship", "start": 1, "box": [0, 0, 500, 500]},           # not in the library
        {"fx": "heart_frame", "box": [0, 0, 500, 500]}])                    # no start
    leaks = [t["clips"][0] for t in movie["timeline"]["tracks"][:2]]
    assert n == 2 and leaks[1]["asset"]["src"].endswith("leak_right_pink_v1.png")
    assert leaks[1]["opacity"] == 0.5 and leaks[1]["transition"] == {"in": "fade"} and leaks[1]["fit"] == "cover"
    assert "transition" not in leaks[0]
    assert st.validate(movie, photos_min=1, photos_max=5) == []


def test_measured_beat_flashes_become_short_leaks_on_one_top_track():
    movie = _movie(dict(PHOTO))
    m = {"beat_flashes": [{"t": 1.27, "length": 0.17, "strength": 0.6, "color": "#FFFFFF", "side": "all"},
                          {"t": 0.27, "length": 0.08, "strength": 0.0, "color": "#FFAA70", "side": "left"},
                          {"t": 1.4, "length": 0.1, "strength": 1.0, "color": "#FFFFFF", "side": "all"},
                          {"t": 14.98, "length": 0.1}]}                        # past the end: skipped
    assert design.add_pulses(movie, m) == 3
    clips = movie["timeline"]["tracks"][0]["clips"]
    assert [c["start"] for c in clips] == [0.24, 1.24, 1.37]
    assert clips[0]["asset"]["src"].endswith("leak_left_warm_v1.png") and clips[0]["opacity"] == design.PULSE_MIN_OPACITY
    assert clips[2]["opacity"] == design.PULSE_MAX_OPACITY and all("transition" not in c for c in clips)
    assert clips[1]["start"] + clips[1]["length"] <= clips[2]["start"] + 1e-9   # one track, never overlapping
    assert st.validate(movie, photos_min=1, photos_max=5) == []
    # where Claude already put a light leak, the measured flash is not doubled
    movie = _movie(dict(PHOTO))
    design.expand_effects(movie, [{"fx": "light_leak", "start": 1.0, "length": 1.0}])
    assert design.add_pulses(movie, {"beat_flashes": [{"t": 1.27}, {"t": 5.0}]}) == 1


def test_a_video_without_any_text_gets_the_name_only_over_the_last_shot():
    movie = _movie(dict(PHOTO))
    assert design.add_name_line(movie, last_shot_start=11.0)
    name = movie["timeline"]["tracks"][0]["clips"][0]
    assert name["asset"]["text"] == "{{name}}" and name["start"] == 12.0 and name["start"] + name["length"] == 15
    movie = _movie(dict(PHOTO))
    design.add_name_line(movie)                                   # no shot info: the last 3 s
    assert movie["timeline"]["tracks"][0]["clips"][0]["start"] == 15 - design.NAME_FINALE_SEC


def test_no_text_gap_is_only_asked_for_when_the_video_has_text():
    m = {"shots": [{"n": 1, "start": 0, "end": 6}], "overlays": []}
    movie = _movie(dict(PHOTO))
    assert not any("no text at all" in g for g in design.gaps(movie, m))
    m["shots"][0]["texts"] = [{"box": [100, 100, 800, 120], "color": "#FFFFFF"}]
    assert any("no text at all" in g for g in design.gaps(movie, m))


# ───────────────────────────────────────────────────────────── overlay graphics


def test_overlay_names_colours_and_drawings():
    assert overlays.nearest_colour("#FFB080") == "warm" and overlays.nearest_colour("#8080FF") in ("blue", "purple")
    assert overlays.nearest_colour("nonsense") == "warm" and overlays.nearest_colour(None) == "warm"
    assert overlays.name_of("light_leak", side="up", colour="green") == "leak_all_warm_v1.png"
    assert overlays.is_overlay_url(overlays.url("film_strip_v1.png")) == "film_strip_v1.png"
    assert overlays.is_overlay_url("https://images.unsplash.com/x.png") is None
    for name, kind in (("heart_frame_v1.png", "heart_frame"), ("film_strip_v1.png", "film_strip"),
                       ("polaroid_v1.png", "polaroid")):
        img = Image.open(io.BytesIO(overlays.draw(name))).convert("RGBA")
        assert img.size == overlays.FRAMES[kind]["size"]
        a = np.asarray(img)[..., 3]
        wins = overlays.FRAMES[kind].get("windows") or [overlays.FRAMES[kind]["window"]]
        for wx, wy, ww, wh in wins:                                 # the photo shows through the middle of every window
            cx, cy = int((wx + ww / 2) * img.width), int((wy + wh / 2) * img.height)
            assert a[cy, cx] < 40
        assert a.max() >= 240                                       # ... and the frame itself is (nearly) solid
    leak = np.asarray(Image.open(io.BytesIO(overlays.draw("leak_left_warm_v1.png"))).convert("RGBA"))[..., 3]
    h, w = leak.shape
    assert leak[:, : w // 4].mean() > 3 * leak[:, -w // 4:].mean()  # bright on its side, fading out across the picture


def test_ensure_in_uploads_each_used_overlay_once(monkeypatch):
    from app import db
    sent = []
    monkeypatch.setattr(db, "upload_bytes", lambda bucket, path, data, ctype, cache=None: sent.append((bucket, path)))
    movie = _movie(dict(PHOTO))
    design.expand_effects(movie, [{"fx": "light_leak", "start": 1}, {"fx": "light_leak", "start": 3},
                                  {"fx": "polaroid", "start": 2, "box": [200, 400, 600, 720], "photo": 1}])
    assert overlays.ensure_in(movie) == 2
    assert sorted(p for _, p in sent) == ["overlays/leak_all_warm_v1.png", "overlays/polaroid_v1.png"]
