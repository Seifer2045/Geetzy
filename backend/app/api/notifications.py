"""Signed-in user: phones (push tokens), the Notifications inbox, admin pop-ups (scratch card / update / notice), rewards."""
import re
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from postgrest.exceptions import APIError

from ..auth import AuthUser, current_user
from ..config import get_settings
from ..db import db, one
from ..i18n import tr
from ..schemas import (ArchiveInput, DeviceInput, MarkReadInput, NotificationIdsInput, NotificationItem, NotificationsPage,
                       Popup, Reward, Rewards, ScratchInfo, ScratchResult)
from ..services import rewards
from ..services.notify import image_url

router = APIRouter()

LIVE_POPUPS = 20


def version_num(v: str | None) -> int | None:
    """"1.3.2" → 10302 (same rule as public.version_num in SQL)."""
    if not v or not re.fullmatch(r"\d{1,3}(\.\d{1,2}){0,2}", v.strip()):
        return None
    parts = [int(p) for p in v.strip().split(".")] + [0, 0]
    return parts[0] * 10000 + parts[1] * 100 + parts[2]


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


# ───────────────────────────────────────────────────────────── phones
@router.post("/devices")
def register_device(body: DeviceInput, user: AuthUser = Depends(current_user)):
    """Called after sign-in and whenever FCM gives the phone a new token. A token moves to whoever signed in last."""
    db().table("devices").upsert({
        "user_id": user.id, "fcm_token": body.token, "platform": body.platform,
        "app_version": body.app_version, "version_num": version_num(body.app_version),
        "last_seen_at": _now_iso(), "disabled_at": None,
    }, on_conflict="fcm_token").execute()
    return {"ok": True}


@router.delete("/devices/{token}")
def unregister_device(token: str, user: AuthUser = Depends(current_user)):
    """Sign-out: this phone stops getting this user's pushes."""
    db().table("devices").delete().eq("fcm_token", token).eq("user_id", user.id).execute()
    return {"ok": True}


# ───────────────────────────────────────────────────────────── inbox
# Two lists on the Notifications screen: Inbox and Archived. Delete and archive are soft (see the 20261219 migration):
# deleted rows are never shown again, "Undo" clears deleted_at.
def _mine(user: AuthUser):
    return db().table("notifications").select("id", count="exact").eq("user_id", user.id).is_("deleted_at", "null")


@router.get("/notifications", response_model=NotificationsPage, response_model_by_alias=True)
def list_notifications(before: Optional[str] = None, limit: int = Query(default=30, ge=1, le=100),
                       box: Literal["inbox", "archived"] = "inbox", user: AuthUser = Depends(current_user)):
    q = db().table("notifications").select("*").eq("user_id", user.id).is_("deleted_at", "null")
    q = q.is_("archived_at", "null") if box == "inbox" else q.not_.is_("archived_at", "null")
    q = q.order("created_at", desc=True).limit(limit)
    if before:
        q = q.lt("created_at", before)
    rows = q.execute().data or []
    unread = _mine(user).is_("archived_at", "null").is_("read_at", "null").limit(1).execute().count or 0
    archived = _mine(user).not_.is_("archived_at", "null").limit(1).execute().count or 0
    items = [NotificationItem(
        id=r["id"], kind=r["kind"], title=r["title"], body=r.get("body") or "", image_url=image_url(r.get("image_path")),
        route=r.get("route"), gift_id=r.get("gift_id"), read=r.get("read_at") is not None,
        archived=r.get("archived_at") is not None, created_at=r["created_at"],
    ) for r in rows]
    return NotificationsPage(items=items, unread_count=unread, archived_count=archived)


@router.post("/notifications/read")
def mark_read(body: MarkReadInput, user: AuthUser = Depends(current_user)):
    q = db().table("notifications").update({"read_at": _now_iso()}).eq("user_id", user.id).is_("read_at", "null")         .is_("deleted_at", "null")
    if body.all:
        q.is_("archived_at", "null").execute()  # "Mark all read" is an Inbox button
    elif body.ids:
        q.in_("id", body.ids).execute()
    return {"ok": True}


@router.post("/notifications/archive")
def archive(body: ArchiveInput, user: AuthUser = Depends(current_user)):
    """Archive (also marks read), or move back to the inbox with archived=false."""
    now = _now_iso()
    patch = {"archived_at": now} if body.archived else {"archived_at": None}
    db().table("notifications").update(patch).eq("user_id", user.id).in_("id", body.ids).execute()
    if body.archived:
        db().table("notifications").update({"read_at": now}).eq("user_id", user.id).in_("id", body.ids)             .is_("read_at", "null").execute()
    return {"ok": True}


@router.post("/notifications/delete")
def delete(body: NotificationIdsInput, user: AuthUser = Depends(current_user)):
    db().table("notifications").update({"deleted_at": _now_iso()}).eq("user_id", user.id).in_("id", body.ids).execute()
    return {"ok": True}


@router.post("/notifications/restore")
def restore(body: NotificationIdsInput, user: AuthUser = Depends(current_user)):
    """The "Undo" in the toast after a delete."""
    db().table("notifications").update({"deleted_at": None}).eq("user_id", user.id).in_("id", body.ids).execute()
    return {"ok": True}


# ───────────────────────────────────────────────────────────── pop-ups
def _prize_hint(reward: dict) -> str:
    if reward.get("kind") == "credit":
        n = int(reward.get("credits") or 1)
        return tr("A free HD video", "एक फ़्री HD वीडियो") if n == 1 else tr(f"{n} free HD videos", f"{n} फ़्री HD वीडियो")
    if reward.get("percent_off"):
        pct = int(reward["percent_off"])
        return tr("A free video", "एक फ़्री वीडियो") if pct >= 100 \
            else tr(f"{pct}% off your next video", f"अगले वीडियो पर {pct}% की छूट")
    return tr(f"₹{reward.get('amount_off')} off your next video", f"अगले वीडियो पर ₹{reward.get('amount_off')} की छूट")


def _reward(r: dict | None) -> Reward | None:
    return Reward.model_validate(r) if r else None


def _for_user(c: dict, user_id: str, app_v: int | None) -> bool:
    aud = c.get("audience") or {}
    lo, hi = version_num(aud.get("min_version")), version_num(aud.get("max_version"))
    if (lo or hi) and app_v is None:
        return False
    if lo and app_v < lo or hi and app_v > hi:
        return False
    kind = aud.get("type", "all")
    if kind == "all":
        return True
    if kind == "user":
        return aud.get("user_id") == user_id
    return bool(db().rpc("user_in_audience", {"p_audience": aud, "p_user": user_id}).execute().data)


@router.get("/popups", response_model=list[Popup], response_model_by_alias=True)
def list_popups(app_version: Optional[str] = Query(default=None, alias="appVersion"), user: AuthUser = Depends(current_user)):
    """Pop-ups this user should see now, in order (a force update first). Each shows once, until closed."""
    prof = one(db().table("profiles").select("blocked_at").eq("id", user.id).execute())
    if prof and prof.get("blocked_at"):
        return []
    now = _now_iso()
    live = db().table("campaigns").select("*").eq("kind", "popup").in_("status", ["sending", "sent"]) \
        .or_(f"ends_at.is.null,ends_at.gt.{now}").order("created_at").limit(LIVE_POPUPS).execute().data or []
    if not live:
        return []
    states = {s["campaign_id"]: s for s in db().table("popup_states").select("*").eq("user_id", user.id)
              .in_("campaign_id", [c["id"] for c in live]).execute().data or []}
    app_v = version_num(app_version)
    store = get_settings().play_store_url
    out: list[Popup] = []
    for c in live:
        st = states.get(c["id"]) or {}
        force = False
        if c["popup_type"] == "update":
            cfg = c.get("update_cfg") or {}
            need = version_num(cfg.get("min_version"))
            if need and app_v is not None and app_v >= need:
                continue  # already on that version
            force = bool(cfg.get("force")) and need is not None and app_v is not None
        if st.get("closed_at") and not force:
            continue
        if not _for_user(c, user.id, app_v):
            continue
        scratch = None
        if c["popup_type"] == "scratch":
            state = "new" if not st.get("claimed_at") else ("won" if st.get("won") else "lost")
            scratch = ScratchInfo(state=state, reward=_reward(st.get("reward")), prize_hint=_prize_hint(c.get("reward") or {}))
        cfg = c.get("update_cfg") or {}
        out.append(Popup(
            id=c["id"], type=c["popup_type"], title=c["title"], body=c.get("body") or "", image_url=image_url(c.get("image_path")),
            cta_label=c.get("cta_label"), cta_route=c.get("cta_route"), ends_at=c.get("ends_at"), force=force,
            store_url=(cfg.get("store_url") or store) if c["popup_type"] == "update" else None,
            min_version=cfg.get("min_version") if c["popup_type"] == "update" else None, scratch=scratch,
        ))
    out.sort(key=lambda p: not p.force)  # stable: a force update first, the rest oldest first
    return out


def _live_popup(pid: str) -> dict:
    c = one(db().table("campaigns").select("id, kind, status").eq("id", pid).execute())
    if not c or c["kind"] != "popup":
        raise HTTPException(404, tr("Pop-up not found", "पॉप-अप नहीं मिला"))
    return c


@router.post("/popups/{pid}/seen")
def popup_seen(pid: str, user: AuthUser = Depends(current_user)):
    _live_popup(pid)
    db().table("popup_states").upsert({"campaign_id": pid, "user_id": user.id, "seen_at": _now_iso()},
                                      on_conflict="campaign_id,user_id", ignore_duplicates=True).execute()
    return {"ok": True}


@router.post("/popups/{pid}/close")
def popup_close(pid: str, user: AuthUser = Depends(current_user)):
    _live_popup(pid)
    db().table("popup_states").upsert({"campaign_id": pid, "user_id": user.id, "closed_at": _now_iso()},
                                      on_conflict="campaign_id,user_id").execute()
    return {"ok": True}


@router.post("/popups/{pid}/scratch", response_model=ScratchResult, response_model_by_alias=True)
def popup_scratch(pid: str, user: AuthUser = Depends(current_user)):
    """The server decides (admin's win chance) and gives the prize. Scratching again returns the same result."""
    _live_popup(pid)
    try:
        res = db().rpc("claim_scratch", {"p_campaign": pid, "p_user": user.id}).execute().data
    except APIError as e:
        msg = str(e.message or e)
        if "scratch_card_ended" in msg:
            raise HTTPException(410, tr("This scratch card has ended.", "यह स्क्रैच कार्ड ख़त्म हो चुका है।"))
        if "not_for_this_user" in msg or "not_a_scratch_card" in msg:
            raise HTTPException(404, tr("Scratch card not found", "स्क्रैच कार्ड नहीं मिला"))
        raise
    return ScratchResult(won=bool(res.get("won")), reward=_reward(res.get("reward")))


# ───────────────────────────────────────────────────────────── rewards
@router.get("/rewards", response_model=Rewards, response_model_by_alias=True)
def my_rewards(user: AuthUser = Depends(current_user)):
    prof = one(db().table("profiles").select("free_credits, unlimited_until").eq("id", user.id).execute()) or {}
    until = prof.get("unlimited_until")
    if until and datetime.fromisoformat(str(until).replace("Z", "+00:00")) <= datetime.now(timezone.utc):
        until = None
    return Rewards(free_videos=int(prof.get("free_credits") or 0), unlimited_until=until,
                   vouchers=[rewards.to_voucher(v) for v in rewards.open_vouchers(user.id)])
