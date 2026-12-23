"""Search Unsplash (thumbs only, no downloads) and draw a contact sheet with photographer names -> scratchpad/us/<tag>.jpg + .json"""
import io, json, re, sys, pathlib, httpx
from PIL import Image, ImageDraw
ROOT = pathlib.Path(__file__).resolve().parents[1]
KEY = re.search(r"^UNSPLASH_ACCESS_KEY=(.+)$", (ROOT.parents[1] / "backend/.env").read_text(), re.M).group(1).strip().strip('"')
OUT = pathlib.Path("C:/Users/HP/AppData/Local/Temp/claude/s/343962074782/scratchpad/us")
tag, q = sys.argv[1], sys.argv[2]
with httpx.Client(headers={"Authorization": f"Client-ID {KEY}", "Accept-Version": "v1"}, timeout=60) as c:
    if q.startswith("@"):
        r = c.get(f"https://api.unsplash.com/users/{q[1:]}/photos", params={"per_page": 30}); r.raise_for_status(); res = r.json()
    else:
        r = c.get("https://api.unsplash.com/search/photos", params={"query": q, "per_page": 30, "content_filter": "high"}); r.raise_for_status()
        res = r.json()["results"]
    sh = Image.new("RGB", (10 * 160, 3 * 230), "white"); d = ImageDraw.Draw(sh); meta = []
    for k, ph in enumerate(res):
        im = Image.open(io.BytesIO(c.get(ph["urls"]["thumb"], follow_redirects=True).content)).convert("RGB"); im.thumbnail((156, 200))
        x, y = (k % 10) * 160, (k // 10) * 230; sh.paste(im, (x + 2, y + 2)); d.text((x + 3, y + 205), f"{k} {ph['user']['username'][:18]}", fill="black")
        meta.append({"k": k, "id": ph["id"], "user": ph["user"]["username"], "name": ph["user"]["name"], "w": ph["width"], "h": ph["height"],
                     "raw": ph["urls"]["raw"], "dl": ph["links"]["download_location"], "link": ph["links"]["html"]})
sh.save(OUT / f"{tag}.jpg", quality=85); (OUT / f"{tag}.json").write_text(json.dumps(meta, indent=1))
print(tag, len(res))
