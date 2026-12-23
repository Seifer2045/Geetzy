"""Contact sheets of the phone takes (time labels) -> device/sheet_<take>.jpg"""
import subprocess, sys, pathlib, numpy as np
from PIL import Image, ImageDraw
FF = r"D:\Geetzy\backend\.venv\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v9.0.2.exe"
DEV = pathlib.Path(__file__).resolve().parents[1] / "device"
def sheet(name, step, t0=0, t1=None, cols=10):
    w, h = 162, 342
    args = [FF, "-v", "error", "-ss", str(t0), "-i", str(DEV / f"{name}.mp4")]
    if t1: args += ["-t", str(t1 - t0)]
    raw = subprocess.run(args + ["-vf", f"fps=1/{step},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    rows = (len(fr) + cols - 1) // cols
    s = Image.new("RGB", (cols * w, rows * h)); d = ImageDraw.Draw(s)
    for i, f in enumerate(fr):
        x, y = (i % cols) * w, (i // cols) * h
        s.paste(Image.fromarray(f), (x, y)); d.rectangle([x, y, x + 52, y + 16], fill=(0, 0, 0)); d.text((x + 3, y + 2), f"{t0 + i * step:.1f}", fill=(255, 255, 0))
    s.save(DEV / f"sheet_{name}.jpg", quality=78); print(name, len(fr), "frames")
if __name__ == "__main__":
    sheet(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 0, float(sys.argv[4]) if len(sys.argv) > 4 else None)
