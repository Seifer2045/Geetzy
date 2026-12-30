"""Credits and the Razorpay plan: balance, checkout, cancel, webhook. Rules: services/billing.py."""
import json
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from ..auth import AuthUser, current_user, require_internal
from ..providers import razorpay
from ..providers.razorpay import RazorpayError
from ..schemas import Billing, Checkout, SubscribeInput, VerifyCheckoutInput
from ..services import billing, offers
from .common import ensure_active

router = APIRouter()


def credits_on(x_geetzy_billing: str | None = Header(default=None)) -> bool:
    """Does this request pay with credits? See CREDITS_MODE (builds without credits stay free in `optin`)."""
    return billing.enforced(x_geetzy_billing)


def _need_credits(on: bool = Depends(credits_on)) -> None:
    if not on:
        raise HTTPException(404, "Credits are off")


@router.get("/billing", response_model=Billing, response_model_by_alias=True, dependencies=[Depends(_need_credits)])
def get_billing(user: AuthUser = Depends(current_user)):
    return billing.overview(user.id)


@router.post("/billing/subscribe", response_model=Checkout, response_model_by_alias=True, dependencies=[Depends(_need_credits)])
def subscribe(body: SubscribeInput | None = None, user: AuthUser = Depends(current_user)):
    ensure_active(user)
    return billing.subscribe(user.id, body.offer_id if body else None)


@router.post("/billing/verify", response_model=Billing, response_model_by_alias=True, dependencies=[Depends(_need_credits)])
def verify(body: VerifyCheckoutInput, user: AuthUser = Depends(current_user)):
    return billing.verify(user.id, payment_id=body.payment_id, subscription_id=body.subscription_id, signature=body.signature)


@router.post("/billing/cancel", response_model=Billing, response_model_by_alias=True)
def cancel(user: AuthUser = Depends(current_user)):
    """Always open, also for a blocked user or with credits switched off: stopping a payment must never be refused."""
    return billing.cancel(user.id)


@router.post("/webhooks/razorpay")
async def razorpay_webhook(request: Request, x_razorpay_signature: str = Header(default=""),
                           x_razorpay_event_id: str | None = Header(default=None)):
    raw = await request.body()  # the signature covers the exact bytes, so check before parsing
    if not razorpay.valid_webhook(raw, x_razorpay_signature):
        raise HTTPException(400, "Bad signature")
    try:
        # An error here answers 5xx on purpose: Razorpay sends the event again later.
        return {"result": await run_in_threadpool(billing.on_webhook, json.loads(raw), x_razorpay_event_id)}
    except RazorpayError as e:
        raise HTTPException(503, str(e))


class PublishOfferInput(offers.OfferInput):
    admin_id: UUID


@router.post("/internal/billing/offers", dependencies=[Depends(require_internal)])
def publish_offer(body: PublishOfferInput):
    """Admin → Plans & pricing → Publish."""
    try:
        row = offers.publish(offers.OfferInput(**body.model_dump(exclude={"admin_id"})), str(body.admin_id))
    except RazorpayError as e:
        raise HTTPException(502, str(e))
    return {"id": row["id"]}


@router.post("/internal/users/{uid}/stop-plan", dependencies=[Depends(require_internal)])
def internal_stop_plan(uid: str):
    """Admin deletes or blocks a user: their autopay stops first."""
    try:
        return {"stopped": billing.stop_for_good(uid)}
    except RazorpayError as e:
        raise HTTPException(502, str(e))
