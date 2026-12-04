"""A small Shotstack template (3 photos in a box, captions, background, song), used by the renderer tests."""


def _text(text: str, start: float, size: int = 80) -> dict:
    return {"asset": {"type": "text", "text": text, "font": {"family": "Montserrat ExtraBold", "size": size, "color": "#FFE8A3"},
                      "alignment": {"horizontal": "center", "vertical": "center"}, "width": 1000, "height": 300},
            "start": start, "length": 3, "position": "center", "offset": {"x": 0, "y": -0.24}}


def _photo(k: int, start: float) -> dict:
    clip = {"asset": {"type": "image", "src": f"{{{{photo_{k}}}}}"}, "start": start, "length": 3, "fit": "cover",
            "width": 907, "height": 960, "position": "center", "offset": {"x": 0, "y": 0.15}}
    if k > 1:
        clip["transition"] = {"in": "fade"}
    return clip


EXAMPLE = {
    "timeline": {
        "background": "#1A0B2E",
        "tracks": [
            {"clips": [_text("Happy Birthday, {{name}}!", 0), _text("{{fun_fact}}", 3, 54), _text("With love, {{sender}}", 6, 64)]},
            {"clips": [_photo(1, 0), _photo(2, 3), _photo(3, 6)]},
            {"clips": [{"asset": {"type": "image", "src": "{{background}}"}, "start": 0, "length": 9, "fit": "cover"}]},
            {"clips": [{"asset": {"type": "audio", "src": "{{audio}}"}, "start": 0, "length": 9}]},
        ],
    },
}
