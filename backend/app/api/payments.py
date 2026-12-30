"""Payments: unlock the HD video."""
from fastapi import APIRouter, Depends, HTTPException

from .. import pipeline
from ..auth import AuthUser, current_user
from ..config import get_settings
from ..db import db
from ..i18n import tr
from ..schemas import Gift, VerifyPaymentInput
from ..services import rewards
from .common import ensure_active, own_gift, to_gift

router = APIRouter()


@router.post("/payments/verify", response_model=Gift, response_model_by_alias=True)
def verify_payment(body: VerifyPaymentInput, user: AuthUser = Depends(current_user)):
    row = own_gift(body.gift_id, user, full=True)  # the full row: marking it paid starts the HD render
    if row["status"] == "paid":
        return to_gift(row)
    if row["status"] != "preview_ready":
        raise HTTPException(409, tr("The video is not ready yet.", "वीडियो अभी तैयार नहीं है।"))
    ensure_active(user)
    # With credits every new gift is prepaid and never comes here: an unpaid one is from before, so it unlocks free.
    # A free template (custom price 0), or the whole app is free for now (FREE_FOR_ALL): unlock without a purchase and
    # without using the user's free credits or vouchers.
    if get_settings().free_for_all or get_settings().credits_mode == "on" or int(row.get("price_inr") or 0) == 0:
        pipeline.mark_paid(row, provider="free", purchase_token=None, amount_inr=0)
        return to_gift(own_gift(body.gift_id, user))
    # Admin-granted free videos / unlimited plan: skip payment.
    used = db().rpc("consume_credit", {"p_user_id": user.id}).execute().data
    if used in ("credit", "unlimited"):
        pipeline.mark_paid(row, provider="credit", purchase_token=None, amount_inr=0)
        return to_gift(own_gift(body.gift_id, user))
    # A scratch-card voucher: the price drops to a lower tier, or to 0 (then nothing is bought).
    offer = rewards.best_offer(user.id, int(row.get("price_inr") or 0))
    if offer and offer.price == 0:
        if not rewards.use(user.id, offer.reward_id, row["id"]):
            raise HTTPException(409, tr("This voucher was already used. Please try again.",
                                        "यह वाउचर पहले ही इस्तेमाल हो चुका है। कृपया फिर से कोशिश करें।"))
        pipeline.mark_paid(row, provider="voucher", purchase_token=None, amount_inr=0)
        return to_gift(own_gift(body.gift_id, user))
    if not get_settings().allow_fake_payments:
        # TODO: verify body.purchase_token with the Google Play Developer API (for a voucher: the offer tier's product).
        raise HTTPException(501, tr("Payments are not set up yet.", "पेमेंट अभी चालू नहीं है।"))
    if offer and not rewards.use(user.id, offer.reward_id, row["id"]):
        offer = None  # used up meanwhile: full price
    pipeline.mark_paid(row, provider="fake", purchase_token=body.purchase_token, amount_inr=offer.price if offer else None)
    return to_gift(own_gift(body.gift_id, user))
