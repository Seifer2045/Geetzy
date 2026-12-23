"""List Indian-accent female voices: my voices + the shared library. Prints name, id, use case, preview URL."""
import json
from el import client

with client() as c:
    sub = c.get("/v1/user/subscription").json()
    print("PLAN", sub.get("tier"), "chars used", sub.get("character_count"), "/", sub.get("character_limit"))
    mine = c.get("/v2/voices", params={"page_size": 100}).json().get("voices", [])
    print("MY VOICES:", len(mine))
    for v in mine:
        l = v.get("labels") or {}
        if "indian" in json.dumps(l).lower() or l.get("gender") == "female":
            print(" mine", v["name"], v["voice_id"], l, sep=" | ")
    for uc in ("narrative_story", "advertisement", "informative_educational", "conversational"):
        r = c.get("/v1/shared-voices", params={"accent": "indian", "gender": "female", "language": "en",
                                               "use_cases": uc, "page_size": 12, "sort": "trending"}).json()
        for v in r.get("voices", []):
            print(uc[:6], v["name"], v["voice_id"], v.get("public_owner_id"), v.get("age"), v.get("descriptive"),
                  v.get("usage_character_count_1y"), v.get("preview_url"), sep=" | ")
