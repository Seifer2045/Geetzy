"""Template preview videos (what every phone downloads on Home / Explore) are rendered small; gift previews and HD are not."""
import inspect

from app import pipeline
from app.studio import service as studio
from app.video import shotstack


def test_small_preview_scales_the_output_only():
    body = {"timeline": {"tracks": []}, "output": shotstack.output(), "callback": "https://cb"}
    small = shotstack.small_preview(body)
    # 1080x1920 layout kept (positions stay right); Shotstack scales the file to 576x1024 (checked with a real render)
    assert small["output"] == {**shotstack.output(), "scaleTo": "sd", "quality": "medium"}
    assert small["timeline"] is body["timeline"] and small["callback"] == "https://cb"
    assert "scaleTo" not in body["output"]  # the original is not changed


def test_only_the_admin_template_preview_is_small():
    assert "create_render(small_preview(body))" in inspect.getsource(studio._preview_video)
    assert "small_preview" not in inspect.getsource(pipeline)  # gift previews + HD keep 1080x1920
