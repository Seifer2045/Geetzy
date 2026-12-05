"""Shared helpers for the routers: DB row → API contract mapping, ownership checks."""
from fastapi import HTTPException

from ..auth import AuthUser
from ..config import get_settings
from ..db import MEDIA_BUCKET, db, one, signed_url
from ..i18n import tr
from ..schemas import Gift, Template
from ..services.pricing import effective_price
from ..services.birthday import date_kind
from ..video.shotstack_template import uses_birthday, uses_year

# Only the columns the app contract needs. NOT `*`: a template row carries the whole design (`movie_json`, up to ~80 KB) and
# prompts, which the catalogue never sends. The "does it ask for a date" answers come from `needs_date` / `needs_year`
# (kept by the DB trigger templates_date_flags, migration 20261223000000_slim_reads.sql), so the design is not read at all.
TEMPLATE_COLUMNS = (
    "id, name, occasion, style, description, tags, color_from, color_to, original_price_inr, custom_price_inr, "
    "duration_sec, photos_min, photos_max, made_count, preview_url, trending, is_active, status, category_id, orientation, "
    "output_type, song_mode, default_song_path, default_song_start_sec, song_json, thumb_path, date_kind, needs_date, needs_year"
)
TEMPLATE_SELECT = f"{TEMPLATE_COLUMNS}, price_tiers(price_inr), categories(slug)"
_TEMPLATE_JOIN = "templates(name, color_from, color_to, output_type, thumb_path)"
# Gift reads for the app (status polling every 3 s, Library of up to 100): NOT `*`, which would also carry `gifts.design`,
# the frozen copy of the template's design (50-200 KB per gift). Only the pipeline and payment need the full row.
GIFT_SELECT = (
    "id, code, user_id, template_id, occasion, recipient_name, sender_name, for_self, status, progress, price_inr, "
    f"preview_path, hd_path, created_at, {_TEMPLATE_JOIN}"
)
GIFT_FULL_SELECT = f"*, {_TEMPLATE_JOIN}"
TEMPLATE_MEDIA_BUCKET = "template-media"  # public bucket, written by the admin dashboard


def template_media_url(path: str | None) -> str | None:
    if not path:
        return None
    return f"{get_settings().supabase_url}/storage/v1/object/public/{TEMPLATE_MEDIA_BUCKET}/{path}"


def needs_date(row: dict) -> bool:
    """The video shows a date, so the app asks the user for theirs. Uses the stored flag; a row without it (older data, a
    caller that read the design) is worked out from `movie_json`."""
    if "needs_date" in row:
        return bool(row["needs_date"])
    return uses_birthday(row.get("movie_json"))


def needs_year(row: dict) -> bool:
    if "needs_year" in row:
        return bool(row["needs_year"])
    return uses_year(row.get("movie_json"))


def to_template(row: dict) -> Template:
    # 'fixed' = the template's shared song; the app plays it and lets the user swap in their own song.
    song_mode = row.get("song_mode") if row.get("song_mode") in ("ai", "upload", "fixed", "none") else "ai"
    dated = needs_date(row)  # the video shows a date: the app asks the user for theirs
    return Template(
        id=row["id"], name=row["name"], occasion=row["occasion"], style=row["style"],
        price=effective_price(row), original_price=row["original_price_inr"],
        duration_sec=row["duration_sec"], photos_min=row["photos_min"], photos_max=row["photos_max"],
        made_count=row["made_count"], description=row["description"], tags=row["tags"],
        colors=(row["color_from"], row["color_to"]), preview_url=row["preview_url"], trending=row["trending"],
        category_id=row.get("category_id"), category=(row.get("categories") or {}).get("slug"),
        orientation=row.get("orientation") or "vertical", output_type=row.get("output_type") or "song_video",
        song_mode=song_mode, song_url=template_media_url(row.get("default_song_path")) if song_mode == "fixed" else None,
        song_start_sec=float(row.get("default_song_start_sec") or 0) if song_mode == "fixed" else 0,
        song_speaks_name=song_mode == "fixed" and bool(row.get("song_json")),
        thumb_url=template_media_url(row.get("thumb_path")),
        preview_type="image" if row.get("output_type") == "image" else "video",
        needs_birthday=dated,
        date_kind=date_kind(row) if dated else None,
        needs_year=dated and needs_year(row),
    )


def to_gift(row: dict) -> Gift:
    t = row["templates"]
    paid = row["status"] == "paid"
    return Gift(
        id=row["id"], template_id=row["template_id"], template_name=t["name"], occasion=row["occasion"],
        recipient_name=row["recipient_name"], sender_name=row["sender_name"], for_self=bool(row.get("for_self")),
        status=row["status"],
        progress=row["progress"], created_at=row["created_at"],
        preview_url=signed_url(MEDIA_BUCKET, row["preview_path"]),
        hd_url=signed_url(MEDIA_BUCKET, row["hd_path"]) if paid else None,
        colors=(t["color_from"], t["color_to"]), price=row["price_inr"],
    )


def own_gift(gift_id: str, user: AuthUser, full: bool = False) -> dict:
    """The user's gift. `full=True` = every column (incl. the frozen design): only for code that renders the video."""
    row = one(db().table("gifts").select(GIFT_FULL_SELECT if full else GIFT_SELECT).eq("id", gift_id).eq("user_id", user.id).is_("deleted_at", "null").execute())
    if not row:
        raise HTTPException(404, tr("Gift not found", "गिफ़्ट नहीं मिला"))
    return row


def ensure_active(user: AuthUser) -> None:
    """Admin-blocked accounts cannot make or pay for anything."""
    row = one(db().table("profiles").select("blocked_at").eq("id", user.id).execute())
    if row and row["blocked_at"]:
        raise HTTPException(403, tr("This account is blocked. Please contact support.",
                                    "यह अकाउंट ब्लॉक है। कृपया सपोर्ट से संपर्क करें।"))


def check_own_path(path: str, user: AuthUser) -> str:
    if not path.startswith(f"{user.id}/") or ".." in path:
        raise HTTPException(400, "Invalid file path")
    return path
