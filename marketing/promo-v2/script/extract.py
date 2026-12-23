"""Phone takes -> frames/takes/<take>/<n>.jpg (30 fps, 760x1604 = 2x phone screen) + change points (big frame jumps)."""
import subprocess, pathlib, sys, json, numpy as np
FF = r"D:\Geetzy\backend\.venv\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"
ROOT = pathlib.Path(__file__).resolve().parents[1]
TAKES = {"r1_template": (0, 31), "r2_details": (0, 18.5), "r2b_chip": (0, 8), "r3_song": (0, 58), "r6_mysong": (0, 5.5),
         "r4_making": (0, 62), "r5_share": (30, 42)}
out = {}
for name, (a, b) in TAKES.items():
    d = ROOT / "frames/takes" / name; d.mkdir(parents=True, exist_ok=True)
    if not any(d.iterdir()):
        subprocess.run([FF, "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", str(ROOT / "device" / f"{name}.mp4"),
                        "-vf", "fps=30,scale=760:1604:flags=lanczos", "-q:v", "3", "-start_number", "0", str(d / "%05d.jpg")], check=True)
    raw = subprocess.run([FF, "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", str(ROOT / "device" / f"{name}.mp4"),
                          "-vf", "fps=30,scale=54:114", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, 114, 54).astype(np.float32)
    diff = np.abs(np.diff(f, axis=0)).mean((1, 2))
    jumps = [(round(a + (i + 1) / 30, 2), round(float(v), 1)) for i, v in enumerate(diff) if v > 6]
    out[name] = {"offset": a, "frames": len(list(d.iterdir())), "jumps": jumps}
    print(name, out[name]["frames"], jumps[:40])
json.dump(out, open(ROOT / "frames/takes/index.json", "w"), indent=1)
