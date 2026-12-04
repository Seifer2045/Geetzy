"""Video analyzer: OpenCV measurements on a synthetic video, Grok's reply -> template (xAI mocked), and the job flow."""
import copy
import json

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import get_settings
from app.providers import xai
from app.reverse import analyze as an
from app.reverse import design
from app.reverse import service
from app.services import json_fix
from app.video import native_template as nt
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


# ───────────────────────────────────────────────────────────── Grok's reply -> template
def _grok_reply(**overrides):
    """What a good Grok answer looks like: the Photo Wall Birthday design with the title given once."""
    movie = presets.get("photo-wall-birthday")["movie"]
    titles = [e for e in movie["scenes"][0]["elements"] if e["type"] == "text"]
    for sc in movie["scenes"]:
        sc["elements"] = [e for e in sc["elements"] if e["type"] != "text"]
    reply = {
        "breakdown": {"summary": "VN birthday photo template", "made_with": "VN app photo template", "shots": [], "text": [],
                      "music": "romantic pop", "left_out": ["QR promo end card"], "notes": []},
        "form": {"name": "Photo Wall Birthday", "description": "Nine photos pop into a wall.", "style": "aesthetic",
                 "song_prompt": "Soft romantic pop, warm female vocal"},
        "persistent_elements": titles,
        "template": {**movie, "exports": [{"destinations": []}], "elements": []},
    }
    reply.update(overrides)
    return json.dumps(reply)


MEASURED = {"usable_duration": 14.5, "shots": []}


def test_grok_reply_becomes_a_valid_template_with_the_title_in_every_scene():
    d = design.build(_grok_reply(), measurements=MEASURED, bpm=104.2)
    assert d.errors == [] and d.movie is not None
    assert "exports" not in d.movie and d.movie["elements"] == [{"type": "audio", "src": "{{audio}}"}]
    for i, sc in enumerate(d.movie["scenes"]):
        texts = [e for e in sc["elements"] if e["type"] == "text"]
        assert [e["text"] for e in texts] == ["Happy", "Birthday", "{{name}}", "wish you all the best"]
        assert all(("fade-in" in e) == (i == 0) for e in texts)   # only the first scene fades the title in
    f = d.form
    assert f["photos_min"] == f["photos_max"] == 9          # same photo count as the video
    assert f["style"] == "genz"                              # unknown style -> a valid one
    assert f["song_prompt"].endswith("About 104 BPM.") and f["duration_sec"] == 15 and f["song_mode"] == "ai"


def test_a_broken_reply_is_reported_not_hidden():
    movie = presets.get("photo-wall-birthday")["movie"]
    movie["scenes"][1]["transition"] = {"style": "zoomin"}
    d = design.build(_grok_reply(template=movie, persistent_elements=[]), measurements=MEASURED, bpm=None)
    assert d.movie is not None and any("transition" in e for e in d.errors)
    assert "BPM" not in d.form["song_prompt"]
    with pytest.raises(design.DesignError):
        design.parse("sorry, I cannot help")
    assert design.build('{"breakdown": {}}', measurements=MEASURED, bpm=None).movie is None


def test_tidy_drops_resize_and_pan_on_user_photos_and_clamps_durations():
    m = {"scenes": [{"duration": 40, "elements": [{"type": "image", "src": "{{ photo_1 }}", "resize": "cover", "pan": "left"}]}],
         "elements": [{"type": "text", "text": "x"}]}
    t = design.tidy(m)
    el = t["scenes"][0]["elements"][0]
    assert el == {"type": "image", "src": "{{photo_1}}"} and t["scenes"][0]["duration"] == nt.MAX_SCENE_SEC
    assert t["width"] == 1080 and t["elements"] == [{"type": "audio", "src": "{{audio}}"}]


def test_messages_carry_measurements_tempo_and_every_picture():
    msgs = design.messages({"shots": [{"n": 1, "brightness": 80, "motion": {"kind": "static", "zoom_pct": 0}}]},
                           [("sheet_1.jpg", b"\xff\xd8a"), ("overlay_closeup.jpg", b"\xff\xd8b")], bpm=98)
    parts = msgs[0]["content"]
    assert "98 BPM" in parts[0]["text"] and "brightness" not in parts[0]["text"]
    assert [p["type"] for p in parts] == ["text", "image_url", "image_url"]
    assert parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")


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
                        lambda path: an.Result(measurements=dict(MEASURED), images=[("sheet_1.jpg", b"\xff\xd8x")]))
    monkeypatch.setenv("XAI_API_KEY", "xai-test")
    get_settings.cache_clear()
    yield fake, row
    get_settings.cache_clear()


def test_job_measures_designs_and_is_ready(job, monkeypatch):
    fake, row = job
    calls = []
    monkeypatch.setattr(xai, "chat_json", lambda system, msgs, **kw: calls.append((msgs, kw)) or _grok_reply())
    assert service.run("a1") == "ready"
    assert row["status"] == "ready" and row["stage"] == "done" and row["validation_errors"] == []
    assert row["sheet_paths"] == ["analyses/a1/sheet_1.jpg"] and fake.files["analyses/a1/sheet_1.jpg"] == b"\xff\xd8x"
    assert row["form"]["photos_max"] == 9 and row["movie_json"]["scenes"]
    assert calls[0][1]["timeout"] == service.DESIGN_TIMEOUT_SEC
    assert fake.ai[0]["kind"] == "analyze" and fake.ai[0]["ok"]
    assert service.run("a1") == "skipped"                      # not queued any more: a double trigger does nothing


def test_problems_go_to_a_repair_run_that_uses_fix_with_ai(job, monkeypatch):
    fake, row = job
    movie = presets.get("photo-wall-birthday")["movie"]
    movie["scenes"][1]["transition"] = {"style": "zoomin"}
    monkeypatch.setattr(xai, "chat_json", lambda *a, **k: _grok_reply(template=movie, persistent_elements=[]))
    assert service.run("a1") == "repair"
    assert row["status"] == "queued" and row["stage"] == "repair" and row["validation_errors"]

    fixed = copy.deepcopy(row["movie_json"])
    fixed["scenes"][1]["transition"] = {"style": "circleopen", "duration": 0.5}
    seen = {}

    def fake_fix(m, photos_min, photos_max):
        seen.update(min=photos_min, max=photos_max)
        return json_fix.FixResult(movie=fixed, errors=[], changed=True, used_ai=True)
    monkeypatch.setattr(service.json_fix, "fix", fake_fix)
    monkeypatch.setattr(xai, "chat_json", lambda *a, **k: pytest.fail("the repair must not design again"))
    assert service.run("a1") == "ready"
    assert row["status"] == "ready" and row["validation_errors"] == [] and seen == {"min": 9, "max": 9}
    assert row["movie_json"]["scenes"][1]["transition"]["style"] == "circleopen"


def test_retry_keeps_the_measurements_and_errors_are_plain(job, monkeypatch):
    fake, row = job
    monkeypatch.setattr(xai, "chat_json", lambda *a, **k: (_ for _ in ()).throw(xai.XaiError("Grok failed (503)")))
    assert service.run("a1") == "error"
    assert row["status"] == "error" and "503" in row["error"] and row["measurements"] and not fake.ai[0]["ok"]
    monkeypatch.setattr(service.analyze_mod, "analyze", lambda p: pytest.fail("a retry must not measure again"))
    monkeypatch.setattr(xai, "chat_json", lambda *a, **k: _grok_reply())
    row["status"] = "queued"
    assert service.run("a1") == "ready"


def test_daily_cap_and_missing_key_stop_before_calling_grok(job, monkeypatch):
    fake, row = job
    monkeypatch.setattr(xai, "chat_json", lambda *a, **k: pytest.fail("must not call Grok"))
    fake.ai.extend({"kind": "analyze"} for _ in range(get_settings().analyses_per_day))
    assert service.run("a1") == "error" and "daily analyzer limit" in row["error"]
    monkeypatch.setenv("XAI_API_KEY", "")
    get_settings.cache_clear()
    row["status"] = "queued"
    assert service.run("a1") == "error" and "XAI_API_KEY" in row["error"]


def test_unreadable_video_is_a_clear_error(job, monkeypatch):
    fake, row = job
    monkeypatch.setattr(service.analyze_mod, "analyze", lambda p: (_ for _ in ()).throw(an.AnalysisError("Could not open the video.")))
    assert service.run("a1") == "error" and row["error"] == "Could not open the video."


def test_the_run_endpoint_needs_the_internal_secret(monkeypatch):
    assert API.post("/internal/analyses/a1/run").status_code in (401, 403)
    monkeypatch.setattr(service, "run", lambda aid: f"ran {aid}")
    assert API.post("/internal/analyses/a1/run", headers=AUTH).json() == {"result": "ran a1"}
