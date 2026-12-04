"""Dead font links: Shotstack fails the whole render (422 ASSET_UNREACHABLE), so they are dropped / reported."""
import httpx

from app.api import internal
from app.video import fonts, shotstack


def _movie(*srcs):
    return {"timeline": {"fonts": [{"src": s} for s in srcs], "tracks": [{"clips": [
        {"asset": {"type": "text", "text": "{{name}}", "font": {"family": "Montserrat SemiBold", "size": 60}}, "start": 0, "length": 3},
        {"asset": {"type": "image", "src": "{{photo_1}}"}, "start": 0, "length": 3, "fit": "cover"}]}]}}


def test_dead_font_links_are_dropped_and_the_rest_kept():
    m = _movie("https://fonts/dead/Montserrat SemiBold.ttf", "https://fonts/ok/GreatVibes.ttf")
    fixed, dropped = fonts.without_broken(m)
    assert dropped == ["https://fonts/dead/Montserrat SemiBold.ttf"]
    assert fixed["timeline"]["fonts"] == [{"src": "https://fonts/ok/GreatVibes.ttf"}]
    assert len(m["timeline"]["fonts"]) == 2                      # the saved design itself is not changed
    only_dead, _ = fonts.without_broken(_movie("https://x/dead.ttf"))
    assert "fonts" not in only_dead["timeline"]
    assert fonts.without_broken(_movie("https://ok.ttf"))[1] == []


def test_admin_validate_reports_a_dead_font_link():
    body = internal.ValidateMovieInput(movie=_movie("https://x/dead.ttf"), photos_min=1, photos_max=1)
    errs = internal.internal_validate_movie(body)["errors"]
    assert len(errs) == 1 and "does not open" in errs[0]


def test_shotstack_error_shows_the_real_reason(monkeypatch):
    res = httpx.Response(422, json={"success": False, "message": "Unprocessable Entity",
                                    "response": {"error": "An asset could not be reached.", "code": "ASSET_UNREACHABLE"}})
    monkeypatch.setattr(shotstack.httpx, "post", lambda *a, **k: res)
    try:
        shotstack.create_render({})
    except shotstack.ShotstackError as e:
        assert str(e) == "Render not started (422): Unprocessable Entity — An asset could not be reached."
    else:
        raise AssertionError("no error")


def test_a_400_validation_error_shows_shotstacks_reason(monkeypatch):
    res = httpx.Response(400, json={"success": False, "message": "Bad Request", "response": {
        "message": "Validation failed for timeline: Found 1 validation error",
        "errors": [{"code": "unknown_property", "message": 'Unknown property "fit" at timeline.tracks[3].clips[0].asset'}]}})
    monkeypatch.setattr(shotstack.httpx, "post", lambda *a, **k: res)
    try:
        shotstack.create_render({})
    except shotstack.ShotstackError as e:
        assert str(e) == 'Render not started (400): Bad Request — Unknown property "fit" at timeline.tracks[3].clips[0].asset'
    else:
        raise AssertionError("no error")


def test_clip_settings_written_inside_a_photo_asset_move_to_the_clip():
    from app.video import shotstack_template as st
    movie = {"timeline": {"tracks": [{"clips": [
        {"asset": {"type": "image", "src": "{{photo_1}}", "fit": "cover", "opacity": 0.5, "junk": 1},
         "start": 0, "length": 3, "width": 540, "height": 1140},
        {"asset": {"type": "text", "text": "{{name}}", "width": 600, "height": 100}, "start": 0, "length": 3}]}]}}
    assert st.photo_frames(movie, n_photos=1) == {1: {(540, 1140)}}   # the inside "fit" counts for the photo crop
    ctx = st.RenderContext(kind="hd", photo_urls=["https://p/1.jpg"], duration_sec=3, values={"name": "Priya"}, watermark=False)
    body = st.render(movie, ctx)
    img = next(c for t in body["timeline"]["tracks"] for c in t["clips"] if c["asset"]["type"] == "image")
    assert img["asset"] == {"type": "image", "src": "https://p/1.jpg"} and img["fit"] == "cover" and img["opacity"] == 0.5
    txt = next(c for t in body["timeline"]["tracks"] for c in t["clips"] if c["asset"]["type"] == "text")
    assert txt["asset"]["width"] == 600                                   # text assets keep their own width/height
    assert st.heal(movie) and movie["timeline"]["tracks"][0]["clips"][0]["fit"] == "cover"
