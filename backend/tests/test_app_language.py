"""App language (English / हिन्दी): Accept-Language → server messages, profile app_language → pushes, /me, library parts."""
from fastapi.testclient import TestClient

from app import i18n, main
from app.api import gifts as gifts_api
from app.api import notifications as notif_api
from app.auth import AuthUser, current_user
from app.services import notify, rewards
from app.services.notify import gift_event as real_gift_event  # conftest stubs it for the pipeline tests

from tests.test_notifications import FakeDB
from tests.test_poster import _Query, _row

USER = AuthUser(id="u1", email="u1@example.com")


def test_parse_accept_language():
    assert i18n.parse("hi") == "hi"
    assert i18n.parse("hi-IN,en;q=0.8") == "hi"
    assert i18n.parse("en") == "en"
    assert i18n.parse("en-IN,hi;q=0.5") == "en"  # only the first choice counts
    assert i18n.parse(None) == i18n.parse("") == i18n.parse("fr") == "en"
    assert i18n.clean("hi") == "hi" and i18n.clean(None) == i18n.clean("xx") == "en"


def test_tr_uses_the_request_language_or_the_given_one():
    assert i18n.tr("Hello", "नमस्ते") == "Hello"  # no request: English
    token = i18n._current.set("hi")
    try:
        assert i18n.tr("Hello", "नमस्ते") == "नमस्ते"
        assert i18n.tr("Hello", "नमस्ते", lang="en") == "Hello"  # explicit wins
        assert rewards.label(20, None) == "20% छूट" and rewards.label(100, None) == "फ़्री वीडियो"
        assert rewards.label(None, 15) == "₹15 छूट"
    finally:
        i18n._current.reset(token)
    assert rewards.label(20, None) == "20% off"


def test_error_details_follow_accept_language(monkeypatch):
    monkeypatch.setattr(notif_api, "db", lambda: FakeDB({"campaigns": []}))
    main.app.dependency_overrides[current_user] = lambda: USER
    try:
        client = TestClient(main.app)
        hi = client.post("/popups/x/seen", headers={"Accept-Language": "hi"})
        en = client.post("/popups/x/seen", headers={"Accept-Language": "en"})
        plain = client.post("/popups/x/seen")
    finally:
        main.app.dependency_overrides.clear()
    assert hi.status_code == 404 and hi.json()["detail"] == "पॉप-अप नहीं मिला"
    assert en.json()["detail"] == plain.json()["detail"] == "Pop-up not found"


def _gift(**kw):
    return {"id": "g1", "user_id": "u1", "recipient_name": "Riya", "for_self": False, "templates": {"output_type": "song_video"}, **kw}


def _event(monkeypatch, tables, status="preview_ready"):
    fake = FakeDB(tables, upsert_result={"notifications": [{"id": "n1"}]})
    monkeypatch.setattr(notify, "db", lambda: fake)
    monkeypatch.setattr(notify.fcm, "configured", lambda: True)
    pushed = []
    monkeypatch.setattr(notify, "push_user", lambda uid, push, **kw: pushed.append(push) or {"sent": 1})
    assert real_gift_event("g1", status) == "pushed"
    row = [w for w in fake.writes if w[0] == "notifications"][0][2]
    return row, pushed[0]


def test_gift_push_is_in_the_users_app_language(monkeypatch):
    row, push = _event(monkeypatch, {"gifts": [_gift()], "profiles": [{"app_language": "hi"}]})
    assert row["title"] == push.title == "Riya का गाना वीडियो तैयार है"
    assert push.body == "अभी देखें और Riya को भेजें।"

    row, _ = _event(monkeypatch, {"gifts": [_gift(for_self=True)], "profiles": [{"app_language": "hi"}]}, "failed")
    assert row["title"] == "आपका गाना वीडियो नहीं बन पाया" and "पैसा नहीं लिया" in row["body"]

    # English profile, or no profile row / no column yet: English as before
    row, _ = _event(monkeypatch, {"gifts": [_gift()], "profiles": [{"app_language": "en"}]})
    assert row["title"] == "Riya's song video is ready"
    row, _ = _event(monkeypatch, {"gifts": [_gift()]})
    assert row["title"] == "Riya's song video is ready"


def test_user_language_falls_back_to_english_when_the_lookup_fails(monkeypatch):
    def boom():
        raise RuntimeError("column app_language does not exist")
    monkeypatch.setattr(notify, "db", boom)
    assert notify._user_language("u1") == "en"


def test_me_reads_and_saves_the_app_language(monkeypatch):
    profile = {"full_name": "Rahul", "email": "r@x.in", "my_dates": {}, "push_enabled": True, "app_language": "hi"}
    fake = FakeDB({"profiles": [profile]})
    monkeypatch.setattr(gifts_api, "db", lambda: fake)
    main.app.dependency_overrides[current_user] = lambda: USER
    try:
        client = TestClient(main.app)
        assert client.get("/me").json()["appLanguage"] == "hi"
        res = client.patch("/me", json={"appLanguage": "en"})
        bad = client.patch("/me", json={"appLanguage": "fr"})
        untouched = len(fake.writes)
        client.patch("/me", json={})
    finally:
        main.app.dependency_overrides.clear()
    assert res.status_code == 200
    assert ("profiles", "update", {"app_language": "en"}) in fake.writes
    assert bad.status_code == 422  # only en / hi
    assert len(fake.writes) == untouched  # nothing to change: no write

    profile.pop("app_language")  # before the migration: English
    assert gifts_api.me(USER).app_language == "en"


def test_library_items_carry_the_parts_for_the_apps_own_title(monkeypatch):
    rows = [_row("g1", "rendering"), {**_row("g2", "rendering"), "for_self": True}]
    monkeypatch.setattr(gifts_api, "db", lambda: type("D", (), {"table": lambda _s, _t: _Query(rows)})())
    monkeypatch.setattr(gifts_api, "signed_urls", lambda bucket, paths: {})
    main.app.dependency_overrides[current_user] = lambda: AuthUser(id="u1", email=None)
    try:
        items = {i["giftId"]: i for i in TestClient(main.app).get("/library").json()}
    finally:
        main.app.dependency_overrides.clear()
    g1, g2 = items["g1"], items["g2"]
    assert g1["title"] == "For Priya" and g1["subtitle"] == "Birthday · Confetti Pop"  # old apps keep working
    assert (g1["forSelf"], g1["recipientName"], g1["occasion"], g1["templateName"]) == (False, "Priya", "birthday", "Confetti Pop")
    assert g2["forSelf"] is True and g2["title"] == "For me"
