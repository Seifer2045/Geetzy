"""Notifications: the inbox + push for gift events, and sending admin campaigns.

- gift_event(): "Your video is ready" / "We couldn't make your video". One inbox row per gift + event (dedupe_key), so a
  retried pipeline step never notifies twice; the push goes only when that row is new. Best-effort: never raises.
- send_campaign(): an admin message. Writes the inbox rows once (campaign_fanout), then pushes page by page within a time
  budget, saving `cursor` so the next call (the every-minute sweep) continues. A lease keeps it to one sender at a time.
- send_due(): sweep hook: starts scheduled campaigns that are due and continues unfinished ones.
- send_test(): the admin's "Send test to me".
Pop-ups need no sending: the app asks GET /popups. A pop-up with "also send as push" goes out like a push campaign.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone

from ..db import TEMPLATE_BUCKET, db, one, public_url
from ..i18n import clean as clean_lang
from ..providers import fcm

log = logging.getLogger("geetzy.notify")

PAGE = 500
DIRECT_BUDGET_SEC = 240   # the admin's "send now" call (Vercel limit 300 s)
SWEEP_BUDGET_SEC = 40     # inside the every-minute sweep
LEASE_EXTRA_SEC = 60


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(t: datetime) -> str:
    """UTC with Z: safe inside a PostgREST filter string (no '+')."""
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _due(c: dict) -> bool:
    at = c.get("schedule_at")
    if not at:
        return True
    when = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    return when <= _now()


def image_url(path: str | None) -> str | None:
    return public_url(TEMPLATE_BUCKET, path) if path else None


def _disable(device_ids: list[str]) -> None:
    if device_ids:
        db().table("devices").update({"disabled_at": _iso(_now())}).in_("id", device_ids).execute()


def push_user(user_id: str, push: fcm.Push, *, respect_setting: bool = True) -> dict:
    """Pushes to every active phone of one user. Returns {"devices", "sent", "errors"}."""
    if respect_setting:
        prof = one(db().table("profiles").select("push_enabled").eq("id", user_id).execute())
        if prof is not None and prof.get("push_enabled") is False:
            return {"devices": 0, "sent": 0, "errors": []}
    devices = db().table("devices").select("id, fcm_token").eq("user_id", user_id).is_("disabled_at", "null").execute().data or []
    if not devices:
        return {"devices": 0, "sent": 0, "errors": []}
    results = fcm.send_many([d["fcm_token"] for d in devices], push)
    _disable([d["id"] for d in devices if results[d["fcm_token"]].token_dead])
    errors = [r.error for r in results.values() if not r.ok and r.error]
    return {"devices": len(devices), "sent": sum(r.ok for r in results.values()), "errors": errors[:5]}


# ───────────────────────────────────────────────────────────── gift events
def _gift_words(g: dict, kind: str, lang: str = "en") -> tuple[str, str]:
    """Title + body of the "ready" / "failed" push and inbox item, in the user's app language (profiles.app_language)."""
    name = (g.get("recipient_name") or "").strip()
    photo = (g.get("templates") or {}).get("output_type") == "image"
    if clean_lang(lang) == "hi":
        thing = "फ़ोटो" if photo else "गाना वीडियो"
        failed_body = "कुछ गड़बड़ हो गई। आपसे कोई पैसा नहीं लिया गया। फिर से कोशिश करने के लिए टैप करें।"
        if kind == "video_ready":
            if g.get("for_self"):
                return f"आपका {thing} तैयार है", "देखने और HD में सेव करने के लिए टैप करें।"
            return f"{name} का {thing} तैयार है", f"अभी देखें और {name} को भेजें।"
        if g.get("for_self"):
            return f"आपका {thing} नहीं बन पाया", failed_body
        return f"{name} का {thing} नहीं बन पाया", failed_body
    thing = "photo" if photo else "song video"
    if kind == "video_ready":
        if g.get("for_self"):
            return f"Your {thing} is ready", "Tap to watch it and save it in HD."
        return f"{name}'s {thing} is ready", f"Watch it now and send it to {name}."
    if g.get("for_self"):
        return f"We couldn't make your {thing}", "Something went wrong. You were not charged. Tap to try again."
    return f"We couldn't make {name}'s {thing}", "Something went wrong. You were not charged. Tap to try again."


def _user_language(user_id: str) -> str:
    """The user's app language; 'en' when unknown (or before the app_language migration)."""
    try:
        row = one(db().table("profiles").select("app_language").eq("id", user_id).execute())
        return clean_lang((row or {}).get("app_language"))
    except Exception:  # noqa: BLE001 — never lose the notification over the language
        return "en"


def gift_event(gift_id: str, status: str) -> str:
    """Called when a gift becomes preview_ready or failed. Returns what happened (for logs/tests)."""
    kind = {"preview_ready": "video_ready", "failed": "video_failed"}.get(status)
    if not kind:
        return "ignored"
    try:
        g = one(db().table("gifts").select("id, user_id, recipient_name, for_self, templates(output_type)").eq("id", gift_id).execute())
        if not g:
            return "no_gift"
        title, body = _gift_words(g, kind, _user_language(g["user_id"]))
        route = f"/create/preview?giftId={gift_id}" if kind == "video_ready" else "/library"
        inserted = db().table("notifications").upsert({
            "user_id": g["user_id"], "gift_id": gift_id, "kind": kind, "title": title, "body": body,
            "route": route, "dedupe_key": f"gift:{gift_id}:{kind}",
        }, on_conflict="dedupe_key", ignore_duplicates=True).execute().data
        if not inserted:
            return "duplicate"
        if not fcm.configured():
            return "inbox_only"
        res = push_user(g["user_id"], fcm.Push(title=title, body=body, data={"route": route, "kind": kind, "giftId": gift_id}))
        return "pushed" if res["sent"] else "inbox_only"
    except Exception:  # noqa: BLE001 — a notification must never break the video pipeline
        log.exception("notification for gift %s (%s) failed", gift_id, kind)
        return "error"


# ───────────────────────────────────────────────────────────── campaigns
def campaign_push(c: dict) -> fcm.Push:
    route = c.get("cta_route") or ("/" if c["kind"] == "popup" else "/notifications")
    return fcm.Push(title=c["title"], body=c.get("body") or "", image_url=image_url(c.get("image_path")),
                    data={"route": route, "kind": "admin", "campaignId": c["id"]})


def _claim(cid: str, budget_sec: int) -> dict | None:
    """Takes the campaign for this sender (status → sending, lease). None = not due / done / another sender has it."""
    c = one(db().table("campaigns").select("status, schedule_at").eq("id", cid).execute())
    if not c or c["status"] not in ("scheduled", "sending") or not _due(c):
        return None
    now = _now()
    lease = _iso(now + timedelta(seconds=budget_sec + LEASE_EXTRA_SEC))
    return one(
        db().table("campaigns").update({"status": "sending", "lease_until": lease})
        .eq("id", cid).in_("status", ["scheduled", "sending"])
        .or_(f"lease_until.is.null,lease_until.lt.{_iso(now)}")
        .execute()
    )


def _finish(cid: str, **fields) -> None:
    db().table("campaigns").update({"status": "sent", "sent_at": _iso(_now()), "lease_until": None, **fields}) \
        .eq("id", cid).execute()


def send_campaign(cid: str, budget_sec: int = DIRECT_BUDGET_SEC) -> str:
    """Returns "sent" | "continue" (time ran out, the sweep goes on) | "skipped" | "failed"."""
    c = _claim(cid, budget_sec)
    if not c:
        return "skipped"
    started = time.monotonic()
    try:
        pushes = c["kind"] == "push" or c.get("also_push")
        if not pushes:  # a pop-up only: the app pulls it from GET /popups from now on
            _finish(cid)
            return "sent"
        if not c.get("inbox_done"):
            db().rpc("campaign_fanout", {"p_campaign": cid}).execute()
        if not fcm.configured():
            _finish(cid, error="Push is not set up (FIREBASE_SERVICE_ACCOUNT). Saved in the in-app inbox only.")
            return "sent"
        push = campaign_push(c)
        cursor, sent, failed = c.get("cursor"), int(c.get("sent") or 0), int(c.get("failed") or 0)
        while True:
            page = db().rpc("campaign_audience", {"p_campaign": cid, "p_after": cursor, "p_limit": PAGE}).execute().data or []
            if not page:
                _finish(cid, cursor=cursor, sent=sent, failed=failed)
                return "sent"
            results = fcm.send_many([d["fcm_token"] for d in page], push)
            _disable([d["device_id"] for d in page if results[d["fcm_token"]].token_dead])
            sent += sum(r.ok for r in results.values())
            failed += sum(not r.ok for r in results.values())
            cursor = page[-1]["device_id"]
            lease = _iso(_now() + timedelta(seconds=budget_sec + LEASE_EXTRA_SEC))
            db().table("campaigns").update({"cursor": cursor, "sent": sent, "failed": failed, "lease_until": lease}).eq("id", cid).execute()
            if len(page) < PAGE:
                _finish(cid, cursor=cursor, sent=sent, failed=failed)
                return "sent"
            if time.monotonic() - started > budget_sec:
                db().table("campaigns").update({"lease_until": None}).eq("id", cid).execute()
                return "continue"
    except fcm.FcmError as e:  # a bad key: retrying every minute would not help
        log.error("campaign %s: %s", cid, e)
        db().table("campaigns").update({"status": "failed", "error": str(e)[:300], "lease_until": None}).eq("id", cid).execute()
        return "failed"
    except Exception as e:  # noqa: BLE001 — leave it "sending": the sweep tries again after the lease
        log.exception("campaign %s send stopped", cid)
        db().table("campaigns").update({"error": str(e)[:300], "lease_until": None}).eq("id", cid).execute()
        return "continue"


def send_due(budget_sec: int = SWEEP_BUDGET_SEC) -> dict[str, int]:
    """Sweep: due scheduled campaigns + unfinished ones (oldest first), within the time budget."""
    rows = db().table("campaigns").select("id").in_("status", ["scheduled", "sending"]) \
        .or_(f"schedule_at.is.null,schedule_at.lte.{_iso(_now())}").order("created_at").limit(5).execute().data or []
    out = {"started": 0, "finished": 0}
    started = time.monotonic()
    for r in rows:
        left = int(budget_sec - (time.monotonic() - started))
        if left <= 5:
            break
        res = send_campaign(r["id"], budget_sec=left)
        if res != "skipped":
            out["started"] += 1
        if res == "sent":
            out["finished"] += 1
    return out


def send_test(cid: str, user_id: str) -> dict:
    """The campaign's push, to one person's phones (the admin's own), now, ignoring audience and the push switch."""
    c = one(db().table("campaigns").select("*").eq("id", cid).execute())
    if not c:
        return {"devices": 0, "sent": 0, "errors": ["Campaign not found"]}
    if not fcm.configured():
        return {"devices": 0, "sent": 0, "errors": ["Push is not set up yet (FIREBASE_SERVICE_ACCOUNT). See docs/PUSH_SETUP.md"]}
    return push_user(user_id, campaign_push(c), respect_setting=False)
