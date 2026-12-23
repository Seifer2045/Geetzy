"""Full voice-over in one take (Devi), with character timings -> word timings for the kinetic captions."""
import base64, json, pathlib
from el import client

ROOT = pathlib.Path(__file__).resolve().parents[1]
VOICE = "q1eMiEpfmoW18ppbTyct"  # Devi - Polished Ad Narrator (approved at gate 1)
# Paragraph breaks give the pauses from script.md; "twenty-nine rupees" spelled out so it is read clearly.
TEXT = (
    "Turn your photos into a song they'll never forget.\n\n"
    "Meet Geetzy.\n\n"
    "Pick a template. Add a few photos, and their name.\n\n"
    "Tell us about them, and AI creates a song made just for them. Your language, your mood, your style.\n\n"
    "Your video is ready in about a minute.\n\n"
    "Starting at just twenty-nine rupees.\n\n"
    "So simple, anyone can make one. Share it straight to WhatsApp or Instagram.\n\n"
    "Geetzy. Songs that say it for you."
)
SETTINGS = {"stability": 0.45, "similarity_boost": 0.8, "style": 0.25, "use_speaker_boost": True}

with client(timeout=300) as c:
    r = c.post(f"/v1/text-to-speech/{VOICE}/with-timestamps", params={"output_format": "mp3_44100_128"},
               json={"text": TEXT, "model_id": "eleven_multilingual_v2", "voice_settings": SETTINGS})
    r.raise_for_status()
    data = r.json()

(ROOT / "audio" / "vo.mp3").write_bytes(base64.b64decode(data["audio_base64"]))
al = data["alignment"]
chars, starts, ends = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
words, cur = [], None
for ch, s, e in zip(chars, starts, ends):
    if ch.isspace():
        if cur: words.append(cur); cur = None
        continue
    if cur is None:
        cur = {"word": ch, "start": s, "end": e}
    else:
        cur["word"] += ch; cur["end"] = e
if cur: words.append(cur)
(ROOT / "audio" / "vo-alignment.json").write_text(json.dumps({"text": TEXT, "alignment": al, "words": words}, indent=1), encoding="utf-8")
print("chars", r.headers.get("character-cost"), "| words", len(words), "| end", round(words[-1]["end"], 2), "s")
for w in words: print(f'{w["start"]:6.2f} {w["end"]:6.2f}  {w["word"]}')
