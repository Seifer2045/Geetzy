"""Shotstack templates: the validator (what an admin may save) and the renderer (one gift's data -> Shotstack body)."""
import copy
import json

import pytest

from app.video import presets
from app.video import shotstack_template as st
from tests.samples import EXAMPLE

PHOTOS = ["https://p/1.jpg", "https://p/2.jpg", "https://p/3.jpg"]
VALUES = {"name": "Priya", "sender": "Rahul", "fun_fact": "loves chai", "occasion": "Birthday"}


def ctx(**kw):
    base = dict(kind="hd", photo_urls=PHOTOS, duration_sec=9, audio_url="https://a/song.mp3", values=VALUES)
    return st.RenderContext(**{**base, **kw})


def clips(body, kind=None):
    return [c for t in body["timeline"]["tracks"] for c in t["clips"] if kind is None or c["asset"]["type"] == kind]


# ───────────────────────────────────────────────────────────── validation
def test_sample_and_every_starter_are_valid():
    assert st.validate(EXAMPLE, photos_min=3, photos_max=5) == []
    for p in presets.PRESETS:
        movie = presets.get(p["id"])["movie"]
        assert st.validate(movie, photos_min=p["photos_min"], photos_max=p["photos_max"]) == [], p["id"]
        assert st.timeline_length(movie) == pytest.approx(15, abs=2), p["id"]


def test_starters_are_stable_and_use_only_safe_fonts():
    assert presets.get("royal-birthday")["movie"] == presets.get("royal-birthday")["movie"]  # seeded: same JSON every time
    for p in presets.PRESETS:
        movie = presets.get(p["id"])["movie"]
        assert all(f["src"].startswith("https://github.com/google/fonts/") for f in movie["timeline"].get("fonts", []))
        assert not clips(movie, "html")  # Shotstack html does not draw css art: decorations are shapes


def test_boxed_photos_never_zoom():
    for p in presets.PRESETS:
        for c in clips(presets.get(p["id"])["movie"], "image"):
            if c.get("width") and c["width"] < 1080:
                assert "effect" not in c, p["id"]


@pytest.mark.parametrize("mutate,needle", [
    (lambda m: m.update(callback="https://evil"), "not allowed top-level"),
    (lambda m: m.update(merge=[{"find": "NAME", "replace": "x"}]), "merge"),
    (lambda m: m.update(output={"size": {"width": 720, "height": 1280}}), "1080 x 1920"),
    (lambda m: m["timeline"].update(background="red"), "background"),
    (lambda m: m["timeline"].update(fonts=[{"src": "http://x/f.ttf"}]), "fonts"),
    (lambda m: m["timeline"]["tracks"].append({"clips": []}), "at least one clip"),
    (lambda m: m["timeline"]["tracks"][0]["clips"][0].update(start="auto"), "'start'"),
    (lambda m: m["timeline"]["tracks"][0]["clips"][0].update(length=0), "'length'"),
    (lambda m: m["timeline"]["tracks"][0]["clips"][0].update(effect="spin"), "effect"),
    (lambda m: m["timeline"]["tracks"][0]["clips"][0].update(transition={"in": "zoomin"}), "transition"),
    (lambda m: m["timeline"]["tracks"][0]["clips"][0].update(colour=1), "unknown field"),
    (lambda m: m["timeline"]["tracks"][0]["clips"][0]["asset"].update(type="text-to-image"), "not supported"),
    (lambda m: m["timeline"]["tracks"][0]["clips"][0]["asset"].update(text="Hi {{ NAME }}"), "cannot be used"),
    (lambda m: m["timeline"]["tracks"][0]["clips"][0]["asset"].update(text="x" * 300), "longer than"),
    (lambda m: m["timeline"]["tracks"][1]["clips"][0]["asset"].update(src="{{photo_9}}"), "max photos"),
    (lambda m: m["timeline"]["tracks"][1]["clips"][0]["asset"].update(src="http://x/a.jpg"), "https://"),
    (lambda m: m["timeline"]["tracks"][1]["clips"][0]["asset"].update(src="{{photo_1}} {{photo_2}}"), "exactly one placeholder"),
    (lambda m: m["timeline"]["tracks"][3]["clips"][0]["asset"].update(src="{{photo_1}}"), "audio src"),
    (lambda m: m["timeline"]["tracks"][0]["clips"].append(
        {"asset": {"type": "video", "src": "{{photo_1}}"}, "start": 0, "length": 1}), "video src"),
    (lambda m: m["timeline"]["tracks"][0]["clips"].append(
        {"asset": {"type": "html", "html": "<script>x</script>"}, "start": 0, "length": 1}), "scripts"),
    (lambda m: m["timeline"]["tracks"][0]["clips"].append(
        {"asset": {"type": "html", "html": "<p>x</p>", "css": "p{background:url(https://x)}"}, "start": 0, "length": 1}), "url("),
    (lambda m: m["timeline"]["tracks"][0]["clips"][0].update(offset={"x": "{{name}}"}), "not allowed"),
])
def test_validator_rejects(mutate, needle):
    m = copy.deepcopy(EXAMPLE)
    mutate(m)
    errs = st.validate(m, photos_min=1, photos_max=5)
    assert errs and any(needle in e for e in errs), errs


def test_needs_a_timeline_and_photo_1():
    assert "Shotstack JSON" in st.validate({"scenes": []})[0]
    m = copy.deepcopy(EXAMPLE)
    m["timeline"]["tracks"][1]["clips"] = [c for c in m["timeline"]["tracks"][1]["clips"] if c["asset"]["src"] != "{{photo_1}}"]
    assert any("{{photo_1}}" in e for e in st.validate(m, photos_min=1, photos_max=5))


def test_studio_export_with_9x16_output_and_empty_merge_is_fine():
    m = {**copy.deepcopy(EXAMPLE), "output": {"format": "mp4", "size": {"width": 1080, "height": 1920}}, "merge": []}
    assert st.validate(m, photos_min=3, photos_max=5) == []


# ───────────────────────────────────────────────────────────── rendering
def test_render_swaps_every_placeholder_and_sets_size():
    body = st.render(EXAMPLE, ctx())
    text = json.dumps(body)
    assert "{{" not in text and body["output"] == {"format": "mp4", "size": {"width": 1080, "height": 1920}, "fps": 25}
    assert [c["asset"]["text"] for c in clips(body, "text")] == ["Happy Birthday, Priya!", "loves chai", "With love, Rahul"]
    assert [c["asset"]["src"] for c in clips(body, "image")] == PHOTOS  # no background uploaded: that clip is left out
    assert "callback" not in body  # render_body adds it


def test_fewer_photos_reuse_them_in_turn():
    body = st.render(EXAMPLE, ctx(photo_urls=PHOTOS[:2]))
    assert [c["asset"]["src"] for c in clips(body, "image")] == [PHOTOS[0], PHOTOS[1], PHOTOS[0]]


def test_the_timeline_is_stretched_to_the_template_length():
    body = st.render(EXAMPLE, ctx(duration_sec=15))
    photos = clips(body, "image")
    assert photos[-1]["start"] + photos[-1]["length"] == pytest.approx(15, abs=0.01)
    assert photos[1]["start"] == pytest.approx(5, abs=0.01)
    assert clips(body, "audio")[0]["length"] == 15  # the song is not stretched: it plays the template length


def test_song_trim_fades_and_always_present():
    audio = clips(st.render(EXAMPLE, ctx(audio_seek=30.5)), "audio")[0]
    assert audio["asset"] == {"type": "audio", "src": "https://a/song.mp3", "volume": 1, "trim": 30.5, "effect": "fadeInFadeOut"}
    no_audio = copy.deepcopy(EXAMPLE)
    no_audio["timeline"]["tracks"].pop()  # the template forgot the song
    assert clips(st.render(no_audio, ctx()), "audio")[0]["asset"]["src"] == "https://a/song.mp3"
    assert not clips(st.render(EXAMPLE, ctx(audio_url=None)), "audio")  # silent template


def test_background_upload_is_used_or_added_at_the_bottom():
    body = st.render(EXAMPLE, ctx(background_url="https://bg/x.jpg"))
    assert any(c["asset"]["src"] == "https://bg/x.jpg" for c in clips(body, "image"))
    plain = copy.deepcopy(EXAMPLE)
    plain["timeline"]["tracks"].pop(2)  # no {{background}} in the design
    body = st.render(plain, ctx(background_url="https://bg/x.jpg"))
    visual = [t for t in body["timeline"]["tracks"] if t["clips"][0]["asset"]["type"] != "audio"]
    bottom = visual[-1]["clips"][0]  # the last picture track = the bottom layer
    assert bottom["asset"]["src"] == "https://bg/x.jpg" and bottom["length"] == 9


def test_preview_watermark_on_top_only_for_gift_previews():
    body = st.render(EXAMPLE, ctx(kind="preview"))
    assert "PREVIEW" in body["timeline"]["tracks"][0]["clips"][0]["asset"]["html"]
    assert not clips(st.render(EXAMPLE, ctx(kind="preview", watermark=False)), "html")
    assert not clips(st.render(EXAMPLE, ctx(kind="hd")), "html")


def test_user_text_is_cleaned_and_escaped_in_html():
    m = copy.deepcopy(EXAMPLE)
    m["timeline"]["tracks"][0]["clips"].append({"asset": {"type": "html", "html": "<p>{{name}}</p>"}, "start": 0, "length": 1})
    body = st.render(m, ctx(values={**VALUES, "name": "<b>Pri{ya}</b>"}))
    html = next(c for c in clips(body, "html"))["asset"]["html"]
    assert html == "<p>&lt;b&gt;Priya&lt;/b&gt;</p>"


def test_empty_text_clips_are_dropped():
    body = st.render(EXAMPLE, ctx(values={**VALUES, "fun_fact": ""}))
    assert [c["asset"]["text"] for c in clips(body, "text")] == ["Happy Birthday, Priya!", "With love, Rahul"]


def test_photo_cuts_are_used_for_their_frame():
    body = st.render(EXAMPLE, ctx(photo_variants={"2:907x960": "https://cut/2.jpg"}))
    assert [c["asset"]["src"] for c in clips(body, "image")] == [PHOTOS[0], "https://cut/2.jpg", PHOTOS[2]]


def test_no_photos_is_an_error():
    with pytest.raises(st.TemplateError):
        st.render(EXAMPLE, ctx(photo_urls=[]))
