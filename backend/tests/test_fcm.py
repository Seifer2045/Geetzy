"""FCM HTTP v1 sender: service-account JWT → access token, message shape, dead tokens."""
import base64
import json

import httpx
import jwt
import pytest
import respx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.config import get_settings
from app.providers import fcm

SEND = "https://fcm.googleapis.com/v1/projects/geetzy-test/messages:send"


@pytest.fixture
def key():
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    return k, pem


def _configure(monkeypatch, value: str):
    monkeypatch.setenv("FIREBASE_SERVICE_ACCOUNT", value)
    get_settings.cache_clear()
    fcm.reset_cache()


@pytest.fixture
def account(monkeypatch, key):
    acc = {"type": "service_account", "project_id": "geetzy-test", "private_key_id": "kid1", "private_key": key[1],
           "client_email": "push@geetzy-test.iam.gserviceaccount.com"}
    _configure(monkeypatch, json.dumps(acc))
    yield acc
    monkeypatch.delenv("FIREBASE_SERVICE_ACCOUNT")
    get_settings.cache_clear()
    fcm.reset_cache()


def test_not_configured_without_a_key(monkeypatch):
    _configure(monkeypatch, "")
    assert fcm.configured() is False
    with pytest.raises(fcm.FcmError):
        fcm.send_many(["t" * 30], fcm.Push(title="Hi"))
    get_settings.cache_clear()
    fcm.reset_cache()


def test_base64_key_is_accepted(monkeypatch, key):
    acc = {"project_id": "p", "client_email": "a@b", "private_key": key[1]}
    _configure(monkeypatch, base64.b64encode(json.dumps(acc).encode()).decode())
    assert fcm.configured()
    get_settings.cache_clear()
    fcm.reset_cache()


def test_message_shape():
    m = fcm.message("tok", fcm.Push(title="Ready", body="Watch it", image_url="https://x/i.jpg", data={"route": "/library", "n": 3}))
    msg = m["message"]
    assert msg["token"] == "tok"
    assert msg["notification"] == {"title": "Ready", "body": "Watch it", "image": "https://x/i.jpg"}
    assert msg["data"] == {"route": "/library", "n": "3"}  # FCM data values must be strings
    assert msg["android"]["priority"] == "HIGH"
    assert msg["android"]["notification"]["channel_id"] == "geetzy"
    assert msg["android"]["notification"]["image"] == "https://x/i.jpg"


@respx.mock
def test_send_many_signs_in_once_and_reports_dead_tokens(account, key):
    seen_assertions = []

    def token_route(request: httpx.Request):
        form = dict(x.split("=", 1) for x in request.content.decode().split("&"))
        seen_assertions.append(form["assertion"])
        return httpx.Response(200, json={"access_token": "ya29.test", "expires_in": 3600})

    respx.post(fcm.TOKEN_URL).mock(side_effect=token_route)

    def send_route(request: httpx.Request):
        assert request.headers["Authorization"] == "Bearer ya29.test"
        token = json.loads(request.content)["message"]["token"]
        if token.startswith("good"):
            return httpx.Response(200, json={"name": "projects/geetzy-test/messages/1"})
        if token.startswith("gone"):
            return httpx.Response(404, json={"error": {"status": "NOT_FOUND", "message": "Requested entity was not found.",
                                                       "details": [{"errorCode": "UNREGISTERED"}]}})
        if token.startswith("junk"):
            return httpx.Response(400, json={"error": {"status": "INVALID_ARGUMENT",
                                                       "message": "The registration token is not a valid FCM registration token"}})
        return httpx.Response(503, json={"error": {"status": "UNAVAILABLE", "message": "try later"}})

    respx.post(SEND).mock(side_effect=send_route)
    tokens = ["good" + "a" * 30, "gone" + "b" * 30, "junk" + "c" * 30, "busy" + "d" * 30]
    out = fcm.send_many(tokens, fcm.Push(title="Hi", body="There"))

    assert out[tokens[0]].ok
    assert not out[tokens[1]].ok and out[tokens[1]].token_dead
    assert not out[tokens[2]].ok and out[tokens[2]].token_dead
    assert not out[tokens[3]].ok and not out[tokens[3]].token_dead  # a server hiccup is not a dead phone
    assert len(seen_assertions) == 1  # one sign-in, cached for all sends

    from urllib.parse import unquote
    claims = jwt.decode(unquote(seen_assertions[0]), key[0].public_key(), algorithms=["RS256"], audience=fcm.TOKEN_URL)
    assert claims["iss"] == account["client_email"] and claims["scope"] == fcm.SCOPE


@respx.mock
def test_bad_key_fails_clearly(account):
    respx.post(fcm.TOKEN_URL).mock(return_value=httpx.Response(400, json={"error": "invalid_grant"}))
    with pytest.raises(fcm.FcmError, match="Google sign-in for FCM failed"):
        fcm.send_many(["good" + "a" * 30], fcm.Push(title="Hi"))
