"""Side-by-side small copies of device/<name>.png -> scratchpad peek.jpg (for checking positions)."""
import sys
from PIL import Image
OUT = "C:/Users/HP/AppData/Local/Temp/claude/s/343962074782/scratchpad/peek.jpg"
ims = [Image.open(f"../device/{n}.png").convert("RGB").resize((360, 760)) for n in sys.argv[1:]]
s = Image.new("RGB", (360 * len(ims), 760))
for i, im in enumerate(ims): s.paste(im, (i * 360, 0))
s.save(OUT, quality=85)
