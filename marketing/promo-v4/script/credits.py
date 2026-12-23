"""Rebuild assets/photos/credits.json (photos.py stopped before writing it). Searches again with the same queries and
matches each result to the saved file by a small thumbnail comparison, so a credit is only written for the right photo.
Key read from backend/.env, never printed."""
import io, json, pathlib, re, httpx, numpy as np
from PIL import Image
ROOT = pathlib.Path(__file__).resolve().parents[1]
KEY = re.search(r"^UNSPLASH_ACCESS_KEY=(.+)$", (ROOT.parents[1] / "backend/.env").read_text(), re.M).group(1).strip().strip('"')
OUT = ROOT / "assets/photos"
QUERIES = {"confused": "confused young indian man looking at phone", "boxes": "gift boxes ribbon", "flowers": "flower bouquet gift",
           "watch": "wrist watch gift box", "bags": "shopping bags", "bday": "indian woman birthday cake candles",
           "selfie": "indian girls friends selfie celebration", "smile": "indian woman smiling portrait happy"}
sig = lambda im: (lambda a: (a - a.mean()) / (a.std() + 1e-6))(np.asarray(im.convert("L").resize((24, 36)), np.float32))
credits, missing = {}, []
with httpx.Client(headers={"Authorization": f"Client-ID {KEY}", "Accept-Version": "v1"}, timeout=60) as c:
    for name, q in QUERIES.items():
        r = c.get("https://api.unsplash.com/search/photos", params={"query": q, "orientation": "portrait", "per_page": 8, "content_filter": "high"})
        r.raise_for_status()
        res = [(ph, sig(Image.open(io.BytesIO(c.get(ph["urls"]["thumb"], follow_redirects=True).content)))) for ph in r.json()["results"]]
        for i in range(6):
            f = OUT / f"{name}_{i}.jpg"
            if not f.exists(): continue
            s = sig(Image.open(f)); best = max(res, key=lambda x: float((x[1] * s).mean()))
            if float((best[1] * s).mean()) > 0.9:
                ph = best[0]; credits[f"{name}_{i}"] = {"by": ph["user"]["name"], "link": ph["links"]["html"]}
            else: missing.append(f"{name}_{i}")
        print(name, "ok")
(OUT / "credits.json").write_text(json.dumps(credits, indent=1), encoding="utf-8")
print(len(credits), "credits; not matched:", missing)
