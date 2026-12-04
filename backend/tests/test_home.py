"""GET /home: the admin's Home list (order + one tag per card), drafts skipped, trending fallback when the list is empty."""
from fastapi.testclient import TestClient

from app import main
from app.api import public


class _Query:
    def __init__(self, rows):
        self.data = rows

    def __getattr__(self, _name):
        return lambda *a, **k: self

    def execute(self):
        return self


def _tpl(tid: str, *, live=True, trending=False) -> dict:
    return {"id": tid, "name": f"Song {tid}", "occasion": "birthday", "style": "genz", "price_tier_id": "tier_49",
            "custom_price_inr": None, "original_price_inr": None, "duration_sec": 15, "photos_min": 1, "photos_max": 3,
            "made_count": 0, "description": "", "tags": [], "color_from": "#000000", "color_to": "#111111",
            "preview_url": None, "trending": trending, "price_tiers": {"price_inr": 49}, "movie_json": None,
            "is_active": True, "status": "published" if live else "draft"}


def _fake_db(monkeypatch, tables: dict[str, list]):
    asked: list[str] = []

    class D:
        def table(self, name):
            asked.append(name)
            return _Query(tables.get(name, []))

    monkeypatch.setattr(public, "db", lambda: D())
    return asked


def test_home_keeps_the_admin_order_and_tags(monkeypatch):
    rows = [  # the DB returns them already ordered by sort_order
        {"sort_order": 10, "templates": _tpl("B"), "template_tags": {"name": "New", "tone": "success", "emoji": "✨", "is_active": True}},
        {"sort_order": 20, "templates": _tpl("D", live=False), "template_tags": None},             # draft: skipped
        {"sort_order": 30, "templates": _tpl("A"), "template_tags": None},                          # no tag
        {"sort_order": 40, "templates": _tpl("C"), "template_tags": {"name": "Old", "tone": "gold", "emoji": "", "is_active": False}},
        {"sort_order": 50, "templates": None, "template_tags": None},                              # hidden by RLS / gone
    ]
    asked = _fake_db(monkeypatch, {"home_templates": rows})
    out = TestClient(main.app).get("/home").json()
    assert [t["id"] for t in out] == ["B", "A", "C"]
    assert out[0]["tag"] == {"name": "New", "tone": "success", "emoji": "✨"}
    assert out[1]["tag"] is None and out[2]["tag"] is None  # an inactive tag shows no badge
    assert asked == ["home_templates"]  # no fallback query when the list has templates


def test_empty_home_list_falls_back_to_trending(monkeypatch):
    asked = _fake_db(monkeypatch, {"home_templates": [], "templates": [_tpl("T", trending=True)]})
    out = TestClient(main.app).get("/home").json()
    assert [t["id"] for t in out] == ["T"] and out[0]["trending"] and out[0]["tag"] is None
    assert asked == ["home_templates", "templates"]
