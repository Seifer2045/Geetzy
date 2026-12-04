"""Public catalogue: categories and templates. A template shows up here once it is active AND published,
under its category — so adding a template in the admin is all it takes for the app to list it."""
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Response

from ..db import db, one
from ..schemas import Category, OutputType, Occasion, Template, TemplateStyle, TemplateTag
from .common import TEMPLATE_SELECT, to_template

HOME_LIMIT = 60

# The public catalogue is the same for everyone: Vercel's CDN keeps it for 60 s and then refreshes it in the background
# (the app sends these requests without a login token, so the cached copy can be shared). An admin change shows within
# about a minute. Browsers / the app itself don't cache (max-age=0); the app keeps its own copy.
CATALOGUE_CACHE = "public, max-age=0, s-maxage=60, stale-while-revalidate=600"


def _cache(response: Response) -> None:
    response.headers["Cache-Control"] = CATALOGUE_CACHE

router = APIRouter()


@router.get("/")
def root():
    return {"name": "Geetzy API", "health": "/health", "docs": "/docs"}


@router.get("/health")
def health():
    return {"ok": True}


@router.get("/templates", response_model=list[Template], response_model_by_alias=True)
def list_templates(
    response: Response,
    occasion: Optional[Occasion] = None, style: Optional[TemplateStyle] = None, q: Optional[str] = None,
    category: Optional[str] = None, output_type: Optional[OutputType] = Query(default=None, alias="outputType"),
    limit: int = Query(default=100, ge=1, le=200),
):
    _cache(response)
    query = db().table("templates").select(TEMPLATE_SELECT).eq("is_active", True).eq("status", "published") \
        .order("sort_order").limit(limit)
    if occasion:
        query = query.eq("occasion", occasion)
    if style:
        query = query.eq("style", style)
    if output_type:
        query = query.eq("output_type", output_type)
    if category:
        cat = one(db().table("categories").select("id").eq("slug", category).eq("is_active", True).execute())
        if not cat:
            return []
        query = query.eq("category_id", cat["id"])
    rows = query.execute().data
    ql = (q or "").strip().lower()
    return [to_template(r) for r in rows
            if not ql or ql in r["name"].lower() or any(ql in tag.lower() for tag in r["tags"])]


def _live(t: dict | None) -> bool:
    return bool(t) and bool(t.get("is_active")) and t.get("status") == "published"


@router.get("/home", response_model=list[Template], response_model_by_alias=True)
def home(response: Response):
    """The app's Home grid: the templates the admin put on the Home list (admin /home-screen), in the admin's order, each
    with its tag. Drafts / hidden templates are skipped, an inactive tag shows no badge. Nothing on the list yet = the
    trending templates (what Home showed before the list existed)."""
    _cache(response)
    rows = db().table("home_templates") \
        .select(f"sort_order, template_tags(name, tone, emoji, is_active), templates({TEMPLATE_SELECT})") \
        .order("sort_order").limit(HOME_LIMIT).execute().data
    out: list[Template] = []
    for r in rows:
        if not _live(r.get("templates")):
            continue
        t = to_template(r["templates"])
        tag = r.get("template_tags")
        if tag and tag.get("is_active"):
            t.tag = TemplateTag(name=tag["name"], tone=tag["tone"], emoji=tag.get("emoji") or "")
        out.append(t)
    if out:
        return out
    trending = db().table("templates").select(TEMPLATE_SELECT).eq("is_active", True).eq("status", "published") \
        .eq("trending", True).order("sort_order").limit(HOME_LIMIT).execute().data
    return [to_template(r) for r in trending]


@router.get("/categories", response_model=list[Category], response_model_by_alias=True)
def list_categories(response: Response, output_type: Optional[OutputType] = Query(default=None, alias="outputType")):
    """Active categories in the order the admin dragged them. Drives the chips on Home / Explore."""
    _cache(response)
    query = db().table("categories").select("*").eq("is_active", True).order("sort_order")
    if output_type:
        query = query.eq("output_type", output_type)
    return [
        Category(id=r["id"], slug=r["slug"], name=r["name"], emoji=r["emoji"],
                 colors=(r["color_from"], r["color_to"]), output_type=r["output_type"])
        for r in query.execute().data
    ]


@router.get("/templates/{tid}", response_model=Template, response_model_by_alias=True)
def get_template(tid: str, response: Response):
    _cache(response)
    row = one(db().table("templates").select(TEMPLATE_SELECT).eq("id", tid).eq("is_active", True).eq("status", "published").execute())
    if not row:
        raise HTTPException(404, f"Template {tid} not found")
    return to_template(row)
