"""Razorpay REST client: subscriptions (the ₹49 trial + ₹299 monthly autopay). Server only; the key secret never leaves it.

Docs: https://razorpay.com/docs/api/payments/subscriptions/ · setup: docs/RAZORPAY_SETUP.md
A live key is refused unless RAZORPAY_LIVE=true, so a test build can never charge real money by mistake.
"""
import hashlib
import hmac

import httpx

from ..config import get_settings

BASE = "https://api.razorpay.com/v1"
TIMEOUT = 20


class RazorpayError(RuntimeError):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


def configured() -> bool:
    s = get_settings()
    return bool(s.razorpay_key_id and s.razorpay_key_secret)


def is_test() -> bool:
    return not get_settings().razorpay_key_id.startswith("rzp_live_")


def _auth() -> tuple[str, str]:
    s = get_settings()
    if not s.razorpay_key_id or not s.razorpay_key_secret:
        raise RazorpayError("Razorpay keys are not set")
    if not is_test() and not s.razorpay_live:
        raise RazorpayError("A live Razorpay key needs RAZORPAY_LIVE=true")
    return s.razorpay_key_id, s.razorpay_key_secret


def _call(method: str, path: str, *, json: dict | None = None, params: dict | None = None) -> dict:
    try:
        r = httpx.request(method, f"{BASE}{path}", auth=_auth(), json=json, params=params, timeout=TIMEOUT)
    except httpx.HTTPError as e:
        raise RazorpayError(f"Razorpay did not answer: {type(e).__name__}") from e
    if r.status_code >= 400:
        try:
            text = r.json()["error"]["description"]
        except Exception:  # noqa: BLE001 — not the usual error shape
            text = r.text[:200]
        raise RazorpayError(f"Razorpay {r.status_code}: {text}", r.status_code)
    return r.json()


def create_plan(*, name: str, amount_inr: int) -> dict:
    return _call("POST", "/plans", json={
        "period": "monthly", "interval": 1, "item": {"name": name, "amount": amount_inr * 100, "currency": "INR"}})


def create_subscription(*, plan_id: str, start_at: int | None, upfront_inr: int, upfront_name: str, notes: dict[str, str]) -> dict:
    """`start_at` (unix) + an upfront amount = a paid trial: only the upfront amount is charged today."""
    body: dict = {"plan_id": plan_id, "total_count": 120, "quantity": 1,
                  "customer_notify": True, "notes": notes}  # 120 months: Razorpay's docs name 10 years as the safe maximum
    if start_at:
        body["start_at"] = start_at
    if upfront_inr:
        body["addons"] = [{"item": {"name": upfront_name, "amount": upfront_inr * 100, "currency": "INR"}}]
    return _call("POST", "/subscriptions", json=body)


def get_subscription(sid: str) -> dict:
    return _call("GET", f"/subscriptions/{sid}")


def cancel_subscription(sid: str, *, at_cycle_end: bool) -> dict:
    return _call("POST", f"/subscriptions/{sid}/cancel", json={"cancel_at_cycle_end": at_cycle_end})


def paid_payment_ids(sid: str) -> list[str]:
    """Payments of a subscription's paid invoices, oldest first."""
    items = _call("GET", "/invoices", params={"subscription_id": sid, "count": 100}).get("items") or []
    paid = [i for i in items if i.get("status") == "paid" and i.get("payment_id")]
    return [i["payment_id"] for i in sorted(paid, key=lambda i: i.get("paid_at") or 0)]


def get_payment(pid: str) -> dict:
    return _call("GET", f"/payments/{pid}")


def _signed(message: bytes, signature: str, secret: str) -> bool:
    if not secret or not signature:
        return False
    return hmac.compare_digest(hmac.new(secret.encode(), message, hashlib.sha256).hexdigest(), signature)


def valid_checkout(payment_id: str, subscription_id: str, signature: str) -> bool:
    """`subscription_id` must be the one from OUR database, not the one the app sent."""
    return _signed(f"{payment_id}|{subscription_id}".encode(), signature, get_settings().razorpay_key_secret)


def explain_signature(payment_id: str, subscription_id: str, signature: str) -> str:
    """For the log only, never to accept a payment: which other text Razorpay signed. No secret or signature in it."""
    secret = get_settings().razorpay_key_secret
    if _signed(f"{subscription_id}|{payment_id}".encode(), signature, secret):
        return "signed as subscription|payment"
    try:
        order_id = get_payment(payment_id).get("order_id")
    except RazorpayError:
        return "payment not found"
    if order_id and _signed(f"{order_id}|{payment_id}".encode(), signature, secret):
        return "signed as order|payment"
    return f"unknown format, length {len(signature)}"


def valid_webhook(raw_body: bytes, signature: str) -> bool:
    return _signed(raw_body, signature, get_settings().razorpay_webhook_secret)
