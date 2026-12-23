"""Try a few male Hindi/Hinglish voices on two lines -> audio/voice-tests/<name>.mp3 (+ speed + pitch numbers)."""
import json, pathlib, subprocess, sys
import numpy as np
from el import client

ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = str(ROOT.parents[1] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
CAND = {"manav": "6MoEUz34rbRrmmyxgRm4", "viraj": "iWNf11sz1GrUE4ppxTOL", "abhishek": "0oZaNvOUQnpeHSZr7Nzi", "laksh": "X0Kc6dUd5Kws5uwEyOnL"}
TEXT = "हर साल वही सवाल... birthday पे gift क्या दें?\n\nAI से personalised birthday song बनाओ, या अपना favourite गाना लगाओ।"
SET = {"stability": 0.45, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True, "speed": 1.05}

def f0(path):
    pcm = subprocess.run([FF, "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(pcm, np.float32); fr = 640; out = []
    for i in range(0, len(x) - fr, 320):
        s = x[i:i + fr]
        if np.sqrt((s ** 2).mean()) < 0.02: continue
        ac = np.correlate(s, s, "full")[fr - 1:]; lo, hi = 16000 // 300, 16000 // 70
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.4 * ac[0]: out.append(16000 / k)
    return float(np.median(out)) if out else 0

if __name__ == "__main__":
    names = sys.argv[1:] or list(CAND)
    with client(180) as c:
        for n in names:
            r = c.post(f"/v1/text-to-speech/{CAND[n]}", params={"output_format": "mp3_44100_128"},
                       json={"text": TEXT, "model_id": "eleven_multilingual_v2", "voice_settings": SET})
            if r.status_code != 200: print(n, r.status_code, r.text[:200]); continue
            p = ROOT / "audio/voice-tests" / f"{n}.mp3"; p.write_bytes(r.content)
            d = subprocess.run([FF, "-i", str(p)], capture_output=True, text=True).stderr.split("Duration: ")[1][:11]
            print(n, d, f"median pitch {f0(p):.0f} Hz", "chars", r.headers.get("character-cost"))
