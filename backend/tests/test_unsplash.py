"""Unsplash stand-in photos for template previews (HTTP and DB mocked)."""
import httpx
import pytest

from app.config import get_settings
from app.providers import unsplash
from app.studio import sample_photos as sp
from app.studio import service
from app.studio.layouts import Slot

RESULT = {
    "id": "abc", "urls": {"raw": "https://images.unsplash.com/photo-1?ixid=x"},
    "user": {"name": "Asha K", "links": {"html": "https://unsplash.com/@asha"}},
    "links": {"html": "https://unsplash.com/photos/abc", "download_location": "https://api.unsplash.com/photos/abc/download?ixid=x"},
}


def _result(i: int) -> dict:
    return {**RESULT, "id": f"p{i}", "urls": {"raw": f"https://images.unsplash.com/photo-{i}?ixid=x"}}


@pytest.fixture
def key(monkeypatch):
    monkeypatch.setattr(get_settings(), "unsplash_access_key", "test-key")


@pytest.fixture
def api(monkeypatch, key):
    calls = {"search": [], "track": []}

    def get(url, headers, params=None, timeout=None):
        assert headers["Authorization"] == "Client-ID test-key"
        if url.endswith("/search/photos"):
            calls["search"].append(params)
            return httpx.Response(200, json={"results": [_result(i) for i in range(params["per_page"])]})
        calls["track"].append(url)
        return httpx.Response(200, json={})

    monkeypatch.setattr(unsplash.httpx, "get", get)
    return calls


class _Db:
    def __init__(self):
        self.updates = []

    def table(self, _name):
        db = self

        class Q:
            def update(self, row):
                db.updates.append(row)
                return self

            def eq(self, *a):
                return self

            def execute(self):
                return None
        return Q()


@pytest.fixture
def fake_db(monkeypatch):
    d = _Db()
    monkeypatch.setattr(sp, "db", lambda: d)
    return d


# ── provider
def test_search_parses_results_with_credits_and_utm(api):
    photos = unsplash.search_portraits("birthday party", 2)
    assert [p.id for p in photos] == ["p0", "p1"]
    assert photos[0].author == "Asha K" and photos[0].author_url.endswith("?utm_source=geetzy&utm_medium=referral")
    assert api["search"][0] == {"query": "birthday party", "orientation": "portrait", "per_page": 2, "content_filter": "high"}


@pytest.mark.parametrize("status,needle", [(401, "access key"), (403, "hourly limit"), (500, "failed")])
def test_search_errors_are_plain(monkeypatch, key, status, needle):
    monkeypatch.setattr(unsplash.httpx, "get", lambda *a, **k: httpx.Response(status, text="x"))
    with pytest.raises(unsplash.UnsplashError, match=needle):
        unsplash.search_portraits("q", 2)


def test_missing_key_and_no_results(monkeypatch, key):
    monkeypatch.setattr(unsplash.httpx, "get", lambda *a, **k: httpx.Response(200, json={"results": []}))
    with pytest.raises(unsplash.UnsplashError, match="no photos"):
        unsplash.search_portraits("q", 2)
    monkeypatch.setattr(get_settings(), "unsplash_access_key", "")
    with pytest.raises(unsplash.UnsplashError, match="UNSPLASH_ACCESS_KEY"):
        unsplash.search_portraits("q", 2)


def test_drinking_photos_are_skipped(monkeypatch, key):
    rows = [{**_result(0), "alt_description": "friends toasting with whisky glasses"},
            {**_result(1), "user": {"name": "OurWhisky Foundation", "links": {"html": "https://unsplash.com/@w"}}},
            {**_result(2), "alt_description": "girls smiling at a birthday party"}]
    monkeypatch.setattr(unsplash.httpx, "get", lambda *a, **k: httpx.Response(200, json={"results": rows}))
    assert [p.id for p in unsplash.search_portraits("party", 3)] == ["p2"]


def test_sized_url_asks_unsplash_for_a_face_crop():
    url = unsplash.sized_url("https://images.unsplash.com/photo-1?ixid=x", 907, 960)
    assert url == "https://images.unsplash.com/photo-1?ixid=x&w=907&h=960&fit=crop&crop=faces&q=80&fm=jpg"


# ── choosing and saving photos per template
def test_query_own_words_win_else_occasion_and_style():
    assert sp.query_for({"sample_query": "  grandparents   smiling "}) == "grandparents smiling"
    assert sp.query_for({"occasion": "birthday", "style": "genz"}) == "young friends birthday party celebration friends"
    assert sp.query_for({"occasion": "other", "style": "x"}, "Wedding") == "Wedding people"


def test_first_preview_searches_once_saves_and_tracks(api, fake_db):
    tpl = {"id": "T", "occasion": "birthday", "style": "retro"}
    photos = sp.ensure_photos(tpl, 3)
    assert len(photos) == 3 and len(api["search"]) == 1 and api["search"][0]["per_page"] == 5
    assert len(api["track"]) == 3  # one download ping per photo used
    saved = fake_db.updates[0]["sample_photos"]
    assert saved["query"] == "vintage birthday party celebration friends" and len(saved["photos"]) == 5


def test_saved_photos_are_reused_without_a_call(api, fake_db):
    tpl = {"id": "T", "occasion": "birthday", "style": "retro",
           "sample_photos": {"query": "vintage birthday party celebration friends", "photos": [{"id": f"p{i}", "raw_url": "u"} for i in range(5)]}}
    assert len(sp.ensure_photos(tpl, 4)) == 4 and not api["search"] and not fake_db.updates


def test_new_query_or_more_photos_search_again(api, fake_db):
    tpl = {"id": "T", "occasion": "birthday", "style": "retro", "sample_query": "family picnic",
           "sample_photos": {"query": "old words", "photos": [{"id": "p0", "raw_url": "u"}]}}
    sp.ensure_photos(tpl, 2)
    assert api["search"][0]["query"] == "family picnic" and fake_db.updates


def test_no_key_or_unsplash_down_means_silhouettes(monkeypatch, fake_db):
    monkeypatch.setattr(get_settings(), "unsplash_access_key", "")
    assert sp.ensure_photos({"id": "T", "occasion": "birthday"}, 3) == []
    monkeypatch.setattr(get_settings(), "unsplash_access_key", "k")
    monkeypatch.setattr(unsplash.httpx, "get", lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectError("down")))
    assert sp.ensure_photos({"id": "T", "occasion": "birthday"}, 3) == [] and not fake_db.updates


# ── previews use them
def test_video_preview_hotlinks_full_screen_and_per_frame_crops(monkeypatch):
    picked = [{"raw_url": f"https://images.unsplash.com/photo-{i}?ixid=x"} for i in range(3)]
    monkeypatch.setattr(service, "ensure_photos", lambda tpl, n, cat="": picked)
    monkeypatch.setattr(service, "photo_frames", lambda tpl, **kw: {1: {(907, 960)}, 2: {(1080, 1920)}})
    layout = type("L", (), {"slots": [Slot(x=0, y=0, w=1, h=1)]})()
    urls, variants = service._video_samples({"id": "T", "occasion": "birthday"}, layout, 3)
    assert urls[0].endswith("&w=1080&h=1920&fit=crop&crop=faces&q=80&fm=jpg") and len(urls) == 3
    assert variants["1:907x960"] == unsplash.sized_url(picked[0]["raw_url"], 907, 960)
    assert variants["2:1080x1920"].startswith("https://images.unsplash.com/photo-1?")


def test_video_preview_falls_back_to_uploaded_silhouettes(monkeypatch):
    monkeypatch.setattr(service, "ensure_photos", lambda tpl, n, cat="": [])
    monkeypatch.setattr(service, "upload_bytes", lambda bucket, path, data, ct: path)
    monkeypatch.setattr(service, "public_url", lambda bucket, path: f"https://pub/{path}")
    layout = type("L", (), {"slots": [Slot(x=0, y=0, w=1, h=1)]})()
    urls, variants = service._video_samples({"id": "T", "occasion": "birthday"}, layout, 2)
    assert len(urls) == 2 and all(u.startswith("https://pub/templates/T/samples/") for u in urls) and variants == {}


def test_photo_template_downloads_slot_sized_photos_or_falls_back(monkeypatch):
    picked = [{"raw_url": "https://images.unsplash.com/photo-9?ixid=x"}]
    seen = []
    monkeypatch.setattr(service, "ensure_photos", lambda tpl, n, cat="": picked)
    monkeypatch.setattr(service, "_download", lambda url: seen.append(url) or b"jpg")
    layout = type("L", (), {"slots": [Slot(x=0, y=0, w=0.5, h=0.25), Slot(x=0.5, y=0, w=0.5, h=0.25)], "photo_count": 2})()
    assert service._image_samples({"id": "T", "occasion": "birthday"}, layout) == [b"jpg", b"jpg"]
    assert all("&w=540&h=480&" in u for u in seen)
    monkeypatch.setattr(service, "_download", lambda url: (_ for _ in ()).throw(RuntimeError("404")))
    out = service._image_samples({"id": "T", "occasion": "birthday"}, layout)
    assert len(out) == 2 and out[0][:2] == b"\xff\xd8"  # silhouettes (JPEG)
