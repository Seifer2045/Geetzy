"""Search Unsplash and make contact sheets so photos can be picked by eye. Key read from backend/.env, never printed.
usage: python search.py <tag> "<query>" [<tag> "<query>" ...]  -> cache/<tag>.json + cache/<tag>.jpg"""
import io, json, re, sys, pathlib, httpx
from PIL import Image, ImageDraw
ROOT = pathlib.Path(__file__).resolve().parents[1]
KEY = re.search(r"^UNSPLASH_ACCESS_KEY=(.+)$", (ROOT.parents[1] / "backend/.env").read_text(), re.M).group(1).strip().strip('"')
C = ROOT / "cache"; C.mkdir(exist_ok=True)
args = sys.argv[1:]
with httpx.Client(headers={"Authorization": f"Client-ID {KEY}", "Accept-Version": "v1"}, timeout=60) as c:
    for tag, q in zip(args[::2], args[1::2]):
        r = c.get("https://api.unsplash.com/search/photos", params={"query": q, "per_page": 30, "content_filter": "high"}); r.raise_for_status()
        res = [{"id": p["id"], "raw": p["urls"]["raw"], "thumb": p["urls"]["thumb"], "dl": p["links"]["download_location"],
                "name": p["user"]["name"], "link": p["links"]["html"], "w": p["width"], "h": p["height"]} for p in r.json()["results"]]
        json.dump(res, open(C / f"{tag}.json", "w"), indent=1)
        sheet = Image.new("RGB", (6 * 200, 5 * 230), "black"); d = ImageDraw.Draw(sheet)
        for i, p in enumerate(res):
            im = Image.open(io.BytesIO(c.get(p["thumb"]).content)).convert("RGB"); im.thumbnail((196, 210))
            x, y = (i % 6) * 200, (i // 6) * 230; sheet.paste(im, (x + 2, y + 2)); d.text((x + 4, y + 214), f"{i}", fill="yellow")
        sheet.save(C / f"{tag}.jpg", quality=80); print(tag, len(res))
