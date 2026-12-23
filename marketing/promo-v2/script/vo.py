"""Promo v2 voice-over, one take (Devi), with word timings for the captions -> audio/vo.mp3 + audio/vo-alignment.json."""
import base64, json, pathlib
from el import client

ROOT = pathlib.Path(__file__).resolve().parents[1]
VOICE = "q1eMiEpfmoW18ppbTyct"  # Devi (approved for v1)
LINES = [
    "Birthday. Anniversary. A special day. You want to make it unforgettable... but what do you gift someone who means everything?",
    "Turn your favourite memories into something personal, made just for them.",
    "Meet Geetzy.",
    "Choose a video template, add your photos, and personalise it for someone you love.",
    "Choose an AI-generated song made for them, or add a song that already means something to you both.",
    "Geetzy brings your photos, video and music together as one thoughtful gift.",
    "For birthdays, anniversaries, and all the moments worth celebrating.",
    "Preview it, save it, and share the feeling.",
    "Geetzy. Make memories a gift.",
]
TEXT = "\n\n".join(LINES)
SETTINGS = {"stability": 0.5, "similarity_boost": 0.8, "style": 0.3, "use_speaker_boost": True}

if __name__ == "__main__":
    with client(timeout=300) as c:
        r = c.post(f"/v1/text-to-speech/{VOICE}/with-timestamps", params={"output_format": "mp3_44100_128"},
                   json={"text": TEXT, "model_id": "eleven_multilingual_v2", "voice_settings": SETTINGS})
        r.raise_for_status()
        data = r.json()
    (ROOT / "audio" / "vo.mp3").write_bytes(base64.b64decode(data["audio_base64"]))
    al = data["alignment"]
    words, cur = [], None
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur: words.append(cur); cur = None
            continue
        if cur is None: cur = {"word": ch, "start": s, "end": e}
        else: cur["word"] += ch; cur["end"] = e
    if cur: words.append(cur)
    (ROOT / "audio" / "vo-alignment.json").write_text(json.dumps({"lines": LINES, "alignment": al, "words": words}, indent=1), encoding="utf-8")
    print("chars", r.headers.get("character-cost"), "| words", len(words), "| end", round(words[-1]["end"], 2), "s")
    for w in words: print(f'{w["start"]:6.2f} {w["end"]:6.2f}  {w["word"]}')
