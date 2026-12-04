"""Unsplash: real-looking stand-in photos for TEMPLATE PREVIEWS only (never in a gift: there the user's photos are used).

API: https://unsplash.com/documentation — `GET /search/photos` with `Authorization: Client-ID <access key>`.
Only the Access Key is needed; the secret key is for user login (OAuth), which we do not do.

Unsplash rules we follow:
- hotlink: the images are shown from Unsplash's own URLs (urls.raw + imgix size options), never copied to our storage;
- when a photo is used, its `download_location` is called once (track_download);
- the photographer is credited ("Photo by X on Unsplash", with utm links) in the admin under the template preview.
Demo apps get 50 requests per hour, so the chosen photos are saved on the template and reused (studio/sample_photos.py).
"""
import logging
from dataclasses import asdict, dataclass
from urllib.parse import urlencode

import httpx

from ..config import get_settings

log = logging.getLogger("geetzy.unsplash")

API = "https://api.unsplash.com"
UTM = "utm_source=geetzy&utm_medium=referral"
# Gift previews are family-friendly: skip photos whose description or photographer is about drinking or smoking.
BLOCKED_WORDS = ("whisky", "whiskey", "wine", "beer", "alcohol", "cocktail", "champagne", "vodka", "liquor", "drunk", "bar ",
                 "pub ", "shots", "cigarette", "smoking", "hookah")


class UnsplashError(RuntimeError):
    pass


@dataclass(frozen=True)
class Photo:
    id: str
    raw_url: str
    author: str
    author_url: str          # photographer's Unsplash page (with utm)
    photo_url: str           # the photo's Unsplash page (with utm)
    download_location: str

    def to_dict(self) -> dict:
        return asdict(self)


def _headers() -> dict[str, str]:
    key = get_settings().unsplash_access_key
    if not key:
        raise UnsplashError("UNSPLASH_ACCESS_KEY is not set on the backend.")
    return {"Authorization": f"Client-ID {key}", "Accept-Version": "v1"}


def _with_utm(url: str) -> str:
    return f"{url}{'&' if '?' in url else '?'}{UTM}" if url else url


def search_portraits(query: str, n: int) -> list[Photo]:
    """Up to n portrait photos for the query (safe content only)."""
    params = {"query": query, "orientation": "portrait", "per_page": max(1, min(30, n)), "content_filter": "high"}
    try:
        res = httpx.get(f"{API}/search/photos", headers=_headers(), params=params, timeout=15)
    except httpx.HTTPError as e:
        raise UnsplashError(f"Unsplash could not be reached: {e}") from e
    if res.status_code == 401:
        raise UnsplashError("Unsplash rejected the access key (401).")
    if res.status_code == 403:
        raise UnsplashError("Unsplash hourly limit reached (403). Try again in an hour.")
    if res.status_code >= 400:
        raise UnsplashError(f"Unsplash search failed ({res.status_code}): {res.text[:200]}")
    photos = []
    for r in (res.json().get("results") or []):
        words = " ".join(str(x or "") for x in (r.get("description"), r.get("alt_description"),
                                                   (r.get("user") or {}).get("name"))).lower() + " "
        if any(w in words for w in BLOCKED_WORDS):
            continue
        try:
            photos.append(Photo(
                id=str(r["id"]), raw_url=r["urls"]["raw"], author=r["user"]["name"],
                author_url=_with_utm(r["user"]["links"]["html"]), photo_url=_with_utm(r["links"]["html"]),
                download_location=r["links"]["download_location"],
            ))
        except (KeyError, TypeError):
            continue  # an odd result: skip it
    if not photos:
        raise UnsplashError(f"Unsplash found no photos for '{query}'.")
    return photos


def track_download(download_location: str) -> None:
    """Tells Unsplash a photo is used (their API rule). Best effort: a failure never stops a preview."""
    try:
        httpx.get(download_location, headers=_headers(), timeout=10)
    except Exception:  # noqa: BLE001
        log.warning("Unsplash download tracking failed for %s", download_location)


def sized_url(raw_url: str, w: int, h: int) -> str:
    """The photo cut to exactly w x h by Unsplash's image server, centred on faces."""
    opts = urlencode({"w": int(w), "h": int(h), "fit": "crop", "crop": "faces", "q": 80, "fm": "jpg"})
    return f"{raw_url}{'&' if '?' in raw_url else '?'}{opts}"
