""""For me" videos: the user makes the video about themselves, so there is no sender (and no dangling "With love,")."""
import copy

import pytest
from pydantic import ValidationError

from app.api import gifts
from app.auth import AuthUser
from app.placeholders import drop_signoff
from app.schemas import CreateGiftInput, SongDraftInput
from app.services.song_prompt import build_user_prompt
from app.video import shotstack_template as st
from tests.samples import EXAMPLE


def _text(text, start=0.0, length=3.0):
    return {"asset": {"type": "text", "text": text, "width": 800, "height": 200, "font": {"family": "Poppins", "size": 90}},
            "start": start, "length": length}


def _texts(body):
    return [c["asset"].get("text") for t in body["timeline"]["tracks"] for c in t["clips"] if c["asset"]["type"] == "text"]


# ───────────────────────────────────────────────────────────── input rules
def test_sender_is_needed_only_when_the_video_is_for_someone_else():
    base = {"templateId": "T", "recipientName": "Priya", "photoPaths": ["u1/a.jpg"]}
    with pytest.raises(ValidationError):
        CreateGiftInput.model_validate({**base, "senderName": "  "})
    with pytest.raises(ValidationError):
        CreateGiftInput.model_validate(base)
    me = CreateGiftInput.model_validate({**base, "senderName": "Rahul", "forSelf": True, "saveMyDate": True})
    assert me.for_self and me.sender_name == "" and me.save_my_date  # a typed sender is ignored for "For me"
    assert CreateGiftInput.model_validate({**base, "senderName": "Rahul"}).for_self is False
    draft = SongDraftInput.model_validate({"draftId": "d" * 10, "templateId": "T", "recipientName": "Priya", "forSelf": True,
                                           "mood": "happy", "singer": "female"})
    assert draft.sender_name == ""


# ───────────────────────────────────────────────────────────── sign-off
@pytest.mark.parametrize("text, out", [
    ("With love,", ""), ("with lots of love", ""), ("Love,", ""), ("From", ""), ("xoxo", ""),
    ("Happy birthday Priya! With love,", "Happy birthday Priya!"), ("Made for you — from", "Made for you"),
    ("I love you", "I love you"), ("Love you Priya", "Love you Priya"), ("Happy birthday", "Happy birthday"),
])
def test_drop_signoff(text, out):
    assert drop_signoff(text) == out


def test_for_me_video_drops_the_signoff_clips_but_keeps_them_with_a_sender():
    movie = copy.deepcopy(EXAMPLE)
    movie["timeline"]["tracks"].insert(0, {"clips": [_text("With love,"), _text("{{sender}}"), _text("Happy birthday {{name}}! With love, {{sender}}")]})
    ctx = dict(kind="hd", photo_urls=["https://p/1.jpg"] * 3, duration_sec=9, audio_url="https://a/s.mp3")
    mine = _texts(st.render(movie, st.RenderContext(**ctx, values={"name": "Priya", "sender": ""})))
    assert "With love," not in mine and "Happy birthday Priya!" in mine
    theirs = _texts(st.render(movie, st.RenderContext(**ctx, values={"name": "Priya", "sender": "Rahul"})))
    assert "With love," in theirs and "Rahul" in theirs and "Happy birthday Priya! With love, Rahul" in theirs


# ───────────────────────────────────────────────────────────── song prompt
def test_for_me_song_has_no_sender_or_relationship():
    common = dict(direction="", style="bollywood", occasion="birthday", name="Priya", fun_fact="", mood="happy", singer="female")
    mine = build_user_prompt(**common, sender="", prefs={"relationship": "friend"}, for_self=True)
    assert "for themselves" in mine and "close friend" not in mine and "from" not in mine.split("\n")[0]
    theirs = build_user_prompt(**common, sender="Rahul", prefs={"relationship": "friend"})
    assert "from Rahul" in theirs and "close friend" in theirs


# ───────────────────────────────────────────────────────────── POST /gifts + GET /me
class _Db:
    def __init__(self, profile=None):
        self.sent, self.updated, self.profile = {}, [], profile or {}

    def __getattr__(self, _):
        return lambda *a, **k: self

    def update(self, values):
        self.updated.append(values)
        return self

    def rpc(self, name, params):
        self.sent.update(params)
        return type("R", (), {"execute": lambda s: type("D", (), {"data": {"id": "g1"}})()})()


def _create(monkeypatch, fake, movie, **body):
    tpl = {"song_mode": "fixed", "duration_sec": 10, "movie_json": movie, "occasion": "birthday", "categories": {"slug": "birthday"}}
    monkeypatch.setattr(gifts, "db", lambda: fake)
    monkeypatch.setattr(gifts, "one", lambda res: fake.profile if fake.sent else tpl)
    monkeypatch.setattr(gifts, "ensure_active", lambda u: None)
    monkeypatch.setattr(gifts, "check_own_path", lambda p, u: p)
    monkeypatch.setattr(gifts, "own_gift", lambda gid, u: {"id": gid})
    monkeypatch.setattr(gifts, "to_gift", lambda r: r)
    inp = CreateGiftInput(template_id="T", recipient_name="Priya", photo_paths=["u1/a.jpg"], **body)
    return gifts.create_gift(inp, AuthUser(id="u1", email=None), credits=False)


def test_for_me_gift_sends_no_sender_and_remembers_the_date(monkeypatch):
    dated = copy.deepcopy(EXAMPLE)
    dated["timeline"]["tracks"].insert(0, {"clips": [_text("{{birth_date}}")]})
    fake = _Db(profile={"my_dates": {"anniversary": {"day": 2, "month": 3}}})
    _create(monkeypatch, fake, dated, for_self=True, save_my_date=True, birth_day=1, birth_month=12)
    assert fake.sent["p_for_self"] is True and fake.sent["p_sender_name"] == ""
    assert fake.updated == [{"my_dates": {"anniversary": {"day": 2, "month": 3}, "birthday": {"day": 1, "month": 12, "year": None}}}]

    fake = _Db()
    _create(monkeypatch, fake, dated, sender_name="Rahul", birth_day=1, birth_month=12, save_my_date=True)
    assert fake.sent["p_for_self"] is False and fake.sent["p_sender_name"] == "Rahul" and fake.updated == []


def test_me_returns_name_and_valid_saved_dates(monkeypatch):
    profile = {"full_name": "Rahul Sharma", "email": "r@x.in",
               "my_dates": {"birthday": {"day": 1, "month": 12, "year": None}, "anniversary": {"day": 40, "month": 1}}}
    monkeypatch.setattr(gifts, "db", lambda: _Db())
    monkeypatch.setattr(gifts, "one", lambda res: profile)
    me = gifts.me(AuthUser(id="u1", email=None)).model_dump(by_alias=True)
    assert me["name"] == "Rahul Sharma" and list(me["myDates"]) == ["birthday"]
    assert me["myDates"]["birthday"] == {"day": 1, "month": 12, "year": None}
