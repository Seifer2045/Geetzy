"""Notifications: voucher prices, gift events (dedupe), pop-up rules (version, force update, once), campaign sending, and the
payment order free → credit → voucher → pay."""
from fastapi.testclient import TestClient

from app import main
from app.api import notifications as notif_api
from app.api import payments
from app.auth import AuthUser, current_user
from app.providers import fcm
from app.services import notify, rewards
from app.services.notify import gift_event as real_gift_event  # conftest stubs it for the pipeline tests
from app.services.pricing import discounted_price, offer_price

TIERS = [{"price_inr": 29}, {"price_inr": 39}, {"price_inr": 49}, {"price_inr": 99}]
USER = AuthUser(id="u1", email="u1@example.com")


# ───────────────────────────────────────────────────────────── a tiny Supabase fake
class _Res:
    def __init__(self, data, count=None):
        self.data, self.count = data, count


class _Q:
    def __init__(self, fake, name):
        self.fake, self.name, self.op = fake, name, None
        self.filters: list = []
        self._negate = False

    @property
    def not_(self):
        self._negate = True
        return self

    def __getattr__(self, fname):  # eq / in_ / or_ / is_ / order / limit / lt / gt / select … (recorded, not applied)
        def f(*a, **k):
            self.filters.append((("not." if self._negate else "") + fname, *a))
            self._negate = False
            return self
        return f

    def update(self, row):
        self.op = ("update", row)
        return self

    def upsert(self, row, **kw):
        self.op = ("upsert", row, kw)
        return self

    def insert(self, row):
        self.op = ("insert", row)
        return self

    def delete(self):
        self.op = ("delete",)
        return self

    def execute(self):
        self.fake.queries.append((self.name, self.op, self.filters))
        if self.op:
            self.fake.writes.append((self.name, *self.op))
        if self.op and self.op[0] == "upsert" and self.name in self.fake.upsert_result:
            return _Res(self.fake.upsert_result[self.name])
        rows = self.fake.tables.get(self.name, [])
        return _Res(rows, count=len(rows))


class FakeDB:
    def __init__(self, tables=None, rpcs=None, upsert_result=None):
        self.tables, self.rpcs, self.upsert_result = tables or {}, rpcs or {}, upsert_result or {}
        self.writes: list = []
        self.calls: list = []
        self.queries: list = []  # (table, op, filters) of every executed query

    def table(self, name):
        return _Q(self, name)

    def rpc(self, name, params):
        self.calls.append((name, params))
        fn = self.rpcs.get(name)
        data = fn(params) if callable(fn) else fn

        class _R:
            def execute(_self):
                return _Res(data)
        return _R()


# ───────────────────────────────────────────────────────────── voucher maths
def test_discounted_price():
    assert discounted_price(49, percent_off=20) == 39
    assert discounted_price(49, amount_off=60) == 0
    assert discounted_price(49) == 49


def test_offer_drops_to_the_highest_tier_at_or_below():
    assert offer_price(49, TIERS, percent_off=20) == 39      # 39.2 → tier 39
    assert offer_price(49, TIERS, percent_off=10) == 39      # 44 → 39 (never more than promised)
    assert offer_price(49, TIERS, amount_off=20) == 29       # 29 → 29
    assert offer_price(49, TIERS, amount_off=15) == 29       # 34 → 29
    assert offer_price(99, TIERS, percent_off=50) == 49      # 49.5 → 49
    assert offer_price(49, TIERS, percent_off=100) == 0      # free
    assert offer_price(29, TIERS, amount_off=5) is None      # 24: no lower tier → nothing to offer
    assert offer_price(39, TIERS, amount_off=20) == 29       # 19: below every tier → the cheapest tier, still cheaper
    assert offer_price(0, TIERS, percent_off=50) is None     # a free template needs no voucher


def test_best_offer_picks_the_cheapest_then_the_soonest(monkeypatch):
    vouchers = [  # soonest expiry first, as the query orders them
        {"id": "v1", "percent_off": 10, "amount_off": None, "expires_at": "2026-12-05T00:00:00Z"},
        {"id": "v2", "percent_off": None, "amount_off": 20, "expires_at": "2026-12-06T00:00:00Z"},
        {"id": "v3", "percent_off": 30, "amount_off": None, "expires_at": "2026-12-07T00:00:00Z"},
    ]
    monkeypatch.setattr(rewards, "db", lambda: FakeDB({"user_rewards": vouchers, "price_tiers": TIERS}))
    offer = rewards.best_offer("u1", 49)
    assert offer.price == 29 and offer.reward_id == "v2" and offer.label == "₹20 off" and offer.original_price == 49
    monkeypatch.setattr(rewards, "db", lambda: FakeDB({"user_rewards": [], "price_tiers": TIERS}))
    assert rewards.best_offer("u1", 49) is None


# ───────────────────────────────────────────────────────────── gift events
def _gift(**kw):
    return {"id": "g1", "user_id": "u1", "recipient_name": "Riya", "for_self": False, "templates": {"output_type": "song_video"}, **kw}


def test_gift_ready_writes_the_inbox_and_pushes_once(monkeypatch):
    fake = FakeDB({"gifts": [_gift()]}, upsert_result={"notifications": [{"id": "n1"}]})
    monkeypatch.setattr(notify, "db", lambda: fake)
    monkeypatch.setattr(notify.fcm, "configured", lambda: True)
    pushed = []
    monkeypatch.setattr(notify, "push_user", lambda uid, push, **kw: pushed.append((uid, push)) or {"sent": 1})
    assert real_gift_event("g1", "preview_ready") == "pushed"
    row = [w for w in fake.writes if w[0] == "notifications"][0]
    assert row[2]["dedupe_key"] == "gift:g1:video_ready" and row[2]["route"] == "/create/preview?giftId=g1"
    assert row[2]["title"] == "Riya's song video is ready"
    assert pushed[0][1].data == {"route": "/create/preview?giftId=g1", "kind": "video_ready", "giftId": "g1"}

    # the same event again (a retried step): the row already exists → no second push
    fake.upsert_result["notifications"] = []
    assert real_gift_event("g1", "preview_ready") == "duplicate"
    assert len(pushed) == 1


def test_gift_failed_words_and_never_raises(monkeypatch):
    fake = FakeDB({"gifts": [_gift(for_self=True)]}, upsert_result={"notifications": [{"id": "n1"}]})
    monkeypatch.setattr(notify, "db", lambda: fake)
    monkeypatch.setattr(notify.fcm, "configured", lambda: False)
    assert real_gift_event("g1", "failed") == "inbox_only"
    row = [w for w in fake.writes if w[0] == "notifications"][0][2]
    assert row["kind"] == "video_failed" and row["route"] == "/library" and "not charged" in row["body"]
    assert row["title"] == "We couldn't make your song video"

    def boom():
        raise RuntimeError("db down")
    monkeypatch.setattr(notify, "db", boom)
    assert real_gift_event("g1", "failed") == "error"
    assert real_gift_event("g1", "rendering") == "ignored"


# ───────────────────────────────────────────────────────────── pop-ups
def _popup(pid, ptype="info", **kw):
    base = {"id": pid, "kind": "popup", "popup_type": ptype, "title": f"T {pid}", "body": "", "image_path": None,
            "cta_label": None, "cta_route": None, "ends_at": None, "audience": {"type": "all"}, "reward": None,
            "update_cfg": None, "status": "sent", "created_at": "2026-12-01T00:00:00Z"}
    return {**base, **kw}


def _popups(monkeypatch, campaigns, states=(), app_version="1.2.0", rpcs=None):
    fake = FakeDB({"profiles": [{"blocked_at": None}], "campaigns": campaigns, "popup_states": list(states)}, rpcs=rpcs)
    monkeypatch.setattr(notif_api, "db", lambda: fake)
    main.app.dependency_overrides[current_user] = lambda: USER
    try:
        res = TestClient(main.app).get("/popups", params={"appVersion": app_version})
    finally:
        main.app.dependency_overrides.clear()
    assert res.status_code == 200, res.text
    return res.json()


def test_version_numbers():
    assert notif_api.version_num("1.3.2") == 10302
    assert notif_api.version_num("2") == 20000
    assert notif_api.version_num("1.3.2-beta") is None and notif_api.version_num(None) is None


def test_force_update_comes_first_and_ignores_close(monkeypatch):
    camps = [
        _popup("info1"),
        _popup("upd", "update", update_cfg={"force": True, "min_version": "1.3.0"}),
    ]
    out = _popups(monkeypatch, camps, states=[{"campaign_id": "upd", "closed_at": "2026-12-02T00:00:00Z"}])
    assert [p["id"] for p in out] == ["upd", "info1"]
    assert out[0]["force"] is True and out[0]["storeUrl"].startswith("https://play.google.com/")


def test_updated_app_gets_no_update_popup_and_closed_popups_stay_closed(monkeypatch):
    camps = [_popup("upd", "update", update_cfg={"force": False, "min_version": "1.3.0"}), _popup("info1")]
    out = _popups(monkeypatch, camps, app_version="1.3.0")
    assert [p["id"] for p in out] == ["info1"]
    out = _popups(monkeypatch, camps, states=[{"campaign_id": "upd", "closed_at": "x"}], app_version="1.0.0")
    assert [p["id"] for p in out] == ["info1"]  # a soft update, once closed, is gone


def test_audience_rules(monkeypatch):
    camps = [
        _popup("mine", audience={"type": "user", "user_id": "u1"}),
        _popup("other", audience={"type": "user", "user_id": "u2"}),
        _popup("newer", audience={"type": "all", "min_version": "1.5.0"}),
        _popup("seg", audience={"type": "segment", "segment": "never_paid"}),
    ]
    out = _popups(monkeypatch, camps, rpcs={"user_in_audience": lambda p: p["p_audience"]["segment"] == "never_paid"})
    assert [p["id"] for p in out] == ["mine", "seg"]


def test_scratch_card_state(monkeypatch):
    camps = [_popup("s1", "scratch", reward={"kind": "discount", "percent_off": 20, "valid_days": 7}),
             _popup("s2", "scratch", reward={"kind": "credit", "credits": 1})]
    states = [{"campaign_id": "s2", "claimed_at": "x", "won": True, "reward": {"kind": "credit", "credits": 1}}]
    out = _popups(monkeypatch, camps, states=states)
    assert out[0]["scratch"] == {"state": "new", "reward": None, "prizeHint": "20% off your next video"}
    assert out[1]["scratch"]["state"] == "won" and out[1]["scratch"]["reward"]["credits"] == 1


def test_scratch_endpoint_maps_the_result(monkeypatch):
    fake = FakeDB({"campaigns": [_popup("s1", "scratch")]},
                  rpcs={"claim_scratch": {"won": True, "reward": {"kind": "discount", "percentOff": 20, "expiresAt": "2026-12-10T00:00:00Z"}}})
    monkeypatch.setattr(notif_api, "db", lambda: fake)
    main.app.dependency_overrides[current_user] = lambda: USER
    try:
        res = TestClient(main.app).post("/popups/s1/scratch").json()
    finally:
        main.app.dependency_overrides.clear()
    assert res["won"] is True and res["reward"]["percentOff"] == 20
    assert fake.calls == [("claim_scratch", {"p_campaign": "s1", "p_user": "u1"})]


# ───────────────────────────────────────────────────────────── campaigns
def _campaign(**kw):
    return {"id": "c1", "kind": "push", "popup_type": None, "title": "Diwali is here", "body": "New templates",
            "image_path": "notifications/a.jpg", "cta_route": "/", "status": "scheduled", "schedule_at": None,
            "inbox_done": False, "cursor": None, "sent": 0, "failed": 0, "also_push": False, **kw}


def test_popup_only_campaign_is_just_marked_sent(monkeypatch):
    fake = FakeDB({"campaigns": [_campaign(kind="popup", popup_type="info")]})
    monkeypatch.setattr(notify, "db", lambda: fake)
    assert notify.send_campaign("c1") == "sent"
    assert not fake.calls  # no inbox fan-out, no push
    assert fake.writes[-1][2]["status"] == "sent"


def test_push_campaign_pages_through_devices_and_disables_dead_ones(monkeypatch):
    pages = [[{"device_id": f"d{i}", "user_id": "u", "fcm_token": f"tok{i}"} for i in range(3)]]
    fake = FakeDB({"campaigns": [_campaign()]},
                  rpcs={"campaign_fanout": 3, "campaign_audience": lambda p: pages.pop(0) if pages else []})
    monkeypatch.setattr(notify, "db", lambda: fake)
    monkeypatch.setattr(notify.fcm, "configured", lambda: True)
    sent_push = []

    def send_many(tokens, push):
        sent_push.append(push)
        return {t: fcm.Result(ok=t != "tok1", token_dead=t == "tok1") for t in tokens}
    monkeypatch.setattr(notify.fcm, "send_many", send_many)

    assert notify.send_campaign("c1") == "sent"
    assert [c[0] for c in fake.calls] == ["campaign_fanout", "campaign_audience"]
    disabled = [w for w in fake.writes if w[0] == "devices"]
    assert disabled and disabled[0][2]["disabled_at"]
    final = [w for w in fake.writes if w[0] == "campaigns"][-1][2]
    assert final["status"] == "sent" and final["sent"] == 2 and final["failed"] == 1 and final["cursor"] == "d2"
    assert sent_push[0].image_url.endswith("/template-media/notifications/a.jpg")
    assert sent_push[0].data == {"route": "/", "kind": "admin", "campaignId": "c1"}


def test_future_campaign_is_not_sent_yet(monkeypatch):
    fake = FakeDB({"campaigns": [_campaign(schedule_at="2999-01-01T00:00:00Z")]})
    monkeypatch.setattr(notify, "db", lambda: fake)
    assert notify.send_campaign("c1") == "skipped"
    assert not fake.writes


def test_a_bad_firebase_key_fails_the_campaign(monkeypatch):
    fake = FakeDB({"campaigns": [_campaign(inbox_done=True)]}, rpcs={"campaign_audience": [{"device_id": "d1", "user_id": "u", "fcm_token": "t"}]})
    monkeypatch.setattr(notify, "db", lambda: fake)
    monkeypatch.setattr(notify.fcm, "configured", lambda: True)

    def bad(tokens, push):
        raise fcm.FcmError("Google sign-in for FCM failed (400)")
    monkeypatch.setattr(notify.fcm, "send_many", bad)
    assert notify.send_campaign("c1") == "failed"
    assert fake.writes[-1][2]["status"] == "failed"


# ───────────────────────────────────────────────────────────── payment order
def _verify(monkeypatch, *, price=49, credit=None, offer=None, use_ok=True):
    from fastapi import HTTPException
    from app.schemas import Offer, VerifyPaymentInput

    row = {"id": "g1", "user_id": "u1", "status": "preview_ready", "price_inr": price}
    paid, used = [], []
    monkeypatch.setattr(payments, "own_gift", lambda gid, user, full=False: row)
    monkeypatch.setattr(payments, "ensure_active", lambda user: None)
    monkeypatch.setattr(payments, "to_gift", lambda r: {"id": r["id"]})
    monkeypatch.setattr(payments.pipeline, "mark_paid", lambda r, **kw: paid.append(kw))
    monkeypatch.setattr(payments, "db", lambda: FakeDB(rpcs={"consume_credit": credit}))
    o = Offer(price=offer, original_price=price, label="x", reward_id="v1", expires_at="2026-12-10T00:00:00Z") if offer is not None else None
    monkeypatch.setattr(payments.rewards, "best_offer", lambda uid, p: o)
    monkeypatch.setattr(payments.rewards, "use", lambda uid, rid, gid: used.append(rid) or use_ok)
    try:
        payments.verify_payment(VerifyPaymentInput(gift_id="g1"), USER)
        status = 200
    except HTTPException as e:
        status = e.status_code
    return status, paid, used


def test_credits_come_before_vouchers(monkeypatch):
    status, paid, used = _verify(monkeypatch, credit="credit", offer=0)
    assert status == 200 and paid[0]["provider"] == "credit" and used == []


def test_a_free_voucher_unlocks_without_paying(monkeypatch):
    status, paid, used = _verify(monkeypatch, offer=0)
    assert status == 200 and paid == [{"provider": "voucher", "purchase_token": None, "amount_inr": 0}] and used == ["v1"]


def test_a_used_up_free_voucher_is_refused(monkeypatch):
    status, paid, used = _verify(monkeypatch, offer=0, use_ok=False)
    assert status == 409 and paid == []


def test_a_discount_voucher_charges_the_lower_tier(monkeypatch):
    status, paid, used = _verify(monkeypatch, offer=29)
    assert status == 200 and paid[0]["provider"] == "fake" and paid[0]["amount_inr"] == 29 and used == ["v1"]


# ───────────────────────────────────────────────────────────── inbox: archive / delete / undo
def _api(monkeypatch, fake):
    monkeypatch.setattr(notif_api, "db", lambda: fake)
    main.app.dependency_overrides[current_user] = lambda: USER
    return TestClient(main.app)


def _row(**kw):
    return {"id": "n1", "kind": "admin", "title": "Hi", "body": "", "image_path": None, "route": None, "gift_id": None,
            "read_at": None, "archived_at": None, "created_at": "2026-12-03T10:00:00Z", **kw}


def test_inbox_hides_archived_and_deleted(monkeypatch):
    fake = FakeDB({"notifications": [_row()]})
    try:
        res = _api(monkeypatch, fake).get("/notifications").json()
    finally:
        main.app.dependency_overrides.clear()
    assert res["items"][0]["archived"] is False and "archivedCount" in res
    listing = fake.queries[0][2]
    assert ("is_", "deleted_at", "null") in listing and ("is_", "archived_at", "null") in listing
    unread = fake.queries[1][2]  # the bell badge: unread INBOX items only
    assert ("is_", "archived_at", "null") in unread and ("is_", "read_at", "null") in unread
    assert ("not.is_", "archived_at", "null") in fake.queries[2][2]  # the Archived tab count


def test_archived_tab_lists_archived_only(monkeypatch):
    fake = FakeDB({"notifications": [_row(archived_at="2026-12-03T11:00:00Z", read_at="2026-12-03T11:00:00Z")]})
    try:
        res = _api(monkeypatch, fake).get("/notifications", params={"box": "archived"}).json()
    finally:
        main.app.dependency_overrides.clear()
    assert res["items"][0]["archived"] is True
    listing = fake.queries[0][2]
    assert ("not.is_", "archived_at", "null") in listing and ("is_", "deleted_at", "null") in listing


def _writes(fake):
    return [(op, filters) for _, op, filters in fake.queries if op]


def test_archive_marks_read_and_only_touches_my_rows(monkeypatch):
    fake = FakeDB()
    try:
        assert _api(monkeypatch, fake).post("/notifications/archive", json={"ids": ["n1"]}).json() == {"ok": True}
    finally:
        main.app.dependency_overrides.clear()
    (op1, f1), (op2, f2) = _writes(fake)
    assert op1[1]["archived_at"] and "read_at" in op2[1]
    for f in (f1, f2):
        assert ("eq", "user_id", "u1") in f and ("in_", "id", ["n1"]) in f


def test_move_back_to_inbox(monkeypatch):
    fake = FakeDB()
    try:
        _api(monkeypatch, fake).post("/notifications/archive", json={"ids": ["n1"], "archived": False})
    finally:
        main.app.dependency_overrides.clear()
    writes = _writes(fake)
    assert len(writes) == 1 and writes[0][0][1] == {"archived_at": None}


def test_delete_then_undo(monkeypatch):
    fake = FakeDB()
    try:
        client = _api(monkeypatch, fake)
        client.post("/notifications/delete", json={"ids": ["n1", "n2"]})
        client.post("/notifications/restore", json={"ids": ["n1", "n2"]})
        assert client.post("/notifications/delete", json={"ids": []}).status_code == 422
    finally:
        main.app.dependency_overrides.clear()
    (d, fd), (r, fr) = _writes(fake)
    assert d[1]["deleted_at"] and r[1] == {"deleted_at": None}
    for f in (fd, fr):
        assert ("eq", "user_id", "u1") in f and ("in_", "id", ["n1", "n2"]) in f


def test_mark_all_read_is_inbox_only(monkeypatch):
    fake = FakeDB()
    try:
        _api(monkeypatch, fake).post("/notifications/read", json={"all": True})
    finally:
        main.app.dependency_overrides.clear()
    (_, f), = _writes(fake)
    assert ("is_", "archived_at", "null") in f and ("is_", "deleted_at", "null") in f
