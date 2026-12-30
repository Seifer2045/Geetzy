"""Credits + Razorpay plan (services/billing.py, api/billing.py). The wallet's SQL rules are in the migration itself."""
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main, pipeline
from app.api import gifts as gifts_api
from app.auth import AuthUser, current_user
from app.config import get_settings
from app.providers import razorpay
from app.providers.razorpay import RazorpayError
from app.services import billing, offers

NOW = datetime.now(timezone.utc)
U = "user-1"


TEXTS = {lang: {"trial": {"badge": "", "title": "T", "subtitle": "{days}"}, "monthly": {"badge": "", "title": "M", "subtitle": "{price}"},
                "benefits": ["a", "b", "c"]} for lang in ("en", "hi")}
OFFER = dict(trial_enabled=True, trial_inr=49, trial_credits=100, trial_days=7, monthly_inr=299, monthly_credits=600, video_credits=50, texts=TEXTS)


class Query:
    """Just enough of the Supabase query builder for billing.py."""

    def __init__(self, fake, table):
        self.fake, self.rows, self.tests, self.op, self.negate = fake, fake.tables.setdefault(table, []), [], None, False
        self.table, self.newest, self.top = table, False, None

    def select(self, *_a, **_k): return self
    def insert(self, row): self.op = ("insert", row); return self
    def upsert(self, row, **_k): self.op = ("insert", row); return self
    def update(self, row): self.op = ("update", row); return self
    def _add(self, fn):
        self.tests.append((lambda r, n=self.negate: fn(r) != n)); self.negate = False
        return self
    @property
    def not_(self): self.negate = True; return self
    def eq(self, k, v): return self._add(lambda r: r.get(k) == v)
    def neq(self, k, v): return self._add(lambda r: r.get(k) != v)
    def is_(self, k, _null): return self._add(lambda r: r.get(k) is None)
    def gt(self, k, v): return self._add(lambda r: r.get(k) is not None and billing._time(r[k]) > billing._time(v))
    def in_(self, k, v): return self._add(lambda r: r.get(k) in v)
    def order(self, _k, desc=False): self.newest = desc; return self
    def limit(self, n): self.top = n; return self

    def execute(self):
        if self.op and self.op[0] == "insert":
            row = {"id": len(self.rows) + 1 if self.table == "billing_offers" else f"{self.table}-{len(self.rows) + 1}", "created_at": datetime.now(timezone.utc).isoformat(), "cancel_at_end": False,
                   "razorpay_subscription_id": None, **self.op[1]}
            self.rows.append(row)
            return SimpleNamespace(data=[dict(row)])
        hit = [r for r in self.rows if all(t(r) for t in self.tests)]
        if self.op:
            for r in hit:
                r.update(self.op[1])
        hit = list(reversed(hit)) if self.newest else hit
        return SimpleNamespace(data=[dict(r) for r in hit[: self.top]])


class FakeDb:
    def __init__(self):
        self.tables = {"credit_wallets": [{"user_id": U, "plan_credits": 0, "plan_expires_at": None, "trial_used_at": None}],
                       "billing_offers": [{"id": 1, **OFFER, "plan_id_test": None, "plan_id_live": None}]}

    def table(self, name): return Query(self, name)

    def rpc(self, name, p):
        w = self.tables["credit_wallets"][0]
        if name == "wallet_summary":
            data = {"plan_credits": w["plan_credits"], "bonus_credits": 0, "free_video": False, "unlimited": False,
                    "trial_available": w["trial_used_at"] is None}
        elif name == "record_plan_payment":
            pays = self.tables.setdefault("billing_payments", [])
            data = all(x["razorpay_payment_id"] != p["p_payment_id"] for x in pays)
            if data:
                pays.append({"id": len(pays), "razorpay_payment_id": p["p_payment_id"], "subscription_id": p["p_subscription"], "kind": p["p_kind"]})
                w["plan_credits"] += p["p_credits"]
                w["plan_expires_at"] = p["p_expires"]
                if p["p_kind"] == "trial":
                    w["trial_used_at"] = "now"
        else:
            raise AssertionError(name)
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=data))


class FakeRazorpay:
    def __init__(self): self.subs, self.payments, self.invoices, self.cancels, self.down, self.plans = {}, {}, {}, [], False, []
    def _up(self):
        if self.down: raise RazorpayError("down")
    def create_plan(self, *, name, amount_inr):
        self._up()
        self.plans.append((name, amount_inr))
        return {"id": f"plan_{len(self.plans)}"}
    def create_subscription(self, *, plan_id, start_at, upfront_inr, upfront_name, notes):
        self._up()
        sid = f"sub_{len(self.subs) + 1}"
        self.subs[sid] = {"id": sid, "status": "created", "start_at": start_at, "upfront": upfront_inr, "plan": plan_id, "current_end": None}
        return self.subs[sid]
    def get_subscription(self, sid): self._up(); return dict(self.subs[sid])
    def cancel_subscription(self, sid, *, at_cycle_end):
        self._up()
        if at_cycle_end and self.subs[sid]["status"] not in ("active", "pending"):
            raise RazorpayError("no billing cycle is going on", 400)
        self.cancels.append((sid, at_cycle_end))
        if not at_cycle_end: self.subs[sid]["status"] = "cancelled"
        return self.subs[sid]
    def paid_payment_ids(self, sid): return list(self.invoices.get(sid, []))
    def get_payment(self, pid): return self.payments[pid]
    def pay(self, sid, pid, rupees, status, *, end=None, invoice=True):
        self.payments[pid] = {"id": pid, "status": "captured", "currency": "INR", "amount": rupees * 100, "method": "upi"}
        if invoice: self.invoices.setdefault(sid, []).append(pid)
        self.subs[sid].update(status=status, current_end=int(end.timestamp()) if end else self.subs[sid]["current_end"])


@pytest.fixture
def env(monkeypatch):
    fake, rz = FakeDb(), FakeRazorpay()
    monkeypatch.setattr(billing, "db", lambda: fake)
    monkeypatch.setattr(offers, "db", lambda: fake)
    for name in ("create_plan", "create_subscription", "get_subscription", "cancel_subscription", "paid_payment_ids", "get_payment"):
        monkeypatch.setattr(razorpay, name, getattr(rz, name))
    s = get_settings()
    for k, v in dict(razorpay_key_id="rzp_test_x", razorpay_key_secret="sec", razorpay_webhook_secret="hook", credits_mode="optin").items():
        monkeypatch.setattr(s, k, v)
    fake.wallet = fake.tables["credit_wallets"][0]
    return SimpleNamespace(db=fake, rz=rz, wallet=fake.wallet)


@pytest.fixture
def client(env):
    main.app.dependency_overrides[current_user] = lambda: AuthUser(id=U, email=None)
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def sign(msg: str, secret="sec"): return hmac.new(secret.encode(), msg.encode(), hashlib.sha256).hexdigest()


def hook(client, event, sid, pid=None, secret="hook", eid="ev1"):
    payload = {"subscription": {"entity": {"id": sid}}}
    if pid: payload["payment"] = {"entity": {"id": pid}}
    raw = json.dumps({"event": event, "payload": payload})
    return client.post("/webhooks/razorpay", content=raw, headers={"X-Razorpay-Signature": sign(raw, secret), "X-Razorpay-Event-Id": eid})


def trial(env):
    out = billing.subscribe(U)
    env.rz.pay(out.subscription_id, "pay_t", 49, "authenticated")
    billing.verify(U, payment_id="pay_t", subscription_id=out.subscription_id, signature=sign(f"pay_t|{out.subscription_id}"))
    return out.subscription_id


def test_trial_charges_49_now_and_299_after_seven_days(env):
    out = billing.subscribe(U)
    sub = env.rz.subs[out.subscription_id]
    assert (out.kind, out.amount_inr, sub["upfront"]) == ("trial", 49, 49)
    assert abs(sub["start_at"] - (NOW + timedelta(days=7)).timestamp()) < 60


def test_verify_and_webhooks_give_the_credits_once(env, client):
    sid = trial(env)
    assert env.wallet["plan_credits"] == 100
    for event in ("subscription.authenticated", "subscription.charged", "subscription.charged"):
        assert hook(client, event, sid, "pay_t").json() == {"result": "ok"}
    assert env.wallet["plan_credits"] == 100
    plan = billing.overview(U).plan
    assert plan.state == "trial" and plan.can_cancel and plan.test_mode


def test_upfront_payment_without_an_invoice_still_counts(env):
    out = billing.subscribe(U)
    env.rz.pay(out.subscription_id, "pay_t", 49, "authenticated", invoice=False)
    billing.verify(U, payment_id="pay_t", subscription_id=out.subscription_id, signature=sign(f"pay_t|{out.subscription_id}"))
    assert env.wallet["plan_credits"] == 100


def test_renewal_adds_600_on_top_and_moves_the_end(env, client):
    sid, end = trial(env), NOW + timedelta(days=37)
    env.rz.pay(sid, "pay_m", 299, "active", end=end)
    hook(client, "subscription.charged", sid, "pay_m")
    assert env.wallet["plan_credits"] == 700
    assert abs(billing._time(env.wallet["plan_expires_at"]) - (end + billing.GRACE)) < timedelta(seconds=2)
    assert billing.overview(U).plan.state == "active"


def test_other_amounts_and_uncaptured_payments_give_nothing(env):
    out = billing.subscribe(U)
    env.rz.pay(out.subscription_id, "pay_5", 5, "authenticated")
    env.rz.pay(out.subscription_id, "pay_a", 49, "authenticated")
    env.rz.payments["pay_a"]["status"] = "authorized"
    billing.sync(env.db.tables["subscriptions"][0])
    assert env.wallet["plan_credits"] == 0


def test_bad_signatures_are_refused(env, client):
    out = billing.subscribe(U)
    env.rz.payments["pay_t"] = {"id": "pay_t", "status": "captured", "currency": "INR", "amount": 4900, "method": "upi"}  # not this plan's
    with pytest.raises(HTTPException) as e:
        billing.verify(U, payment_id="pay_t", subscription_id=out.subscription_id, signature="nope")
    assert e.value.status_code == 400
    with pytest.raises(HTTPException):  # someone else's subscription
        billing.verify("user-2", payment_id="pay_t", subscription_id=out.subscription_id, signature=sign(f"pay_t|{out.subscription_id}"))
    assert hook(client, "subscription.charged", out.subscription_id, "pay_t", secret="wrong").status_code == 400
    assert env.wallet["plan_credits"] == 0


def test_a_wrong_signature_counts_only_what_razorpay_itself_lists(env):
    out = billing.subscribe(U)
    env.rz.pay(out.subscription_id, "pay_t", 49, "authenticated")
    env.rz.payments["pay_x"] = {**env.rz.payments["pay_t"], "id": "pay_x"}  # a payment that is not from this plan
    for _ in range(2):
        b = billing.verify(U, payment_id="pay_x", subscription_id=out.subscription_id, signature="nope")
    assert b.credits == 100 and [p["razorpay_payment_id"] for p in env.db.tables["billing_payments"]] == ["pay_t"]


def test_the_log_names_the_text_razorpay_signed(env):
    env.rz.payments["pay_t"] = {"id": "pay_t", "order_id": "order_1"}
    for text, says in (("sub_1|pay_t", "subscription|payment"), ("order_1|pay_t", "order|payment"), ("other", "unknown")):
        assert says in razorpay.explain_signature("pay_t", "sub_1", sign(text))


def test_webhook_error_asks_razorpay_to_send_it_again(env, client):
    out = billing.subscribe(U)
    env.rz.down = True
    assert hook(client, "subscription.charged", out.subscription_id).status_code == 503
    assert not env.db.tables.get("billing_events")


def test_cancel_in_the_trial_is_immediate_but_keeps_the_credits_to_day_seven(env):
    sid = trial(env)
    plan = billing.cancel(U).plan
    assert env.rz.cancels == [(sid, False)]
    assert plan.state == "cancelled" and plan.next_charge_at is None and not plan.can_cancel
    left = billing._time(env.wallet["plan_expires_at"]) - NOW
    assert env.wallet["plan_credits"] == 100 and timedelta(days=6, hours=23) < left < timedelta(days=7, minutes=5)


def test_cancel_in_a_paid_month_runs_to_its_end(env):
    sid, end = trial(env), NOW + timedelta(days=30)
    env.rz.pay(sid, "pay_m", 299, "active", end=end)
    billing.sync(env.db.tables["subscriptions"][0])
    plan = billing.cancel(U).plan
    assert env.rz.cancels == [(sid, True)] and plan.state == "cancelled"
    assert abs(billing._time(env.wallet["plan_expires_at"]) - end) < timedelta(seconds=2)
    billing.cancel(U)  # a second tap does nothing
    assert len(env.rz.cancels) == 1


def test_no_second_trial_and_a_late_event_of_the_old_plan_changes_nothing(env, client):
    old = trial(env)
    billing.cancel(U)
    out = billing.subscribe(U)
    assert (out.kind, out.amount_inr) == ("monthly", 299) and env.rz.subs[out.subscription_id]["start_at"] is None
    end = NOW + timedelta(days=30)
    env.rz.pay(out.subscription_id, "pay_m", 299, "active", end=end)
    hook(client, "subscription.charged", out.subscription_id, "pay_m")
    before = env.wallet["plan_expires_at"]
    hook(client, "subscription.cancelled", old)
    assert env.wallet["plan_expires_at"] == before and env.wallet["plan_credits"] == 700


def test_a_running_plan_blocks_a_second_one_and_an_open_checkout_is_reused(env):
    first = billing.subscribe(U)
    assert billing.subscribe(U).subscription_id == first.subscription_id
    env.rz.pay(first.subscription_id, "pay_t", 49, "authenticated")
    with pytest.raises(HTTPException) as e:
        billing.subscribe(U)
    assert e.value.status_code == 409 and env.wallet["plan_credits"] == 100  # the missed payment was found on the way


def test_missed_webhook_is_found_when_the_app_asks(env):
    out = billing.subscribe(U)
    env.rz.pay(out.subscription_id, "pay_t", 49, "authenticated")
    assert billing.overview(U).credits == 100


def test_failed_renewal_shows_and_halted_can_subscribe_again(env, client):
    sid = trial(env)
    env.rz.subs[sid]["status"] = "pending"
    hook(client, "subscription.pending", sid)
    assert billing.overview(U).plan.state == "payment_failed"
    env.rz.subs[sid]["status"] = "halted"
    hook(client, "subscription.halted", sid)
    assert billing.subscribe(U).kind == "monthly"


def test_delete_account_needs_the_autopay_stopped(env, client, monkeypatch):
    sid, removed = trial(env), []
    monkeypatch.setattr(gifts_api, "remove_folder", lambda *a: removed.append(a))
    monkeypatch.setattr(gifts_api, "db", lambda: SimpleNamespace(auth=SimpleNamespace(admin=SimpleNamespace(delete_user=removed.append))))
    env.rz.down = True
    assert client.delete("/me").status_code == 503 and not removed
    env.rz.down = False
    assert client.delete("/me").status_code == 200
    assert env.rz.cancels == [(sid, False)] and removed[-1] == U


def test_modes(env, client, monkeypatch):
    assert client.get("/billing").status_code == 404  # an installed build without credits
    assert client.get("/billing", headers={"X-Geetzy-Billing": "credits"}).status_code == 200
    monkeypatch.setattr(get_settings(), "credits_mode", "on")
    assert client.get("/billing").status_code == 200
    monkeypatch.setattr(get_settings(), "credits_mode", "off")
    assert client.get("/billing", headers={"X-Geetzy-Billing": "credits"}).status_code == 404


@pytest.mark.parametrize("header,rpc", [({}, "create_gift"), ({"X-Geetzy-Billing": "credits"}, "create_gift_charged")])
def test_create_gift_charges_only_builds_with_credits(env, client, monkeypatch, header, rpc):
    from postgrest.exceptions import APIError
    calls = []

    def fake_rpc(name, p):
        calls.append((name, p))
        raise APIError({"message": "insufficient_credits", "code": "P0001", "details": None, "hint": None})
    tpl = SimpleNamespace(data=[{"song_mode": "none", "duration_sec": 15, "needs_date": False, "needs_year": False, "occasion": "birthday"}])
    q = SimpleNamespace(execute=lambda: tpl)
    q.select = q.eq = lambda *a, **k: q
    monkeypatch.setattr(gifts_api, "db", lambda: SimpleNamespace(table=lambda _n: q, rpc=fake_rpc))
    monkeypatch.setattr(gifts_api, "ensure_active", lambda u: None)
    out = client.post("/gifts", headers=header, json={"templateId": "T", "recipientName": "A", "senderName": "B", "photoPaths": [f"{U}/a.jpg"]})
    assert calls[0][0] == rpc and ("p_cost" in calls[0][1]) == (rpc == "create_gift_charged")
    assert out.status_code == 402 and out.headers["x-error-code"] == "insufficient_credits"


def test_the_song_is_not_made_without_credits(env, client, monkeypatch):
    from app.api import songs
    monkeypatch.setattr(songs, "ensure_active", lambda u: None)
    monkeypatch.setattr(songs, "make_draft", lambda *a: (_ for _ in ()).throw(AssertionError("ElevenLabs called")))
    body = {"draftId": "11111111-1111-4111-8111-111111111111", "templateId": "T", "recipientName": "A", "senderName": "B",
            "mood": "happy", "singer": "female", "prefs": {}}
    assert client.post("/songs/draft", headers={"X-Geetzy-Billing": "credits"}, json=body).status_code == 402


def test_live_keys_need_the_switch(env, monkeypatch):
    monkeypatch.setattr(get_settings(), "razorpay_key_id", "rzp_live_x")
    with pytest.raises(RazorpayError, match="RAZORPAY_LIVE"):
        razorpay._auth()


@pytest.mark.parametrize("charge,success,want", [("credits", True, "paid"), ("credits", False, "queued"), (None, True, "preview_ready")])
def test_prepaid_video_is_one_hd_render(monkeypatch, charge, success, want):
    kind = "hd" if charge else "preview"
    gift = {"id": "g", "user_id": U, "template_id": "T", "status": "rendering", "attempts": 1, "charge_kind": charge}
    seen = {}
    q = SimpleNamespace(execute=lambda: SimpleNamespace(data=[{"id": "j", "gift_id": "g", "kind": kind, "status": "running"}]))
    for m in ("select", "eq", "update", "insert"):
        setattr(q, m, lambda *a, **k: q)
    monkeypatch.setattr(pipeline, "db", lambda: SimpleNamespace(table=lambda _n: q, rpc=lambda *a: q))
    monkeypatch.setattr(pipeline, "_gift", lambda _id: gift)
    monkeypatch.setattr(pipeline, "_set_status", lambda _id, status, **f: seen.update(status=status, **f))
    monkeypatch.setattr(pipeline, "_save_poster", lambda *a: seen.update(poster=True))
    monkeypatch.setattr(pipeline, "upload_bytes", lambda _b, path, *a: path)
    monkeypatch.setattr(pipeline.httpx, "get", lambda *a, **k: SimpleNamespace(content=b"v", raise_for_status=lambda: None))
    pipeline.on_render_done("j", success=success, video_url="https://cdn/v.mp4", error=None)
    assert seen["status"] == want
    if want == "paid":
        assert seen["hd_path"].endswith("/hd.mp4") and seen["poster"]


# ───────────────────────────────────────────── prices from the admin (services/offers.py)
def _publish(client, monkeypatch, **changes):
    monkeypatch.setattr(get_settings(), "internal_secret", "inside")
    return client.post("/internal/billing/offers", headers={"X-Internal-Secret": "inside"},
                       json={**OFFER, **changes, "admin_id": "11111111-1111-4111-8111-111111111111"})


def test_a_new_monthly_price_makes_a_new_plan_and_the_same_price_reuses_it(env, client, monkeypatch):
    assert _publish(client, monkeypatch).status_code == 200
    assert _publish(client, monkeypatch, trial_inr=59).status_code == 200
    assert env.rz.plans == [("Geetzy monthly, 600 credits", 299)]
    assert _publish(client, monkeypatch, monthly_inr=399).status_code == 200
    assert len(env.rz.plans) == 2
    billing.subscribe(U)
    assert env.rz.subs["sub_1"]["plan"] == "plan_2"


def test_subscribers_keep_their_price_and_credits(env, client, monkeypatch):
    billing.subscribe(U)
    env.rz.pay("sub_1", "pay_1", 49, "authenticated")
    billing.overview(U)
    _publish(client, monkeypatch, trial_inr=99, monthly_inr=399, monthly_credits=500)
    env.rz.pay("sub_1", "pay_2", 299, "active", end=NOW + timedelta(days=37))
    billing.sync(billing._open_sub(U))
    b = billing.overview(U)
    assert env.wallet["plan_credits"] == 700
    assert (b.plan.monthly_inr, b.plan.monthly_credits, b.prices.monthly_inr) == (299, 600, 399)


def test_nobody_pays_a_price_they_did_not_see(env, client, monkeypatch):
    monkeypatch.setattr("app.api.billing.ensure_active", lambda _u: None)
    first = client.post("/billing/subscribe", headers={"X-Geetzy-Billing": "credits"}, json={"offerId": 1})
    assert first.json()["amountInr"] == 49
    _publish(client, monkeypatch, trial_inr=59)
    r = client.post("/billing/subscribe", headers={"X-Geetzy-Billing": "credits"}, json={"offerId": 1})
    assert (r.status_code, r.headers["X-Error-Code"]) == (409, "offer_changed")
    r = client.post("/billing/subscribe", headers={"X-Geetzy-Billing": "credits"}, json={"offerId": 2})
    assert r.json()["amountInr"] == 59 and r.json()["subscriptionId"] == "sub_2"  # the unpaid old checkout is not reused
    assert env.rz.subs["sub_1"]["status"] == "cancelled"


def test_trial_switched_off_starts_with_the_month(env, client, monkeypatch):
    _publish(client, monkeypatch, trial_enabled=False)
    assert billing.overview(U).trial_available is False
    c = billing.subscribe(U)
    assert (c.kind, c.amount_inr, env.rz.subs["sub_1"]["start_at"]) == ("monthly", 299, None)


def test_video_price_comes_from_the_offer(env, client, monkeypatch):
    env.wallet["plan_credits"] = 60
    assert billing.overview(U).can_make_video
    _publish(client, monkeypatch, video_credits=80)
    assert not billing.overview(U).can_make_video


@pytest.mark.parametrize("bad", [
    {"trial_inr": 299}, {"trial_inr": 0}, {"trial_days": 31}, {"trial_credits": 40}, {"monthly_inr": 20_000}, {"video_credits": 0},
    {"texts": {"en": TEXTS["en"]}}, {"texts": {**TEXTS, "hi": {**TEXTS["hi"], "benefits": ["a", "", "c"]}}},
    {"texts": {**TEXTS, "en": {**TEXTS["en"], "benefits": ["{prize}", "b", "c"]}}},
])
def test_wrong_offers_are_refused(env, client, monkeypatch, bad):
    assert _publish(client, monkeypatch, **bad).status_code == 422
    assert len(env.db.tables["billing_offers"]) == 1 and not env.rz.plans


def test_publishing_is_for_the_admin_and_needs_razorpay(env, client, monkeypatch):
    assert client.post("/internal/billing/offers", json=OFFER).status_code == 403
    env.rz.down = True
    assert _publish(client, monkeypatch, monthly_inr=399).status_code == 502
    assert len(env.db.tables["billing_offers"]) == 1
