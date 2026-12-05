"""Phone sign-in for ONE test account (testing / Play review). There is no SMS provider yet.

Only `TEST_PHONE` with `TEST_PHONE_OTP` signs in; every other number is refused (403). On success the backend (secret
key) makes a one-time Supabase magic-link token for the test account's email (`TEST_PHONE_EMAIL`, created on first use)
and the app turns it into a real session with `supabase.auth.verifyOtp({ token_hash, type: 'magiclink' })`. No email
is sent. Empty `TEST_PHONE_OTP` = phone sign-in off.
"""
import hmac
import logging
import re

from fastapi import APIRouter, HTTPException
from supabase_auth.errors import AuthApiError

from ..config import get_settings
from ..db import db, one
from ..i18n import tr
from ..schemas import PhoneLogin, PhoneLoginInput

log = logging.getLogger(__name__)
router = APIRouter()


def national_number(phone: str) -> str:
    """'+91 99999 99955', '919999999955' or '9999999955' → '9999999955'. Anything else comes back as its digits."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 12 and digits.startswith("91"):
        return digits[2:]
    return digits


def _same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def _ensure_test_user(email: str, phone: str) -> None:
    """The test account exists after the first sign-in (profiles row comes from the handle_new_user trigger)."""
    if one(db().table("profiles").select("id").eq("email", email).limit(1).execute()):
        return
    try:
        db().auth.admin.create_user({
            "email": email, "email_confirm": True,
            "phone": f"+91{phone}", "phone_confirm": True,
            "user_metadata": {"full_name": "Test User"},
        })
    except AuthApiError as e:
        if "already" not in str(e).lower():  # made meanwhile by a parallel sign-in: fine
            raise


@router.post("/auth/phone", response_model=PhoneLogin, response_model_by_alias=True)
def phone_login(body: PhoneLoginInput):
    s = get_settings()
    phone = national_number(body.phone)
    if not s.test_phone_otp or not _same(phone, national_number(s.test_phone)):
        raise HTTPException(403, tr("Phone sign-in is not available for this number. Please continue with Google.",
                                    "इस नंबर से फ़ोन साइन-इन नहीं हो सकता। कृपया Google से आगे बढ़ें।"))
    if not _same(body.otp.strip(), s.test_phone_otp):
        raise HTTPException(401, tr("Wrong code. Please try again.", "गलत कोड। कृपया फिर से कोशिश करें।"))
    _ensure_test_user(s.test_phone_email, phone)
    link = db().auth.admin.generate_link({"type": "magiclink", "email": s.test_phone_email})
    token = link.properties.hashed_token
    if not token:
        log.error("generate_link returned no hashed_token for the test phone account")
        raise HTTPException(502, tr("Could not sign in. Please try again.", "साइन इन नहीं हो पाया। कृपया फिर से कोशिश करें।"))
    return PhoneLogin(token_hash=token)
