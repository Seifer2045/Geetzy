"""v5 photos from Unsplash (picked with search.py): 10 couple-at-a-party photos for the real Camera Love Story gift + 2 extras for the
gallery scene. Unsplash License; download_location is pinged. Key read from backend/.env, never printed.
-> assets/photos/<name>.jpg + assets/photos/credits.json"""
import json, re, pathlib, httpx
ROOT = pathlib.Path(__file__).resolve().parents[1]
KEY = re.search(r"^UNSPLASH_ACCESS_KEY=(.+)$", (ROOT.parents[1] / "backend/.env").read_text(), re.M).group(1).strip().strip('"')
D = "C:/Users/HP/AppData/Local/Temp/claude/s/343962074782/scratchpad/us/"
PICK = [("dance", "c", 4), ("lights1", "c", 9), ("lights2", "c", 10), ("laugh1", "c", 24), ("laugh2", "d", 18), ("cake", "a", 15),
        ("party", "a", 26), ("highfive", "a", 27), ("selfie", "b", 11), ("kiss", "c", 20), ("x_fairy", "a", 12), ("x_hug", "d", 14)]
OUT = ROOT / "assets/photos"; OUT.mkdir(parents=True, exist_ok=True); credits = {}
with httpx.Client(headers={"Authorization": f"Client-ID {KEY}", "Accept-Version": "v1"}, timeout=90) as c:
    for name, f, i in PICK:
        m = json.load(open(D + f + ".json"))[i]
        (OUT / f"{name}.jpg").write_bytes(c.get(m["raw"], params={"w": 1600, "fm": "jpg", "q": 88}, follow_redirects=True).content)
        c.get(m["dl"])
        credits[name] = {"by": m["name"], "link": m["link"]}; print(name)
(OUT / "credits.json").write_text(json.dumps(credits, indent=1), encoding="utf-8")
