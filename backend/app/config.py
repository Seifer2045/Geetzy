import os
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables (Vercel) or backend/.env (local)."""

    # str_strip_whitespace: a pasted key with a stray space/newline would otherwise break auth checks.
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", str_strip_whitespace=True)

    supabase_url: str
    supabase_secret_key: str
    # Video render: Shotstack Edit API. env "v1" = production (paid key, no watermark; default since 2026-11-29),
    # "stage" = free sandbox (Shotstack watermark). A key works ONLY on its own env (production key on stage = 403).
    shotstack_api_key: str
    shotstack_env: str = "v1"
    shotstack_base: str = "https://api.shotstack.io/edit"
    # Unsplash: real stand-in photos in TEMPLATE previews (never in gifts). Empty = drawn silhouettes. Access Key only.
    unsplash_access_key: str = ""
    internal_secret: str
    webhook_secret: str
    public_base_url: str = ""
    allow_fake_payments: bool = False
    # TEMPORARY (2026-12-09): the whole app is free. /payments/verify unlocks every HD video at ₹0 (provider 'free'),
    # no purchase, no credit, no voucher used. Turn off (FREE_FOR_ALL=false) when Play Billing goes live.
    free_for_all: bool = False
    # Credits + Razorpay plan (ADR-019, docs/RAZORPAY_SETUP.md). off = nobody uses credits; optin = only builds that send
    # X-Geetzy-Billing: credits (the Play test stays free); on = everybody (real launch).
    credits_mode: Literal["off", "optin", "on"] = "off"
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    razorpay_live: bool = False    # a live key is refused until this is true
    # Phone sign-in = ONE test account until a real SMS provider exists (api/phone_login.py). Every other number is
    # refused. Empty TEST_PHONE_OTP = phone sign-in off. The email is the account's Supabase login (no mail is sent);
    # a "+" alias of the support inbox, so nobody else can own it.
    test_phone: str = "9999999955"
    test_phone_otp: str = "123456"
    test_phone_email: str = "factoryofapps.info+phone9999999955@gmail.com"

    # AI songs: ElevenLabs Music. Empty key = AI songs fail with a clear message (own songs still work).
    elevenlabs_api_key: str = ""
    elevenlabs_model: str = "music_v1"
    # The personal song the user makes on the song screen: ONE per create flow (draft id), plus a daily cap per user.
    song_drafts_per_day: int = 5

    # Anthropic Claude (admin only, never per gift): "Fix with AI" repairs a pasted video design, and the video analyzer reads
    # a reference video's pictures and writes a template. Fix with AI + the analyzer's auto-repair = the cheapest Claude
    # (Haiku 5.5, ~₹1-2 a fix; cost choice 2026-12-07); the design itself = AI_DESIGN_MODEL (Opus) below.
    anthropic_api_key: str = ""
    ai_model: str = "claude-haiku-5-5"
    ai_effort: str = "medium"  # Fix with AI: low | medium | high | xhigh | max (how hard Claude thinks; more = slower + pricier)
    ai_speed: str = "fast"     # only used when AI_MODEL is a fast-mode model (Opus 5.5); Haiku ignores it
    ai_fix_calls_per_day: int = 30  # all admins together; protects the bill
    # Video analyzer. Opus 5.5 (2026-12-07): Haiku rebuilt a 40-element collage reel as 10 boxes and grey panels; reading
    # motion graphics from ~10 contact sheets and writing 30-50 clips needs the strongest vision model (~$0.5-1 per analysis,
    # admin only). Empty = ai_model. Speed "standard" (cost choice 2026-12-07: half the price of fast mode, ~₹40-70 per
    # design); "fast" = Opus fast mode (faster output at 2x price) if busy reels run past Vercel's 300 s.
    ai_design_model: str = "claude-opus-5-5"
    ai_design_effort: str = "medium"  # was "high": its thinking used up the whole reply and cut the JSON off (2026-12-03)
    ai_design_speed: str = "standard"
    analyses_per_day: int = 0  # design calls per day, all admins together; 0 = no limit (each is a vision call, the most expensive AI call we make)

    # The voice that SPEAKS the person's name over the shared song (Shotstack "text-to-speech" asset; Kajal = Indian English,
    # accepted by a real stage render 2026-11-27). Chosen here, never by a template.
    name_voice: str = "Kajal"
    song_jobs_per_day: int = 30  # ElevenLabs shared-song generations from the admin, all admins together

    # Push notifications: Firebase Cloud Messaging HTTP v1. The service account key JSON (Firebase console → Project
    # settings → Service accounts → Generate new private key), pasted as one line or base64. Empty = no pushes
    # (the in-app inbox and pop-ups still work). Steps: docs/PUSH_SETUP.md
    firebase_service_account: str = ""
    # "Update now" in an update pop-up when the admin gives no link.
    play_store_url: str = "https://play.google.com/store/apps/details?id=com.geetzy.app"


    @property
    def base_url(self) -> str:
        """Public URL of this API (used for the Shotstack callback)."""
        if self.public_base_url:
            return self.public_base_url.rstrip("/")
        vercel_host = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL") or os.environ.get("VERCEL_URL")
        if vercel_host:
            return f"https://{vercel_host}"
        raise RuntimeError("Set PUBLIC_BASE_URL so Shotstack can call the callback.")


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
