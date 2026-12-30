"""Signed-in user: create a gift, read it, library, delete account, onboarding."""
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from postgrest.exceptions import APIError

from ..auth import AuthUser, current_user
from ..db import MEDIA_BUCKET, UPLOADS_BUCKET, db, one, remove_folder, signed_urls
from ..i18n import clean as clean_lang, tr
from ..pipeline import poster_path
from ..schemas import CreateGiftInput, Gift, LibraryItem, Me, MyDate, OnboardingInput, UpdateMeInput
from ..providers.razorpay import RazorpayError
from ..services import billing, offers, rewards
from ..services.birthday import DATE_LABEL, DATE_LABEL_HI, date_kind, valid as valid_birthday
from ..services.song_draft import approved_draft
from .billing import credits_on
from .common import GIFT_SELECT, check_own_path, ensure_active, needs_date, needs_year, own_gift, template_media_url, to_gift

router = APIRouter()


@router.post("/gifts", response_model=Gift, response_model_by_alias=True)
def create_gift(body: CreateGiftInput, user: AuthUser = Depends(current_user), credits: bool = Depends(credits_on)):
    ensure_active(user)
    photos = [check_own_path(p, user) for p in body.photo_paths]
    tpl = one(db().table("templates").select("song_mode, duration_sec, needs_date, needs_year, date_kind, occasion, categories(slug)").eq("id", body.template_id)
              .eq("is_active", True).eq("status", "published").execute())
    if not tpl:
        raise HTTPException(404, tr("Template not found", "टेम्पलेट नहीं मिला"))
    birthday: dict = {}
    kind = date_kind(tpl)
    if needs_date(tpl):  # the video shows a date: the user's own date replaces it
        with_year = needs_year(tpl)
        if not valid_birthday(body.birth_day, body.birth_month, body.birth_year if with_year else None) \
                or (with_year and body.birth_year is None):
            raise HTTPException(422, tr(f"Please pick the {DATE_LABEL[kind]}{' and the year' if with_year else ''}.",
                                        f"कृपया {DATE_LABEL_HI[kind]}{' और साल' if with_year else ''} चुनें।"))
        birthday = {"p_birth_day": body.birth_day, "p_birth_month": body.birth_month}
        if with_year:
            birthday["p_birth_year"] = body.birth_year
    mode = tpl["song_mode"]
    song: dict | None
    if mode == "none" or (mode == "fixed" and body.song is None):
        song = None  # photo templates, silent videos, and the template's shared song
    elif body.song is None:
        raise HTTPException(422, tr("Please choose a song for this template.", "कृपया इस टेम्पलेट के लिए गाना चुनें।"))
    elif body.song.type == "ai":
        if mode == "fixed":
            raise HTTPException(422, tr("This template has its own song. Use it or upload your own.",
                                        "इस टेम्पलेट का अपना गाना है। वही इस्तेमाल करें या अपना गाना अपलोड करें।"))
        if mode == "upload":
            raise HTTPException(422, tr("This template needs your own song.", "इस टेम्पलेट के लिए अपना गाना चाहिए।"))
        song = {"source": "ai", "mood": body.song.mood, "singer": body.song.singer,
                "version": body.song.version, "lyrics": body.song.lyrics.strip(), "prefs": body.song.prefs.model_dump()}
        if body.song.draft_id:  # the song the user already heard and approved: the video reuses it, no second ElevenLabs call
            song["audio_path"] = approved_draft(user.id, body.song.draft_id)["audio_path"]
    else:  # the user's own song: 'upload' templates, or a 'fixed' template where the user swapped in their song
        if mode == "ai":
            raise HTTPException(422, tr("This template uses an AI song.", "यह टेम्पलेट AI गाना इस्तेमाल करता है।"))
        # The video only uses `duration_sec` of the song, so the chosen window must fit inside the file.
        if body.song.trim_start_sec + tpl["duration_sec"] > body.song.duration_sec + 0.5:
            raise HTTPException(422, tr("Please pick a part of the song that is long enough.",
                                        "कृपया गाने का इतना लंबा हिस्सा चुनें जो वीडियो के लिए काफ़ी हो।"))
        song = {"source": "upload", "upload_path": check_own_path(body.song.storage_path, user),
                "upload_file_name": body.song.file_name, "upload_duration_sec": body.song.duration_sec,
                "trim_start_sec": body.song.trim_start_sec, "fade": body.song.fade}
    try:
        # With credits the gift and its payment are one transaction (create_gift_charged); without, nothing is charged.
        charge = {"p_cost": offers.current()["video_credits"], "p_request_id": str(body.request_id) if body.request_id else None} if credits else {}
        created = db().rpc("create_gift_charged" if credits else "create_gift", {
            **charge,
            "p_user_id": user.id, "p_template_id": body.template_id,
            "p_recipient_name": body.recipient_name.strip(), "p_sender_name": body.sender_name.strip(),
            "p_fun_fact": body.fun_fact.strip(), "p_photo_paths": photos, "p_song": song,
            **birthday,  # only sent for date templates
            "p_for_self": body.for_self,
        }).execute().data
    except APIError as e:
        msg = e.message or ""
        if "insufficient_credits" in msg:
            raise billing.not_enough()
        if "template_not_found" in msg:
            raise HTTPException(404, tr("Template not found", "टेम्पलेट नहीं मिला"))
        if "blocked" in msg:
            raise HTTPException(403, tr("This account is blocked. Please contact support.",
                                        "यह अकाउंट ब्लॉक है। कृपया सपोर्ट से संपर्क करें।"))
        if "photo_count" in msg:
            raise HTTPException(422, tr("Please add the right number of photos for this template.",
                                        "कृपया इस टेम्पलेट के लिए सही संख्या में फ़ोटो डालें।"))
        raise
    gift_id = created["id"] if isinstance(created, dict) else created[0]["id"]
    if body.for_self and body.save_my_date and birthday:
        _save_my_date(user, kind, birthday)
    # Work starts from the database trigger (pg_net → /internal/gifts/{id}/run).
    return to_gift(own_gift(gift_id, user))


@router.get("/gifts/{gid}", response_model=Gift, response_model_by_alias=True)
def get_gift(gid: str, user: AuthUser = Depends(current_user)):
    gift = to_gift(own_gift(gid, user))
    if gift.status == "preview_ready" and gift.price > 0:
        try:  # a scratch-card voucher lowers the price on the pay screen
            gift.offer = rewards.best_offer(user.id, gift.price)
        except Exception:  # noqa: BLE001 - never hide the video because of a voucher lookup
            gift.offer = None
    return gift


@router.get("/library", response_model=list[LibraryItem], response_model_by_alias=True)
def library(user: AuthUser = Depends(current_user)):
    rows = db().table("gifts").select(GIFT_SELECT).eq("user_id", user.id).is_("deleted_at", "null") \
        .order("created_at", desc=True).limit(100).execute().data
    # One signing request for every file the cards need (posters of older gifts may not exist: they are left out).
    wanted: list[str] = []
    for r in rows:
        wanted += [r.get("preview_path"), r.get("hd_path") if r["status"] == "paid" else None]
        if (r.get("preview_path") or "").endswith(".mp4"):
            wanted.append(poster_path(r["user_id"], r["id"]))
    urls = signed_urls(MEDIA_BUCKET, [p for p in wanted if p])
    items = []
    for r in rows:
        is_image = r["templates"].get("output_type") == "image"
        status = ("hd" if r["status"] == "paid" else "preview" if r["status"] == "preview_ready"
                  else "failed" if r["status"] == "failed" else "making")
        if is_image and status not in ("making", "failed"):
            status = "photo"
        ready = r["status"] in ("preview_ready", "paid")
        watch = (urls.get(r.get("hd_path") or "") if r["status"] == "paid" else None) or urls.get(r.get("preview_path") or "")
        template_pic = template_media_url(r["templates"].get("thumb_path"))
        thumb = (watch if is_image else urls.get(poster_path(r["user_id"], r["id"]))) if ready else None
        items.append(LibraryItem(
            id=f"LIB-{r['code']}", kind="photo" if is_image else "video", title="For me" if r.get("for_self") else f"For {r['recipient_name']}",
            subtitle=f"{r['occasion'].title()} · {r['templates']['name']}", status=status,
            progress=r["progress"], colors=(r["templates"]["color_from"], r["templates"]["color_to"]),
            gift_id=r["id"], created_at=r["created_at"],
            thumb_url=thumb or template_pic, preview_url=watch if ready else None,
            for_self=bool(r.get("for_self")), recipient_name=r.get("recipient_name"), occasion=r.get("occasion"),
            template_name=r["templates"].get("name"),
        ))
    return items


_PROFILE = "full_name, email, my_dates, push_enabled, app_language"


def _profile(user: AuthUser) -> dict:
    """The profile row. Before the onboarding migration the new columns don't exist: read without them
    (then `onboarded_at` is missing and /me says onboarded, so nobody is stuck on a screen that cannot save)."""
    try:
        return one(db().table("profiles").select(f"{_PROFILE}, birth_date, onboarded_at").eq("id", user.id).execute()) or {}
    except APIError:
        pass
    try:
        row = one(db().table("profiles").select(_PROFILE).eq("id", user.id).execute()) or {}
    except APIError:  # before the app_language migration too
        row = one(db().table("profiles").select("full_name, email, my_dates, push_enabled").eq("id", user.id).execute()) or {}
    return {**row, "onboarded_at": "n/a"}


def _save_my_date(user: AuthUser, kind: str, birthday: dict) -> None:
    """Remember the user's own date ("For me" videos), so the next one fills it in. Never fails the gift."""
    try:
        dates = dict(_profile(user).get("my_dates") or {})
        dates[kind] = {"day": birthday["p_birth_day"], "month": birthday["p_birth_month"], "year": birthday.get("p_birth_year")}
        db().table("profiles").update({"my_dates": dates}).eq("id", user.id).execute()
    except Exception:  # noqa: BLE001 - a nice-to-have; the gift is already made
        pass


@router.get("/me", response_model=Me, response_model_by_alias=True)
def me(user: AuthUser = Depends(current_user)):
    """The user's own name and saved dates, to fill a "For me" video."""
    row = _profile(user)
    name = (row.get("full_name") or "").strip() or (row.get("email") or user.email or "").split("@")[0]
    dates: dict = {}
    for kind, d in (row.get("my_dates") or {}).items():
        try:
            dates[kind] = MyDate.model_validate(d)
        except Exception:  # noqa: BLE001 - skip a broken saved date
            continue
    born = _birth_date(row.get("birth_date"))
    if born and "birthday" not in dates:  # the date of birth from onboarding fills "For me" birthday videos
        dates["birthday"] = MyDate(day=born.day, month=born.month, year=born.year)
    return Me(name=name, my_dates={k: v for k, v in dates.items() if k in ("birthday", "anniversary", "special")},
              push_enabled=row.get("push_enabled") is not False, app_language=clean_lang(row.get("app_language")),
              onboarded=bool(row.get("onboarded_at")), birth_date=born)


def _birth_date(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


@router.post("/me/onboarding", response_model=Me, response_model_by_alias=True)
def complete_onboarding(body: OnboardingInput, user: AuthUser = Depends(current_user)):
    """The onboarding screen: name, date of birth and app language, saved once; then the app opens Home."""
    try:
        db().table("profiles").update({
            "full_name": body.name, "birth_date": body.birth_date.isoformat(), "app_language": body.app_language,
            "onboarded_at": datetime.now(timezone.utc).isoformat(),
        }).eq("id", user.id).execute()
    except APIError:
        raise HTTPException(503, tr("We could not save your details right now. Please try again.",
                                    "अभी आपकी जानकारी सेव नहीं हो पाई। कृपया फिर से कोशिश करें।"))
    return me(user)


@router.patch("/me", response_model=Me, response_model_by_alias=True)
def update_me(body: UpdateMeInput, user: AuthUser = Depends(current_user)):
    """Profile → Notifications switch (off = no pushes; the inbox and pop-ups still work) and the app language."""
    patch: dict = {}
    if body.push_enabled is not None:
        patch["push_enabled"] = body.push_enabled
    if body.app_language is not None:
        patch["app_language"] = body.app_language
    if patch:
        db().table("profiles").update(patch).eq("id", user.id).execute()
    return me(user)


@router.delete("/me")
def delete_account(user: AuthUser = Depends(current_user)):
    """Stops the autopay, deletes the user's files, then the auth user (all rows cascade; payment records stay without a user)."""
    try:
        billing.stop_for_good(user.id)  # first: a deleted account must never be charged again
    except RazorpayError:
        raise HTTPException(503, tr("We could not stop your monthly plan, so your account was not deleted. Please try again in a minute.",
                                    "हम आपका मासिक प्लान बंद नहीं कर पाए, इसलिए अकाउंट डिलीट नहीं हुआ। कृपया एक मिनट बाद फिर से कोशिश करें।"))
    for bucket in (UPLOADS_BUCKET, MEDIA_BUCKET):
        remove_folder(bucket, user.id)
    db().auth.admin.delete_user(user.id)
    return {"ok": True}
