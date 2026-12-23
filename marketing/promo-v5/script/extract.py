"""v4 phone takes -> frames/takes/<take>/<n>.jpg (30 fps, 760x1604 = v2's working size) + change points (jumps) in index.json.
   python extract.py [take ...]   (default: every device/*.mp4)"""
import subprocess, pathlib, json, sys, numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = str(ROOT.parents[1] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
idx_p = ROOT / "frames/takes/index.json"; idx_p.parent.mkdir(parents=True, exist_ok=True)
out = json.load(open(idx_p)) if idx_p.exists() else {}
names = sys.argv[1:] or [p.stem for p in sorted((ROOT / "device").glob("*.mp4"))]
for name in names:
    src = ROOT / "device" / f"{name}.mp4"
    d = ROOT / "frames/takes" / name; d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.jpg"): f.unlink()
    subprocess.run([FF, "-v", "error", "-i", str(src), "-vf", "fps=30,scale=760:1604:flags=lanczos",
                    "-q:v", "3", "-start_number", "0", str(d / "%05d.jpg")], check=True)
    raw = subprocess.run([FF, "-v", "error", "-i", str(src), "-vf", "fps=30,scale=54:114", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, 114, 54).astype(np.float32)
    diff = np.abs(np.diff(f, axis=0)).mean((1, 2))
    out[name] = {"offset": 0, "frames": len(list(d.iterdir())), "jumps": [(round((i + 1) / 30, 2), round(float(v), 1)) for i, v in enumerate(diff) if v > 2]}
    print(name, out[name]["frames"], out[name]["jumps"][:40])
json.dump(out, open(idx_p, "w"), indent=1)
