"""Credits and the Razorpay plan (ADR-019). Prices, credits and texts come from the admin (services/offers.py).

Money path: `sync(sub)` is the ONLY code that gives plan credits. The app's /billing/verify, the webhook and GET /billing
all end there: it re-reads the subscription and its payments from Razorpay and records each captured payment once
(public.record_plan_payment, unique by payment id). A webhook that is late, doubled or out of order changes nothing.
"""
import logging
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from postgrest.exceptions import APIError

from ..config import get_settings
from ..db import db, one
from ..i18n import tr
from ..providers import razorpay
from ..providers.razorpay import RazorpayError
from ..schemas import Billing, BillingPlan, BillingPrices, Checkout, CreditEntry
from . import offers

log = logging.getLogger("geetzy.billing")

# A failed renewal is retried by Razorpay for 3 days; the old credits stay usable meanwhile.
GRACE = timedelta(days=4)
RUNNING = ("authenticated", "active", "pending")  # autopay is set up
ENDED = ("cancelled", "completed", "halted", "expired")
OPEN = ("creating", "created", *RUNNING)           # = the unique index subscriptions_one_live_idx
REUSE_CHECKOUT = timedelta(minutes=30)             # an unpaid checkout can be opened again this long
CREATING_TIMEOUT = timedelta(minutes=2)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _time(v) -> datetime | None:
    if not v:
        return None
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v, timezone.utc)
    return datetime.fromisoformat(str(v).replace("Z", "+00:00"))


def _iso(v: datetime | None) -> str | None:
    return v.isoformat() if v else None


# ───────────────────────────────────────────────────────────── who uses credits
def enforced(header: str | None) -> bool:
    """CREDITS_MODE: off = nobody · optin = only builds that send `X-Geetzy-Billing: credits` · on = everybody."""
    mode = get_settings().credits_mode
    return mode == "on" or (mode == "optin" and (header or "").strip().lower() == "credits")


def wallet(user_id: str) -> dict:
    return one(db().rpc("wallet_summary", {"p_user": user_id}).execute()) or {}


def can_make(w: dict, video_credits: int) -> bool:
    return bool(w.get("unlimited") or w.get("free_video")) or \
        int(w.get("plan_credits") or 0) + int(w.get("bonus_credits") or 0) >= video_credits


def not_enough() -> HTTPException:
    return HTTPException(402, tr("You do not have enough credits for this video.", "इस वीडियो के लिए आपके पास काफ़ी क्रेडिट नहीं हैं।"),
                         headers={"X-Error-Code": "insufficient_credits"})


def ensure_can_make(user_id: str) -> None:
    """Before the AI song (it costs money): is there a free video or enough credits for the video it belongs to?"""
    if not can_make(wallet(user_id), offers.current()["video_credits"]):
        raise not_enough()


# ───────────────────────────────────────────────────────────── subscriptions
def _update(sub: dict, **fields) -> dict:
    db().table("subscriptions").update(fields).eq("id", sub["id"]).execute()
    return {**sub, **fields}


def _open_sub(user_id: str) -> dict | None:
    return one(db().table("subscriptions").select("*").eq("user_id", user_id).in_("status", list(OPEN)).limit(1).execute())


def _latest_sub(user_id: str) -> dict | None:
    rows = db().table("subscriptions").select("*").eq("user_id", user_id).not_.in_("status", ["creating", "created", "expired"]) \
        .order("created_at", desc=True).limit(1).execute()
    return one(rows)


def _period_end(sub: dict) -> datetime | None:
    """End of what is paid for: the month, or the trial (its first monthly charge)."""
    return _time(sub.get("current_end")) or _time(sub.get("start_at"))


def sync(sub: dict, payment_id: str | None = None) -> dict:
    """Brings our copy in line with Razorpay and gives the credits of every captured payment that has none yet."""
    sid = sub["razorpay_subscription_id"]
    remote = razorpay.get_subscription(sid)
    sub = {**sub, "current_end": _iso(_time(remote.get("current_end"))) or sub.get("current_end")}
    ending = bool(sub.get("cancel_at_end")) or remote["status"] in ENDED
    end = _period_end(sub)

    ids = razorpay.paid_payment_ids(sid)
    if payment_id and payment_id not in ids:
        ids.append(payment_id)
    if ids and sub.get("user_id"):
        known = db().table("billing_payments").select("razorpay_payment_id").in_("razorpay_payment_id", ids).execute().data or []
        seen = {r["razorpay_payment_id"] for r in known}
        for pid in [i for i in ids if i not in seen]:
            _record(sub, razorpay.get_payment(pid), end)

    if ending and sub.get("user_id") and end and _owns_credits(sub):
        # Cancelled, or retries used up: the credits end with the paid period, without the grace days.
        db().table("credit_wallets").update({"plan_expires_at": _iso(end)}).eq("user_id", sub["user_id"]) \
            .gt("plan_expires_at", _iso(end)).execute()
    return _update(sub, status=remote["status"], current_end=sub["current_end"], synced_at=_iso(_now()))


def _owns_credits(sub: dict) -> bool:
    """Do the plan credits come from THIS plan? A late "cancelled" event of an unpaid checkout, or of an older plan the
    user has already replaced, must not shorten the credits of the plan that runs now."""
    paid = one(db().table("billing_payments").select("id").eq("subscription_id", sub["id"]).limit(1).execute())
    other = one(db().table("subscriptions").select("id").eq("user_id", sub["user_id"]).neq("id", sub["id"])
                .in_("status", list(RUNNING)).limit(1).execute())
    return bool(paid) and not other


def _record(sub: dict, payment: dict, end: datetime | None) -> None:
    if payment.get("status") != "captured" or payment.get("currency") != "INR":
        return  # still authorising, failed or refunded; the webhook comes back when it is captured
    rupees = int(payment["amount"]) / 100
    offer = offers.of(sub)  # what this user agreed to, also after a price change
    if sub["kind"] == "trial" and rupees == offer["trial_inr"]:
        kind, credits = "trial", offer["trial_credits"]
    elif rupees == offer["monthly_inr"]:
        kind, credits = "monthly", offer["monthly_credits"]
    else:  # e.g. Razorpay's ₹5 card check, which it refunds itself
        log.warning("payment %s of ₹%s on %s gives no credits", payment.get("id"), rupees, sub["razorpay_subscription_id"])
        return
    expires = (end or _now() + timedelta(days=31)) + GRACE
    db().rpc("record_plan_payment", {
        "p_payment_id": payment["id"], "p_subscription": sub["id"], "p_user": sub["user_id"], "p_kind": kind,
        "p_amount_inr": int(rupees), "p_credits": credits, "p_expires": _iso(expires),
        "p_method": payment.get("method"), "p_is_test": bool(sub.get("is_test")),
    }).execute()


def _unavailable(e: Exception) -> HTTPException:
    log.error("razorpay: %s", e)
    return HTTPException(502, tr("Payments are not answering right now. Please try again in a minute.",
                                 "पेमेंट सेवा अभी जवाब नहीं दे रही। कृपया एक मिनट बाद फिर से कोशिश करें।"))


def _trial_open(w: dict, offer: dict) -> bool:
    return bool(offer["trial_enabled"] and w.get("trial_available", True))


def subscribe(user_id: str, seen_offer: int | None = None) -> Checkout:
    """Prepares the checkout: the trial once per account (when it is on), otherwise the monthly plan straight away."""
    if not razorpay.configured():
        raise HTTPException(501, tr("Payments are not set up yet.", "पेमेंट अभी चालू नहीं है।"))
    offer = offers.current()
    if seen_offer is not None and seen_offer != offer["id"]:  # nobody pays a price they did not see
        raise HTTPException(409, tr("The price has just changed. Please check it and try again.", "कीमत अभी बदली है। कृपया देखकर फिर से कोशिश करें।"),
                            headers={"X-Error-Code": "offer_changed"})
    old = _open_sub(user_id)
    try:
        if old and old["razorpay_subscription_id"]:
            old = sync(old)  # it may have been paid a moment ago
        if old and old["status"] in RUNNING and old["cancel_at_end"]:
            # Cancelled, month still running: end it at Razorpay now (its credits and end date stay) and start a new plan.
            razorpay.cancel_subscription(old["razorpay_subscription_id"], at_cycle_end=False)
            old = _update(old, status="cancelled")
        if old and old["status"] in RUNNING:
            raise HTTPException(409, tr("You already have a plan.", "आपका प्लान पहले से चालू है।"))
        kind = "trial" if _trial_open(wallet(user_id), offer) else "monthly"
        if old and old["status"] == "created" and old["kind"] == kind and old.get("offer_id") == offer["id"] and _time(old["created_at"]) > _now() - REUSE_CHECKOUT:
            return _checkout(old, offer)
        if old and old["status"] == "creating" and _time(old["created_at"]) > _now() - CREATING_TIMEOUT:
            raise HTTPException(409, tr("Your payment page is opening. Please wait.", "आपका पेमेंट पेज खुल रहा है। कृपया रुकें।"))
        if old and old["status"] in ("creating", "created"):
            if old["razorpay_subscription_id"]:
                razorpay.cancel_subscription(old["razorpay_subscription_id"], at_cycle_end=False)
            _update(old, status="cancelled")
        return _checkout(_create(user_id, kind, offer), offer)
    except RazorpayError as e:
        raise _unavailable(e)


def _create(user_id: str, kind: str, offer: dict) -> dict:
    start = _now() + timedelta(days=offer["trial_days"]) if kind == "trial" else None
    try:  # the row first: the unique index lets only one request per user through
        sub = one(db().table("subscriptions").insert({
            "user_id": user_id, "kind": kind, "offer_id": offer["id"], "status": "creating", "start_at": _iso(start), "is_test": razorpay.is_test()}).execute())
    except APIError:
        raise HTTPException(409, tr("Your payment page is opening. Please wait.", "आपका पेमेंट पेज खुल रहा है। कृपया रुकें।"))
    try:
        remote = razorpay.create_subscription(
            plan_id=offers.plan_id(offer), start_at=int(start.timestamp()) if start else None,
            upfront_inr=offer["trial_inr"] if kind == "trial" else 0, upfront_name=f"{offer['trial_days']}-day trial, {offer['trial_credits']} credits", notes={"subscription_row": sub["id"]})
    except RazorpayError:
        _update(sub, status="cancelled")
        raise
    return _update(sub, razorpay_subscription_id=remote["id"], status=remote["status"])


def _checkout(sub: dict, offer: dict) -> Checkout:
    trial = sub["kind"] == "trial"
    return Checkout(key_id=get_settings().razorpay_key_id, subscription_id=sub["razorpay_subscription_id"], kind=sub["kind"],
                    amount_inr=offer["trial_inr"] if trial else offer["monthly_inr"], test_mode=bool(sub["is_test"]))


def verify(user_id: str, *, payment_id: str, subscription_id: str, signature: str) -> Billing:
    """The app came back from the checkout. Credits only ever come from sync(), which asks Razorpay itself.

    A signature that does not match proves nothing, so the app's payment id is then ignored. It does not stop the user
    either: a real, captured test payment came back with one (2026-12-30). Razorpay's own records decide.
    """
    sub = one(db().table("subscriptions").select("*").eq("user_id", user_id).eq("razorpay_subscription_id", subscription_id).execute())
    unconfirmed = HTTPException(400, tr("We could not confirm this payment.", "हम इस पेमेंट की पुष्टि नहीं कर पाए।"))
    if not sub or not sub["razorpay_subscription_id"]:
        raise unconfirmed
    signed = razorpay.valid_checkout(payment_id, sub["razorpay_subscription_id"], signature)
    try:
        if not signed:
            log.warning("checkout signature mismatch on %s: %s", subscription_id,
                        razorpay.explain_signature(payment_id, subscription_id, signature))
        sub = sync(sub, payment_id if signed else None)
        if not signed and sub["status"] not in RUNNING:
            raise unconfirmed
    except RazorpayError as e:
        raise _unavailable(e)
    return overview(user_id)


def on_webhook(event: dict, event_id: str | None) -> str:
    entity = lambda name: ((event.get("payload") or {}).get(name) or {}).get("entity") or {}  # noqa: E731
    sid = entity("subscription").get("id")
    if not sid:
        return "ignored"
    sub = one(db().table("subscriptions").select("*").eq("razorpay_subscription_id", sid).execute())
    if not sub:
        return "unknown_subscription"
    sync(sub, entity("payment").get("id"))
    if event_id:
        db().table("billing_events").upsert({"event_id": event_id, "event": str(event.get("event"))[:80], "razorpay_subscription_id": sid},
                                            on_conflict="event_id", ignore_duplicates=True).execute()
    return "ok"


def _stop(sub: dict, *, now: bool) -> dict:
    """Stops the autopay. A trial has no billing cycle yet, so Razorpay only accepts an immediate cancel there."""
    at_end = sub["status"] in ("active", "pending") and not now
    razorpay.cancel_subscription(sub["razorpay_subscription_id"], at_cycle_end=at_end)
    return sync(_update(sub, cancel_at_end=True))


def cancel(user_id: str) -> Billing:
    sub = _open_sub(user_id)
    if not sub or sub["status"] not in RUNNING:
        raise HTTPException(404, tr("You have no plan to cancel.", "रद्द करने के लिए कोई प्लान नहीं है।"))
    if not sub["cancel_at_end"]:
        try:
            _stop(sub, now=False)
        except RazorpayError as e:
            raise _unavailable(e)
    return overview(user_id)


def stop_for_good(user_id: str) -> bool:
    """Account deleted or blocked: no more charges, from now. Raises when Razorpay does not confirm it, so the caller
    never deletes an account whose autopay is still running."""
    try:
        sub = _open_sub(user_id)
    except APIError as e:
        if e.code in ("42P01", "PGRST205"):  # before the credits migration there are no plans
            return False
        raise
    if not sub or not sub["razorpay_subscription_id"]:
        return False
    sub = sync(sub)
    if sub["status"] not in OPEN:
        return False
    _stop(sub, now=True)
    return True


# ───────────────────────────────────────────────────────────── what the app shows
def _stale(sub: dict) -> bool:
    """Did we miss a webhook? An opened checkout that may be paid by now (asked at most once a minute, for a day), or a
    renewal date that has passed (at most every 10 minutes)."""
    end, synced = _period_end(sub), _time(sub.get("synced_at"))
    quiet = lambda wait: synced is None or synced < _now() - wait  # noqa: E731
    if sub["status"] == "created":
        return _time(sub["created_at"]) > _now() - timedelta(days=1) and quiet(timedelta(minutes=1))
    return sub["status"] in RUNNING and end is not None and end < _now() and quiet(timedelta(minutes=10))


def overview(user_id: str) -> Billing:
    live = _open_sub(user_id)
    if live and live["razorpay_subscription_id"] and _stale(live):
        try:
            sync(live)
        except RazorpayError as e:
            log.warning("could not refresh %s: %s", live["id"], e)  # show what we have
    sub = _latest_sub(user_id)
    w, offer = wallet(user_id), offers.current()
    rows = db().table("credit_ledger").select("id, kind, delta, created_at").eq("user_id", user_id).order("id", desc=True).limit(30).execute().data or []
    plan = None
    if sub:
        ends = _period_end(sub)
        running = sub["status"] in RUNNING and not sub["cancel_at_end"]
        if running or (ends and ends > _now()) or sub["status"] == "halted":
            state = ("payment_failed" if sub["status"] in ("pending", "halted") and not sub["cancel_at_end"]
                     else "cancelled" if not running else "trial" if sub["status"] == "authenticated" else "active")
            own = offers.of(sub)
            plan = BillingPlan(monthly_inr=own["monthly_inr"], monthly_credits=own["monthly_credits"], state=state, next_charge_at=ends if running else None, ends_at=ends,
                               can_cancel=running, test_mode=bool(sub["is_test"]))
    return Billing(
        credits=int(w.get("plan_credits") or 0) + int(w.get("bonus_credits") or 0),
        free_video=bool(w.get("free_video", True)), unlimited=bool(w.get("unlimited")), can_make_video=can_make(w, offer["video_credits"]),
        plan=plan, trial_available=_trial_open(w, offer),
        prices=BillingPrices(offer_id=offer["id"], **{k: offer[k] for k in BillingPrices.model_fields if k != "offer_id"}),
        history=[CreditEntry(id=str(r["id"]), kind=r["kind"], delta=r["delta"], created_at=r["created_at"]) for r in rows],
    )
