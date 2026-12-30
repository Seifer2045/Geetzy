"""Custom birthday date: templates that show {{birth_day}} / {{birth_month}} / {{birth_date}} ask the user for day + month."""
import copy

import pytest
from fastapi import HTTPException

from app.api import common, gifts
from app.auth import AuthUser
from app.reverse import design
from app.schemas import CreateGiftInput
from app.services.birthday import birthday_values, valid
from app.video import shotstack_template as st
from tests.samples import EXAMPLE


def _text(text, start=0.0, length=3.0, **asset):
    return {"asset": {"type": "text", "text": text, "width": 800, "height": 200, "font": {"family": "Poppins", "size": 90}, **asset},
            "start": start, "length": length}


def _with_date(movie, *texts):
    m = copy.deepcopy(movie)
    m["timeline"]["tracks"].insert(0, {"clips": list(texts)})
    return m


def _texts(body):
    return [c["asset"].get("text") for t in body["timeline"]["tracks"] for c in t["clips"] if c["asset"]["type"] == "text"]


# ───────────────────────────────────────────────────────────── the date itself
def test_day_must_fit_the_month_and_29_february_is_allowed():
    assert valid(1, 12) and valid(29, 2) and valid(31, 1)
    assert not valid(31, 4) and not valid(30, 2) and not valid(0, 5) and not valid(5, 13) and not valid(None, 5)
    assert birthday_values(1, 12) == {"birth_day": "1", "birth_month": "December", "birth_date": "1 December"}
    assert birthday_values(None, None) == {} and birthday_values(31, 4) == {}


# ───────────────────────────────────────────────────────────── Shotstack template
def test_a_design_with_a_date_placeholder_needs_a_birthday_and_renders_the_users_date():
    movie = _with_date(EXAMPLE, _text("{{birth_day}}", size=200), _text("{{birth_month}}"), _text("Born {{ birth_date }}"))
    assert st.uses_birthday(movie) and st.uses_birthday(str(movie).replace("'", '"'))
    assert not st.uses_birthday(EXAMPLE) and not st.uses_birthday(None)
    assert st.validate(movie, photos_min=3, photos_max=5) == []
    ctx = st.RenderContext(kind="hd", photo_urls=["https://p/1.jpg"] * 3, duration_sec=9, audio_url="https://a/s.mp3",
                           values={"name": "Priya", **birthday_values(15, 8)})
    texts = _texts(st.render(movie, ctx))
    assert "15" in texts and "August" in texts and "Born 15 August" in texts


def test_template_api_says_when_a_birthday_is_needed():
    row = {"id": "T", "name": "Call", "occasion": "birthday", "style": "genz", "price_tier_id": "tier_29", "custom_price_inr": 0,
           "original_price_inr": None, "duration_sec": 10, "photos_min": 1, "photos_max": 3, "made_count": 0, "description": "",
           "tags": [], "color_from": "#000000", "color_to": "#111111", "preview_url": None, "trending": False,
           "price_tiers": {"price_inr": 29}}
    assert common.to_template({**row, "movie_json": _with_date(EXAMPLE, _text("{{birth_month}}"))}).needs_birthday is True
    t = common.to_template({**row, "movie_json": EXAMPLE})
    assert t.needs_birthday is False and t.model_dump(by_alias=True)["needsBirthday"] is False


# ───────────────────────────────────────────────────────────── POST /gifts
def _create(monkeypatch, movie, **body):
    sent = {}

    class Chain:
        def __getattr__(self, _):
            return lambda *a, **k: self

        def rpc(self, name, params):
            sent.update(params)
            return type("R", (), {"execute": lambda s: type("D", (), {"data": {"id": "g1"}})()})()

    monkeypatch.setattr(gifts, "db", lambda: Chain())
    monkeypatch.setattr(gifts, "one", lambda res: {"song_mode": "fixed", "duration_sec": 10, "movie_json": movie})
    monkeypatch.setattr(gifts, "ensure_active", lambda u: None)
    monkeypatch.setattr(gifts, "check_own_path", lambda p, u: p)
    monkeypatch.setattr(gifts, "own_gift", lambda gid, u: {"id": gid})
    monkeypatch.setattr(gifts, "to_gift", lambda r: r)
    inp = CreateGiftInput(template_id="T", recipient_name="Priya", sender_name="Rahul", photo_paths=["u1/a.jpg"], **body)
    return gifts.create_gift(inp, AuthUser(id="u1", email=None), credits=False), sent


def test_a_date_template_needs_a_valid_date_other_templates_ignore_it(monkeypatch):
    dated = _with_date(EXAMPLE, _text("{{birth_day}}"))
    for bad in ({}, {"birth_day": 31, "birth_month": 4}):
        with pytest.raises(HTTPException) as e:
            _create(monkeypatch, dated, **bad)
        assert e.value.status_code == 422
    _, sent = _create(monkeypatch, dated, birth_day=29, birth_month=2)
    assert sent["p_birth_day"] == 29 and sent["p_birth_month"] == 2
    _, sent = _create(monkeypatch, EXAMPLE, birth_day=1, birth_month=1)
    assert "p_birth_day" not in sent  # not a date template: nothing extra sent to the database
    assert CreateGiftInput.model_validate({"templateId": "T", "recipientName": "P", "senderName": "R", "photoPaths": ["u1/a"],
                                           "birthDay": 5, "birthMonth": 6}).birth_month == 6


# ───────────────────────────────────────────────────────────── analyzer safety net
def test_a_copied_date_becomes_the_users_birthday_but_other_numbers_stay():
    html_month = {"asset": {"type": "html", "html": "<p>December</p>", "css": "p { font-size: 120px; }", "width": 900, "height": 200},
                  "start": 0.5, "length": 2}
    movie = {"timeline": {"tracks": [{"clips": [
        _text("1", start=0.5, length=2), html_month,           # the "is calling" screen: big day + month at the same time
        _text("3", start=5, length=1),                          # a countdown number later on: not a date
        _text("1st Dec", start=6, length=2),                    # day + month on one line
        _text("Happy Birthday", start=0, length=9),
    ]}]}}
    found = design.replace_dates(movie)
    clips = movie["timeline"]["tracks"][0]["clips"]
    assert clips[0]["asset"]["text"] == "{{birth_day}}"
    assert clips[1]["asset"]["html"] == "<p>{{birth_month}}</p>"
    assert clips[2]["asset"]["text"] == "3" and clips[4]["asset"]["text"] == "Happy Birthday"
    assert clips[3]["asset"]["text"] == "{{birth_date}}"
    assert sorted(found) == ["1 December", "1st Dec"]
    assert design.replace_dates(movie) == []  # already placeholders: nothing changes


def test_a_lone_month_without_a_day_still_becomes_the_month_placeholder():
    movie = {"timeline": {"tracks": [{"clips": [_text("MAY"), _text("12", start=10)]}]}}
    assert design.replace_dates(movie) == ["MAY"]
    assert _texts(movie) == ["{{birth_month}}", "12"]  # "12" is not on screen with the month


# ───────────────────────────────────────────────────────────── any occasion + optional year (2026-12-02)
from app.services.birthday import date_kind  # noqa: E402


def test_the_year_is_checked_only_when_given_and_29_february_needs_a_leap_year():
    assert valid(29, 2) and valid(29, 2, 2020) and not valid(29, 2, 2021)
    assert valid(12, 3, 2021) and not valid(12, 3, 1899) and not valid(12, 3, 2999)
    assert birthday_values(12, 3, 2021) == {"birth_day": "12", "birth_month": "March", "birth_date": "12 March", "date_year": "2021"}
    assert "date_year" not in birthday_values(29, 2, 2021)  # a wrong year is left out, the day + month stay


def test_what_the_date_is_comes_from_the_admin_else_from_the_category():
    assert date_kind({"date_kind": "birthday", "categories": {"slug": "apology"}}) == "birthday"  # admin's choice wins
    assert date_kind({"categories": {"slug": "anniversary"}}) == "anniversary"
    assert date_kind({"categories": {"slug": "birthday"}}) == "birthday"
    assert date_kind({"categories": {"slug": "apology"}}) == "special"
    assert date_kind({"occasion": "anniversary"}) == "anniversary"  # no category joined: the template's occasion


def test_template_api_tells_the_app_what_the_date_is_and_whether_the_year_is_needed():
    row = {"id": "T", "name": "Us", "occasion": "anniversary", "style": "genz", "price_tier_id": "tier_29", "custom_price_inr": 0,
           "original_price_inr": None, "duration_sec": 10, "photos_min": 1, "photos_max": 3, "made_count": 0, "description": "",
           "tags": [], "color_from": "#000000", "color_to": "#111111", "preview_url": None, "trending": False,
           "price_tiers": {"price_inr": 29}, "categories": {"slug": "anniversary"}}
    t = common.to_template({**row, "movie_json": _with_date(EXAMPLE, _text("{{birth_date}} {{date_year}}"))}).model_dump(by_alias=True)
    assert t["needsBirthday"] is True and t["dateKind"] == "anniversary" and t["needsYear"] is True
    t = common.to_template({**row, "movie_json": _with_date(EXAMPLE, _text("{{birth_month}}")), "date_kind": "special"})
    assert t.date_kind == "special" and t.needs_year is False
    t = common.to_template({**row, "movie_json": EXAMPLE})
    assert t.needs_birthday is False and t.date_kind is None and t.needs_year is False


def test_the_year_is_required_and_sent_only_for_designs_that_show_it(monkeypatch):
    with_year = _with_date(EXAMPLE, _text("{{birth_date}} {{date_year}}"))
    with pytest.raises(HTTPException) as e:
        _create(monkeypatch, with_year, birth_day=12, birth_month=3)
    assert e.value.status_code == 422 and "year" in e.value.detail
    with pytest.raises(HTTPException):
        _create(monkeypatch, with_year, birth_day=29, birth_month=2, birth_year=2021)  # not a leap year
    _, sent = _create(monkeypatch, with_year, birth_day=12, birth_month=3, birth_year=2021)
    assert sent["p_birth_year"] == 2021
    _, sent = _create(monkeypatch, _with_date(EXAMPLE, _text("{{birth_day}}")), birth_day=12, birth_month=3, birth_year=2021)
    assert "p_birth_year" not in sent  # the design shows no year


def test_the_missing_date_message_follows_the_occasion(monkeypatch):
    dated = _with_date(EXAMPLE, _text("{{birth_day}}"))
    _create(monkeypatch, EXAMPLE)  # sets up the fake database; `one` is replaced below
    for tpl_extra, label in (({"categories": {"slug": "anniversary"}}, "anniversary date"), ({"date_kind": "special"}, "the date.")):
        monkeypatch.setattr(gifts, "one", lambda res, x=tpl_extra: {"song_mode": "fixed", "duration_sec": 10, "movie_json": dated, **x})
        with pytest.raises(HTTPException) as e:
            gifts.create_gift(CreateGiftInput(template_id="T", recipient_name="P", sender_name="R", photo_paths=["u1/a.jpg"]),
                              AuthUser(id="u1", email=None))
        assert label in e.value.detail


def test_the_year_is_rendered_from_the_users_date():
    movie = _with_date(EXAMPLE, _text("Since {{date_year}}"))
    assert st.uses_year(movie) and st.uses_birthday(movie) and not st.uses_year(_with_date(EXAMPLE, _text("{{birth_day}}")))
    ctx = st.RenderContext(kind="hd", photo_urls=["https://p/1.jpg"] * 3, duration_sec=9, audio_url="https://a/s.mp3",
                           values={"name": "Priya", **birthday_values(12, 3, 2019)})
    assert "Since 2019" in _texts(st.render(movie, ctx))


def test_a_copied_date_with_a_year_becomes_the_users_date_and_year():
    movie = {"timeline": {"tracks": [{"clips": [
        _text("12 March 2021", start=0, length=2),
        _text("March", start=3, length=2), _text("2019", start=3, length=2),  # month + year as two clips at the same time
        _text("2024", start=8, length=1),                                      # a lone year with no date on screen: stays
        _text("June, 2020", start=10, length=1),
    ]}]}}
    found = design.replace_dates(movie)
    assert _texts(movie) == ["{{birth_date}} {{date_year}}", "{{birth_month}}", "{{date_year}}", "2024", "{{birth_month}} {{date_year}}"]
    assert "12 March 2021" in found and "March 2019" in found
