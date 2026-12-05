"""The catalogue and gift reads must not pull the big design JSON (migration 20261223000000_slim_reads.sql)."""
import re

from app.api import common

EXAMPLE_ROW = {
    "id": "T1", "name": "N", "occasion": "birthday", "style": "genz", "description": "", "tags": [],
    "color_from": "#FF4D8D", "color_to": "#C04CF0", "original_price_inr": None, "custom_price_inr": None,
    "price_tiers": {"price_inr": 49}, "duration_sec": 15, "photos_min": 3, "photos_max": 5, "made_count": 0,
    "preview_url": None, "trending": False, "orientation": "vertical", "output_type": "song_video",
    "song_mode": "ai", "categories": {"slug": "birthday"},
}


def _columns(select: str) -> set[str]:
    flat = re.sub(r"\w+\([^)]*\)", "", select)  # drop the joined tables: templates(...), price_tiers(...)
    return {c.strip() for c in flat.split(",") if c.strip()}


def test_template_select_leaves_out_the_design():
    cols = _columns(common.TEMPLATE_SELECT)
    assert "movie_json" not in cols and "*" not in cols
    assert {"needs_date", "needs_year", "is_active", "status"} <= cols


def test_gift_select_leaves_out_the_frozen_design():
    cols = _columns(common.GIFT_SELECT)
    assert "design" not in cols and "*" not in cols
    assert "design" not in _columns(common.GIFT_SELECT) and "*" in _columns(common.GIFT_FULL_SELECT)


def test_stored_flags_decide_the_date_question():
    t = common.to_template({**EXAMPLE_ROW, "needs_date": True, "needs_year": True, "movie_json": None})
    assert t.needs_birthday is True and t.needs_year is True
    t = common.to_template({**EXAMPLE_ROW, "needs_date": False, "needs_year": True})
    assert t.needs_birthday is False and t.needs_year is False  # a year without a date is never asked


def test_a_row_without_flags_is_worked_out_from_the_design():
    movie = {"timeline": {"tracks": [{"clips": [{"asset": {"type": "text", "text": "{{ birth_day }}"}}]}]}}
    assert common.to_template({**EXAMPLE_ROW, "movie_json": movie}).needs_birthday is True
    assert common.to_template({**EXAMPLE_ROW, "movie_json": None}).needs_birthday is False
