import os

# Fake settings so tests never touch real services or the local .env.
os.environ.update(
    SUPABASE_URL="https://example.supabase.co",
    SUPABASE_SECRET_KEY="sb_secret_test",
    SHOTSTACK_API_KEY="test-shotstack",
    SHOTSTACK_ENV="v1",
    INTERNAL_SECRET="internal-test",
    WEBHOOK_SECRET="webhook-test",
    PUBLIC_BASE_URL="https://api.example.com",
    ALLOW_FAKE_PAYMENTS="true",
    FREE_FOR_ALL="false",  # the payment tests test payments; test_api sets it true where needed
)


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _offline_font_check(monkeypatch):
    """Font links are checked over the network in real use; in tests every link "opens" unless it contains "dead"."""
    from app.video import fonts
    monkeypatch.setattr(fonts, "reachable", lambda url: "dead" not in url)


@pytest.fixture(autouse=True)
def _offline_measuring_fonts(monkeypatch):
    """Text fitting downloads the real font file in use; tests measure with Pillow's own font instead (no network)."""
    from PIL import ImageFont

    from app.video import fonts
    monkeypatch.setattr(fonts, "measuring_font", lambda family, size: ImageFont.load_default(size=size) if family else None)


@pytest.fixture(autouse=True)
def _no_gift_notifications(monkeypatch):
    """The pipeline notifies on "ready" / "failed"; pipeline tests use fake DBs, so that hook is a no-op here.
    tests/test_notifications.py calls the real gift_event (imported before this fixture runs)."""
    from app.services import notify
    monkeypatch.setattr(notify, "gift_event", lambda gift_id, status: "stubbed")
