"""Analyzer fidelity: what made the "Birthday is calling" template look nothing like its reference video.
- the call screen was only seen in thumbnails (now: a full frame per shot + measured layout boxes on plain screens);
- an orange/white flash at the cut was read as "a yellow date panel" (now: measured as a flash, frames skip it);
- the date stayed over the photos, a yellow box hid the photo, the name sat on the date (now: safety nets)."""
import cv2
import numpy as np
import pytest

from app.reverse import analyze as an
from app.reverse import design
from app.video import fonts

FPS = 30


def _text(text, start, length, box, size=90, family="Roboto"):
    l, t, w, h = box
    clip = {"asset": {"type": "text", "text": text, "font": {"family": family, "size": size, "color": "#FFFFFF"}},
            "start": start, "length": length, "box": [l, t, w, h]}
    design.apply_box(clip)
    return clip


# ───────────────────────────────────────────────────────────── measuring
def _call_screen(w=1080, h=1920):
    img = np.full((h, w, 3), (22, 22, 20), np.uint8)
    cv2.putText(img, "Birthday", (330, 330), cv2.FONT_HERSHEY_SIMPLEX, 3, (230, 230, 230), 6, cv2.LINE_AA)
    cv2.putText(img, "1", (500, 640), cv2.FONT_HERSHEY_SIMPLEX, 4, (250, 250, 250), 14, cv2.LINE_AA)
    cv2.putText(img, "DECEMBER", (110, 850), cv2.FONT_HERSHEY_SIMPLEX, 5, (245, 245, 240), 18, cv2.LINE_AA)
    cv2.circle(img, (240, 1530), 100, (240, 240, 240), -1)
    return img


def test_a_plain_screen_gets_layout_boxes_and_a_photo_does_not():
    boxes = an._layout_boxes(_call_screen())
    assert boxes[0] == {"background": "#141616"}
    tall = sorted((b["box"] for b in boxes[1:]), key=lambda b: -b[2])
    month = tall[0]
    assert month[2] > 700 and 100 < month[3] < 220            # the big month line: wide and tall, as drawn
    assert all(b["color"].startswith("#F") or b["color"].startswith("#E") for b in boxes[1:])  # light ink, not the screen
    rnd = np.random.default_rng(3)
    photo = cv2.resize(rnd.integers(0, 255, (240, 135, 3), dtype=np.uint8), (1080, 1920), interpolation=cv2.INTER_NEAREST)
    assert an._layout_boxes(photo) is None


@pytest.fixture(scope="module")
def flash_video(tmp_path_factory):
    """9:16, 3 s: 0-1.5 s a call screen, then an orange -> white flash over the cut, then a busy photo."""
    w, h = 270, 480
    path = str(tmp_path_factory.mktemp("flash") / "flash.mp4")
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (w, h))
    screen = cv2.resize(_call_screen(), (w, h), interpolation=cv2.INTER_AREA)
    rnd = np.random.default_rng(5)
    photo = cv2.resize(rnd.integers(0, 180, (60, 34, 3), dtype=np.uint8), (w, h), interpolation=cv2.INTER_CUBIC)
    for i in range(int(3.0 * FPS)):
        t = i / FPS
        if t < 1.4:
            frame = screen
        elif t < 1.5:
            frame = np.full((h, w, 3), (20, 110, 230), np.uint8)    # orange (BGR)
        elif t < 1.6:
            frame = np.full((h, w, 3), (235, 245, 250), np.uint8)   # white burst
        else:
            frame = photo
        out.write(frame)
    out.release()
    return path


def test_a_flash_at_a_cut_is_measured_and_every_shot_gets_a_full_frame(flash_video):
    r = an.analyze(flash_video)
    shots = r.measurements["shots"]
    assert len(shots) >= 2
    flashed = [s for s in shots if s.get("flash_out")]
    assert flashed, shots
    f = flashed[0]["flash_out"]
    assert 1.2 <= f["from"] <= 1.5 and 1.45 <= f["to"] <= 1.8
    names = [n for n, _ in r.images]
    assert sum(n.startswith("frame_shot") for n in names) >= 2       # not only the longest shot
    assert shots[0].get("layout"), "the call screen is a plain screen: it gets layout boxes"


# ───────────────────────────────────────────────────────────── safety nets
MEASURED = {"shots": [{"n": 1, "start": 0, "end": 2.07}, {"n": 2, "start": 2.07, "end": 9.8}], "overlays": []}


def test_text_from_a_title_card_does_not_run_over_the_photos_after_it():
    date = _text("{{birth_month}}", 0, 9.8, [100, 700, 880, 200])
    name = _text("{{name}}", 0, 9.8, [100, 1000, 880, 150])
    movie = {"timeline": {"tracks": [{"clips": [date, name]}]}}
    assert design.keep_in_shots(movie, MEASURED) == 1
    assert date["length"] == 2.07 and name["length"] == 9.8          # the name line may stay
    # a measured overlay across the cut is a real title: it stays
    date2 = _text("Happy Birthday", 0, 9.8, [100, 700, 880, 200])
    m2 = {**MEASURED, "overlays": [{"start": 0, "end": 9.8}]}
    assert design.keep_in_shots({"timeline": {"tracks": [{"clips": [date2]}]}}, m2) == 0 and date2["length"] == 9.8


def test_a_solid_shape_over_a_photo_moves_behind_it_but_a_tint_stays():
    photo = {"asset": {"type": "image", "src": "{{photo_1}}"}, "start": 2.07, "length": 7.73, "fit": "cover", "box": [0, 720, 540, 1140]}
    design.apply_box(photo)
    panel = {"asset": {"type": "shape", "shape": "rectangle", "fill": {"color": "#FFCC00", "opacity": 0.95}},
             "start": 2.07, "length": 7.73, "box": [0, 720, 540, 1140]}
    design.apply_box(panel)
    tint = {"asset": {"type": "shape", "shape": "rectangle", "fill": {"color": "#000000", "opacity": 0.3}},
            "start": 2.07, "length": 7.73}
    movie = {"timeline": {"tracks": [{"clips": [tint]}, {"clips": [photo, panel]}]}}
    assert design.shapes_under_photos(movie) == 1
    tracks = movie["timeline"]["tracks"]
    assert tracks[0]["clips"] == [tint] and tracks[1]["clips"] == [photo] and tracks[2]["clips"] == [panel]


def test_the_added_name_line_avoids_the_date_and_other_text():
    birthday = _text("Birthday", 0, 2.07, [330, 270, 420, 110], size=110)
    day = _text("{{birth_day}}", 0, 2.07, [470, 520, 140, 180], size=150)
    month = _text("{{birth_month}}", 0, 2.07, [80, 690, 920, 220], size=210)
    calling = _text("is calling...", 0, 2.07, [380, 380, 320, 60], size=40)
    movie = {"timeline": {"tracks": [{"clips": [birthday, day, month, calling]}]}}
    assert design.add_name_line(movie)
    name = movie["timeline"]["tracks"][0]["clips"][0]
    assert name["asset"]["text"] == "{{name}}"
    assert name["asset"]["font"]["family"] == "Roboto"           # copied from "Birthday", not from the date
    nb = design._clip_box(name)
    for other in (birthday, day, month, calling):
        assert design._overlap_area(nb, design._clip_box(other)) <= 0.05 * nb[2] * nb[3]


def test_fonts_come_from_the_checked_library():
    movie = {"timeline": {"fonts": [{"src": "https://github.com/google/fonts/raw/main/ofl/montserrat/Montserrat%20SemiBold.ttf"}],
                          "tracks": [{"clips": [_text("1", 0, 2, [470, 520, 140, 180], family="Lilita One"),
                                                _text("x", 0, 2, [0, 0, 200, 80], family="Montserrat SemiBold")]}]}}
    assert fonts.add_links(movie) == ["Lilita One"]
    assert movie["timeline"]["fonts"] == [{"src": fonts.LIBRARY["Lilita One"]}]   # the built-in Montserrat needs no link
    assert "Lilita One" in fonts.FAMILIES and "Montserrat SemiBold" in fonts.FAMILIES
    assert "Lilita One" in design.SYSTEM                                            # Claude is told which families exist


def test_a_blink_on_the_same_screen_is_not_a_scene_change():
    measured = {"shots": [{"n": 1, "start": 0, "end": 1.3}, {"n": 2, "start": 1.3, "end": 2.07, "same_scene": True},
                          {"n": 3, "start": 2.07, "end": 9.8}], "overlays": []}
    pill = _text("slide to answer", 0, 2.07, [420, 1500, 300, 60])
    stretched = _text("{{birth_day}}", 0, 9.8, [470, 520, 140, 180])
    movie = {"timeline": {"tracks": [{"clips": [pill, stretched]}]}}
    assert design.keep_in_shots(movie, measured) == 1
    assert pill["length"] == 2.07                    # the call screen goes on across the blink at 1.3 s
    assert stretched["length"] == 2.07               # but stops where the photo starts


def test_claude_font_links_are_replaced_by_the_library_and_weights_are_understood():
    movie = {"timeline": {"tracks": [{"clips": [_text("x", 0, 2, [0, 0, 300, 90], family="Poppins Bold")]}]}}
    assert fonts.normalise_families(movie) == ["Poppins Bold -> Poppins"]
    fonts.add_links(movie)
    assert movie["timeline"]["fonts"] == [{"src": fonts.LIBRARY["Poppins"]}]


# ───────────────────────────────────────────────────────────── text fitting, flash, second look
CALL = {"shots": [
    {"n": 1, "start": 0, "end": 2.07, "flash_out": {"at": 2.07, "from": 1.97, "to": 2.17, "color": "#DD6813"},
     "layout": [{"background": "#141616"}, {"box": [363, 273, 390, 91], "color": "#E8E6E6"},
                {"box": [505, 540, 65, 110], "color": "#FCFDFD"}, {"box": [105, 699, 797, 156], "color": "#F7F7F1"},
                {"box": [139, 1430, 208, 213], "color": "#F8F8F0"}, {"box": [843, 1819, 126, 15], "color": "#676969"}]},
    {"n": 2, "start": 2.07, "end": 9.8, "flash_in": {"at": 2.07}}], "overlays": []}


def test_a_text_on_a_measured_box_gets_the_size_that_fills_it():
    from PIL import ImageFont
    month = _text("{{birth_month}}", 0, 2.07, [105, 699, 797, 156], size=60, family="Anton")
    movie = {"timeline": {"tracks": [{"clips": [month]}]}}
    assert design.fit_text(movie, CALL) == 1
    size = month["asset"]["font"]["size"]
    x0, y0, x1, y1 = ImageFont.load_default(size=size).getbbox("December")
    assert abs((x1 - x0) - 797) <= 12 or abs((y1 - y0) - 156) <= 6          # the word fills the measured box
    cx = design._clip_box(month)[0] + design._clip_box(month)[2] / 2
    assert abs(cx - (105 + 797 / 2)) < 2                                         # centred where it was measured
    assert design.fit_text(movie, CALL) == 0                                     # already right: left alone
    photo_text = _text("happy b'day", 3, 2, [100, 300, 300, 50], size=30)
    assert design.fit_text({"timeline": {"tracks": [{"clips": [photo_text]}]}}, CALL) == 0   # no layout on photo shots


def test_a_measured_flash_is_added_once():
    movie = {"timeline": {"tracks": [{"clips": [_text("1", 0, 2.07, [505, 540, 65, 110])]}]}}
    assert design.add_flashes(movie, CALL) == 1
    flash = movie["timeline"]["tracks"][0]["clips"][0]
    assert flash["asset"]["fill"]["color"] == "#DD6813" and flash["start"] == 1.97
    assert "transition" not in flash and flash["length"] >= 0.25     # a fade would be longer than the flash: never seen
    assert design.add_flashes(movie, CALL) == 0


def test_gaps_name_what_is_still_missing():
    photo = {"asset": {"type": "image", "src": "{{photo_1}}"}, "start": 2.07, "length": 7.73, "fit": "cover"}
    movie = {"timeline": {"tracks": [{"clips": [_text("{{birth_month}}", 0, 2.07, [105, 699, 797, 156])]},
                                     {"clips": [photo]}]}}
    missing = design.gaps(movie, CALL)
    assert any("[363, 273, 390, 91]" in g for g in missing)                 # "Birthday" line not rebuilt
    assert any("[139, 1430, 208, 213]" in g for g in missing)               # the green call button
    assert not any("[105, 699, 797, 156]" in g for g in missing)            # the month is there
    assert not any("[843, 1819" in g for g in missing)                      # the creator handle is not asked for
    assert any("shot 2" in g and "no text at all" in g for g in missing)    # the photo shot has no text


def test_the_second_look_is_used_only_when_it_is_better(monkeypatch):
    import json
    from app.providers import claude
    from app.reverse import service

    photo = {"asset": {"type": "image", "src": "{{photo_1}}"}, "start": 2.07, "length": 7.73, "fit": "cover"}

    def reply(clips):
        return json.dumps({"breakdown": {"notes": []}, "form": {"name": "Call", "style": "genz"}, "persistent_clips": [],
                           "template": {"timeline": {"tracks": [{"clips": clips}, {"clips": [photo]}]}}})

    thin = reply([{"asset": {"type": "text", "text": "{{name}}", "font": {"family": "Roboto", "size": 60}},
                   "start": 0, "length": 2.07, "box": [105, 699, 797, 156]}])
    full = reply([{"asset": {"type": "text", "text": t, "font": {"family": "Roboto", "size": 60}}, "start": s, "length": ln, "box": b}
                  for t, s, ln, b in [("{{name}}", 0, 2.07, [105, 699, 797, 156]), ("Birthday", 0, 2.07, [363, 273, 390, 91]),
                                      ("1", 0, 2.07, [505, 540, 65, 110]), ("O", 0, 2.07, [139, 1430, 208, 213]),
                                      ("happy b'day", 3, 6, [100, 300, 300, 50])]])
    first = design.build(thin, measurements=CALL, bpm=None)
    calls = []
    monkeypatch.setattr(claude, "chat_json", lambda system, msgs, **k: calls.append(msgs) or full)
    monkeypatch.setattr(service, "_log_ai", lambda *a: None)
    better = service._review(first, thin, [{"role": "user", "content": "x"}], CALL, {}, "claude", __import__("time").monotonic())
    assert len(calls) == 1 and "CHECK YOUR TEMPLATE" in calls[0][-1]["content"]
    assert len(design.gaps(better.movie, CALL)) < len(design.gaps(first.movie, CALL))
    assert any("Second look: added" in n for n in better.breakdown["notes"])
    # a worse answer is ignored
    monkeypatch.setattr(claude, "chat_json", lambda system, msgs, **k: thin)
    kept = service._review(first, thin, [], CALL, {}, "claude", __import__("time").monotonic())
    assert kept is first


def test_a_pill_and_a_round_button_are_measured_as_panels():
    img = np.full((1920, 1080, 3), (22, 22, 20), np.uint8)
    cv2.rectangle(img, (250, 1430), (930, 1650), (78, 74, 77), -1)        # grey pill body
    cv2.circle(img, (250, 1540), 110, (78, 74, 77), -1)                   # its round left end
    cv2.circle(img, (930, 1540), 110, (78, 74, 77), -1)
    cv2.circle(img, (250, 1540), 98, (240, 246, 246), -1)                 # white call button on its left end
    cv2.putText(img, "DECEMBER", (110, 850), cv2.FONT_HERSHEY_SIMPLEX, 5, (245, 245, 240), 40, cv2.LINE_AA)  # chunky word
    panels = [b for b in an._layout_boxes(img) if "panel" in b]
    kinds = sorted(b["panel"] for b in panels)
    assert kinds == ["pill", "round"], panels
    pill = next(b for b in panels if b["panel"] == "pill")["box"]
    assert pill[0] <= 160 and pill[0] + pill[2] >= 1020                  # the pill runs under the button
    assert not any(b["box"][1] < 1000 for b in panels)                   # no letter of the word counts as a panel


def test_a_text_box_too_small_for_its_word_is_enlarged_and_duplicates_go():
    from PIL import ImageFont
    small = _text("happy b'day", 3, 6, [100, 300, 140, 32], size=36)
    movie = {"timeline": {"tracks": [{"clips": [small]}]}}
    assert design.text_room(movie) == 1
    f = ImageFont.load_default(size=36)
    assert small["asset"]["width"] >= f.getbbox("happy b'day")[2] - f.getbbox("happy b'day")[0]
    assert small["asset"]["height"] >= 36
    assert design.text_room(movie) == 0
    a = _text("slide to answer", 0, 2.07, [420, 1500, 400, 60], size=44)
    b = _text("slide to answer", 1.3, 0.77, [440, 1500, 420, 80], size=60)
    other = _text("Message", 0, 2.07, [740, 1280, 200, 50])
    dup = {"timeline": {"tracks": [{"clips": [a, b, other]}]}}
    assert design.drop_duplicates(dup) == 1
    assert dup["timeline"]["tracks"][0]["clips"] == [a, other]


def test_a_flash_over_a_screen_of_the_same_size_is_not_a_duplicate():
    cw, ch = 1080, 1920
    screen = {"asset": {"type": "shape", "shape": "rectangle", "width": cw, "height": ch, "fill": {"color": "#141616", "opacity": 1}},
              "start": 0, "length": 2.07}
    movie = {"timeline": {"tracks": [{"clips": [screen]}]}}
    assert design.add_flashes(movie, CALL) == 1
    assert design.drop_duplicates(movie) == 0
    assert len([c for t in movie["timeline"]["tracks"] for c in t["clips"]]) == 2
