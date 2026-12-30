"""Song modes: ai (personal AI song) · fixed (one shared song, the user may upload their own) · upload (own song) · none."""
import pytest
from fastapi import HTTPException

from app import pipeline
from app.api import common, gifts
from app.auth import AuthUser
from app.schemas import CreateGiftInput
from app.studio import service as studio
from tests.samples import EXAMPLE

USER = AuthUser(id="u1", email=None)
AI = {"type": "ai", "mood": "happy", "singer": "female"}
UPLOAD = {"type": "upload", "file_name": "s.mp3", "storage_path": "u1/s.mp3", "duration_sec": 60, "trim_start_sec": 5}


# ───────────────────────────────────────────────────────────── POST /gifts
def _create(monkeypatch, mode, song=None):
    sent = {}

    class Chain:
        def __getattr__(self, _):
            return lambda *a, **k: self

        def rpc(self, name, params):
            sent.update(params)
            return type("R", (), {"execute": lambda s: type("D", (), {"data": {"id": "g1"}})()})()

    monkeypatch.setattr(gifts, "db", lambda: Chain())
    monkeypatch.setattr(gifts, "one", lambda res: {"song_mode": mode, "duration_sec": 15, "movie_json": EXAMPLE})
    monkeypatch.setattr(gifts, "ensure_active", lambda u: None)
    monkeypatch.setattr(gifts, "check_own_path", lambda p, u: p)
    monkeypatch.setattr(gifts, "own_gift", lambda gid, u: {"id": gid})
    monkeypatch.setattr(gifts, "to_gift", lambda r: r)
    body = {"template_id": "T", "recipient_name": "Priya", "sender_name": "Rahul", "photo_paths": ["u1/a.jpg"]}
    if song:
        body["song"] = song
    gifts.create_gift(CreateGiftInput(**body), USER, credits=False)
    return sent["p_song"]


@pytest.mark.parametrize("mode, song", [("fixed", AI), ("ai", UPLOAD), ("upload", AI), ("ai", None), ("upload", None)])
def test_a_song_the_template_does_not_allow_is_refused(monkeypatch, mode, song):
    with pytest.raises(HTTPException) as e:
        _create(monkeypatch, mode, song)
    assert e.value.status_code == 422


def test_same_song_template_uses_its_song_unless_the_user_uploads_one(monkeypatch):
    assert _create(monkeypatch, "fixed") is None  # the shared song
    own = _create(monkeypatch, "fixed", UPLOAD)
    assert own["source"] == "upload" and own["upload_path"] == "u1/s.mp3" and own["trim_start_sec"] == 5


def test_other_modes_store_the_expected_song(monkeypatch):
    assert _create(monkeypatch, "none", UPLOAD) is None
    assert _create(monkeypatch, "upload", UPLOAD)["source"] == "upload"
    assert _create(monkeypatch, "ai", AI)["source"] == "ai"


# ───────────────────────────────────────────────────────────── template API
ROW = {"id": "T", "name": "Song", "occasion": "birthday", "style": "genz", "price_tier_id": "tier_29", "custom_price_inr": 0,
       "original_price_inr": None, "duration_sec": 15, "photos_min": 1, "photos_max": 3, "made_count": 0, "description": "",
       "tags": [], "color_from": "#000000", "color_to": "#111111", "preview_url": None, "trending": False,
       "price_tiers": {"price_inr": 29}, "movie_json": EXAMPLE, "default_song_path": "templates/T/song_1.mp3"}


def test_the_app_sees_the_real_mode_and_the_shared_song():
    t = common.to_template({**ROW, "song_mode": "fixed"}).model_dump(by_alias=True)
    assert t["songMode"] == "fixed" and t["songUrl"].endswith("/template-media/templates/T/song_1.mp3")
    assert common.to_template({**ROW, "song_mode": "upload"}).song_url is None  # a preview sample is not the gift's song
    assert common.to_template({**ROW, "song_mode": "both"}).song_mode == "ai"  # old rows read as AI song


# ───────────────────────────────────────────────────────────── admin preview song
def test_preview_song_never_calls_ai_for_upload_or_fixed_templates(monkeypatch):
    monkeypatch.setattr(studio, "get_or_make_song", lambda *a, **k: pytest.fail("no ElevenLabs call expected"))
    base = {"default_song_path": None, "default_song_start_sec": 3}
    assert studio._sample_song({**base, "song_mode": "none"}) == (None, 0)
    assert studio._sample_song({**base, "song_mode": "upload"}) == (None, 0)
    assert studio._sample_song({**base, "song_mode": "fixed"}) == (None, 0)  # not generated yet: silent preview
    url, seek = studio._sample_song({**base, "song_mode": "upload", "default_song_path": "templates/T/s.mp3"})
    assert url.endswith("templates/T/s.mp3") and seek == 3


# ───────────────────────────────────────────────────────────── render: which audio goes in
class _Stop(Exception):
    pass


def _render(monkeypatch, tpl, song, expect=_Stop):
    """Runs start_render up to the Shotstack body and returns the movie_body arguments."""
    # (no song passed: the gift's song row = none) → twin render check → the new render job
    rows = iter(([None] if song is None else []) + [None, {"id": "job1"}])

    class Chain:
        data = [{"storage_path": "u1/a.jpg"}]

        def __getattr__(self, _):
            return lambda *a, **k: self

    got = {}

    def body(*a, **k):
        got.update(k)
        raise _Stop

    monkeypatch.setattr(pipeline, "db", lambda: Chain())
    monkeypatch.setattr(pipeline, "one", lambda res: next(rows))
    monkeypatch.setattr(pipeline, "get_settings", lambda: type("S", (), {"base_url": "https://api", "webhook_secret": "x"})())
    monkeypatch.setattr(pipeline, "with_frozen_design", lambda t, g: t)
    monkeypatch.setattr(pipeline, "photo_frames", lambda *a, **k: {})
    monkeypatch.setattr(pipeline, "prepare_photos", lambda *a, **k: type("P", (), {"urls": ["https://p/1.jpg"], "variants": {}})())
    monkeypatch.setattr(pipeline, "public_url", lambda b, p: f"https://public/{p}")
    monkeypatch.setattr(pipeline, "signed_url", lambda b, p: f"https://signed/{p}")
    monkeypatch.setattr(pipeline, "movie_body", body)
    g = {"id": "g1", "user_id": "u1", "template_id": "T", "occasion": "birthday", "recipient_name": "Priya", "sender_name": "Rahul",
         "fun_fact": ""}
    with pytest.raises(expect):
        pipeline.start_render(g, "preview", song=song, tpl=tpl)
    return got


TPL = {"id": "T", "song_mode": "fixed", "default_song_path": "templates/T/song.mp3", "default_song_start_sec": 0,
       "song_json": {"name_slots": []}, "updated_at": "t", "video_prompt": "", "layout_id": None}
OWN = {"source": "upload", "upload_path": "u1/own.mp3", "trim_start_sec": 7, "fade": True}


def test_shared_song_gets_the_spoken_name(monkeypatch):
    k = _render(monkeypatch, TPL, None)
    assert k["audio_url"] == "https://public/templates/T/song.mp3" and k["song_json"] == {"name_slots": []}


def test_users_own_song_wins_over_the_shared_song_and_has_no_spoken_name(monkeypatch):
    k = _render(monkeypatch, TPL, OWN)
    assert k["audio_url"] == "https://signed/u1/own.mp3" and k["audio_seek"] == 7 and k["song_json"] is None


def test_same_song_template_without_a_song_cannot_render(monkeypatch):
    _render(monkeypatch, {**TPL, "default_song_path": None}, None, expect=RuntimeError)


# ───────────────────────────────────────────────────────────── shared song = the admin's own file (analyzer: original audio)
FILE_TPL = {**TPL, "song_source": "file", "default_song_path": "templates/_incoming/song-1.wav", "default_song_start_sec": 1.5,
            "song_json": None}


def test_own_file_shared_song_plays_as_it_is(monkeypatch):
    k = _render(monkeypatch, FILE_TPL, None)
    assert k["audio_url"] == "https://public/templates/_incoming/song-1.wav"
    assert k["audio_seek"] == 1.5 and k["song_json"] is None  # no spoken name over the original audio


def test_app_knows_whether_the_name_is_spoken_and_where_the_song_starts():
    own = common.to_template({**ROW, "song_mode": "fixed", "song_source": "file", "default_song_start_sec": 2.5}).model_dump(by_alias=True)
    assert own["songSpeaksName"] is False and own["songStartSec"] == 2.5
    made = common.to_template({**ROW, "song_mode": "fixed", "song_json": {"name_slots": [{"t": 1}]}})
    assert made.song_speaks_name is True and made.song_start_sec == 0
    assert common.to_template({**ROW, "song_mode": "upload", "default_song_start_sec": 4}).song_start_sec == 0


def test_preview_of_own_file_song_keeps_the_exact_start_and_never_calls_ai(monkeypatch):
    monkeypatch.setattr(studio, "get_or_make_song", lambda *a, **k: pytest.fail("no ElevenLabs call expected"))
    url, seek = studio._sample_song({**FILE_TPL})
    assert url.endswith("templates/_incoming/song-1.wav") and seek == 1.5


def test_preview_of_own_file_song_without_the_file_does_not_make_an_ai_song(monkeypatch):
    monkeypatch.setattr(studio.song_design, "ensure", lambda t: pytest.fail("no ElevenLabs song expected"))
    monkeypatch.setattr(studio, "_video_samples", lambda *a, **k: ([], {}))
    with pytest.raises(RuntimeError, match="song file"):
        studio._preview_video({**FILE_TPL, "default_song_path": None, "photos_max": 3}, layout=None)
