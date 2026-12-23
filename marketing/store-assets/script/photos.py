"""Download the picked Unsplash photos (Unsplash License; download_location pinged as the API rules ask).
Key read from backend/.env, never printed. -> photos/<name>.jpg + photos/credits.json"""
import json, re, pathlib, httpx
ROOT = pathlib.Path(__file__).resolve().parents[1]
KEY = re.search(r"^UNSPLASH_ACCESS_KEY=(.+)$", (ROOT.parents[1] / "backend/.env").read_text(), re.M).group(1).strip().strip('"')
PICK = {
 # the gift subject "Priya" (one person, one party)
 "p1": ("girlbday", 14), "p2": ("girlbday", 26), "p3": ("girlbday", 21), "p4": ("girlbday", 12), "p5": ("cake", 4),
 # template cards
 "b1": ("bday", 20), "b2": ("girlbday", 0), "b3": ("girlbday", 1), "b4": ("cake", 28), "b5": ("girlbday", 29), "b6": ("girlbday", 28),
 "c1": ("couple", 21), "c2": ("couple", 13), "c3": ("couple", 26), "c4": ("couple", 0), "c5": ("couple", 9), "c6": ("couple", 20),
 "a1": ("anniv", 6), "a2": ("anniv", 12), "a3": ("anniv", 17), "a4": ("couple", 17), "a5": ("family", 28), "a6": ("couple", 24),
 "f1": ("selfie", 7), "f2": ("selfie", 15), "f3": ("friends", 3), "f4": ("woman", 27), "f5": ("woman", 29), "f6": ("family", 19),
}
OUT = ROOT / "photos"; OUT.mkdir(exist_ok=True); credits = {}
with httpx.Client(headers={"Authorization": f"Client-ID {KEY}", "Accept-Version": "v1"}, timeout=90) as c:
    for name, (tag, i) in PICK.items():
        m = json.load(open(ROOT / "cache" / f"{tag}.json"))[i]
        f = OUT / f"{name}.jpg"
        if not f.exists():
            f.write_bytes(c.get(m["raw"], params={"w": 1400, "fm": "jpg", "q": 86}, follow_redirects=True).content)
            c.get(m["dl"])
        credits[name] = {"by": m["name"], "link": m["link"], "id": m["id"]}; print(name, end=" ")
(OUT / "credits.json").write_text(json.dumps(credits, indent=1), encoding="utf-8")
