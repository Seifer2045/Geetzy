"""Cut vo.mp3 into its 9 lines (cut points = middle of each pause) and place each at its scene time -> audio/vo-placed.wav.
Also writes audio/words-timeline.json (every word on the final timeline) for the kinetic captions."""
import json, pathlib, subprocess
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = str(pathlib.Path(__file__).resolve().parents[3] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
SR = 48000
tl = json.load(open(ROOT / "script/timeline.json"))
words = json.load(open(ROOT / "audio/vo-alignment.json", encoding="utf-8"))["words"]
# script lines (from script.md): merge sentences into the 8 lines
want = ["everything?", "them.", "Geetzy.", "love.", "both.", "gift.", "celebrating.", "feeling.", "gift."]
lines, cur = [], []
for w in words:
    cur.append(w)
    if w["word"] == want[len(lines)]:
        lines.append(cur); cur = []
assert len(lines) == 9, [l[-1]["word"] for l in lines]
pcm = subprocess.run([FF, "-v", "error", "-i", str(ROOT / "audio/vo.mp3"), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                     capture_output=True, check=True).stdout
vo = np.frombuffer(pcm, np.float32)
out = np.zeros(int(tl["duration"] * SR), np.float32)
placed = []
for i, (line, sc) in enumerate(zip(lines, tl["scenes"])):
    a = line[0]["start"] - (0.12 if i == 0 else min(0.15, (line[0]["start"] - lines[i - 1][-1]["end"]) / 2))
    b = line[-1]["end"] + (0.35 if i == 8 else min(0.3, (lines[i + 1][0]["start"] - line[-1]["end"]) / 2))
    a = max(a, 0)
    seg = vo[int(a * SR):int(b * SR)].copy()
    fade = int(0.01 * SR); seg[:fade] *= np.linspace(0, 1, fade); seg[-fade:] *= np.linspace(1, 0, fade)
    at = sc["vo_at"] - (line[0]["start"] - a)  # so the first WORD starts at vo_at
    s = int(at * SR); out[s:s + len(seg)] += seg[: len(out) - s]
    shift = sc["vo_at"] - line[0]["start"]
    for w in line:
        placed.append({"word": w["word"], "start": round(w["start"] + shift, 3), "end": round(w["end"] + shift, 3), "line": i, "scene": sc["id"]})
    print(f'{sc["id"]} "{" ".join(w["word"] for w in line)}"  {sc["vo_at"]:.2f} -> {line[-1]["end"] + shift:.2f}  (scene ends {sc["end"]})')
subprocess.run([FF, "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "pcm_s24le", str(ROOT / "audio/vo-placed.wav")],
               input=out.tobytes(), check=True)
json.dump(placed, open(ROOT / "audio/words-timeline.json", "w", encoding="utf-8"), indent=1)
