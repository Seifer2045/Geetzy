"""Gift pipeline: ElevenLabs song → Shotstack preview → (after payment) HD.

Nothing here runs "in the background" on Vercel. Each step is started by an HTTP call:
- new gift row → Supabase trigger (pg_net) → POST /internal/gifts/{id}/run → run_gift()
- Shotstack finished → POST /webhooks/shotstack → on_render_done()
- every minute → Supabase pg_cron → POST /internal/sweep → sweep() (retries + safety net)
All functions are safe to call twice.
"""
import hashlib
import json
import logging
from datetime import datetime, timedelta, timezone

import httpx
from .config import get_settings
from .db import MEDIA_BUCKET, TEMPLATE_BUCKET, UPLOADS_BUCKET, db, one, public_url, signed_url, upload_bytes
from .placeholders import fill
from .providers import elevenlabs
from .services.song_prompt import gift_prompt
from .services.songs import get_or_make_song
from .studio import service as studio_service
from .studio.compose import compose_image
from .studio.layouts import get_layout
from .services.photo_prep import prepare_photos
from .services.render_body import movie_body, photo_frames
from .video.shotstack_template import is_shotstack
from .video.shotstack import DONE, FAILED, create_render, get_render, split_video_prompt
from .video.poster import poster_jpg
from .video.watermark import make_preview

log = logging.getLogger("geetzy.pipeline")

MAX_ATTEMPTS = 3
PROGRESS = {
    "queued": 0.05,
    "writing_lyrics": 0.2,
    "composing": 0.45,
    "rendering": 0.75,
    "preview_ready": 1.0,
    "paid": 1.0,
    "failed": 0.0,
}
# The cron only calls the sweep when public.sweep_due() (migration 20261222000000_cron_savings.sql) sees work, using
# these same limits. Change both together (tests/test_sweep_due.py checks them).
RETRY_AFTER = timedelta(seconds=60)
STUCK_AFTER = timedelta(minutes=6)  # longer than the 300 s function limit
POLL_RENDER_AFTER = timedelta(minutes=3)
RENDER_TIMEOUT = timedelta(minutes=20)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _ago(delta: timedelta) -> str:
    return (_now() - delta).isoformat()


def _older_than(ts: str, delta: timedelta) -> bool:
    return datetime.fromisoformat(ts) < _now() - delta


# The parts of a template that decide how the video LOOKS. They are copied onto the gift when it is created
# (gifts.design, see migration 20261125), so the HD video the user pays for matches the preview they saw,
# even if the admin edits or regenerates the template in between.
DESIGN_KEYS = ("movie_json", "song_json", "duration_sec", "color_from", "color_to", "render_config", "video_prompt", "updated_at")


def with_frozen_design(tpl: dict, gift: dict) -> dict:
    """The template as it was when this gift was created. Older gifts (no snapshot) use the live template."""
    design = gift.get("design")
    if not isinstance(design, dict):
        return tpl
    frozen = {k: design[k] for k in DESIGN_KEYS if k in design}
    # Gifts created before the switch to Shotstack (2026-11-27) froze a JSON2Video design, which Shotstack cannot read:
    # those use the live template's design instead (and the built-in design if that is not Shotstack either).
    if frozen.get("movie_json") and not is_shotstack(frozen["movie_json"]):
        frozen.pop("movie_json")
    return {**tpl, **frozen}


def _gift(gift_id: str) -> dict | None:
    return one(db().table("gifts").select("*").eq("id", gift_id).execute())


def _update_gift(gift_id: str, **fields) -> None:
    db().table("gifts").update(fields).eq("id", gift_id).execute()


def _set_status(gift_id: str, status: str, **fields) -> None:
    _update_gift(gift_id, status=status, progress=PROGRESS[status], **fields)
    if status in ("preview_ready", "failed"):
        from .services import notify  # inbox row + push ("video ready" / "couldn't make it"); never raises

        notify.gift_event(gift_id, status)


def _log_ai(
    user_id: str, gift_id: str | None, kind: str, model: str, cost: float, *,
    provider: str | None = None, ok: bool = True, latency_ms: int | None = None, error: str | None = None,
) -> None:
    db().table("ai_requests").insert({
        "user_id": user_id, "gift_id": gift_id, "kind": kind, "model": model, "est_cost_usd": cost,
        "provider": provider, "ok": ok, "latency_ms": latency_ms, "error": (error or None) and error[:300],
    }).execute()


# ───────────────────────────────────────────────────────────── step 1+2: song, then preview render
def run_gift(gift_id: str) -> str:
    g = _gift(gift_id)
    if not g or g["status"] != "queued" or g["deleted_at"]:
        return "skipped"
    if g["attempts"] >= MAX_ATTEMPTS:
        _set_status(gift_id, "failed", error=g["error"] or "Too many attempts")
        return "failed"

    # Claim it (only one runner wins, even if trigger and sweep fire together).
    claimed = one(
        db().table("gifts")
        .update({"status": "composing", "progress": PROGRESS["composing"], "attempts": g["attempts"] + 1})
        .eq("id", gift_id).eq("status", "queued").eq("attempts", g["attempts"])
        .execute()
    )
    if not claimed:
        return "skipped"

    try:
        _make_song_and_render(claimed)
        return "rendering"
    except Exception as e:  # noqa: BLE001 — any failure: retry later or give up
        log.exception("gift %s failed (attempt %s)", gift_id, claimed["attempts"])
        retry = claimed["attempts"] < MAX_ATTEMPTS
        _set_status(gift_id, "queued" if retry else "failed", error=str(e)[:500])
        return "retry" if retry else "failed"


def _make_song_and_render(g: dict) -> None:
    song = one(db().table("gift_songs").select("*").eq("gift_id", g["id"]).execute())
    tpl = one(db().table("templates").select("*").eq("id", g["template_id"]).execute())
    if not tpl:
        raise RuntimeError("Gift is missing its template")

    if tpl["output_type"] == "image":  # photo template: one picture, no song, no Shotstack
        if not (tpl.get("layout_id") and tpl.get("art_status") == "ready" and tpl.get("art_bg_path")):
            raise RuntimeError("This photo template is not ready (no art)")
        _compose_photo_template(g, tpl)
        return
    mode = tpl["song_mode"]
    if mode not in ("none", "fixed") and not song:
        raise RuntimeError("Gift is missing its song")
    # 'fixed': no song row = the template's shared song; a row = the user swapped in their own upload.
    song = None if mode == "none" else song

    if song and song["source"] == "ai" and not song["audio_path"]:  # a retry after a failed render reuses the song
        _set_status(g["id"], "composing")
        # Only when the user did not make the song on the phone (old app build): same personal prompt as the song screen.
        prompt = gift_prompt(tpl, g, song)
        path, _cached = get_or_make_song(
            prompt, seconds=tpl["duration_sec"], instrumental=bool(tpl.get("song_instrumental")),
            on_made=lambda ms, ok, err: _log_ai(g["user_id"], g["id"], "song", get_settings().elevenlabs_model,
                                                elevenlabs.EST_COST_SONG_USD if ok else 0.0, provider="elevenlabs",
                                                ok=ok, latency_ms=ms, error=err),
        )
        db().table("gift_songs").update({"audio_path": path, "model": get_settings().elevenlabs_model}).eq("gift_id", g["id"]).execute()
        song = {**song, "audio_path": path}

    _set_status(g["id"], "rendering", error=None)
    # Prepaid with credits: straight to the HD video. No watermarked preview = one Shotstack render instead of two.
    start_render(g, "hd" if g.get("charge_kind") else "preview", song=song, tpl=tpl)


def _finish_prepaid(g: dict, *, preview_path: str, hd_path: str) -> None:
    """A video paid with credits (or the free first one) is done: unlocked at once, and the user hears about it."""
    _set_status(g["id"], "paid", preview_path=preview_path, hd_path=hd_path, error=None)  # first: the video matters most
    db().table("payments").insert({"gift_id": g["id"], "user_id": g["user_id"], "provider": "credit", "amount_inr": 0,
                                   "status": "verified", "verified_at": _now().isoformat()}).execute()
    db().rpc("increment_made_count", {"p_template_id": g["template_id"]}).execute()
    from .services import notify

    notify.gift_event(g["id"], "preview_ready")


# ───────────────────────────────────────────────────────────── photo templates (styled still image)
def _compose_photo_template(g: dict, tpl: dict) -> None:
    """Template Studio photo template: the user's photos go into the layout's slots on the template art (Pillow only)."""
    layout = get_layout(tpl["layout_id"])
    if not layout:
        raise RuntimeError("Template layout not found")
    _set_status(g["id"], "composing")
    photos = db().table("gift_photos").select("storage_path").eq("gift_id", g["id"]).order("position").execute().data
    raw: list[bytes] = []
    for p in photos:
        url = signed_url(UPLOADS_BUCKET, p["storage_path"])
        if url:
            r = httpx.get(url, timeout=60)
            r.raise_for_status()
            raw.append(r.content)
    if not raw:
        raise RuntimeError("Photos not found in storage")
    bg = httpx.get(public_url(TEMPLATE_BUCKET, tpl["art_bg_path"]), timeout=60)
    bg.raise_for_status()
    full = compose_image(bg.content, layout.slots, raw, recipient=g["recipient_name"], sender=g["sender_name"], occasion=g["occasion"])

    base = f"{g['user_id']}/{g['id']}"
    full_path = upload_bytes(MEDIA_BUCKET, f"{base}/full.jpg", full, "image/jpeg")
    preview_path = upload_bytes(MEDIA_BUCKET, f"{base}/preview.jpg", make_preview(full), "image/jpeg")
    if g.get("charge_kind"):
        _finish_prepaid(g, preview_path=preview_path, hd_path=full_path)
        return
    # hd_url is only returned to the app once the gift is paid, so storing hd_path now is safe.
    _set_status(g["id"], "preview_ready", preview_path=preview_path, hd_path=full_path, error=None)
    db().rpc("increment_made_count", {"p_template_id": g["template_id"]}).execute()


# ───────────────────────────────────────────────────────────── rendering
def start_render(g: dict, kind: str, *, song: dict | None = None, tpl: dict | None = None) -> str:
    s = get_settings()
    tpl = tpl or one(db().table("templates").select("*").eq("id", g["template_id"]).execute())
    if not tpl:
        raise RuntimeError("Gift is missing its template")
    tpl = with_frozen_design(tpl, g)
    mode = tpl["song_mode"]
    silent = mode == "none"
    song = None if silent else (song or one(db().table("gift_songs").select("*").eq("gift_id", g["id"]).execute()))
    # 'fixed' without a song row = the template's shared song (same for every gift, no AI cost per gift).
    # With a row the user swapped in their own song, which then wins.
    shared = mode == "fixed" and not song
    if not silent and not shared and not song:
        raise RuntimeError("Gift is missing its song")
    if shared and not tpl.get("default_song_path"):
        raise RuntimeError("This template has no song yet")

    photos = db().table("gift_photos").select("storage_path").eq("gift_id", g["id"]).order("position").execute().data
    audio_url: str | None = None
    audio_ref, seek, lines, fade = "", 0.0, [], bool(song["fade"]) if song else False
    if shared:
        audio_ref, seek, fade = tpl["default_song_path"], float(tpl.get("default_song_start_sec") or 0), True
        audio_url = public_url(TEMPLATE_BUCKET, audio_ref)
    elif song and song["source"] == "ai":
        audio_ref = song["audio_path"]
        audio_url = signed_url(MEDIA_BUCKET, audio_ref)
        lines = [line for line in (song["lyrics"] or "").splitlines() if line.strip()]
    elif song:
        audio_ref, seek = song["upload_path"], float(song["trim_start_sec"] or 0)
        audio_url = signed_url(UPLOADS_BUCKET, audio_ref)
    if ((song or shared) and not audio_url) or not photos:
        raise RuntimeError("Song or photos not found in storage")

    # Template Studio video: photos go into the frame, the art overlay (transparent hole) sits on top.
    layout = get_layout(tpl["layout_id"]) if tpl.get("layout_id") else None
    studio_art = public_url(TEMPLATE_BUCKET, tpl.get("art_path")) if layout and tpl.get("art_status") == "ready" else None
    # Admin's video prompt → opening headline (line 1) and closing caption (line 2).
    headline, closing = split_video_prompt(fill(tpl.get("video_prompt") or "", name=g["recipient_name"], sender=g["sender_name"],
                                                fun_fact=g["fun_fact"], occasion=g["occasion"]))

    # Never pay Shotstack twice for the exact same request (retry, double webhook, sweep racing the trigger).
    birth = [g["birth_day"], g["birth_month"]] if g.get("birth_day") else []  # only date gifts (keeps older hashes stable)
    if g.get("birth_year"):
        birth.append(g["birth_year"])
    fingerprint = hashlib.sha256(json.dumps(
        [kind, [p["storage_path"] for p in photos], audio_ref, seek, tpl["updated_at"], headline, closing, g["recipient_name"], g["sender_name"],
         *birth],
        sort_keys=True).encode()).hexdigest()
    twin = one(db().table("render_jobs").select("id").eq("gift_id", g["id"]).eq("kind", kind).eq("input_hash", fingerprint)
               .in_("status", ["pending", "running"]).limit(1).execute())
    if twin:
        return twin["id"]

    # Cut every photo for the frame(s) it is shown in (face placed well). Reuses files from an earlier render of this gift.
    slot = layout.slots[0] if studio_art and layout else None
    frames = photo_frames(tpl, n_photos=len(photos), studio_art=bool(studio_art), slot=slot)
    prepared = prepare_photos(g["user_id"], g["id"], [p["storage_path"] for p in photos], frames)
    if not prepared.urls:
        raise RuntimeError("Photos not found in storage")

    job = one(db().table("render_jobs").insert({"gift_id": g["id"], "kind": kind, "input_hash": fingerprint}).execute())
    callback = f"{s.base_url}/webhooks/shotstack?secret={s.webhook_secret}&job={job['id']}"
    body = movie_body(
        tpl, kind=kind, occasion=g["occasion"], recipient=g["recipient_name"], sender=g["sender_name"], fun_fact=g["fun_fact"],
        photo_urls=prepared.urls, photo_variants=prepared.variants, audio_url=audio_url, audio_seek=seek, fade=fade, lyric_lines=lines, art_url=studio_art,
        background_url=public_url(TEMPLATE_BUCKET, tpl.get("art_bg_path")) if tpl.get("art_status") == "ready" else None,
        slot=slot, watermark=True, callback_url=callback, headline=headline, closing=closing,
        # The spoken name is timed to the shared song only; a user's own song or AI song gets no voice over it.
        song_json=tpl.get("song_json") if shared else None,
        birth_day=g.get("birth_day"), birth_month=g.get("birth_month"), birth_year=g.get("birth_year"),
    )
    try:
        project = create_render(body)
    except Exception as e:
        db().table("render_jobs").update({"status": "error", "error": str(e)[:500], "finished_at": _now().isoformat()}).eq("id", job["id"]).execute()
        raise
    db().table("render_jobs").update({"provider_project_id": project, "status": "running"}).eq("id", job["id"]).execute()
    return job["id"]


def poster_path(user_id: str, gift_id: str) -> str:
    return f"{user_id}/{gift_id}/poster.jpg"


def _save_poster(g: dict, video: bytes) -> None:
    """A frame of the gift's video for the app's Library card. Optional: the library falls back to the template picture."""
    jpg = poster_jpg(video)
    if not jpg:
        return
    try:
        upload_bytes(MEDIA_BUCKET, poster_path(g["user_id"], g["id"]), jpg, "image/jpeg")
    except Exception:  # noqa: BLE001
        log.exception("poster upload for gift %s failed", g["id"])


def on_render_done(job_id: str, *, success: bool, video_url: str | None, error: str | None) -> str:
    job = one(db().table("render_jobs").select("*").eq("id", job_id).execute())
    if not job or job["status"] in ("done", "error"):
        return "skipped"
    g = _gift(job["gift_id"])
    if not g:
        return "skipped"
    finished = {"finished_at": _now().isoformat()}

    if success and video_url:
        video = httpx.get(video_url, timeout=120, follow_redirects=True)
        video.raise_for_status()
        path = upload_bytes(MEDIA_BUCKET, f"{g['user_id']}/{g['id']}/{job['kind']}.mp4", video.content, "video/mp4")
        prepaid = job["kind"] == "hd" and g["status"] == "rendering"  # paid with credits: this HD is the first video
        if job["kind"] == "preview" or prepaid:
            _save_poster(g, video.content)
        db().table("render_jobs").update({"status": "done", **finished}).eq("id", job_id).execute()
        if prepaid:
            _finish_prepaid(g, preview_path=path, hd_path=path)
        elif job["kind"] == "hd":
            _update_gift(g["id"], hd_path=path)
        elif g["status"] == "rendering":
            _set_status(g["id"], "preview_ready", preview_path=path, error=None)
            db().rpc("increment_made_count", {"p_template_id": g["template_id"]}).execute()
        else:
            _update_gift(g["id"], preview_path=path)
        return "done"

    db().table("render_jobs").update({"status": "error", "error": (error or "Render failed")[:500], **finished}).eq("id", job_id).execute()
    if g["status"] == "rendering" and (job["kind"] == "preview" or g.get("charge_kind")):
        retry = g["attempts"] < MAX_ATTEMPTS
        _set_status(g["id"], "queued" if retry else "failed", error=error or "Render failed")
    # HD failures are retried by sweep()
    return "error"


# ───────────────────────────────────────────────────────────── payment → HD
def mark_paid(g: dict, *, provider: str, purchase_token: str | None, amount_inr: int | None = None) -> None:
    """provider "credit" = the admin granted free videos: nothing is charged (amount 0)."""
    db().table("payments").insert({
        "gift_id": g["id"], "user_id": g["user_id"], "provider": provider, "purchase_token": purchase_token,
        "amount_inr": g["price_inr"] if amount_inr is None else amount_inr,
        "status": "verified", "verified_at": _now().isoformat(),
    }).execute()
    _set_status(g["id"], "paid")
    if g.get("hd_path"):  # photo templates already have the full-size file
        return
    try:
        start_render({**g, "status": "paid"}, "hd")
    except Exception:  # noqa: BLE001 — sweep() retries the HD render
        log.exception("HD render for %s not started", g["id"])


# ───────────────────────────────────────────────────────────── safety net (every minute)
def sweep() -> dict[str, int]:
    done = {"requeued": 0, "dispatched": 0, "polled": 0, "hd_started": 0}

    # 1) gifts stuck mid-step (function died) → back to the queue
    stuck = db().table("gifts").select("id, attempts").in_("status", ["writing_lyrics", "composing"]) \
        .lt("updated_at", _ago(STUCK_AFTER)).is_("deleted_at", "null").limit(20).execute().data
    for g in stuck:
        status = "queued" if g["attempts"] < MAX_ATTEMPTS else "failed"
        _set_status(g["id"], status, error="Timed out, retrying" if status == "queued" else "Timed out")
        done["requeued"] += 1

    # 2) queued gifts nobody picked up (trigger missed, or waiting for a retry) → start them
    waiting = db().table("gifts").select("id").eq("status", "queued").lt("updated_at", _ago(RETRY_AFTER)) \
        .is_("deleted_at", "null").order("updated_at").limit(5).execute().data
    for g in waiting:
        db().rpc("call_backend", {"p_path": f"/internal/gifts/{g['id']}/run"}).execute()
        done["dispatched"] += 1

    # 3) renders whose callback never arrived → ask Shotstack
    running = db().table("render_jobs").select("*").in_("status", ["pending", "running"]) \
        .lt("created_at", _ago(POLL_RENDER_AFTER)).limit(10).execute().data
    for job in running:
        done["polled"] += 1
        if not job["provider_project_id"]:
            if _older_than(job["created_at"], RENDER_TIMEOUT):
                on_render_done(job["id"], success=False, video_url=None, error="Render never started")
            continue
        try:
            movie = get_render(job["provider_project_id"])
        except Exception:  # noqa: BLE001
            log.exception("status check failed for job %s", job["id"])
            continue
        if movie["status"] == DONE:
            on_render_done(job["id"], success=True, video_url=movie["url"], error=None)
        elif movie["status"] == FAILED or _older_than(job["created_at"], RENDER_TIMEOUT):
            on_render_done(job["id"], success=False, video_url=None, error=movie["error"] or "Render timed out")

    # 4) paid gifts without HD and no HD render in progress → (re)start HD, max 3 tries
    #    Oldest first, and gifts whose HD already failed 3 times are skipped without using up the 5 starts per run
    #    (before, 5 such gifts blocked every other paid gift).
    paid = db().table("gifts").select("*").eq("status", "paid").is_("hd_path", "null").order("updated_at").limit(25).execute().data
    for g in paid:
        if done["hd_started"] >= 5:
            break
        jobs = db().table("render_jobs").select("status").eq("gift_id", g["id"]).eq("kind", "hd").execute().data
        if any(j["status"] in ("pending", "running") for j in jobs) or sum(j["status"] == "error" for j in jobs) >= MAX_ATTEMPTS:
            continue
        try:
            start_render(g, "hd")
            done["hd_started"] += 1
        except Exception:  # noqa: BLE001
            log.exception("HD render for %s not started", g["id"])
    try:
        from .services import notify

        for k, v in notify.send_due().items():  # scheduled admin campaigns + big sends still going
            done[f"campaigns_{k}"] = v
    except Exception:  # noqa: BLE001
        log.exception("campaign sweep failed")
    try:
        for k, v in studio_service.sweep_templates().items():
            done[f"templates_{k}"] = v
    except Exception:  # noqa: BLE001 — never let template housekeeping break the gift safety net
        log.exception("template sweep failed")
    try:
        from .reverse import service as analyzer  # imported here: OpenCV analysis code is only needed by the sweep and the job

        for k, v in analyzer.sweep().items():
            done[f"analyses_{k}"] = v
    except Exception:  # noqa: BLE001
        log.exception("analyzer sweep failed")
    return done
