"""Phone sign-in: only the test number + test OTP get a one-time Supabase token; every other number is refused."""
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app import main
from app.api import phone_login


class _Query:
    def __init__(self, rows):
        self._rows = rows

    def select(self, *_a):
        return self

    def eq(self, *_a):
        return self

    def limit(self, *_a):
        return self

    def execute(self):
        return SimpleNamespace(data=self._rows)


class _Admin:
    def __init__(self):
        self.created: list[dict] = []
        self.links: list[dict] = []

    def create_user(self, attrs):
        self.created.append(attrs)

    def generate_link(self, params):
        self.links.append(params)
        return SimpleNamespace(properties=SimpleNamespace(hashed_token="hash-123"))


class _DB:
    def __init__(self, profiles):
        self._profiles = profiles
        self.auth = SimpleNamespace(admin=_Admin())

    def table(self, _name):
        return _Query(self._profiles)


def _client(monkeypatch, profiles=()):
    fake = _DB(list(profiles))
    monkeypatch.setattr(phone_login, "db", lambda: fake)
    return TestClient(main.app), fake


def test_the_test_number_with_the_right_code_gets_a_token(monkeypatch):
    client, fake = _client(monkeypatch)
    res = client.post("/auth/phone", json={"phone": "+919999999955", "otp": "123456"})
    assert res.status_code == 200
    assert res.json() == {"tokenHash": "hash-123", "type": "magiclink"}
    # first sign-in makes the account; the token is for its email
    email = "factoryofapps.info+phone9999999955@gmail.com"
    assert fake.auth.admin.created[0]["email"] == email and fake.auth.admin.created[0]["phone"] == "+919999999955"
    assert fake.auth.admin.links == [{"type": "magiclink", "email": email}]


def test_an_existing_test_account_is_not_created_again(monkeypatch):
    client, fake = _client(monkeypatch, profiles=[{"id": "u1"}])
    res = client.post("/auth/phone", json={"phone": "9999999955", "otp": "123456"})
    assert res.status_code == 200 and fake.auth.admin.created == []


def test_other_numbers_and_wrong_codes_are_refused(monkeypatch):
    client, fake = _client(monkeypatch)
    other = client.post("/auth/phone", json={"phone": "+919876543210", "otp": "123456"})
    wrong = client.post("/auth/phone", json={"phone": "9999999955", "otp": "654321"})
    hindi = client.post("/auth/phone", json={"phone": "9876543210", "otp": "123456"}, headers={"Accept-Language": "hi"})
    assert other.status_code == 403 and wrong.status_code == 401
    assert "Google" in other.json()["detail"] and "गलत" not in wrong.json()["detail"]
    assert "नंबर" in hindi.json()["detail"]
    assert fake.auth.admin.links == [] and fake.auth.admin.created == []


def test_empty_otp_setting_turns_phone_sign_in_off(monkeypatch):
    client, fake = _client(monkeypatch)
    monkeypatch.setattr(phone_login, "get_settings", lambda: SimpleNamespace(
        test_phone="9999999955", test_phone_otp="", test_phone_email="x@example.com"))
    res = client.post("/auth/phone", json={"phone": "9999999955", "otp": ""})
    assert res.status_code == 403 and fake.auth.admin.links == []


def test_national_number():
    assert phone_login.national_number("+91 99999 99955") == "9999999955"
    assert phone_login.national_number("919999999955") == "9999999955"
    assert phone_login.national_number("9999999955") == "9999999955"
