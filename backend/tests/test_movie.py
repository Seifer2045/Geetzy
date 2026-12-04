"""The built-in Shotstack design (no template JSON, or a broken one)."""
import pytest

from app.video.shotstack import TRANSITION_SEC, MovieInput, build_movie


def movie(kind="preview", photos=3, seek=0.0, lines=None, **kw):
    base = dict(
        kind=kind, occasion="birthday", style="bollywood", recipient_name="Priya", sender_name="Rahul",
        photo_urls=[f"https://x/p{i}.jpg" for i in range(photos)], audio_url="https://x/song.mp3",
        audio_seek=seek, lyric_lines=lines or [],
    )
    return build_movie(MovieInput(**{**base, **kw}))


def clips(m, kind=None):
    out = [c for t in m["timeline"]["tracks"] for c in t["clips"]]
    return [c for c in out if kind is None or c["asset"]["type"] == kind]


def texts(m):
    return [c["asset"]["text"] for c in sorted(clips(m, "text"), key=lambda c: c["start"])]


@pytest.mark.parametrize("photos", [3, 4, 5])
def test_total_length_is_15_seconds(photos):
    m = movie(photos=photos)
    photos_ = sorted(clips(m, "image"), key=lambda c: c["start"])
    end = photos_[-1]["start"] + photos_[-1]["length"]
    assert end == pytest.approx(15, abs=0.01)
    assert photos_[1]["start"] == pytest.approx(photos_[0]["length"] - TRANSITION_SEC, abs=0.01)  # overlap = transition
    assert "transition" not in photos_[0] and all("transition" in c for c in photos_[1:])


def test_preview_has_watermark_and_full_size():
    m = movie("preview")
    assert m["output"]["size"] == {"width": 1080, "height": 1920}  # pixel sizes are output pixels: always full size
    assert any("PREVIEW" in c["asset"]["html"] for c in clips(m, "html"))


def test_hd_has_no_watermark():
    m = movie("hd")
    assert m["output"]["size"] == {"width": 1080, "height": 1920}
    assert not clips(m, "html")


def test_audio_trim_and_fades():
    audio = clips(movie(seek=42.5), "audio")[0]
    assert audio["asset"]["trim"] == 42.5 and audio["length"] == 15 and audio["asset"]["effect"] == "fadeInFadeOut"
    assert "trim" not in clips(movie(), "audio")[0]["asset"]


def test_no_callback_in_the_builder():
    assert "callback" not in movie()  # render_body adds it


def test_captions_name_sender_and_lyrics():
    t = texts(movie(photos=4, lines=["line one", "line two"]))
    assert t[0] == "Happy Birthday, Priya!"
    assert t[-1] == "With love, Rahul"
    assert "line one" in t


def test_spoken_name_slots():
    m = movie(voice="Kajal", name_slots=[{"at": 3.2, "spoken": "Priya"}])
    tts = clips(m, "text-to-speech")
    assert tts == [{"asset": {"type": "text-to-speech", "text": "Priya", "voice": "Kajal"}, "start": 3.2, "length": "auto"}]
    assert not clips(movie(voice="Kajal", name_slots=[{"at": 3.2, "spoken": "Priya"}], audio_url=None), "text-to-speech")


def test_full_screen_photos_zoom():
    assert all(c["effect"] in ("zoomInSlow", "zoomOutSlow") for c in clips(movie(), "image"))


def test_needs_photos():
    with pytest.raises(ValueError):
        movie(photos=0)
