"""v4 stock photos from Unsplash: S1 gift panic (confused guy, ordinary gifts) + the birthday photos for the real gift (Priya). Unsplash License; download_location
is pinged as the API asks. Key read from backend/.env, never printed.  -> assets/photos/<name>_<i>.jpg + credits.json + sheet"""
import json, pathlib, re, httpx
from PIL import Image, ImageDraw
ROOT = pathlib.Path(__file__).resolve().parents[1]
ENV = ROOT.parents[1] / "backend/.env"
KEY = re.search(r"^UNSPLASH_ACCESS_KEY=(.+)$", ENV.read_text(), re.M).group(1).strip().strip('"')
OUT = ROOT / "assets/photos"; OUT.mkdir(parents=True, exist_ok=True)
QUERIES = {"confused": "confused young indian man looking at phone", "boxes": "gift boxes ribbon", "flowers": "flower bouquet gift",
           "watch": "wrist watch gift box", "bags": "shopping bags", "bday": "indian woman birthday cake candles",
           "selfie": "indian girls friends selfie celebration", "smile": "indian woman smiling portrait happy", "cake": "birthday cake candles party"}
credits = {}
with httpx.Client(headers={"Authorization": f"Client-ID {KEY}", "Accept-Version": "v1"}, timeout=60) as c:
    for name, q in QUERIES.items():
        r = c.get("https://api.unsplash.com/search/photos", params={"query": q, "orientation": "portrait", "per_page": 8, "content_filter": "high"})
        r.raise_for_status()
        for i, ph in enumerate(r.json()["results"][:6]):
            img = c.get(ph["urls"]["raw"], params={"w": 1400, "fm": "jpg", "q": 85}, follow_redirects=True)
            (OUT / f"{name}_{i}.jpg").write_bytes(img.content)
            c.get(ph["links"]["download_location"])
            credits[f"{name}_{i}"] = {"by": ph["user"]["name"], "link": ph["links"]["html"]}
        print(name, "ok")
(OUT / "credits.json").write_text(json.dumps(credits, indent=1), encoding="utf-8")
names = sorted(credits); sh = Image.new("RGB", (10 * 180, ((len(names) + 9) // 10) * 330), "white"); d = ImageDraw.Draw(sh)
for k, n in enumerate(names):
    im = Image.open(OUT / f"{n}.jpg").convert("RGB"); im.thumbnail((176, 310)); x, y = (k % 10) * 180, (k // 10) * 330
    sh.paste(im, (x + 2, y + 2)); d.text((x + 4, y + 314), n, fill="black")
sh.save(ROOT / "assets/photos_sheet.jpg", quality=85)
