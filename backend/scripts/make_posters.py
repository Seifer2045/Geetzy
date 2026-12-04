"""Backfill poster frames (card pictures) for previews made before posters existed (2026-11-29).

Run from D:\\Geetzy\\backend (uses backend/.env, the secret key):
    .venv\\Scripts\\python.exe -m scripts.make_posters            # templates + gifts
    .venv\\Scripts\\python.exe -m scripts.make_posters templates  # only templates

  templates: a frame of the preview MP4 -> template-media/templates/{id}/poster_{ts}.jpg, set as thumb_path
             (skipped when thumb_path is already a poster)
  gifts:     a frame of the preview MP4 -> gift-media/{user}/{gift}/poster.jpg (skipped when it exists)
New previews get their poster automatically (studio/service.py, pipeline.py). Safe to run again. No API costs.
"""
from __future__ import annotations

import sys
import time

import httpx

from app.db import MEDIA_BUCKET, TEMPLATE_BUCKET, db, public_url, signed_url, signed_urls, upload_bytes
from app.pipeline import poster_path
from app.video.poster import poster_jpg


def _get(url: str) -> bytes:
    r = httpx.get(url, timeout=120, follow_redirects=True)
    r.raise_for_status()
    return r.content


def templates() -> None:
    rows = db().table("templates").select("id, name, preview_video_path, thumb_path").execute().data
    for t in rows:
        path = t.get("preview_video_path") or ""
        if not path.endswith(".mp4") or "/poster_" in (t.get("thumb_path") or ""):
            continue
        jpg = poster_jpg(_get(public_url(TEMPLATE_BUCKET, path)))
        if not jpg:
            print(f"  ! {t['id']} {t['name']}: could not read the preview")
            continue
        thumb = upload_bytes(TEMPLATE_BUCKET, f"templates/{t['id']}/poster_{int(time.time())}.jpg", jpg, "image/jpeg")
        db().table("templates").update({"thumb_path": thumb}).eq("id", t["id"]).execute()
        print(f"  ok {t['id']} {t['name']}")


def gifts() -> None:
    rows = db().table("gifts").select("id, user_id, preview_path").like("preview_path", "%.mp4").is_("deleted_at", "null").execute().data
    have = signed_urls(MEDIA_BUCKET, [poster_path(g["user_id"], g["id"]) for g in rows])
    for g in rows:
        target = poster_path(g["user_id"], g["id"])
        if target in have:
            continue
        url = signed_url(MEDIA_BUCKET, g["preview_path"])
        jpg = poster_jpg(_get(url)) if url else None
        if not jpg:
            print(f"  ! gift {g['id']}: could not read the preview")
            continue
        upload_bytes(MEDIA_BUCKET, target, jpg, "image/jpeg")
        print(f"  ok gift {g['id']}")


if __name__ == "__main__":
    which = set(sys.argv[1:]) or {"templates", "gifts"}
    if "templates" in which:
        print("templates:")
        templates()
    if "gifts" in which:
        print("gifts:")
        gifts()
