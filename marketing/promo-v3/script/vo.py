"""Promo v3 voice-over (male Hinglish, ElevenLabs voice "Abhishek - Conversational Hinglish"), one request per line so each
fits its scene; Hindi words are sent in Devanagari (true Hindi phonetics), English words in Latin, Geetzy stays Latin (read GEET-zee; the Devanagari spelling came out "Geet-jee").
Captions use the script's own Roman words: each TTS word maps 1:1 to a caption word.
  python vo.py            -> audio/vo/line-<n>.mp3 + audio/vo-lines.json (word timings per line)
"""
import base64, json, pathlib, sys
from el import client

ROOT = pathlib.Path(__file__).resolve().parents[1]
VOICE = "0oZaNvOUQnpeHSZr7Nzi"          # Abhishek - Conversational Hinglish (young male, ~114 Hz)
MODEL = "eleven_multilingual_v2"
# (tts text, caption text) - same word count
LINES = [
    ("हर साल वही सवाल... birthday पे gift क्या दें?", "Har saal wahi sawaal... birthday pe gift kya dein?"),
    ("इस बार कुछ ऐसा दो, जो सिर्फ़ उनके लिए हो।", "Is baar kuch aisa do, jo sirf unke liye ho."),
    ("Meet Geetzy!", "Meet Geetzy!"),
    ("बस एक video template चुनो, अपनी photos और नाम add करो।", "Bas ek video template chuno, apni photos aur naam add karo."),
    ("AI से personalised birthday song बनाओ, या अपना favourite गाना लगाओ।", "AI se personalised birthday song banao, ya apna favourite gaana lagao."),
    ("Editing का कोई झंझट नहीं। बस कुछ ही taps...", "Editing ka koi jhanjhat nahi. Bas kuch hi taps..."),
    ("और तुम्हारा personalised birthday video-song gift ready!", "Aur tumhara personalised birthday video-song gift ready!"),
    ("Preview करो, और share कर दो।", "Preview karo, aur share kar do."),
    ("Geetzy. इस birthday, gift them a memory.", "Geetzy. Is birthday, gift them a memory."),
]
# delivery per line: curious -> confident -> conversational -> warm
STYLE = [(0.40, 0.45, 1.04), (0.45, 0.35, 1.03), (0.35, 0.55, 1.0), (0.45, 0.35, 1.08), (0.45, 0.35, 1.08),
         (0.40, 0.45, 1.06), (0.35, 0.55, 1.06), (0.45, 0.40, 1.1), (0.50, 0.35, 1.0)]

def words_of(al):
    out, cur = [], None
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur: out.append(cur); cur = None
            continue
        if cur is None: cur = {"w": ch, "start": s, "end": e}
        else: cur["w"] += ch; cur["end"] = e
    if cur: out.append(cur)
    return out

if __name__ == "__main__":
    only = [int(a) for a in sys.argv[1:]] or range(len(LINES))
    out_dir = ROOT / "audio/vo"; out_dir.mkdir(parents=True, exist_ok=True)
    meta_p = ROOT / "audio/vo-lines.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else [None] * len(LINES)
    with client(300) as c:
        for i in only:
            tts, cap = LINES[i]; st, sy, sp = STYLE[i]
            body = {"text": tts, "model_id": MODEL,
                    "voice_settings": {"stability": st, "similarity_boost": 0.8, "style": sy, "use_speaker_boost": True, "speed": sp},
                    "previous_text": LINES[i - 1][0] if i else None, "next_text": LINES[i + 1][0] if i + 1 < len(LINES) else None}
            r = c.post(f"/v1/text-to-speech/{VOICE}/with-timestamps", params={"output_format": "mp3_44100_128"}, json=body)
            if r.status_code != 200: sys.exit(f"line {i + 1}: {r.status_code} {r.text[:300]}")
            r.raise_for_status(); d = r.json()
            (out_dir / f"line-{i + 1}.mp3").write_bytes(base64.b64decode(d["audio_base64"]))
            ws = words_of(d["alignment"]); caps = cap.split()
            assert len(ws) == len(caps), (i, [w["w"] for w in ws], caps)
            meta[i] = {"tts": tts, "caption": cap, "words": [{"word": cw, "start": w["start"], "end": w["end"]} for w, cw in zip(ws, caps)]}
            print(f"{i + 1}: {ws[0]['start']:.2f}-{ws[-1]['end']:.2f} s  {cap}")
    meta_p.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
