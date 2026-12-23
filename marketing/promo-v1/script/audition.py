"""Gate 1 audition: the first two script lines in 3 Indian-English female voices (+ one on the newest model)."""
import pathlib, subprocess, sys
from el import client

OUT = pathlib.Path(__file__).resolve().parents[1] / "audio" / "audition"
OUT.mkdir(parents=True, exist_ok=True)
TEXT = "Turn your photos into a song they'll never forget.\n\nMeet Geetzy."
SETTINGS = {"stability": 0.45, "similarity_boost": 0.8, "style": 0.25, "use_speaker_boost": True}
VOICES = [
    ("1-devi-polished-ad", "q1eMiEpfmoW18ppbTyct", "eleven_multilingual_v2"),
    ("2-tripti-luxury-tvc", "ET6E1GmpkG4a6Sotpwm3", "eleven_multilingual_v2"),
    ("3-nim-warm-confident", "bQnIpi9pYcG1X7IArv1Z", "eleven_multilingual_v2"),
    ("4-devi-eleven-v4", "q1eMiEpfmoW18ppbTyct", "eleven_v4"),
]
total = 0
with client() as c:
    for name, vid, model in VOICES:
        body = {"text": TEXT, "model_id": model}
        if model == "eleven_multilingual_v2":
            body["voice_settings"] = SETTINGS
        r = c.post(f"/v1/text-to-speech/{vid}", params={"output_format": "mp3_44100_128"}, json=body)
        if r.status_code != 200:
            print(name, "FAILED", r.status_code, r.text[:300]); continue
        (OUT / f"{name}.mp3").write_bytes(r.content)
        cost = r.headers.get("character-cost") or r.headers.get("x-character-count")
        total += int(cost or len(TEXT))
        print(name, "ok", len(r.content) // 1024, "KB, chars", cost)
print("characters used ~", total)
