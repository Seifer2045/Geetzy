"""Seed the Birthday pack: 5 FREE, published, 15 s Birthday templates, each with its own shared AI song and a preview.

Run from D:\\Geetzy\\backend (uses backend/.env, the secret key):
    .venv\\Scripts\\python.exe -m scripts.seed_birthday_pack

The deployed backend does the real work, started by the DB triggers like an admin click:
  1. insert a draft (design = a starter from app/video/presets.py, layout 'free', price 0)
  2. song_status 'queued'  -> /internal/templates/{id}/song: ONE 15 s ElevenLabs instrumental, template becomes song_mode
     'fixed' with song_json (the name is spoken over the song by Shotstack text-to-speech)
  3. art_status 'queued' + auto_preview -> gradient thumbnail, then a real 15 s Shotstack preview with sample photos
  4. status 'published'
Safe to run again: a template that already exists (same name in Birthday) is picked up where it stopped, never duplicated.
Costs: one ElevenLabs song + one Shotstack preview per new template.
"""
from __future__ import annotations

import random
import sys
import time

from app.db import TEMPLATE_BUCKET, db, one
from app.video import presets, shotstack_template

DESIGNS = [
    ("pastel-balloon-party", "#FF9EC7", "#8FE3CF", ["pastel", "balloons", "cute"],
     "Bright, playful birthday pop with ukulele, glockenspiel, hand claps and a bouncy bass line, happy and sweet"),
    ("golden-cake-night", "#2A1608", "#F2C14E", ["gold", "cake", "elegant"],
     "Warm Bollywood-style celebration with sitar flourishes, soft strings, dholak groove and a glowing, festive build"),
    ("retro-polaroid-memories", "#F3E3C3", "#C0825A", ["retro", "polaroid", "memories"],
     "Nostalgic lo-fi birthday tune with warm Rhodes piano, vinyl crackle, gentle brushed drums and a tender, smiling mood"),
    ("confetti-pop", "#7C5CFF", "#FFD84D", ["party", "confetti", "fun"],
     "High-energy party EDM pop with punchy kicks, synth stabs, claps and a big celebratory drop, made for dancing"),
    ("starry-royal-wish", "#0B1640", "#C9D6FF", ["stars", "royal", "dreamy"],
     "Dreamy cinematic birthday theme with twinkling celesta, soaring strings, soft choir pads and a grand, magical finish"),
]
SONG_TIMEOUT = 240
PREVIEW_TIMEOUT = 420
POLL = 6


def _tpl(tid: str) -> dict:
    return one(db().table("templates").select("*").eq("id", tid).execute()) or {}


def _set(tid: str, **fields) -> None:
    db().table("templates").update(fields).eq("id", tid).execute()


def _wait(tid: str, column: str, timeout: int) -> dict:
    """Poll until `column` is ready (or error / timeout)."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        t = _tpl(tid)
        if t.get(column) in ("ready", "error"):
            return t
        time.sleep(POLL)
    raise TimeoutError(f"{tid}: {column} still '{_tpl(tid).get(column)}' after {timeout} s")


def _new_id() -> str:
    while True:
        tid = f"TPL-BI-{random.randint(1000, 9999)}"
        if not _tpl(tid):
            return tid


def seed_one(preset_id: str, color_from: str, color_to: str, tags: list[str], song_prompt: str, *, category_id: str,
             sort_order: int) -> dict:
    p = presets.get(preset_id)
    assert p, preset_id
    errors = shotstack_template.validate(p["movie"], photos_min=3, photos_max=5)
    if errors:
        raise SystemExit(f"{p['name']}: the design is not valid: {errors}")

    found = one(db().table("templates").select("id").eq("category_id", category_id).eq("name", p["name"]).execute())
    if found:
        tid = found["id"]
        print(f"· {p['name']}: already there ({tid}), continuing")
        if _tpl(tid).get("movie_json") != p["movie"]:  # the design changed: save it and make the preview again
            print("  design: updated, the preview will be made again")
            _set(tid, movie_json=p["movie"], status="draft", preview_status="none", preview_error=None)
    else:
        tid = _new_id()
        db().table("templates").insert({
            "id": tid, "name": p["name"], "category_id": category_id, "description": p["description"], "tags": tags,
            "style": p["style"], "color_from": color_from, "color_to": color_to,
            "price_tier_id": "tier_29", "custom_price_inr": 0,                       # free
            "duration_sec": 15, "photos_min": 3, "photos_max": 5, "orientation": "vertical",
            "layout_id": "free", "video_prompt": "", "song_prompt": song_prompt, "song_instrumental": True, "song_mode": "none",
            "movie_json": p["movie"], "movie_source": "manual", "movie_status": "ready",
            "status": "draft", "is_active": True, "sort_order": sort_order,
        }).execute()
        print(f"+ {p['name']}: created {tid}")

    t = _tpl(tid)
    if t["song_status"] != "ready" or not t.get("default_song_path"):
        print("  song: making the 15 s shared song (ElevenLabs)…")
        _set(tid, song_status="queued", song_error=None)
        t = _wait(tid, "song_status", SONG_TIMEOUT)
        if t["song_status"] != "ready":
            raise SystemExit(f"{p['name']}: song failed: {t.get('song_error')}")
    print(f"  song: ready ({t['default_song_path']})")

    if t["preview_status"] != "ready" or t["art_status"] != "ready":
        print("  preview: making the thumbnail and the 15 s sample video (Shotstack)…")
        _set(tid, auto_preview=True, art_status="queued", art_error=None)
        t = _wait(tid, "art_status", 90)
        if t["art_status"] != "ready":
            raise SystemExit(f"{p['name']}: art failed: {t.get('art_error')}")
        if t["preview_status"] not in ("queued", "running", "ready"):
            _set(tid, preview_status="queued", preview_error=None)
        t = _wait(tid, "preview_status", PREVIEW_TIMEOUT)
        if t["preview_status"] != "ready":
            raise SystemExit(f"{p['name']}: preview failed: {t.get('preview_error')}")
    print(f"  preview: ready ({t.get('preview_url')})")

    _set(tid, status="published")
    t = _tpl(tid)
    print(f"  published: {t['status'] == 'published'}")
    return t


def main() -> None:
    cat = one(db().table("categories").select("id").eq("slug", "birthday").execute())
    if not cat:
        raise SystemExit("No 'birthday' category.")
    last = one(db().table("templates").select("sort_order").order("sort_order", desc=True).limit(1).execute())
    order = int((last or {}).get("sort_order") or 0)
    only = set(sys.argv[1:])
    done = []
    for i, (pid, cf, ct, tags, prompt) in enumerate(DESIGNS, 1):
        if only and pid not in only:
            continue
        done.append(seed_one(pid, cf, ct, tags, prompt, category_id=cat["id"], sort_order=order + 10 * i))
    print("\nid            name                      song  preview  status")
    for t in done:
        print(f"{t['id']:<13} {t['name']:<25} {'yes' if t.get('default_song_path') else 'no ':<5} "
              f"{'yes' if t.get('preview_url') else 'no ':<8} {t['status']}")
    print(f"\nSongs live in the public bucket '{TEMPLATE_BUCKET}'.")


if __name__ == "__main__":
    main()
