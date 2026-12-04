"""Stand-in photos for a template's PREVIEW: real photos from Unsplash, saved on the template so every later preview reuses them.

templates.sample_query  admin's own search words ('' = picked from the category + style)
templates.sample_photos {"query": "...", "photos": [{id, raw_url, author, author_url, photo_url, download_location}, ...]}

If the key is missing or Unsplash fails, `ensure_photos` returns [] and the preview uses the drawn silhouettes (samples.py):
a preview never fails because of Unsplash. User gifts never use these photos.
"""
import logging

from ..config import get_settings
from ..db import db
from ..providers import unsplash

log = logging.getLogger("geetzy.samples")

OCCASION_WORDS = {
    "birthday": "birthday party celebration friends",
    "anniversary": "happy couple portrait",
    "apology": "happy young couple smiling",  # the "Couple" category (slug kept)
    "festival": "indian festival family celebration",
}
STYLE_WORDS = {"bollywood": "indian", "retro": "vintage", "genz": "young friends"}
MAX_QUERY = 80


def query_for(tpl: dict, category_name: str = "") -> str:
    """The admin's own words win; else the occasion / category plus a word for the style."""
    own = " ".join((tpl.get("sample_query") or "").split())[:MAX_QUERY]
    if own:
        return own
    base = OCCASION_WORDS.get(tpl.get("occasion") or "") or f"{category_name or 'celebration'} people"
    style = STYLE_WORDS.get(tpl.get("style") or "", "")
    return " ".join(f"{style} {base}".split())[:MAX_QUERY]


def saved(tpl: dict) -> dict:
    s = tpl.get("sample_photos")
    return s if isinstance(s, dict) and isinstance(s.get("photos"), list) else {"query": "", "photos": []}


def ensure_photos(tpl: dict, n: int, category_name: str = "") -> list[dict]:
    """n stand-in photos for this template (saved ones when they fit), or [] to fall back to the silhouettes."""
    n = max(1, n)
    query = query_for(tpl, category_name)
    have = saved(tpl)
    if have["query"] == query and len(have["photos"]) >= n:
        return have["photos"][:n]
    if not get_settings().unsplash_access_key:
        return []
    try:
        found = unsplash.search_portraits(query, n + 2)  # a few spare, in case the admin asks for more photos later
    except unsplash.UnsplashError as e:
        log.warning("Unsplash for %s: %s", tpl.get("id"), e)
        return []
    photos = [p.to_dict() for p in found]
    old_ids = {p.get("id") for p in have["photos"]} if have["query"] == query else set()
    for p in photos[:n]:
        if p["id"] not in old_ids:
            unsplash.track_download(p["download_location"])
    try:  # saved so the next preview reuses them; never fatal (e.g. before migration 20261208 is applied)
        db().table("templates").update({"sample_photos": {"query": query, "photos": photos}}).eq("id", tpl["id"]).execute()
    except Exception:  # noqa: BLE001
        log.exception("could not save the sample photos of %s", tpl.get("id"))
    if len(photos) < n:  # fewer results than slots: repeat them (the renderer would reuse photos anyway)
        photos = [photos[i % len(photos)] for i in range(n)]
    return photos[:n]
