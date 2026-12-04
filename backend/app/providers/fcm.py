"""Firebase Cloud Messaging (FCM) HTTP v1: sends push notifications to the app's phones.

Docs: https://firebase.google.com/docs/cloud-messaging/send-message (REST `projects/{id}/messages:send`).
No firebase-admin package: the service account's private key signs a short JWT (RS256, pyjwt), which Google swaps for
an OAuth access token (cached ~55 min). The key lives in FIREBASE_SERVICE_ACCOUNT (the JSON file's text, or base64 of it).

Android look: channel "geetzy" (made by the app), brand colour, the admin's image as the "big picture". The small icon is
the app's default notification icon (expo-notifications plugin in app.json), so it is not sent here.
"""
from __future__ import annotations

import base64
import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache

import httpx
import jwt

from ..config import get_settings

log = logging.getLogger("geetzy.fcm")

TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
SEND_URL = "https://fcm.googleapis.com/v1/projects/{project}/messages:send"
CHANNEL_ID = "geetzy"
BRAND_COLOR = "#FF4D8D"
MAX_PARALLEL = 20

# FCM answers that mean "this phone token will never work again": stop sending to it.
DEAD_CODES = {"UNREGISTERED", "SENDER_ID_MISMATCH"}


class FcmError(RuntimeError):
    pass


@dataclass(frozen=True)
class Result:
    ok: bool
    token_dead: bool = False
    error: str | None = None


@dataclass(frozen=True)
class Push:
    title: str
    body: str = ""
    image_url: str | None = None
    data: dict[str, str] | None = None  # e.g. {"route": "/library", "kind": "video_ready"}


@lru_cache
def _account() -> dict:
    raw = get_settings().firebase_service_account.strip()
    if not raw:
        raise FcmError("Push notifications are not set up (FIREBASE_SERVICE_ACCOUNT is empty).")
    if not raw.startswith("{"):
        try:
            raw = base64.b64decode(raw).decode("utf-8")
        except Exception as e:  # noqa: BLE001
            raise FcmError("FIREBASE_SERVICE_ACCOUNT is not JSON or base64 JSON.") from e
    try:
        acc = json.loads(raw)
    except json.JSONDecodeError as e:
        raise FcmError("FIREBASE_SERVICE_ACCOUNT is not valid JSON.") from e
    for key in ("project_id", "client_email", "private_key"):
        if not acc.get(key):
            raise FcmError(f"FIREBASE_SERVICE_ACCOUNT has no {key}.")
    return acc


def configured() -> bool:
    try:
        _account()
        return True
    except FcmError:
        return False


_token_lock = threading.Lock()
_token: tuple[str, float] | None = None  # (access token, expires at)


def _access_token(client: httpx.Client) -> str:
    global _token
    with _token_lock:
        if _token and _token[1] - 300 > time.time():
            return _token[0]
        acc = _account()
        now = int(time.time())
        assertion = jwt.encode(
            {"iss": acc["client_email"], "scope": SCOPE, "aud": TOKEN_URL, "iat": now, "exp": now + 3600},
            acc["private_key"], algorithm="RS256", headers={"kid": acc.get("private_key_id")} if acc.get("private_key_id") else None,
        )
        res = client.post(TOKEN_URL, data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion}, timeout=20)
        if res.status_code != 200:
            raise FcmError(f"Google sign-in for FCM failed ({res.status_code}): {res.text[:200]}")
        body = res.json()
        _token = (body["access_token"], time.time() + int(body.get("expires_in", 3600)))
        return _token[0]


def message(token: str, push: Push) -> dict:
    """The FCM v1 message body. Data values must be strings."""
    note: dict = {"title": push.title[:100], "body": push.body[:400]}
    android_note: dict = {"channel_id": CHANNEL_ID, "color": BRAND_COLOR}
    if push.image_url:
        note["image"] = push.image_url
        android_note["image"] = push.image_url
    return {"message": {
        "token": token,
        "notification": note,
        "data": {k: str(v) for k, v in (push.data or {}).items() if v is not None},
        "android": {"priority": "HIGH", "notification": android_note},
    }}


def _error_code(res: httpx.Response) -> tuple[str, str]:
    try:
        err = res.json().get("error", {})
    except ValueError:
        return "", res.text[:200]
    code = ""
    for d in err.get("details") or []:
        code = d.get("errorCode") or code
    return code or err.get("status", ""), err.get("message", "")[:200]


def _send_one(client: httpx.Client, url: str, token: str, push: Push) -> Result:
    try:
        res = client.post(url, json=message(token, push), headers={"Authorization": f"Bearer {_access_token(client)}"}, timeout=20)
    except httpx.HTTPError as e:
        return Result(ok=False, error=f"network: {e}"[:200])
    if res.status_code == 200:
        return Result(ok=True)
    code, msg = _error_code(res)
    dead = code in DEAD_CODES or res.status_code == 404 or (code == "INVALID_ARGUMENT" and "token" in msg.lower())
    return Result(ok=False, token_dead=dead, error=f"{res.status_code} {code} {msg}".strip())


def send_many(tokens: list[str], push: Push, *, client: httpx.Client | None = None) -> dict[str, Result]:
    """Sends the same push to many phones (max 20 at once). Returns {token: Result}. Never raises per token."""
    if not tokens:
        return {}
    url = SEND_URL.format(project=_account()["project_id"])
    own = client is None
    client = client or httpx.Client()
    try:
        _access_token(client)  # once, before the threads (a bad key fails the whole send with a clear message)
        with ThreadPoolExecutor(max_workers=min(MAX_PARALLEL, len(tokens))) as pool:
            results = list(pool.map(lambda t: _send_one(client, url, t, push), tokens))
    finally:
        if own:
            client.close()
    return dict(zip(tokens, results))


def reset_cache() -> None:
    """Tests / key rotation: forget the parsed key and the access token."""
    global _token
    _account.cache_clear()
    _token = None
