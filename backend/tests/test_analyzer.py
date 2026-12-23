"""Video analyzer: OpenCV measurements on a synthetic video, Claude's reply -> template (Claude mocked), and the job flow."""
import copy
import json

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import get_settings
from app.providers import claude
from app.reverse import analyze as an
from app.reverse import design
from app.reverse import service
from app.providers import elevenlabs
from app.services import json_fix, song_prompt
from app.video import shotstack_template as st
from app.video import presets

API = TestClient(main.app)
AUTH = {"x-internal-secret": "internal-test"}
FPS = 30


# ───────────────────────────────────────────────────────────── a synthetic reference video
def _photo(seed: int, w: int, h: int) -> np.ndarray:
    rnd = np.random.default_rng(seed)
    noise = rnd.integers(0, 255, (h // 8, w // 8, 3), dtype=np.uint8)
    img = cv2.resize(noise, (w, h), interpolation=cv2.INTER_CUBIC)
    tint = np.array([(seed * 70) % 255, (seed * 130) % 255, (seed * 40 + 90) % 255], np.float32)
    return np.clip(img * 0.5 + tint * 0.5, 0, 255).astype(np.uint8)


@pytest.fixture(scope="module")
def reference(tmp_path_factory):
    """16:9 file with a 9:16 picture in the middle (black bars), 4 s:
    0-1.5 s   2 x 2 grid on black, cells pop in at 0.0, 0.5, 1.0 s, a white 'title' bar always on top
    1.5-2.7 s hard cut to photo A, which fades to black (0.3 s)
    2.7-4.0 s photo B fades up from black (0.3 s), then a hard cut... no: video ends
    """
    W, H, cw, ch = 1280, 720, 405, 720
    x0 = (W - cw) // 2
    path = str(tmp_path_factory.mktemp("ref") / "ref.mp4")
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    cells = [_photo(k, cw // 2, ch // 2) for k in range(1, 5)]
    a, b = _photo(7, cw, ch), _photo(9, cw, ch)

    def title(img):
        cv2.rectangle(img, (cw // 2 - 120, ch // 2 - 30), (cw // 2 + 120, ch // 2 + 30), (255, 255, 255), -1)
        return img

    for i in range(int(4.0 * FPS)):
        t = i / FPS
        pic = np.zeros((ch, cw, 3), np.uint8)
        if t < 1.5:
            shown = 2 if t < 0.5 else 3 if t < 1.0 else 4
            for k in range(shown):
                r, c = divmod(k, 2)
                ys, xs = slice(r * ch // 2, (r + 1) * ch // 2), slice(c * cw // 2, (c + 1) * cw // 2)
                pic[ys, xs] = cv2.resize(cells[k], (xs.stop - xs.start, ys.stop - ys.start))
        elif t < 2.7:
            fade = min(1.0, (2.7 - t) / 0.3)
            pic = (a * fade).astype(np.uint8)
        else:
            fade = min(1.0, (t - 2.7) / 0.3)
            pic = (b * fade).astype(np.uint8)
        frame = np.zeros((H, W, 3), np.uint8)
        frame[:, x0:x0 + cw] = title(pic)
        out.write(frame)
    out.release()
    return path


def test_measures_bars_shots_fades_pops_and_the_title(reference):
    res = an.analyze(reference)
    m = res.measurements
    assert m["content_box"]["black_bars"] and m["content_box"]["fills_canvas"].startswith("exactly")
    assert m["content_box"]["method"] == "bars" and (m["content_box"]["x"], m["content_box"]["w"]) == (437, 405)
    assert res.source_frame and res.source_frame[:2] == b"\xff\xd8"
    assert "source_frame" not in [n for n, _ in res.images]     # the uncropped frame is never sent to Claude
    shots = m["shots"]
    assert len(shots) == 3, [(s["start"], s["end"], s["enter"]) for s in shots]
    grid, photo_a, photo_b = shots
    assert grid["exit"] == "cut" and photo_a["enter"] == "cut"
    assert abs(grid["end"] - 1.5) < 0.1
    assert photo_a["exit"] == "to_black" and photo_b["enter"] == "from_black"
    assert 0.15 <= photo_a["fade_out"] <= 0.45 and 0.15 <= photo_b["fade_in"] <= 0.45
    pops = [p["t"] for p in grid["pops"]]
    assert any(abs(t - 0.5) < 0.1 for t in pops) and any(abs(t - 1.0) < 0.1 for t in pops)
    one = next(p for p in grid["pops"] if abs(p["t"] - 0.5) < 0.1)
    x, y, w, h = one["box"]                    # the 3rd cell: bottom-left quarter of the canvas
    assert x < 60 and abs(y - 960) < 80 and abs(w - 540) < 80 and abs(h - 960) < 80
    assert all(s["motion"]["kind"] == "static" for s in shots)
    assert not any(s["qr_code"] for s in shots)
    assert m["overlays"], "the white title bar stays on screen in every shot"
    ox, oy, ow, oh = m["overlays"][0]["box"]
    assert abs(ox + ow / 2 - 540) < 40 and abs(oy + oh / 2 - 960) < 40 and m["overlays"][0]["colour"] > "#E0"
    names = [n for n, _ in res.images]
    assert names[0] == "sheet_1.jpg" and "overlay_closeup.jpg" in names
    assert all(data[:2] == b"\xff\xd8" for _, data in res.images)


@pytest.fixture(scope="module")
def strip_reference(tmp_path_factory):
    """The VN 'photo strip' pattern that used to fail, in a 16:9 file with a 9:16 picture (so the picture is small):
    0-1.5 s     a title card: white text block on black, slowly dimming, then 2 black frames (ONE shot, not two)
    1.5-4.0 s   collage: a flower-ish picture on the left, a strip of 3 empty (black) slots on the right; a photo FADES
                into each slot (0.3 s) at 2.0, 2.6 and 3.2 s (no one-frame jump: only the reveal check sees them)
    4.0-7.0 s   three full photos (hard cuts) with a yellow caption bar over all three (an overlay on shots 3-5 only)
    7.0-7.1 s   3 frames of the next photo: the trim ended just after a cut
    """
    W, H, cw, ch = 1280, 720, 405, 720
    x0 = (W - cw) // 2
    path = str(tmp_path_factory.mktemp("strip") / "strip.mp4")
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    flower = _photo(3, cw // 2, ch)
    slots = [(cw // 2 + 20, 40 + k * 220, cw // 2 - 40, 200) for k in range(3)]  # x, y, w, h
    slot_photos = [_photo(11 + k, s[2], s[3]) for k, s in enumerate(slots)]
    fulls = [_photo(21 + k, cw, ch) for k in range(4)]
    for i in range(int(7.1 * FPS)):
        t = i / FPS
        pic = np.zeros((ch, cw, 3), np.uint8)
        if t < 1.5:
            if t < 1.43:
                level = 1.0 - 0.3 * t / 1.43
                cv2.rectangle(pic, (100, 300), (305, 380), (int(250 * level),) * 3, -1)
        elif t < 4.0:
            pic[:, :cw // 2] = flower
            pic[:, cw // 2:] = (180, 200, 220)  # paper strip
            for k, (sx, sy, sw, sh) in enumerate(slots):
                a = min(1.0, max(0.0, (t - (2.0 + 0.6 * k)) / 0.3))
                pic[sy:sy + sh, sx:sx + sw] = (slot_photos[k] * a).astype(np.uint8)
        else:
            pic = fulls[min(3, int((t - 4.0) // 1.0))].copy()
            if t < 7.0:
                cv2.rectangle(pic, (60, 560), (345, 610), (40, 200, 230), -1)
        frame = np.zeros((H, W, 3), np.uint8)
        frame[:, x0:x0 + cw] = pic
        out.write(frame)
    out.release()
    return path


def test_photo_strip_reveals_timed_caption_title_card_and_cut_off_tail(strip_reference):
    m = an.analyze(strip_reference).measurements
    shots = m["shots"]
    starts = [s["start"] for s in shots]
    assert len(starts) == 5 and all(abs(a - b) < 0.1 for a, b in zip(starts, [0.0, 1.45, 4.0, 5.0, 6.0])), starts
    # the dark title card is one shot (it used to be split by a false "dip through black")
    assert shots[0]["exit"] == "to_black" and shots[1]["enter"] == "from_black"
    # the trim stopped 3 frames into the next photo: the video ends at that cut
    assert abs(shots[-1]["end"] - 7.0) < 0.05 and 0.05 <= m["cut_off_tail_sec"] <= 0.15
    assert abs(m["usable_duration"] - 7.0) < 0.05
    # every slot's photo fades in and is found, in order, with the slot's box (right half, stacked)
    rev = shots[1]["reveals"]
    assert len(rev) == 3, rev
    for k, r in enumerate(rev):
        assert abs(r["t_in_shot"] - (0.5 + 0.6 * k)) < 0.2, rev
        x, y, w, h = r["box"]
        assert 540 <= x + w / 2 <= 1080 and abs(y - (40 + 220 * k) * 1920 / 720) < 60 and abs(h - 200 * 1920 / 720) < 80, rev
        assert r["before"] == "empty"
    # the caption bar is an overlay on the last three shots only, in its colour
    assert len(m["overlays"]) == 1, m["overlays"]
    o = m["overlays"][0]
    assert (o["from_shot"], o["to_shot"], o["whole_video"]) == (3, 5, False) and abs(o["start"] - 4.0) < 0.05
    assert abs(o["box"][1] - 560 * 1920 / 720) < 50 and o["colour"].startswith("#E")


def test_a_box_from_claude_becomes_shotstack_fields_with_y_going_up():
    top_slot = {"asset": {"type": "image", "src": "{{photo_1}}"}, "start": 0, "length": 2, "box": [630, 34, 450, 430],
                "effect": "zoomInSlow"}
    caption = {"asset": {"type": "text", "text": "Happy Birthday", "font": {"family": "Roboto", "size": 60}},
               "start": 0, "length": 2, "box": [172, 1380, 716, 212]}
    bar = {"asset": {"type": "shape", "shape": "rectangle", "fill": {"color": "#000000"}}, "start": 0, "length": 2,
           "box": [0, 1700, 1080, 220]}
    movie = design.tidy({"timeline": {"tracks": [{"clips": [caption]}, {"clips": [bar]}, {"clips": [top_slot]}]}})
    cap, rect, slot = (t["clips"][0] for t in movie["timeline"]["tracks"])
    assert slot["width"] == 450 and slot["height"] == 430 and slot["offset"]["y"] > 0.3   # near the TOP: positive y
    assert "effect" not in slot and "box" not in slot                                     # a boxed photo never zooms
    assert cap["asset"]["width"] == 716 and cap["offset"]["y"] < -0.2 and "width" not in cap
    assert rect["asset"]["rectangle"]["width"] == 1080 and rect["asset"]["height"] == 220
    assert st.validate(movie, photos_min=1, photos_max=1) == []


def test_the_song_prompt_is_a_detailed_brief_with_clean_lyrics_and_the_name_placeholder():
    brief = "Joyful Bollywood dance-pop for a birthday, in D major, dhol and bansuri, polished female playback vocal. " * 4
    reply = _claude_reply(form={"name": "My Girl", "description": "x", "style": "bollywood", "song_prompt": brief,
                              "song_lyrics": ["Aaja yaaron, mehfil sajao", "Happy birthday {{name}}, jashn manao", "[x]" * 0]})
    f = design.build(reply, measurements=MEASURED, bpm=181.6).form
    p = f["song_prompt"]
    assert "About 91 BPM." in p                             # a double-counted tempo is halved
    assert "[Aaja yaaron, mehfil sajao / Happy birthday {name}, jashn manao]." in p and "{{name}}" not in p
    assert len(p) <= design.MAX_SONG_PROMPT
    assert design.lyric_lines("Line one / Hey [name] <b>") == ["Line one", "Hey {name} b"]
    # the gift fills the name in and keeps the words; a shared instrumental song drops them
    from app.placeholders import fill
    gift = song_prompt.build_user_prompt(direction=fill(p, name="Priya"), style="bollywood", occasion="birthday", name="Priya",
                                         sender="Rahul", fun_fact="", mood="happy", singer="female", prefs=None)
    assert "Happy birthday Priya, jashn manao" in gift and elevenlabs.QUALITY_HINT in gift


def test_claude_never_sees_source_file_pixels():
    m = {"source": {"width": 1920, "height": 1080, "fps": 30, "duration": 9.8}, "trim": {"start": 0, "end": 9.8},
         "content_box": {"x": 656, "y": 0, "w": 608, "h": 1080}, "version": 1,
         "shots": [{"n": 1, "brightness": 40, "motion": {"kind": "static", "zoom_pct": 0}, "reveals": [], "qr_code": False,
                    "promo": False}], "overlays": [], "usable_duration": 9.8}
    g = design._for_model(m)
    assert "608" not in json.dumps(g) and "1920, " not in json.dumps(g)
    assert g["video"] == {"fps": 30, "duration": 9.8, "canvas": "1080 x 1920"}
    assert "reveals" not in g["shots"][0] and "brightness" not in g["shots"][0]


def test_too_long_or_unreadable_videos_are_refused(tmp_path):
    bad = tmp_path / "x.mp4"
    bad.write_bytes(b"not a video")
    with pytest.raises(an.AnalysisError):
        an.analyze(str(bad))
    long_path = str(tmp_path / "long.mp4")
    out = cv2.VideoWriter(long_path, cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 114))
    for _ in range(10 * 33):
        out.write(np.zeros((114, 64, 3), np.uint8))
    out.release()
    with pytest.raises(an.AnalysisError, match="longer than"):
        an.analyze(long_path)


# ───────────────────────────────────────────────────────────── Claude's reply -> template
def _broken_wall():
    movie = presets.get("photo-wall-birthday")["movie"]
    photos = next(t for t in movie["timeline"]["tracks"] if t["clips"][0]["asset"].get("src") == "{{photo_1}}")
    photos["clips"][1]["transition"] = {"in": "zoomin"}
    return movie, photos


def _claude_reply(**overrides):
    """What a good Claude answer looks like: the Photo Wall Birthday design with the title given once."""
    movie = presets.get("photo-wall-birthday")["movie"]
    tracks = movie["timeline"]["tracks"]
    title_track = next(t for t in tracks if t["clips"][0]["asset"]["type"] == "text")
    titles = [{k: v for k, v in c.items() if k != "length"} for c in title_track["clips"][:4]]  # the title of the first scene
    tracks.remove(title_track)
    reply = {
        "breakdown": {"summary": "VN birthday photo template", "made_with": "VN app photo template", "shots": [], "text": [],
                      "music": "romantic pop", "left_out": ["QR promo end card"], "notes": []},
        "form": {"name": "Photo Wall Birthday", "description": "Nine photos pop into a wall.", "style": "aesthetic",
                 "song_prompt": "Soft romantic pop, warm female vocal"},
        "persistent_clips": titles,
        "template": {**movie, "output": {"format": "mp4"}, "callback": "https://evil"},
    }
    reply.update(overrides)
    return json.dumps(reply)


MEASURED = {"usable_duration": 14.5, "shots": []}


def test_claude_reply_becomes_a_valid_template_with_the_title_for_the_whole_video():
    d = design.build(_claude_reply(), measurements=MEASURED, bpm=104.2)
    assert d.errors == [] and d.movie is not None
    assert set(d.movie) == {"timeline"}                       # Claude's output / callback are dropped
    tracks = d.movie["timeline"]["tracks"]
    titles = [t["clips"][0] for t in tracks[:4]]
    assert [c["asset"]["text"] for c in titles] == ["Happy", "Birthday", "{{name}}", "wish you all the best"]
    end = st.timeline_length(d.movie)
    assert all(abs(c["start"] + c["length"] - end) < 0.01 for c in titles)   # they stay until the end
    assert tracks[-1]["clips"][0]["asset"] == {"type": "audio", "src": "{{audio}}"}
    f = d.form
    assert f["photos_min"] == f["photos_max"] == 9          # same photo count as the video
    assert f["style"] == "genz"                              # unknown style -> a valid one
    assert f["song_prompt"].endswith("About 104 BPM.") and f["duration_sec"] == 15 and f["song_mode"] == "ai"


def test_a_forgotten_name_is_added_under_the_greeting_in_the_same_font():
    greeting = {"asset": {"type": "text", "text": "Happy Birthday My Girl", "width": 1000, "height": 240,
                          "font": {"family": "Great Vibes", "size": 120, "color": "#E0C554"}},
                "start": 0.5, "length": 9, "position": "center", "offset": {"x": 0, "y": 0.2}, "transition": {"in": "fade"}}
    small = {"asset": {"type": "text", "text": "with love", "width": 600, "height": 100, "font": {"family": "Poppins", "size": 40}},
             "start": 0, "length": 9}
    photo = {"asset": {"type": "image", "src": "{{photo_1}}"}, "start": 0, "length": 9.5, "fit": "cover"}
    tpl = {"timeline": {"tracks": [{"clips": [greeting]}, {"clips": [small]}, {"clips": [photo]}]}}
    titles = [{"asset": {"type": "text", "text": "Happy Birthday My Girl", "font": {"family": "Great Vibes", "size": 120}},
               "start": 0, "box": [40, 300, 1000, 240]}]
    d = design.build(_claude_reply(template=tpl, persistent_clips=[]), measurements=MEASURED, bpm=None)
    name = d.movie["timeline"]["tracks"][0]["clips"][0]
    assert d.errors == [] and name["asset"]["text"] == "{{name}}"
    assert name["asset"]["font"] == {"family": "Great Vibes", "size": 102, "color": "#E0C554"}   # same look, a bit smaller
    assert name["start"] == 0.5 and name["length"] == 9 and name["transition"] == {"in": "fade"}
    assert name["offset"]["y"] < 0.2                                  # under the greeting (Shotstack y goes up)
    assert any("{{name}} line was added" in n for n in d.breakdown["notes"])
    # a greeting at the very bottom gets the name above it; no text at all gets a plain line
    greeting["offset"]["y"] = -0.4
    d = design.build(_claude_reply(template=copy.deepcopy(tpl), persistent_clips=[]), measurements=MEASURED, bpm=None)
    assert d.movie["timeline"]["tracks"][0]["clips"][0]["offset"]["y"] > -0.4
    bare = {"timeline": {"tracks": [{"clips": [photo]}]}}
    d = design.build(_claude_reply(template=bare, persistent_clips=[]), measurements=MEASURED, bpm=None)
    assert d.errors == [] and d.movie["timeline"]["tracks"][0]["clips"][0]["asset"]["text"] == "{{name}}"
    # Claude's own name line is left alone
    d = design.build(_claude_reply(persistent_clips=titles + [{**titles[0], "asset": {**titles[0]["asset"], "text": "{{name}}"}}]),
                     measurements=MEASURED, bpm=None)
    assert not any("line was added" in n for n in d.breakdown.get("notes", []))


def test_a_broken_reply_is_reported_not_hidden():
    movie, _ = _broken_wall()
    d = design.build(_claude_reply(template=movie, persistent_clips=[]), measurements=MEASURED, bpm=None)
    assert d.movie is not None and any("transition" in e for e in d.errors)
    assert "BPM" not in d.form["song_prompt"]
    with pytest.raises(design.DesignError):
        design.parse("sorry, I cannot help")
    assert design.build('{"breakdown": {}}', measurements=MEASURED, bpm=None).movie is None


def test_tidy_wraps_a_bare_timeline_fixes_photo_srcs_and_drops_zoom_on_boxed_photos():
    m = {"tracks": [{"clips": [{"asset": {"type": "image", "src": "{{ photo_1 }}"}, "start": -1, "length": 3, "width": 500,
                                "height": 500, "effect": "zoomIn"}]}], "soundtrack": {"src": "{{audio}}"}, "junk": 1}
    t = design.tidy(m)
    clip = t["timeline"]["tracks"][0]["clips"][0]
    assert clip["asset"]["src"] == "{{photo_1}}" and clip["fit"] == "cover" and "effect" not in clip and clip["start"] == 0
    assert set(t) == {"timeline"} and "junk" not in t["timeline"]


def test_messages_carry_measurements_tempo_and_every_picture():
    msgs = design.messages({"shots": [{"n": 1, "brightness": 80, "motion": {"kind": "static", "zoom_pct": 0}}]},
                           [("sheet_1.jpg", b"\xff\xd8a"), ("overlay_closeup.jpg", b"\xff\xd8b")], bpm=98)
    parts = msgs[0]["content"]
    assert "98 BPM" in parts[0]["text"] and "brightness" not in parts[0]["text"]
    assert [p["type"] for p in parts] == ["text", "text", "image", "text", "image"]   # each picture right after its name
    assert parts[1]["text"] == "Picture: sheet_1.jpg" and parts[3]["text"] == "Picture: overlay_closeup.jpg"
    assert parts[2]["source"] == {"type": "base64", "media_type": "image/jpeg", "data": "/9hh"}


# ───────────────────────────────────────────────────────────── the job
class FakeDb:
    """Just enough of the Supabase client for service.py."""

    def __init__(self, row):
        self.rows = {row["id"]: row}
        self.ai: list[dict] = []
        self.files: dict[str, bytes] = {"refs/a.mp4": b"video"}
        self.rpcs: list = []

    def table(self, name):
        return _Query(self, name)

    @property
    def storage(self):
        db = self

        class Bucket:
            def upload(self, path, data, opts=None):
                db.files[path] = data

            def download(self, path):
                return db.files[path]

        class S:
            def from_(self, _bucket):
                return Bucket()
        return S()

    def rpc(self, name, args):
        self.rpcs.append((name, args))

        class R:
            def execute(self):
                return None
        return R()


class _Query:
    def __init__(self, db, name):
        self.db, self.name, self.filters, self.patch, self.row = db, name, [], None, None

    def select(self, *a, **k):
        return self

    def eq(self, key, value):
        self.filters.append((key, value))
        return self

    def lt(self, *a):
        return self

    def gte(self, *a):
        return self

    def limit(self, *a):
        return self

    def update(self, patch):
        self.patch = patch
        return self

    def insert(self, row):
        self.row = row
        return self

    def execute(self):
        db = self.db

        class R:
            pass
        r = R()
        if self.name == "ai_requests":
            if self.row is not None:
                db.ai.append(self.row)
            r.count, r.data = len(db.ai), []
            return r
        hits = [x for x in db.rows.values() if all(x.get(k) == v for k, v in self.filters)]
        if self.patch is not None:
            for x in hits:
                x.update(self.patch)
        r.data = [dict(x) for x in hits]
        return r


@pytest.fixture
def job(monkeypatch):
    row = {"id": "a1", "status": "queued", "stage": "analyze", "video_path": "refs/a.mp4", "bpm": 104.0,
           "measurements": None, "sheet_paths": [], "movie_json": None, "form": None}
    fake = FakeDb(row)
    monkeypatch.setattr(service, "db", lambda: fake)
    monkeypatch.setattr(service.analyze_mod, "analyze",
                        lambda path, **kw: an.Result(measurements={**MEASURED, "version": an.MEASURE_VERSION},
                                                     images=[("sheet_1.jpg", b"\xff\xd8x")]))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    get_settings.cache_clear()
    yield fake, row
    get_settings.cache_clear()


def test_job_measures_designs_and_is_ready(job, monkeypatch):
    fake, row = job
    calls = []
    monkeypatch.setattr(claude, "chat_json", lambda system, msgs, **kw: calls.append((msgs, kw)) or _claude_reply())
    assert service.run("a1") == "ready"
    assert row["status"] == "ready" and row["stage"] == "done" and row["validation_errors"] == []
    assert row["sheet_paths"] == ["analyses/a1/sheet_1.jpg"] and fake.files["analyses/a1/sheet_1.jpg"] == b"\xff\xd8x"
    assert row["form"]["photos_max"] == 9 and row["movie_json"]["timeline"]["tracks"]
    assert calls[0][1]["timeout"] == service.DESIGN_TIMEOUT_SEC
    assert fake.ai[0]["kind"] == "analyze" and fake.ai[0]["ok"]
    assert service.run("a1") == "skipped"                      # not queued any more: a double trigger does nothing


def test_problems_go_to_a_repair_run_that_uses_fix_with_ai(job, monkeypatch):
    fake, row = job
    movie, _ = _broken_wall()
    monkeypatch.setattr(claude, "chat_json", lambda *a, **k: _claude_reply(template=movie, persistent_clips=[]))
    assert service.run("a1") == "repair"
    assert row["status"] == "queued" and row["stage"] == "repair" and row["validation_errors"]

    fixed = copy.deepcopy(row["movie_json"])
    photos = next(t for t in fixed["timeline"]["tracks"] if t["clips"][0]["asset"].get("src") == "{{photo_1}}")
    photos["clips"][1]["transition"] = {"in": "zoom"}
    seen = {}

    def fake_fix(m, photos_min, photos_max):
        seen.update(min=photos_min, max=photos_max)
        return json_fix.FixResult(movie=fixed, errors=[], changed=True, used_ai=True)
    monkeypatch.setattr(service.json_fix, "fix", fake_fix)
    monkeypatch.setattr(claude, "chat_json", lambda *a, **k: pytest.fail("the repair must not design again"))
    assert service.run("a1") == "ready"
    assert row["status"] == "ready" and row["validation_errors"] == [] and seen == {"min": 9, "max": 9}
    assert "zoomin" not in json.dumps(row["movie_json"])


def test_retry_keeps_the_measurements_and_errors_are_plain(job, monkeypatch):
    fake, row = job
    monkeypatch.setattr(claude, "chat_json", lambda *a, **k: (_ for _ in ()).throw(claude.ClaudeError("Claude failed (503)")))
    assert service.run("a1") == "error"
    assert row["status"] == "error" and "503" in row["error"] and row["measurements"] and not fake.ai[0]["ok"]
    monkeypatch.setattr(service.analyze_mod, "analyze", lambda p, **kw: pytest.fail("a retry must not measure again"))
    monkeypatch.setattr(claude, "chat_json", lambda *a, **k: _claude_reply())
    row["status"] = "queued"
    assert service.run("a1") == "ready"


def test_daily_cap_and_missing_key_stop_before_calling_claude(job, monkeypatch):
    fake, row = job
    monkeypatch.setattr(claude, "chat_json", lambda *a, **k: pytest.fail("must not call Claude"))
    monkeypatch.setenv("ANALYSES_PER_DAY", "10")
    get_settings.cache_clear()
    fake.ai.extend({"kind": "analyze"} for _ in range(get_settings().analyses_per_day))
    assert service.run("a1") == "error" and "daily analyzer limit" in row["error"]
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    get_settings.cache_clear()
    row["status"] = "queued"
    assert service.run("a1") == "error" and "ANTHROPIC_API_KEY" in row["error"]


def test_unreadable_video_is_a_clear_error(job, monkeypatch):
    fake, row = job
    monkeypatch.setattr(service.analyze_mod, "analyze", lambda p, **kw: (_ for _ in ()).throw(an.AnalysisError("Could not open the video.")))
    assert service.run("a1") == "error" and row["error"] == "Could not open the video."


# ───────────────────────────────────────────────────────────── the 9:16 picture inside a 16:9 file (frame.py)
SW, SH = 640, 360
STRIP_W = round(SH * 9 / 16)      # 202


def _wrapped(tmp_path, kind: str, *, x0: int | None = None, secs: float = 2.0) -> tuple[str, tuple[int, int, int, int]]:
    """A 16:9 file with a moving 9:16 picture and the given kind of sides. Returns (path, true box)."""
    x0 = (SW - STRIP_W) // 2 if x0 is None else x0
    path = str(tmp_path / f"{kind}.mp4")
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 25, (SW, SH))
    pics = [_photo(k, STRIP_W, SH) for k in range(1, 6)]
    gradient = np.zeros((SH, SW, 3), np.uint8)
    gradient[:] = np.linspace(40, 220, SH, dtype=np.uint8)[:, None, None]
    for i in range(int(secs * 25)):
        t = i / 25
        pic = np.roll(pics[int(t / 0.4) % len(pics)], int(6 * np.sin(t * 3)), axis=1)
        if kind == "wide":        # real 16:9 content, no inner picture
            frame = np.roll(_photo(10 + int(t / 0.5), SW, SH), int(18 * np.sin(t * 3)), axis=1)
        else:
            if kind == "white_logo":
                frame = np.full((SH, SW, 3), 245, np.uint8)
                cv2.putText(frame, "MyChannel", (8, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (30, 30, 200), 2)
                cv2.circle(frame, (SW - 60, SH - 60), 30, (0, 120, 255), -1)
            elif kind == "gradient":
                frame = gradient.copy()
            elif kind == "blurred":
                big = cv2.resize(pic, (SW, round(SW * 16 / 9)))
                y = (big.shape[0] - SH) // 2
                frame = (cv2.GaussianBlur(big[y:y + SH], (0, 0), 12) * 0.7).astype(np.uint8)
            else:                 # black, off-centre, intro
                frame = np.zeros((SH, SW, 3), np.uint8)
            frame[:, x0:x0 + STRIP_W] = pic
            if kind == "intro" and t < 0.4:
                frame = _photo(99, SW, SH)              # a full-width title card first
        out.write(frame)
    out.release()
    return path, (x0, 0, STRIP_W, SH)


@pytest.mark.parametrize("kind,method", [
    ("black", "bars"), ("white_logo", "bars"), ("gradient", "bars"), ("blurred", "blurred"), ("intro", "bars"),
])
def test_the_9x16_picture_is_found_whatever_the_sides_are(tmp_path, kind, method):
    path, truth = _wrapped(tmp_path, kind)
    box = an.analyze(path).measurements["content_box"]
    found = (box["x"], box["y"], box["w"], box["h"])
    assert all(abs(a - b) <= 4 for a, b in zip(found, truth)), (kind, found, truth)
    assert box["method"] == method and box["confidence"] >= 0.6 and box["fills_canvas"].startswith("exactly")


def test_an_off_centre_strip_is_found_where_it_is(tmp_path):
    path, truth = _wrapped(tmp_path, "black", x0=60)
    box = an.analyze(path).measurements["content_box"]
    assert abs(box["x"] - 60) <= 4 and abs(box["w"] - STRIP_W) <= 4


def test_real_16x9_content_is_not_cropped_and_asks_the_admin(tmp_path):
    path, _ = _wrapped(tmp_path, "wide")
    m = an.analyze(path).measurements
    box = m["content_box"]
    assert box["method"] == "full" and (box["w"], box["h"]) == (SW, SH)
    assert service.needs_area_check(m, {})                 # a 16:9 file with no 9:16 part: the admin checks first
    assert not service.needs_area_check(m, {"crop": [0, 0, 202, 360]})


def test_a_native_vertical_video_is_used_whole(tmp_path):
    path = str(tmp_path / "native.mp4")
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 25, (270, 480))
    for i in range(40):
        out.write(np.roll(_photo(i // 10 + 1, 270, 480), i, axis=1))
    out.release()
    m = an.analyze(path).measurements
    assert m["content_box"]["method"] == "full" and not m["content_box"]["black_bars"]
    assert not service.needs_area_check(m, {})


def test_letterbox_bars_are_removed_but_a_flat_background_is_not(tmp_path):
    from app.reverse import frame as fr
    # a 16:9 picture letterboxed in a 9:16 file: equal black bars above and below
    W, H, ph = 270, 480, round(270 * 9 / 16)
    top = (H - ph) // 2
    frames = []
    for i in range(30):
        f = np.zeros((H, W, 3), np.uint8)
        f[top:top + ph] = np.roll(_photo(i // 6 + 1, W, ph), i * 2, axis=1)
        frames.append(f)
    found = fr.detect_frame(frames, frames[::6], W, H)
    assert abs(found.box[1] - top) <= 3 and abs(found.box[3] - ph) <= 4 and found.method == "bars"
    # a template with a steady vertical gradient and a moving photo in the middle: nothing is cut off
    grad = np.zeros((H, W, 3), np.uint8)
    grad[:] = np.linspace(30, 200, H, dtype=np.uint8)[:, None, None]
    frames = []
    for i in range(30):
        f = grad.copy()
        f[180:300, 60:210] = _photo(i // 6 + 1, 150, 120)
        frames.append(f)
    assert fr.detect_frame(frames, frames[::6], W, H).method == "full"


def test_the_admins_own_area_is_used_as_is(tmp_path):
    path, _ = _wrapped(tmp_path, "wide")
    res = an.analyze(path, crop=[100, 0, 202, 360])
    box = res.measurements["content_box"]
    assert box["method"] == "manual" and (box["x"], box["y"], box["w"], box["h"]) == (100, 0, 202, 360)
    assert an.analyze(path, crop=[600, 300, 900, 900]).measurements["content_box"]["x"] == 600  # clipped to the file


def test_an_uncertain_area_stops_before_claude_and_the_frame_is_kept_apart(job, monkeypatch):
    fake, row = job
    measured = {**MEASURED, "content_box": {"method": "edges", "confidence": 0.45, "source_aspect": 1.778}}
    monkeypatch.setattr(service.analyze_mod, "analyze", lambda path, **kw: an.Result(
        measurements=dict(measured), images=[("sheet_1.jpg", b"\xff\xd8x")], source_frame=b"\xff\xd8frame"))
    monkeypatch.setattr(claude, "chat_json", lambda *a, **k: pytest.fail("must not call Claude before the admin checks the area"))
    assert service.run("a1") == "crop"
    assert row["stage"] == "crop" and row["status"] == "ready"
    assert row["measurements"]["content_box"]["frame_image"] == "analyses/a1/source_frame.jpg"
    assert row["sheet_paths"] == ["analyses/a1/sheet_1.jpg"]          # what Claude will see: no uncropped frame

    # the admin moved the area: it is measured again with it and goes straight on to Claude
    seen = {}
    monkeypatch.setattr(service.analyze_mod, "analyze", lambda path, **kw: seen.update(kw) or an.Result(
        measurements=dict(measured), images=[("sheet_1.jpg", b"\xff\xd8x")]))
    monkeypatch.setattr(claude, "chat_json", lambda *a, **k: _claude_reply())
    row.update(status="queued", stage="analyze", crop=[10, 0, 202, 360], measurements=None, sheet_paths=[])
    assert service.run("a1") == "ready" and seen["crop"] == [10, 0, 202, 360]


def test_the_run_endpoint_needs_the_internal_secret(monkeypatch):
    assert API.post("/internal/analyses/a1/run").status_code in (401, 403)
    monkeypatch.setattr(service, "run", lambda aid: f"ran {aid}")
    assert API.post("/internal/analyses/a1/run", headers=AUTH).json() == {"result": "ran a1"}


# ───────────────────────────────────────────────────────────── trim window
def test_only_the_chosen_part_is_measured_and_times_start_at_zero(reference):
    m = an.analyze(reference, start=1.5, end=4.0).measurements
    assert m["trim"] == {"start": 1.5, "end": 4.0}
    assert abs(m["source"]["duration"] - 2.5) < 0.1
    shots = m["shots"]
    assert len(shots) == 2, [(s["start"], s["end"], s["enter"]) for s in shots]
    assert shots[0]["start"] == 0 and shots[0]["exit"] == "to_black" and abs(shots[0]["end"] - 1.2) < 0.15
    assert shots[1]["enter"] == "from_black"
    assert an.analyze(reference).measurements["trim"] is None


def test_the_30_second_limit_is_for_the_chosen_part_not_the_file(tmp_path):
    path = str(tmp_path / "long.mp4")
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 114))
    for i in range(10 * 45):
        out.write(np.full((114, 64, 3), (i * 3) % 255, np.uint8))
    out.release()
    m = an.analyze(path, start=10.0, end=30.0).measurements
    assert abs(m["source"]["duration"] - 20.0) < 0.2 and m["trim"]["start"] == 10.0
    with pytest.raises(an.AnalysisError, match="chosen part is longer"):
        an.analyze(path, start=0.0, end=40.0)


def test_the_trim_is_passed_to_the_analyzer(job, monkeypatch):
    fake, row = job
    row.update(trim_start=3.5, trim_end=18.0, crop=[10, 0, 202, 360])
    seen = {}
    monkeypatch.setattr(service.analyze_mod, "analyze", lambda path, **kw: seen.update(kw) or an.Result(
        measurements=dict(MEASURED), images=[("sheet_1.jpg", b"\xff\xd8x")]))
    monkeypatch.setattr(claude, "chat_json", lambda *a, **k: _claude_reply())
    assert service.run("a1") == "ready"
    assert seen == {"crop": [10, 0, 202, 360], "start": 3.5, "end": 18.0}


# ───────────────────────────────────────────────────────────── admin directions for Claude
def test_directions_go_into_the_user_turn_cleaned_and_capped():
    msgs = design.messages({"shots": []}, [], bpm=None, direction="  Gold   elegant title,\n slower cuts  " + "x" * 2000)
    text = msgs[0]["content"][0]["text"]
    assert "DIRECTIONS FROM THE ADMIN" in text and "Gold elegant title, slower cuts" in text
    wish = text.split("never break a FORMAT RULE):\n", 1)[1].split("\n\n", 1)[0]
    assert len(wish) == design.MAX_DIRECTION
    assert "DIRECTIONS FROM THE ADMIN" not in design.messages({"shots": []}, [], bpm=None, direction="   ")[0]["content"][0]["text"]
    assert "ADMIN DIRECTIONS" in design.SYSTEM and "directions_followed" in design.SYSTEM


def test_the_job_sends_the_rows_directions_and_marks_the_format(job, monkeypatch):
    fake, row = job
    row["direction"] = "Use 4 photos and a gold script name"
    seen = []
    monkeypatch.setattr(claude, "chat_json", lambda system, msgs, **kw: seen.append(msgs[0]["content"][0]["text"]) or _claude_reply())
    assert service.run("a1") == "ready"
    assert "Use 4 photos and a gold script name" in seen[0]
    assert row["form"]["movie_format"] == "shotstack"
