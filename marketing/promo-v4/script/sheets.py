"""Contact sheet of a take: frames every <step> s with time labels -> scratchpad sheet_<take>.jpg
   python sheets.py take step [t0 t1]"""
import sys, json, pathlib
from PIL import Image, ImageDraw
ROOT = pathlib.Path(__file__).resolve().parents[1]
name, step = sys.argv[1], float(sys.argv[2])
n = json.load(open(ROOT / "frames/takes/index.json"))[name]["frames"]
t0 = float(sys.argv[3]) if len(sys.argv) > 3 else 0; t1 = float(sys.argv[4]) if len(sys.argv) > 4 else n / 30
ts = []; t = t0
while t < t1: ts.append(t); t += step
cols = 10; rows = (len(ts) + cols - 1) // cols; w, h = 150, 317
sh = Image.new("RGB", (cols * w, rows * (h + 18)), "white"); d = ImageDraw.Draw(sh)
for k, t in enumerate(ts):
    i = min(n - 1, int(t * 30)); im = Image.open(ROOT / f"frames/takes/{name}/{i:05d}.jpg").resize((w - 4, h))
    x, y = (k % cols) * w, (k // cols) * (h + 18); sh.paste(im, (x + 2, y)); d.text((x + 4, y + h + 2), f"{t:.2f}", fill="black")
sh.save(f"C:/Users/HP/AppData/Local/Temp/claude/s/343962074782/scratchpad/sheet_{name}.jpg", quality=80)
