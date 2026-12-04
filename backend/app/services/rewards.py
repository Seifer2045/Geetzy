"""Scratch-card prizes: discount vouchers (user_rewards) and their price on a video.

Free HD videos won on a card are plain admin-style credits (profiles.free_credits, used by consume_credit at payment).
"""
from datetime import datetime, timezone

from ..db import db
from ..i18n import tr
from ..schemas import Offer, Voucher
from .pricing import offer_price


def label(percent_off: int | None, amount_off: int | None) -> str:
    if percent_off:
        return tr("Free video", "फ़्री वीडियो") if percent_off >= 100 else tr(f"{percent_off}% off", f"{percent_off}% छूट")
    return tr(f"₹{amount_off} off", f"₹{amount_off} छूट")


def open_vouchers(user_id: str) -> list[dict]:
    """Unused, unexpired vouchers, soonest expiry first."""
    now = datetime.now(timezone.utc).isoformat()
    return db().table("user_rewards").select("id, percent_off, amount_off, expires_at") \
        .eq("user_id", user_id).is_("used_at", "null").gt("expires_at", now).order("expires_at").limit(20).execute().data or []


def to_voucher(row: dict) -> Voucher:
    return Voucher(id=row["id"], label=label(row.get("percent_off"), row.get("amount_off")),
                   percent_off=row.get("percent_off"), amount_off=row.get("amount_off"), expires_at=row["expires_at"])


def _tiers() -> list[dict]:
    return db().table("price_tiers").select("price_inr").eq("active", True).execute().data or []


def best_offer(user_id: str, price: int) -> Offer | None:
    """The voucher that makes this price lowest (ties: the one that expires first). None = no voucher helps."""
    if price <= 0:
        return None
    vouchers = open_vouchers(user_id)
    if not vouchers:
        return None
    tiers = _tiers()
    best: tuple[int, dict] | None = None
    for v in vouchers:  # already soonest-expiry first, so a strict < keeps the earliest on a tie
        p = offer_price(price, tiers, percent_off=v.get("percent_off"), amount_off=v.get("amount_off"))
        if p is not None and (best is None or p < best[0]):
            best = (p, v)
    if not best:
        return None
    p, v = best
    return Offer(price=p, original_price=price, label=label(v.get("percent_off"), v.get("amount_off")),
                 reward_id=v["id"], expires_at=v["expires_at"])


def use(user_id: str, reward_id: str, gift_id: str) -> bool:
    """Marks the voucher used for this gift. False = someone else used it first / it expired."""
    row = db().rpc("use_discount", {"p_user": user_id, "p_reward": reward_id, "p_gift": gift_id}).execute().data
    if isinstance(row, list):
        row = row[0] if row else None
    return bool(row and row.get("id"))
