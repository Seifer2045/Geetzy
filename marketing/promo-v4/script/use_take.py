"""Use one continuous voice take (from vo_takes.py) for the promo: cut it into the 9 script lines at the middle of the
pauses between them -> audio/vo/line-<n>.wav + audio/vo-lines.json (word timings per line, caption words).
  python use_take.py rian      then: place_vo.py, audio_master.py, render.py --video (captions), finalize.py"""
import json, pathlib, subprocess, sys
import numpy as np
from vo import LINES

ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = str(ROOT.parents[1] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
SR = 48000
name = sys.argv[1]
words = json.load(open(ROOT / f"audio/takes/{name}.json", encoding="utf-8"))["words"]
x = np.frombuffer(subprocess.run([FF, "-v", "error", "-i", str(ROOT / f"audio/takes/{name}.mp3"), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                 capture_output=True, check=True).stdout, np.float32)
counts = [len(c.split()) for _, c in LINES]
assert sum(counts) == len(words), (sum(counts), len(words))
bounds, i = [], 0
for m in counts: bounds.append((i, i + m)); i += m
out_dir = ROOT / "audio/vo"; out_dir.mkdir(exist_ok=True)
for f in out_dir.glob("line-*.*"): f.unlink()
meta = []
for k, (a, b) in enumerate(bounds):
    ws = words[a:b]
    t0 = 0.0 if k == 0 else (words[a - 1]["end"] + ws[0]["start"]) / 2
    t1 = len(x) / SR if k == len(bounds) - 1 else (ws[-1]["end"] + words[b]["start"]) / 2
    t0 = max(t0, ws[0]["start"] - 0.15); t1 = min(t1, ws[-1]["end"] + 0.35)
    seg = x[int(t0 * SR):int(t1 * SR)].copy(); f = int(0.01 * SR); seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
    subprocess.run([FF, "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "pcm_s24le", str(out_dir / f"line-{k + 1}.wav")],
                   input=seg.tobytes(), check=True)
    caps = LINES[k][1].split()
    meta.append({"tts": LINES[k][0], "caption": LINES[k][1], "voice": name,
                 "words": [{"word": cw, "start": round(w["start"] - t0, 3), "end": round(w["end"] - t0, 3)} for w, cw in zip(ws, caps)]})
    print(f"line {k + 1}: {ws[-1]['end'] - ws[0]['start']:.2f} s  {LINES[k][1]}")
(ROOT / "audio/vo-lines.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
