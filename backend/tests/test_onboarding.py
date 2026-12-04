"""Onboarding after login: name + date of birth + app language saved once; /me says whether it is done."""
from datetime import date, timedelta

from fastapi.testclient import TestClient
from postgrest.exceptions import APIError

from app import main
from app.api import gifts as gifts_api
from app.auth import AuthUser, current_user
from tests.test_notifications import FakeDB

USER = AuthUser(id="u1", email="rahul@example.com")


def _client(monkeypatch, fake):
    monkeypatch.setattr(gifts_api, "db", lambda: fake)
    main.app.dependency_overrides[current_user] = lambda: USER
    return TestClient(main.app)


def test_onboarding_saves_name_date_and_language(monkeypatch):
    profile = {"full_name": "Rahul Sharma", "email": "rahul@example.com", "my_dates": {}, "app_language": "en"}
    fake = FakeDB({"profiles": [profile]})
    try:
        res = _client(monkeypatch, fake).post("/me/onboarding", json={"name": "  Rahul   S ", "birthDate": "1998-03-12", "appLanguage": "hi"})
    finally:
        main.app.dependency_overrides.clear()
    assert res.status_code == 200
    saved = [w[2] for w in fake.writes if w[0] == "profiles" and w[1] == "update"][0]
    assert saved["full_name"] == "Rahul S" and saved["birth_date"] == "1998-03-12" and saved["app_language"] == "hi"
    assert saved["onboarded_at"]


def test_onboarding_rejects_empty_name_and_future_dates(monkeypatch):
    fake = FakeDB({"profiles": [{}]})
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    try:
        client = _client(monkeypatch, fake)
        empty = client.post("/me/onboarding", json={"name": "   ", "birthDate": "1998-03-12"})
        future = client.post("/me/onboarding", json={"name": "Rahul", "birthDate": tomorrow})
        ancient = client.post("/me/onboarding", json={"name": "Rahul", "birthDate": "1850-01-01"})
        long = client.post("/me/onboarding", json={"name": "R" * 41, "birthDate": "1998-03-12"})
        young = client.post("/me/onboarding", json={"name": "Riya", "birthDate": (date.today() - timedelta(days=400)).isoformat()})
    finally:
        main.app.dependency_overrides.clear()
    assert empty.status_code == future.status_code == ancient.status_code == long.status_code == 422
    assert young.status_code == 200  # no age check (product decision)
    assert len([w for w in fake.writes if w[0] == "profiles"]) == 1


def test_me_reports_onboarding_and_fills_the_birthday_from_the_date_of_birth(monkeypatch):
    monkeypatch.setattr(gifts_api, "db", lambda: FakeDB())
    row = {"full_name": "Rahul", "my_dates": {}, "birth_date": "1998-03-12", "onboarded_at": "2026-12-04T10:00:00Z"}
    monkeypatch.setattr(gifts_api, "one", lambda res: row)
    me = gifts_api.me(USER).model_dump(by_alias=True, mode="json")
    assert me["onboarded"] is True and me["birthDate"] == "1998-03-12"
    assert me["myDates"]["birthday"] == {"day": 12, "month": 3, "year": 1998}

    # a birthday saved from a "For me" video wins over the date of birth
    row["my_dates"] = {"birthday": {"day": 1, "month": 12, "year": None}}
    assert gifts_api.me(USER).my_dates["birthday"].day == 1

    # never onboarded
    monkeypatch.setattr(gifts_api, "one", lambda res: {"full_name": "Rahul", "onboarded_at": None})
    assert gifts_api.me(USER).onboarded is False


def test_before_the_migration_users_are_not_stuck_on_onboarding(monkeypatch):
    calls = []

    class _Q:
        def __init__(self, cols=""):
            self.cols = cols

        def select(self, cols):
            return _Q(cols)

        def eq(self, *a):
            return self

        def execute(self):
            calls.append(self.cols)
            if "onboarded_at" in self.cols:
                raise APIError({"message": "column profiles.onboarded_at does not exist"})
            return type("R", (), {"data": [{"full_name": "Rahul", "email": "r@x.in", "my_dates": {}}]})()

    monkeypatch.setattr(gifts_api, "db", lambda: type("D", (), {"table": lambda _s, _t: _Q()})())
    me = gifts_api.me(USER)
    assert me.name == "Rahul" and me.onboarded is True and len(calls) == 2
