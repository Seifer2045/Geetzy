from fastapi.testclient import TestClient

from app import main, pipeline
from app.schemas import CreateGiftInput

client = TestClient(main.app)


def test_health():
    assert client.get("/health").json() == {"ok": True}


def test_user_routes_need_sign_in():
    assert client.get("/library").status_code == 401
    assert client.get("/gifts/abc", headers={"Authorization": "Token x"}).status_code == 401


def test_internal_routes_need_secret(monkeypatch):
    monkeypatch.setattr(pipeline, "sweep", lambda: {"ok": 1})
    assert client.post("/internal/sweep").status_code == 403
    assert client.post("/internal/sweep", headers={"x-internal-secret": "wrong"}).status_code == 403
    assert client.post("/internal/sweep", headers={"x-internal-secret": "internal-test"}).json() == {"ok": 1}


def test_webhook_checks_secret_and_forwards(monkeypatch):
    calls = []
    monkeypatch.setattr(pipeline, "on_render_done", lambda job, **kw: calls.append((job, kw)) or "done")
    bad = client.post("/webhooks/shotstack?secret=nope&job=j1", json={"status": "done"})
    assert bad.status_code == 403
    ok = client.post("/webhooks/shotstack?secret=webhook-test&job=j1",
                     json={"type": "edit", "action": "render", "id": "r1", "status": "done", "url": "https://cdn/x.mp4", "error": ""})
    assert ok.json() == {"result": "done"}
    assert calls == [("j1", {"success": True, "video_url": "https://cdn/x.mp4", "error": None})]


def test_webhook_failed_render_and_in_between_steps(monkeypatch):
    calls = []
    monkeypatch.setattr(pipeline, "on_render_done", lambda job, **kw: calls.append((job, kw)) or "error")
    out = client.post("/webhooks/shotstack?secret=webhook-test&job=j2", json={"status": "failed", "error": "bad image"})
    assert out.json() == {"result": "error"} and calls == [("j2", {"success": False, "video_url": None, "error": "bad image"})]
    assert client.post("/webhooks/shotstack?secret=webhook-test&job=j3", json={"status": "rendering"}).json() == {"result": "ignored"}
    assert len(calls) == 1


def test_webhook_template_preview_goes_to_the_studio(monkeypatch):
    from app.studio import service as studio_service
    seen = []
    monkeypatch.setattr(studio_service, "on_template_preview_done", lambda job, **kw: seen.append((job, kw)) or "done")
    out = client.post("/webhooks/shotstack?secret=webhook-test&job=t1&type=template", json={"status": "done", "url": "https://cdn/p.mp4"})
    assert out.json() == {"result": "done"} and seen[0][1]["video_url"] == "https://cdn/p.mp4"


def test_webhook_test_ping_is_ignored(monkeypatch):
    monkeypatch.setattr(pipeline, "on_render_done", lambda *a, **k: (_ for _ in ()).throw(AssertionError("called")))
    assert client.post("/webhooks/shotstack?secret=webhook-test&job=j", json={"test": True}).json() == {"ok": True}


def test_shotstack_client_uses_the_stage_url_and_key(monkeypatch):
    import httpx

    from app.video import shotstack
    sent = {}

    def post(url, headers, json, timeout):
        sent.update(url=url, key=headers["x-api-key"], body=json)
        return httpx.Response(201, json={"success": True, "message": "Created", "response": {"id": "abc"}})

    def get(url, headers, timeout):
        sent["get"] = url
        return httpx.Response(200, json={"success": True, "response": {"status": "done", "url": "https://cdn/v.mp4", "error": ""}})

    monkeypatch.setattr(shotstack.httpx, "post", post)
    monkeypatch.setattr(shotstack.httpx, "get", get)
    assert shotstack.create_render({"timeline": {}}) == "abc"
    assert sent["url"] == "https://api.shotstack.io/edit/v1/render" and sent["key"] == "test-shotstack"
    assert shotstack.get_render("abc") == {"status": "done", "url": "https://cdn/v.mp4", "error": ""}
    assert sent["get"] == "https://api.shotstack.io/edit/v1/render/abc"
    monkeypatch.setattr(shotstack.httpx, "post", lambda *a, **k: httpx.Response(400, json={"success": False, "message": "Bad clip"}))
    import pytest
    with pytest.raises(shotstack.ShotstackError, match="Bad clip"):
        shotstack.create_render({})


def test_create_gift_contract_is_camel_case():
    body = CreateGiftInput.model_validate({
        "templateId": "TPL-BD-0142", "recipientName": "Priya", "senderName": "Rahul", "funFact": "loves chai",
        "photoPaths": ["u1/a.jpg", "u1/b.jpg", "u1/c.jpg"],
        "song": {"type": "upload", "fileName": "s.mp3", "storagePath": "u1/s.mp3", "durationSec": 180,
                 "trimStartSec": 30, "fade": True},
    })
    assert body.song.type == "upload" and body.song.storage_path == "u1/s.mp3"


def test_own_path_check():
    user = main.AuthUser(id="u1", email=None)
    assert main._check_own_path("u1/x.jpg", user) == "u1/x.jpg"
    for bad in ("u2/x.jpg", "u1/../u2/x.jpg", "x.jpg"):
        try:
            main._check_own_path(bad, user)
        except main.HTTPException as e:
            assert e.status_code == 400
        else:
            raise AssertionError(bad)


def _verify(monkeypatch, price):
    """POST /payments/verify for a preview-ready gift of `price`, with the DB parts stubbed."""
    from app.api import payments
    from app.auth import AuthUser

    row = {"id": "g1", "user_id": "u1", "status": "preview_ready", "price_inr": price}
    paid, credits = [], []
    monkeypatch.setattr(payments, "own_gift", lambda gid, user, full=False: row)
    monkeypatch.setattr(payments, "ensure_active", lambda user: None)
    monkeypatch.setattr(payments, "to_gift", lambda r: {"id": r["id"]})
    monkeypatch.setattr(payments.pipeline, "mark_paid", lambda r, **kw: paid.append(kw))
    monkeypatch.setattr(payments.rewards, "best_offer", lambda user_id, price: None)  # no scratch-card voucher

    class Rpc:
        def execute(self):
            credits.append(1)
            return type("R", (), {"data": None})()
    monkeypatch.setattr(payments, "db", lambda: type("D", (), {"rpc": lambda self, *a: Rpc()})())
    from fastapi import HTTPException
    from app.schemas import VerifyPaymentInput
    try:
        res = payments.verify_payment(VerifyPaymentInput(gift_id="g1"), AuthUser(id="u1", email=None))
    except HTTPException as e:
        res = e.status_code
    return res, paid, credits


def test_a_free_template_unlocks_hd_without_paying_or_using_credits(monkeypatch):
    res, paid, credits = _verify(monkeypatch, 0)
    assert res == {"id": "g1"}
    assert paid == [{"provider": "free", "purchase_token": None, "amount_inr": 0}] and credits == []


def test_free_for_all_unlocks_a_paid_template_at_zero_without_credits(monkeypatch):
    monkeypatch.setenv("FREE_FOR_ALL", "true")
    from app.config import get_settings
    get_settings.cache_clear()
    res, paid, credits = _verify(monkeypatch, 49)
    get_settings.cache_clear()
    assert res == {"id": "g1"}
    assert paid == [{"provider": "free", "purchase_token": None, "amount_inr": 0}] and credits == []


def test_a_paid_template_still_needs_payment(monkeypatch):
    monkeypatch.setenv("ALLOW_FAKE_PAYMENTS", "false")
    from app.config import get_settings
    get_settings.cache_clear()
    res, paid, credits = _verify(monkeypatch, 49)
    get_settings.cache_clear()
    assert res == 501 and paid == [] and credits == [1]
