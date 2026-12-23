"""Promo v5 voice (female): ONE continuous take of the whole script per candidate voice (ElevenLabs eleven_v3 with
emotion tags), word timings by forced alignment, plus liveliness numbers (pitch movement, pace) to compare takes.
  python vo_takes.py make [voice ...]    -> audio/takes/<voice>.mp3
  python vo_takes.py check [voice ...]   -> alignment + numbers (audio/takes/<voice>.json)
"""
import json, pathlib, subprocess, sys
import numpy as np
from el import client
from vo import LINES                                   # (tts text, caption text) - the script, unchanged

ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = str(ROOT.parents[1] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
TAKES = ROOT / "audio/takes"
VOICES = {"tara": "Be3X8pg7kLN4vyyMC3QN",       # Tara - Calm & Cinematic Ad (soft, expressive, warm)
          "shreya": "KawjuInLhxYsnVJlqveG",     # Shreya G - Candid Hinglish Show Host (warm, easy)
          "adhya": "Icov0pR6jgWuaZhmlmtO",      # Adhya - Soothing yet Expressive, Bubbly
          "tara2": "24dlQ7ON1LVwBihIiCBg",      # Tara - Massy Brand Ad (genuine, warm)
          "samayra": "S85GAlTdJF2N4BFuGH1l",    # Samayra - Young, Energetic Ad Narrator
          "monika": "f1abxvIEijusskcPWE5x",     # Monika Sogam - Premium Hindi Commercial
          "rudrika": "2kb0BzqPNMYVxWCj9dqt",    # Rudrika - warm, friendly, clear English
          "anika": "UbB19hYD8fvYxwJAVTY5"}      # Anika - Expressive & High Energy (sweet)
TAGS = ["[curious]", "[warmly]", "[excited]", "[confidently]", "[tenderly]", "[playfully]", "[amazed]", "[cheerfully]", "[softly]"]
TEXT = "\n".join(f"{tag} {tts}" for tag, (tts, _) in zip(TAGS, LINES))
PLAIN = " ".join(tts for tts, _ in LINES)

def decode(p, sr=16000):
    return np.frombuffer(subprocess.run([FF, "-v", "error", "-i", str(p), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                                        capture_output=True).stdout, np.float32)

def pitch_track(x, sr=16000):
    fr, out = 640, []
    for i in range(0, len(x) - fr, 160):
        s = x[i:i + fr]
        if np.sqrt((s ** 2).mean()) < 0.02: continue
        ac = np.correlate(s, s, "full")[fr - 1:]; lo, hi = sr // 350, sr // 70
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.45 * ac[0]: out.append(sr / k)
    return np.array(out)

if __name__ == "__main__":
    cmd, names = sys.argv[1], sys.argv[2:] or list(VOICES)
    with client(300) as c:
        for n in names:
            p = TAKES / f"{n}.mp3"
            if cmd == "make":
                r = c.post(f"/v1/text-to-speech/{VOICES[n]}", params={"output_format": "mp3_44100_128"},
                           json={"text": TEXT, "model_id": "eleven_v3", "voice_settings": {"stability": 0.5, "similarity_boost": 0.8}})
                if r.status_code != 200: print(n, r.status_code, r.text[:300]); continue
                p.write_bytes(r.content); print(n, "made", len(r.content) // 1024, "KB")
            if cmd == "check":
                r = c.post("/v1/forced-alignment", data={"text": PLAIN}, files={"file": (p.name, p.read_bytes(), "audio/mpeg")})
                if r.status_code != 200: print(n, "align", r.status_code, r.text[:300]); continue
                words = [w for w in r.json()["words"] if w["text"].strip()]
                x = decode(p); f0 = pitch_track(x); st = 12 * np.log2(f0 / np.median(f0))
                dur = len(x) / 16000; speech = words[-1]["end"] - words[0]["start"]
                gaps = [round(b["start"] - a["end"], 2) for a, b in zip(words, words[1:]) if b["start"] - a["end"] > 0.25]
                info = {"dur": round(dur, 2), "speech": round(speech, 2), "median_hz": round(float(np.median(f0))),
                        "pitch_range_st": round(float(np.percentile(st, 90) - np.percentile(st, 10)), 1), "pitch_std_st": round(float(st.std()), 2),
                        "words_per_s": round(len(words) / speech, 2), "pauses": gaps, "n_words": len(words)}
                (TAKES / f"{n}.json").write_text(json.dumps({"info": info, "words": words}, ensure_ascii=False, indent=1), encoding="utf-8")
                print(n, info)
