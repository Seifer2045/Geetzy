"""Place the voice lines (split at their commas where timeline.json says) on the 45 s timeline -> audio/vo-placed.wav
+ audio/words-timeline.json (every caption word with its final time, for the kinetic captions)."""
import json, pathlib, subprocess
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = str(ROOT.parents[1] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
SR = 48000
TL = json.load(open(ROOT / "script/timeline.json"))
META = json.load(open(ROOT / "audio/vo-lines.json", encoding="utf-8"))

def decode(p):
    return np.frombuffer(subprocess.run([FF, "-v", "error", "-i", str(p), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                        capture_output=True, check=True).stdout, np.float32)

out = np.zeros(int(TL["duration"] * SR), np.float32); placed = []
for k, pl in enumerate(TL["vo"]):
    ln = pl["line"]; ws = META[ln]["words"]; audio = decode(ROOT / f"audio/vo/line-{ln + 1}.wav")
    nxt = next((q["from_word"] for q in TL["vo"][k + 1:] if q["line"] == ln), len(ws))
    part = ws[pl["from_word"]:nxt]
    a = 0.0 if pl["from_word"] == 0 else (ws[pl["from_word"] - 1]["end"] + part[0]["start"]) / 2
    b = len(audio) / SR if nxt == len(ws) else (part[-1]["end"] + ws[nxt]["start"]) / 2
    a = max(a, part[0]["start"] - 0.12) if pl["from_word"] else 0.0
    seg = audio[int(a * SR):int(b * SR)].copy()
    f = int(0.008 * SR); seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
    shift = pl["at"] - part[0]["start"]
    s = int((a + shift) * SR); n = min(len(seg), len(out) - s); out[s:s + n] += seg[:n]
    for w in part:
        placed.append({"word": w["word"], "start": round(w["start"] + shift, 3), "end": round(w["end"] + shift, 3), "line": ln})
    sc = next(s_ for s_ in TL["scenes"] if s_["start"] <= pl["at"] < s_["end"])
    end = part[-1]["end"] + shift
    print(f'{sc["id"]} {pl["at"]:6.2f}-{end:6.2f}  {" ".join(w["word"] for w in part)}' + ("   <-- past scene end" if end > sc["end"] else ""))
subprocess.run([FF, "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "pcm_s24le", str(ROOT / "audio/vo-placed.wav")],
               input=out.tobytes(), check=True)
json.dump(placed, open(ROOT / "audio/words-timeline.json", "w", encoding="utf-8"), indent=1)
