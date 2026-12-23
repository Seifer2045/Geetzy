"""New v3 phone take(s) -> frames/takes/<take>/<n>.jpg (30 fps, 760x1604 = v2's working size) + change points.
The v2 takes are read straight from promo-v2/frames/takes."""
import subprocess, pathlib, json, numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]
V2 = ROOT.parent / "promo-v2"
FF = str(ROOT.parents[1] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
TAKES = {"r7_birthday": (0, 18.3)}          # recorded for v3: Explore -> Birthday chip -> scroll -> Birthday Pop Collage
out = {}
for name, (a, b) in TAKES.items():
    src = V2 / "device" / f"{name}.mp4"
    d = ROOT / "frames/takes" / name; d.mkdir(parents=True, exist_ok=True)
    if not any(d.iterdir()):
        subprocess.run([FF, "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", str(src), "-vf", "fps=30,scale=760:1604:flags=lanczos",
                        "-q:v", "3", "-start_number", "0", str(d / "%05d.jpg")], check=True)
    raw = subprocess.run([FF, "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", str(src), "-vf", "fps=30,scale=54:114",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, 114, 54).astype(np.float32)
    diff = np.abs(np.diff(f, axis=0)).mean((1, 2))
    out[name] = {"offset": a, "frames": len(list(d.iterdir())), "jumps": [(round(a + (i + 1) / 30, 2), round(float(v), 1)) for i, v in enumerate(diff) if v > 2]}
    print(name, out[name]["frames"], out[name]["jumps"])
json.dump(out, open(ROOT / "frames/takes/index.json", "w"), indent=1)
