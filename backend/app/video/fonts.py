"""Font files listed in a Shotstack design (`timeline.fonts`). Shotstack refuses the WHOLE render (422 ASSET_UNREACHABLE) when one
link does not open, and Claude sometimes guesses links that do not exist (e.g. ".../ofl/montserrat/Montserrat SemiBold.ttf": Google
now ships Montserrat as one variable file). A broken font is dropped: the text then uses Shotstack's built-in font of that name, or
its default font, instead of the gift failing."""
import copy
import logging
import re
from functools import lru_cache
from typing import Any

import httpx

log = logging.getLogger("geetzy.fonts")


@lru_cache(maxsize=256)
def reachable(url: str) -> bool:
    try:
        res = httpx.head(url, follow_redirects=True, timeout=8)
        if res.status_code == 405:  # some hosts do not answer HEAD
            res = httpx.get(url, follow_redirects=True, timeout=8, headers={"Range": "bytes=0-0"})
        return res.status_code < 400
    except httpx.HTTPError:
        return False


def broken(movie: Any) -> list[str]:
    """Links in timeline.fonts that do not open."""
    tl = movie.get("timeline") if isinstance(movie, dict) else None
    fonts = tl.get("fonts") if isinstance(tl, dict) else None
    if not isinstance(fonts, list):
        return []
    return [f["src"] for f in fonts if isinstance(f, dict) and isinstance(f.get("src"), str) and not reachable(f["src"])]


def without_broken(movie: dict) -> tuple[dict, list[str]]:
    """A copy of the design without the font links that do not open, and the links removed."""
    bad = broken(movie)
    if not bad:
        return movie, []
    fixed = copy.deepcopy(movie)
    fixed["timeline"]["fonts"] = [f for f in fixed["timeline"]["fonts"] if f.get("src") not in bad]
    if not fixed["timeline"]["fonts"]:
        del fixed["timeline"]["fonts"]
    return fixed, bad


def errors(movie: Any) -> list[str]:
    """For the admin's Validate / Save."""
    return [f"timeline.fonts: this font link does not open: {u} — remove it (Montserrat ExtraBold, Montserrat SemiBold, Open Sans, "
            "Roboto, Permanent Marker … are built in and need no link)." for u in broken(movie)]


# ───────────────────────────────────────────────────────────── font library
# Fonts Shotstack has built in (use the family name, no file).
BUILTIN = ("Montserrat ExtraBold", "Montserrat SemiBold", "Open Sans", "Roboto", "Arapey", "Permanent Marker",
           "Sue Ellen Francisco", "Didact Gothic", "Work Sans Light")
_GF = "https://github.com/google/fonts/raw/main/"
# Google Fonts with links checked on 2026-11-29 (all answer 200). The analyzer only writes the family name; we add the file.
LIBRARY = {
    "Lilita One": _GF + "ofl/lilitaone/LilitaOne-Regular.ttf",
    "Luckiest Guy": _GF + "apache/luckiestguy/LuckiestGuy-Regular.ttf",
    "Titan One": _GF + "ofl/titanone/TitanOne-Regular.ttf",
    "Chewy": _GF + "apache/chewy/Chewy-Regular.ttf",
    "Bebas Neue": _GF + "ofl/bebasneue/BebasNeue-Regular.ttf",
    "Anton": _GF + "ofl/anton/Anton-Regular.ttf",
    "Oswald": _GF + "ofl/oswald/Oswald%5Bwght%5D.ttf",
    "Archivo Black": _GF + "ofl/archivoblack/ArchivoBlack-Regular.ttf",
    "Bungee": _GF + "ofl/bungee/Bungee-Regular.ttf",
    "Righteous": _GF + "ofl/righteous/Righteous-Regular.ttf",
    "Poppins": _GF + "ofl/poppins/Poppins-ExtraBold.ttf",
    "Inter": _GF + "ofl/inter/Inter%5Bopsz,wght%5D.ttf",
    "Great Vibes": _GF + "ofl/greatvibes/GreatVibes-Regular.ttf",
    "Pacifico": _GF + "ofl/pacifico/Pacifico-Regular.ttf",
    "Dancing Script": _GF + "ofl/dancingscript/DancingScript%5Bwght%5D.ttf",
    "Sacramento": _GF + "ofl/sacramento/Sacramento-Regular.ttf",
    "Allura": _GF + "ofl/allura/Allura-Regular.ttf",
    "Satisfy": _GF + "apache/satisfy/Satisfy-Regular.ttf",
    "Lobster": _GF + "ofl/lobster/Lobster-Regular.ttf",
    "Playfair Display": _GF + "ofl/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf",
    "Abril Fatface": _GF + "ofl/abrilfatface/AbrilFatface-Regular.ttf",
    "Yatra One": _GF + "ofl/yatraone/YatraOne-Regular.ttf",
    "Kalam": _GF + "ofl/kalam/Kalam-Bold.ttf",
}
FAMILIES = (*BUILTIN, *LIBRARY)
_CSS_FAMILY = re.compile(r"font-family\s*:\s*['\"]?([^;'\",}]+)", re.I)


def _families(movie: dict) -> set[str]:
    found: set[str] = set()
    for tr in (movie.get("timeline") or {}).get("tracks") or []:
        for c in (tr.get("clips") if isinstance(tr, dict) else None) or []:
            a = c.get("asset") if isinstance(c, dict) else None
            if not isinstance(a, dict):
                continue
            font = a.get("font")
            if isinstance(font, dict) and isinstance(font.get("family"), str):
                found.add(font["family"].strip())
            if isinstance(a.get("css"), str):
                found.update(m.strip() for m in _CSS_FAMILY.findall(a["css"]))
    return found


_WEIGHTS = re.compile(r"\b(thin|extralight|extra light|light|regular|medium|semibold|semi bold|bold|extrabold|extra bold|"
                      r"black|italic)\b", re.I)
_NORMAL = {f.lower().replace(" ", ""): f for f in FAMILIES}


def normalise_families(movie: Any) -> list[str]:
    """Family names Claude writes with a weight ("Poppins Bold", "Lilita One Regular") or other spacing become the library
    name. Unknown families are left alone (Shotstack then uses its default font). Returns the names changed."""
    changed: list[str] = []
    for tr in ((movie.get("timeline") or {}).get("tracks") or []) if isinstance(movie, dict) else []:
        for c in (tr.get("clips") if isinstance(tr, dict) else None) or []:
            font = (c.get("asset") or {}).get("font") if isinstance(c, dict) and isinstance(c.get("asset"), dict) else None
            if not isinstance(font, dict) or not isinstance(font.get("family"), str) or font["family"] in FAMILIES:
                continue
            raw = font["family"].strip()
            hit = _NORMAL.get(raw.lower().replace(" ", "")) or _NORMAL.get(_WEIGHTS.sub("", raw).lower().replace(" ", ""))
            if hit:
                changed.append(f"{raw} -> {hit}")
                font["family"] = hit
    return changed


def add_links(movie: Any) -> list[str]:
    """Adds the file of every library font the design uses to timeline.fonts (and drops links for built-in fonts, which
    need none). In place; returns the families added."""
    tl = movie.get("timeline") if isinstance(movie, dict) else None
    if not isinstance(tl, dict):
        return []
    used = _families(movie)
    have = [f for f in tl.get("fonts") or [] if isinstance(f, dict) and isinstance(f.get("src"), str)]
    srcs = {f["src"] for f in have}
    added = [fam for fam in sorted(used) if fam in LIBRARY and LIBRARY[fam] not in srcs]
    keep = [f for f in have if not any(b.replace(" ", "").lower() in f["src"].replace("%20", "").replace(" ", "").lower()
                                       for b in BUILTIN)]
    fonts = keep + [{"src": LIBRARY[fam]} for fam in added]
    if fonts:
        tl["fonts"] = fonts[:10]
    else:
        tl.pop("fonts", None)
    return added


# ───────────────────────────────────────────────────────────── font files for MEASURING text (analyzer)
# Shotstack's built-in fonts are Google Fonts too: these files have the same letter shapes, so text can be sized before
# the render. (family, variable-font weight or None)
_MEASURE = {
    "Montserrat ExtraBold": (_GF + "ofl/montserrat/Montserrat%5Bwght%5D.ttf", 800),
    "Montserrat SemiBold": (_GF + "ofl/montserrat/Montserrat%5Bwght%5D.ttf", 600),
    "Open Sans": (_GF + "ofl/opensans/OpenSans%5Bwdth,wght%5D.ttf", None),
    "Roboto": (_GF + "ofl/roboto/Roboto%5Bwdth,wght%5D.ttf", None),
    "Arapey": (_GF + "ofl/arapey/Arapey-Regular.ttf", None),
    "Permanent Marker": (_GF + "apache/permanentmarker/PermanentMarker-Regular.ttf", None),
    "Sue Ellen Francisco": (_GF + "ofl/sueellenfrancisco/SueEllenFrancisco-Regular.ttf", None),
    "Didact Gothic": (_GF + "ofl/didactgothic/DidactGothic-Regular.ttf", None),
    "Work Sans Light": (_GF + "ofl/worksans/WorkSans%5Bwght%5D.ttf", 300),
    **{fam: (url, 800 if fam == "Poppins" else None) for fam, url in LIBRARY.items()},
}


@lru_cache(maxsize=64)
def _download(url: str) -> bytes | None:
    try:
        res = httpx.get(url, follow_redirects=True, timeout=15)
        return res.content if res.status_code == 200 and len(res.content) > 1000 else None
    except httpx.HTTPError:
        return None


def measuring_font(family: str, size: int):
    """A Pillow font with the same shapes as `family` (Shotstack built-in or library), or None when unknown / offline."""
    from io import BytesIO

    from PIL import ImageFont

    spec = _MEASURE.get(family)
    data = _download(spec[0]) if spec else None
    if not data:
        return None
    try:
        font = ImageFont.truetype(BytesIO(data), size)
        if spec[1]:
            try:
                font.set_variation_by_axes([spec[1]] + ([100] if "wdth" in spec[0] else []))
            except (OSError, ValueError):
                pass  # a static file, or an axis order we did not expect: the default weight is close enough
        return font
    except OSError:
        return None
