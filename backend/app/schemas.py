"""API contract — keep in sync with mobile/src/api/types.ts (camelCase on the wire)."""
from datetime import date, datetime
from typing import Annotated, Literal, Optional, Union
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

Occasion = Literal["birthday", "anniversary", "apology", "festival"]
TemplateStyle = Literal["bollywood", "retro", "genz"]
Mood = Literal["happy", "filmy", "romantic", "party"]
Singer = Literal["female", "male", "duet"]
GiftStatus = Literal["queued", "writing_lyrics", "composing", "rendering", "preview_ready", "paid", "failed"]
LibraryStatus = Literal["hd", "preview", "making", "failed", "draft", "photo"]
Orientation = Literal["vertical", "horizontal"]
OutputType = Literal["song_video", "image"]
# ai = personal AI song per gift · fixed = one shared AI song per template (user may upload their own instead)
# upload = the user's own song · none = silent
SongMode = Literal["ai", "upload", "fixed", "none"]


class Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class _Names(Camel):
    """Names on a song or gift. `for_self` = the user makes the video about themselves: no sender then."""
    recipient_name: str = Field(min_length=1, max_length=20)
    sender_name: str = Field(default="", max_length=20)
    for_self: bool = False

    @model_validator(mode="after")
    def _sender(self):
        if self.for_self:
            self.sender_name = ""
        elif not self.sender_name.strip():
            raise ValueError("sender_name is required unless the video is for yourself")
        return self


TagTone = Literal["brand", "gold", "pink", "success", "light", "dark"]  # = the app's Badge tones


class TemplateTag(Camel):
    """The badge on a Home screen card (Trending, New, …), set by the admin per template on the Home list."""
    name: str
    tone: TagTone = "brand"
    emoji: str = ""


class Template(Camel):
    id: str
    name: str
    occasion: Occasion
    style: TemplateStyle
    price: int  # INR, decided by the server
    original_price: Optional[int] = None
    currency: Literal["INR"] = "INR"
    duration_sec: int = 15
    photos_min: int = 3
    photos_max: int = 5
    made_count: int = 0
    description: str
    tags: list[str]
    colors: tuple[str, str]
    preview_url: Optional[str] = None
    trending: bool = False
    # admin-managed (older app builds ignore these)
    category_id: Optional[str] = None
    category: Optional[str] = None  # category slug
    orientation: Orientation = "vertical"
    output_type: OutputType = "song_video"
    song_mode: SongMode = "ai"
    # 'fixed' only: the template's shared song (the app plays it on the song screen), from this second of the file.
    song_url: Optional[str] = None
    song_start_sec: float = 0
    # 'fixed' only: a voice says the name over the shared song (ElevenLabs song). False = the song plays as it is
    # (e.g. the admin's own file, like a reference video's audio).
    song_speaks_name: bool = False
    thumb_url: Optional[str] = None
    preview_type: Literal["video", "image"] = "video"  # what preview_url points to
    # True when the design shows a date ({{birth_day}} …): the app then asks for day + month (any occasion).
    needs_birthday: bool = False
    # What that date is, for the app's wording: admin's choice, else from the category. None when no date is shown.
    date_kind: Optional[Literal["birthday", "anniversary", "special"]] = None
    # The design also shows the year ({{date_year}}): the app asks for it too.
    needs_year: bool = False
    # Only on GET /home: the badge the admin gave this template on the Home list.
    tag: Optional[TemplateTag] = None


class Category(Camel):
    id: str
    slug: str
    name: str
    emoji: Optional[str] = None
    colors: tuple[str, str]
    output_type: OutputType = "song_video"


Language = Literal["hindi", "hinglish", "english", "punjabi", "tamil", "telugu"]
MusicStyle = Literal["bollywood_pop", "punjabi_bhangra", "acoustic", "lofi", "edm_party", "sufi", "ballad"]
Relationship = Literal["friend", "partner", "mom", "dad", "sibling", "colleague", "relative"]
Trait = Literal["funny", "caring", "foodie", "always_late", "dancer", "traveller", "gamer", "bookworm", "sporty", "shy"]


class SongPrefs(Camel):
    """What makes the song personal. Ids only (no free text) except `idea`, which is cleaned before it reaches a prompt."""
    language: Language = "hinglish"
    music_style: Optional[MusicStyle] = None
    relationship: Optional[Relationship] = None
    traits: list[Trait] = Field(default_factory=list, max_length=3)
    idea: str = Field(default="", max_length=150)


class AiSongInput(Camel):
    type: Literal["ai"]
    mood: Mood
    singer: Singer
    version: int = Field(default=1, ge=1, le=3)
    lyrics: str = Field(default="", max_length=600)  # unused since Gemini was removed; old app builds may still send it
    draft_id: Optional[str] = Field(default=None, max_length=64)  # the song the user already made and approved on the song screen
    prefs: SongPrefs = Field(default_factory=SongPrefs)


class SongDraftInput(_Names):
    draft_id: str = Field(min_length=8, max_length=64)
    template_id: str
    fun_fact: str = Field(default="", max_length=120)
    mood: Mood
    singer: Singer
    prefs: SongPrefs = Field(default_factory=SongPrefs)


class SongDraft(Camel):
    audio_url: str
    duration_sec: int
    tries_used: int
    tries_left: int


class UploadSongInput(Camel):
    type: Literal["upload"]
    file_name: str = Field(max_length=200)
    storage_path: str  # gift-uploads bucket, must start with "{user_id}/"
    duration_sec: float = Field(gt=0)
    trim_start_sec: float = Field(ge=0)
    fade: bool = True


class CreateGiftInput(_Names):
    template_id: str
    # For me only: remember the date in profiles.my_dates so the next "For me" video fills it in.
    save_my_date: bool = False
    fun_fact: str = Field(default="", max_length=120)
    # The user's date (birthday, anniversary, special day). Required only when the template's needs_birthday is True
    # (the year only when needs_year is True); ignored otherwise.
    birth_day: Optional[int] = Field(default=None, ge=1, le=31)
    birth_month: Optional[int] = Field(default=None, ge=1, le=12)
    birth_year: Optional[int] = Field(default=None, ge=1900, le=2100)
    photo_paths: list[str] = Field(min_length=1, max_length=10)  # gift-uploads bucket
    # One id per create flow: the same request again (double tap, lost connection) returns the same gift, charged once.
    request_id: Optional[UUID] = None
    # None for photo templates and for templates whose song mode is "none"
    song: Optional[Annotated[Union[AiSongInput, UploadSongInput], Field(discriminator="type")]] = None


class Gift(Camel):
    id: str
    template_id: str
    template_name: str
    occasion: Occasion
    recipient_name: str
    sender_name: str
    for_self: bool = False
    status: GiftStatus
    progress: float
    created_at: datetime
    preview_url: Optional[str] = None
    hd_url: Optional[str] = None
    colors: tuple[str, str]
    price: int
    # A scratch-card voucher the user can use on this video (only while the preview waits for payment).
    offer: Optional["Offer"] = None


class Offer(Camel):
    """The voucher price: Play can only charge fixed tiers, so a discount drops to the highest tier at or below it."""
    price: int
    original_price: int
    label: str            # "₹20 off" / "50% off"
    reward_id: str
    expires_at: datetime


class LibraryItem(Camel):
    id: str
    kind: Literal["video", "photo", "draft"]
    title: str
    subtitle: str
    status: LibraryStatus
    progress: float
    colors: tuple[str, str]
    gift_id: Optional[str] = None
    created_at: datetime
    # Card picture (a frame of the gift's video, the photo itself, or the template's picture) and the watchable file:
    # the HD file once paid, else the watermarked preview. Signed URLs, valid for an hour.
    thumb_url: Optional[str] = None
    preview_url: Optional[str] = None
    # The parts of title/subtitle, so the app writes them in its own language (title/subtitle stay English for old apps).
    for_self: bool = False
    recipient_name: Optional[str] = None
    occasion: Optional[str] = None
    template_name: Optional[str] = None


class VerifyPaymentInput(Camel):
    gift_id: str
    purchase_token: Optional[str] = None  # from Google Play Billing


class MyDate(Camel):
    day: int = Field(ge=1, le=31)
    month: int = Field(ge=1, le=12)
    year: Optional[int] = Field(default=None, ge=1900, le=2100)


class Me(Camel):
    """The signed-in user's own details, used to fill a "For me" video."""
    name: str
    my_dates: dict[Literal["birthday", "anniversary", "special"], MyDate] = Field(default_factory=dict)
    push_enabled: bool = True  # Profile → Notifications switch
    app_language: Literal["en", "hi"] = "en"  # language of the app screens (pushes use it too); not the song language
    onboarded: bool = False  # false = the app shows the onboarding screen (name, date of birth, language)
    birth_date: Optional[date] = None


class PhoneLoginInput(Camel):
    """Phone sign-in (only the test number works until there is an SMS provider)."""
    phone: str = Field(max_length=20)
    otp: str = Field(max_length=10)


class PhoneLogin(Camel):
    """One-time Supabase token: the app calls verifyOtp({ token_hash, type: 'magiclink' }) to get a real session."""
    token_hash: str
    type: Literal["magiclink"] = "magiclink"


class OnboardingInput(Camel):
    """The onboarding screen right after login. No age check (by choice): the date is only saved."""
    name: str = Field(max_length=40)
    birth_date: date
    app_language: Literal["en", "hi"] = "en"

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("name is required")
        return v

    @field_validator("birth_date")
    @classmethod
    def _born(cls, v: date) -> date:
        if v.year < 1900 or v > date.today():
            raise ValueError("birth_date must be a real past date")
        return v


class UpdateMeInput(Camel):
    push_enabled: Optional[bool] = None
    app_language: Optional[Literal["en", "hi"]] = None


# ───────────────────────────────────────────────────────────── notifications
class DeviceInput(Camel):
    token: str = Field(min_length=20, max_length=4096)  # the phone's FCM token
    platform: Literal["android", "ios"] = "android"
    app_version: Optional[str] = Field(default=None, max_length=20)


class NotificationItem(Camel):
    id: str
    kind: Literal["admin", "video_ready", "video_failed"]
    title: str
    body: str
    image_url: Optional[str] = None
    route: Optional[str] = None  # app path to open on tap
    gift_id: Optional[str] = None
    read: bool
    archived: bool = False
    created_at: datetime


class NotificationsPage(Camel):
    items: list[NotificationItem]
    unread_count: int  # inbox only (the bell badge)
    archived_count: int = 0


class MarkReadInput(Camel):
    ids: Optional[list[str]] = Field(default=None, max_length=200)
    all: bool = False


class NotificationIdsInput(Camel):
    """Delete / restore (the toast's Undo)."""
    ids: list[str] = Field(min_length=1, max_length=200)


class ArchiveInput(Camel):
    ids: list[str] = Field(min_length=1, max_length=200)
    archived: bool = True  # False = move back to the inbox


class Reward(Camel):
    kind: Literal["credit", "discount"]
    credits: Optional[int] = None
    percent_off: Optional[int] = None
    amount_off: Optional[int] = None
    expires_at: Optional[datetime] = None


class ScratchInfo(Camel):
    state: Literal["new", "won", "lost"]
    reward: Optional[Reward] = None
    prize_hint: str  # what the card can give, shown before scratching ("A free HD video", "Up to 50% off")


class Popup(Camel):
    id: str
    type: Literal["scratch", "update", "info"]
    title: str
    body: str
    image_url: Optional[str] = None
    cta_label: Optional[str] = None
    cta_route: Optional[str] = None
    ends_at: Optional[datetime] = None
    force: bool = False            # update: the app cannot be used until it is updated (no close button)
    store_url: Optional[str] = None
    min_version: Optional[str] = None
    scratch: Optional[ScratchInfo] = None


class ScratchResult(Camel):
    won: bool
    reward: Optional[Reward] = None


class Voucher(Camel):
    id: str
    label: str
    percent_off: Optional[int] = None
    amount_off: Optional[int] = None
    expires_at: datetime


class Rewards(Camel):
    free_videos: int
    unlimited_until: Optional[datetime] = None
    vouchers: list[Voucher]


# ───────────────────────────────────────────── credits + plan (services/billing.py)
class PlanTextsOut(Camel):
    badge: str
    title: str
    subtitle: str


class OfferTextsOut(Camel):
    trial: PlanTextsOut
    monthly: PlanTextsOut
    benefits: list[str]


class BillingPrices(Camel):
    """Today's offer (admin → Plans & pricing). A subscriber's own price is in BillingPlan."""
    offer_id: int
    trial_enabled: bool
    texts: dict[Literal["en", "hi"], OfferTextsOut]
    video_credits: int
    trial_inr: int
    trial_credits: int
    trial_days: int
    monthly_inr: int
    monthly_credits: int


class BillingPlan(Camel):
    state: Literal["trial", "active", "payment_failed", "cancelled"]
    next_charge_at: Optional[datetime] = None  # the next ₹299; null once cancelled
    ends_at: Optional[datetime] = None         # end of the trial or paid month
    can_cancel: bool = False
    test_mode: bool = False
    monthly_inr: int      # what THIS user pays; a later price change does not touch it
    monthly_credits: int


class CreditEntry(Camel):
    id: str
    kind: Literal["trial", "monthly", "admin", "scratch", "video", "free_video", "returned", "expired", "cleared"]
    delta: int
    created_at: datetime


class Billing(Camel):
    credits: int
    free_video: bool
    unlimited: bool
    can_make_video: bool
    plan: Optional[BillingPlan] = None
    trial_available: bool
    prices: BillingPrices
    history: list[CreditEntry]


class SubscribeInput(Camel):
    offer_id: Optional[int] = None  # the offer the user saw; a different one now = 409 offer_changed


class Checkout(Camel):
    """What the app needs to open Razorpay's checkout. The amount is only shown; Razorpay charges what the server set up."""
    key_id: str
    subscription_id: str
    kind: Literal["trial", "monthly"]
    amount_inr: int
    test_mode: bool


class VerifyCheckoutInput(Camel):
    payment_id: str = Field(pattern=r"^pay_[A-Za-z0-9]+$", max_length=60)
    subscription_id: str = Field(pattern=r"^sub_[A-Za-z0-9]+$", max_length=60)
    signature: str = Field(max_length=200)


Gift.model_rebuild()  # Gift.offer refers to Offer, defined after it
