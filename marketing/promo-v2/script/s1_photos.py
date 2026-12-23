"""S1 stock photos from Unsplash (Unsplash License; download_location is pinged as the API asks). Key read from backend/.env, never printed."""
import json, pathlib, re, httpx
ROOT = pathlib.Path(__file__).resolve().parents[1]
ENV = ROOT.parents[1] / "backend/.env"
KEY = re.search(r"^UNSPLASH_ACCESS_KEY=(.+)$", ENV.read_text(), re.M).group(1).strip().strip('"')
OUT = ROOT / "assets/s1"; OUT.mkdir(parents=True, exist_ok=True)
QUERIES = {"gift": "wrapped gift box ribbon", "flowers": "bouquet of flowers", "bags": "shopping bags",
           "card": "greeting card envelope", "scroll": "hand scrolling smartphone", "cake": "birthday cake candles"}
credits = {}
with httpx.Client(headers={"Authorization": f"Client-ID {KEY}", "Accept-Version": "v1"}, timeout=60) as c:
    for name, q in QUERIES.items():
        r = c.get("https://api.unsplash.com/search/photos", params={"query": q, "orientation": "portrait", "per_page": 4, "content_filter": "high"})
        r.raise_for_status()
        for i, ph in enumerate(r.json()["results"][:3]):
            img = c.get(ph["urls"]["raw"], params={"w": 1400, "fm": "jpg", "q": 85}, follow_redirects=True)
            (OUT / f"{name}_{i}.jpg").write_bytes(img.content)
            c.get(ph["links"]["download_location"])
            credits[f"{name}_{i}"] = {"by": ph["user"]["name"], "link": ph["links"]["html"]}
        print(name, "ok")
(OUT / "credits.json").write_text(json.dumps(credits, indent=1), encoding="utf-8")
