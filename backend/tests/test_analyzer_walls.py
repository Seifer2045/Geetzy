"""Photo walls (a 3 x 5 grid of photos filling up tile by tile), wall titles, sticker overlays and the shared song of a
preview. Made after an anniversary reference came out as one photo + tiny grey text + a white circle instead of a heart."""
import json

import cv2
import numpy as np
import pytest

from app.reverse import analyze as an
from app.reverse import design
from app.services import song_design
from app.studio import service as studio
from app.video import shotstack_template as st

CELL_W, CELL_H = 360, 384


def _reveal(col, row, t, *, w=CELL_W, h=CELL_H):
    return {"t_in_shot": t, "settled_in_shot": t + 0.4, "box": [col * CELL_W, row * CELL_H, w, h], "area_pct": 6.0, "before": "empty"}


def _wall_reveals():
    """13 of 15 tiles seen (one hidden under the title, two arriving together as one tall box)."""
    out, t = [], 0.1
    for row in range(5):
        for col in range(3):
            if (row, col) in ((3, 1), (1, 2)):
                continue
            h = CELL_H * 2 if (row, col) == (0, 2) else CELL_H
            out.append(_reveal(col, row, round(t, 2), h=h))
            t += 0.5
    return out


# ───────────────────────────────────────────────────────────── measuring
def test_reveals_snap_to_a_full_grid_and_hidden_cells_get_a_time():
    g = an._grid(_wall_reveals())
    assert (g["cols"], g["rows"], g["cell"]) == (3, 5, [360, 384])
    cells = {(c["row"], c["col"]): c for c in g["cells"]}
    assert len(cells) == 15 and cells[(1, 1)]["box"] == [0, 0, 360, 384]
    assert cells[(2, 3)]["t_in_shot"] == cells[(1, 3)]["t_in_shot"]  # covered by the tall box
    hidden = cells[(4, 2)]
    assert not hidden["seen"] and cells[(4, 1)]["t_in_shot"] < hidden["t_in_shot"] < cells[(4, 3)]["t_in_shot"]


def test_a_few_reveals_or_a_small_collage_are_not_a_wall():
    assert an._grid(_wall_reveals()[:4]) is None
    strip = [{**_reveal(c, 2, 0.2 * c), "box": [c * 270, 800, 270, 300]} for c in range(4)] * 2
    assert an._grid(strip) is None


def test_reveals_are_found_when_a_wall_builds_up_from_black():
    """Almost every pixel changes (it starts black), which used to be thrown away as a zoom / pan."""
    frames, h, w = 60, 170, 96
    gray = np.zeros((frames, h, w), np.float32)
    rng = np.random.default_rng(1)
    for k, (r, c) in enumerate([(r, c) for r in range(5) for c in range(3)]):
        t = 2 + k * 3
        tile = rng.uniform(80, 220, (h // 5, w // 3))
        gray[t:, r * (h // 5):(r + 1) * (h // 5), c * (w // 3):(c + 1) * (w // 3)] = tile
    found = an._reveals(gray, 0, frames - 1, 0, 30.0, an._Mapper(w, h))
    assert len(found) >= 10


def test_titles_over_a_black_and_white_wall_are_measured():
    canvas = np.full((1920, 1080, 3), 110, np.uint8)
    cv2.putText(canvas, "Happy", (420, 740), cv2.FONT_HERSHEY_SCRIPT_COMPLEX, 3, (255, 255, 255), 6)
    cv2.putText(canvas, "1st Anniversary", (250, 860), cv2.FONT_HERSHEY_SIMPLEX, 2.2, (100, 160, 175), 5)  # gold (BGR)
    cv2.rectangle(canvas, (100, 1300), (220, 1500), (250, 250, 250), -1)  # a white shirt: solid, not a text line
    texts = an._wall_texts(canvas)
    assert len(texts) == 2 and texts[0]["box"][1] < texts[1]["box"][1]
    assert texts[0]["color"].startswith("#F") and texts[1]["box"][2] > 400


def test_a_small_overlay_becomes_a_transparent_sticker_but_a_title_does_not():
    mapper = an._Mapper(1080, 1920)
    frames = []
    for k in range(4):
        f = np.full((1920, 1080, 3), 40 + 50 * k, np.uint8)  # the photos under it change
        cv2.circle(f, (540, 1240), 40, (230, 230, 230), -1)   # the heart stays
        frames.append(f)
    png = an._sticker([490, 1190, 100, 100], frames, mapper)
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)
    assert img.shape[2] == 4 and img[img.shape[0] // 2, img.shape[1] // 2, 3] > 200 and img[2, 2, 3] < 50
    assert an._sticker([100, 800, 880, 120], frames, mapper) is None  # wide = a title: stays editable text


# ───────────────────────────────────────────────────────────── design safety nets
def _measurements(sticker=True):
    g = an._grid(_wall_reveals())
    g["mono"] = True
    texts = [{"box": [437, 651, 239, 99], "color": "#FCFCFE"}, {"box": [249, 768, 607, 86], "color": "#AFA164"}]
    shots = [
        {"n": 1, "start": 0.0, "end": 7.9, "grid": g, "texts": texts, "pops": []},
        {"n": 2, "start": 7.9, "end": 9.0, "texts": texts,
         "grid": {**g, "mono": False, "continues_from_shot": 1, "cells": [{**c, "t_in_shot": 0.0, "fade": False} for c in g["cells"]]},
         "pops": [{"box": [90, 1050, 709, 870]}, {"box": [0, 361, 1080, 1559]}]},
        {"n": 3, "start": 9.0, "end": 12.0},
    ]
    overlays = [{"box": [488, 1188, 100, 100], "start": 9.0, "end": 12.0, "colour": "#DAD8D8",
                 **({"sticker": "https://x.supabase.co/storage/v1/object/public/template-media/analyses/a/sticker_1.png"} if sticker else {})}]
    return {"shots": shots, "overlays": overlays, "usable_duration": 12.0}


def _text(text, top, size=60):
    return {"asset": {"type": "text", "text": text, "font": {"family": "Great Vibes", "size": size, "color": "#C3B8BE"},
                      "width": 400, "height": 90}, "start": 0, "length": 7.9, "box": [340, top, 400, 90]}


def _photo(n, start, length, box_=None):
    clip = {"asset": {"type": "image", "src": "{{photo_%d}}" % n}, "start": start, "length": length, "fit": "cover"}
    if box_:
        clip["box"] = box_
    return clip


GROK = {"template": {"timeline": {"background": "#000000", "tracks": [
    {"clips": [_text("{{name}}", 300), _text("Happy", 400)]},
    {"clips": [_text("1st Anniversary", 480, 48)]},
    {"clips": [{"asset": {"type": "shape", "shape": "circle", "fill": {"color": "#DAD8D8", "opacity": 0.9}, "circle": {"radius": 50}},
                "start": 9, "length": 3, "box": [488, 1188, 100, 100]}]},
    {"clips": [_photo(1, 0, 7.9, [0, 1131, 1080, 789]),
               _photo(2, 7.93, 1.07, [90, 1050, 709, 870]), _photo(3, 8.03, 0.97, [0, 361, 1080, 1559]),
               *[_photo(k, 9 + (k - 4), 1, None) for k in range(4, 7)]]},
    {"clips": [{"asset": {"type": "audio", "src": "{{audio}}"}, "start": 0, "length": 12}]},
]}}, "form": {"name": "Anniversary", "song_prompt": "romantic ballad"}, "breakdown": {}}


def _clips(movie):
    return [c for tr in movie["timeline"]["tracks"] for c in tr["clips"]]


def test_a_wall_claude_left_out_is_rebuilt_tile_by_tile():
    d = design.build(json.dumps(GROK), measurements=_measurements(), bpm=None)
    assert d.errors == []
    clips = _clips(d.movie)
    tiles = [c for c in clips if design._is_photo(c) and design._clip_box(c)[2:] == (360, 384)]
    first, second = [c for c in tiles if c["start"] < 7.9], [c for c in tiles if c["start"] >= 7.9]
    assert len(first) == 15 and len(second) == 15
    assert all(c["filter"] == "greyscale" for c in first) and not any("filter" in c for c in second)
    assert sorted(c["start"] for c in first)[0] == pytest.approx(0.1) and any(c.get("transition") == {"in": "fade"} for c in first)
    # Claude's one big photo and the photo covering the whole wall are gone; the sticker-sized photo landing on it stays
    boxes = [tuple(round(v) for v in design._clip_box(c)) for c in clips if design._is_photo(c) and c["start"] < 9]
    assert (0, 1131, 1080, 789) not in boxes and (0, 361, 1080, 1559) not in boxes and (90, 1050, 709, 870) in boxes
    assert d.form["photos_max"] == 6 and st.validate(d.movie, photos_min=6, photos_max=6) == []


def test_wall_titles_move_to_their_measured_place_and_colour_and_carry_on():
    d = design.build(json.dumps(GROK), measurements=_measurements(), bpm=None)
    texts = {c["asset"]["text"]: c for c in _clips(d.movie) if c["asset"]["type"] == "text"}
    happy, anniv, name = texts["Happy"], texts["1st Anniversary"], texts["{{name}}"]
    for clip, measured in ((happy, [437, 651, 239, 99]), (anniv, [249, 768, 607, 86])):
        x, y, w, h = design._clip_box(clip)
        assert abs(y + h / 2 - (measured[1] + measured[3] / 2)) < 3
    assert happy["asset"]["font"]["color"] == "#FCFCFE" and anniv["asset"]["font"]["color"] == "#AFA164"
    assert anniv["asset"]["font"]["size"] > 48  # sized to fill the measured line
    assert design._clip_box(name)[1] > 768 + 86  # the name sits under the title
    assert happy["start"] + happy["length"] == pytest.approx(9.0)  # the same wall (in colour) keeps its title


def test_a_sticker_replaces_the_shape_claude_drew_for_it():
    d = design.build(json.dumps(GROK), measurements=_measurements(), bpm=None)
    clips = _clips(d.movie)
    assert not any(c["asset"]["type"] == "shape" and c["start"] == 9 for c in clips)
    hearts = [c for c in clips if c["asset"].get("src", "").endswith("sticker_1.png")]
    assert len(hearts) == 1 and hearts[0]["fit"] == "contain" and hearts[0]["length"] == pytest.approx(3.0)
    # no sticker measured: Claude's shape is left alone
    d2 = design.build(json.dumps(GROK), measurements=_measurements(sticker=False), bpm=None)
    assert any(c["asset"]["type"] == "shape" and c["start"] == 9 for c in _clips(d2.movie))


def test_claude_walls_that_are_already_right_are_kept():
    m = _measurements()
    tiles = [_photo(i % 6 + 1, round(c["t_in_shot"], 2), round(7.9 - c["t_in_shot"], 2), c["box"])
             for i, c in enumerate(m["shots"][0]["grid"]["cells"])]
    reply = {**GROK, "template": {"timeline": {"tracks": [{"clips": [_text("Happy", 651)]}, *({"clips": [t]} for t in tiles)]}}}
    movie = design.tidy(json.loads(json.dumps(reply["template"])))
    assert design.build_grids(movie, {"shots": m["shots"][:1]}) == 0


# ───────────────────────────────────────────────────────────── shared song of a preview
def test_a_same_song_preview_makes_the_shared_song_first(monkeypatch):
    saved = {}
    monkeypatch.setattr(song_design, "make", lambda tpl: {"default_song_path": "templates/T/song_1.mp3", "default_song_start_sec": 0,
                                                          "song_instrumental": True, "song_json": {"version": 1}})
    monkeypatch.setattr(song_design, "_set", lambda tid, **f: saved.update(f))
    tpl = song_design.ensure({"id": "T", "song_mode": "fixed", "default_song_path": None, "song_prompt": "romantic ballad"})
    assert tpl["default_song_path"] == "templates/T/song_1.mp3" and saved["song_status"] == "ready"
    with pytest.raises(RuntimeError, match="song should be like"):
        song_design.ensure({"id": "T", "song_mode": "fixed", "default_song_path": None, "song_prompt": " "})
    monkeypatch.setattr(studio, "get_or_make_song", lambda *a, **k: pytest.fail("no per-preview AI call for a shared song"))
    url, _ = studio._sample_song(tpl)
    assert url.endswith("templates/T/song_1.mp3")
