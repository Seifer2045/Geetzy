"""List ElevenLabs shared voices (female, Hindi) to pick candidates. Prints id, name, accent, age, use case, descriptive text."""
import sys
from el import client
with client(60) as c:
    seen = set()
    for q in sys.argv[1:] or ["hinglish", "hindi", "ad", "warm"]:
        r = c.get("/v1/shared-voices", params={"gender": "female", "language": "hi", "search": q, "page_size": 40, "sort": "usage_character_count_1y"})
        for v in r.json().get("voices", []):
            if v["voice_id"] in seen: continue
            seen.add(v["voice_id"])
            print(v["voice_id"], "|", v["name"][:45], "|", v.get("accent"), "|", v.get("age"), "|", v.get("use_case"), "|",
                  (v.get("description") or "")[:110].replace("\n", " "))
