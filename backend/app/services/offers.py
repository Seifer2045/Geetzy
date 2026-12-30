"""The plan offer: prices, credits and paywall texts, set in the admin (Plans & pricing, ADR-020).

Every publish is a new row in billing_offers and old rows never change, so a subscriber keeps the price and credits of the
row they bought (subscriptions.offer_id). The newest row is what new users see.
"""
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..db import db, one
from ..providers import razorpay

LANGS = ("en", "hi")
TOKENS = {"credits", "videos", "days", "price", "cost"}  # {cost} = credits for one video


class PlanTexts(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    badge: str = Field(default="", max_length=24)
    title: str = Field(min_length=1, max_length=60)
    subtitle: str = Field(min_length=1, max_length=90)


class OfferTexts(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    trial: PlanTexts
    monthly: PlanTexts
    benefits: list[str] = Field(min_length=3, max_length=3)

    @field_validator("benefits")
    @classmethod
    def _benefits(cls, v: list[str]) -> list[str]:
        v = [b.strip() for b in v]
        if any(not b or len(b) > 60 for b in v):
            raise ValueError("Each benefit needs 1 to 60 characters")
        return v


class OfferInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    trial_enabled: bool
    trial_inr: int = Field(ge=1, le=5000)
    trial_credits: int = Field(ge=1, le=100_000)
    trial_days: int = Field(ge=1, le=30)
    monthly_inr: int = Field(ge=1, le=15_000)
    monthly_credits: int = Field(ge=1, le=100_000)
    video_credits: int = Field(ge=1, le=10_000)
    texts: dict[str, OfferTexts]

    @model_validator(mode="after")
    def _together(self):
        if self.trial_inr >= self.monthly_inr:  # the amount also tells a trial payment from a monthly one
            raise ValueError("The trial must cost less than the monthly plan")
        if min(self.trial_credits, self.monthly_credits) < self.video_credits:
            raise ValueError("Each plan needs enough credits for at least one video")
        if set(self.texts) != set(LANGS):
            raise ValueError("Fill in the texts in English and Hindi")
        for texts in self.texts.values():
            for line in [*texts.trial.model_dump().values(), *texts.monthly.model_dump().values(), *texts.benefits]:
                bad = [x for x in re.findall(r"\{([^{}]*)\}", line) if x not in TOKENS]
                if bad:
                    raise ValueError(f"Unknown word in brackets: {{{bad[0]}}}. Use {{credits}} {{videos}} {{days}} {{price}} {{cost}}")
        return self


def current() -> dict:
    row = one(db().table("billing_offers").select("*").order("id", desc=True).limit(1).execute())
    if not row:
        raise RuntimeError("billing_offers is empty: run the migration 20261229000000_billing_offers.sql")
    return row


def of(sub: dict) -> dict:
    """The offer this subscriber bought, not today's."""
    row = one(db().table("billing_offers").select("*").eq("id", sub["offer_id"]).limit(1).execute()) if sub.get("offer_id") else None
    return row or current()


def _plan_column() -> str:
    return "plan_id_test" if razorpay.is_test() else "plan_id_live"


def _find_or_make_plan(monthly_inr: int, monthly_credits: int) -> str:
    """Razorpay plans can never be edited, so a new price needs a new plan. The same price and credits reuse the old one."""
    col = _plan_column()
    same = one(db().table("billing_offers").select(col).eq("monthly_inr", monthly_inr).eq("monthly_credits", monthly_credits)
               .not_.is_(col, "null").limit(1).execute())
    return same[col] if same else razorpay.create_plan(name=f"Geetzy monthly, {monthly_credits} credits", amount_inr=monthly_inr)["id"]


def plan_id(offer: dict) -> str:
    """The Razorpay plan of an offer; made on first use (the first offer, or the switch from test to live keys)."""
    col = _plan_column()
    if offer.get(col):
        return offer[col]
    pid = _find_or_make_plan(offer["monthly_inr"], offer["monthly_credits"])
    db().table("billing_offers").update({col: pid}).eq("id", offer["id"]).execute()
    return pid


def publish(body: OfferInput, admin_id: str) -> dict:
    """The plan first: if Razorpay refuses the price, nothing is published."""
    pid = _find_or_make_plan(body.monthly_inr, body.monthly_credits)
    return one(db().table("billing_offers").insert({**body.model_dump(), _plan_column(): pid, "created_by": admin_id}).execute())
