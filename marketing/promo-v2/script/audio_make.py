"""Promo v2 music (ElevenLabs Music, composition plan timed to the 9 scenes, 100 BPM) + 2 new sound effects."""
import json, pathlib, sys
from el import client

AUDIO = pathlib.Path(__file__).resolve().parents[1] / "audio"
GLOBAL = ["premium emotional brand film underscore", "100 BPM", "4/4", "D major", "modern pop with a light Indian touch",
          "soft santoor pluck motif", "warm felt piano", "airy synth pads", "polished studio mix", "wide stereo",
          "controlled low end", "instrumental"]
NEG = ["vocals", "choir", "spoken words", "harsh distortion", "aggressive drums", "cheesy", "dubstep"]
SECTIONS = [
    ("Question", 10200, ["curious and gently emotional", "sparse felt piano notes", "soft ticking pluck pattern",
                         "a little suspense", "slow swell riser in the last two seconds", "ends on an open, unresolved chord"],
     ["drums", "full band", "happy"]),
    ("Warmth", 5400, ["warm pads bloom", "santoor motif enters", "hopeful", "soft heartbeat kick"], ["busy drums"]),
    ("Reveal", 3000, ["a short breath, then a sparkling bell accent with a deep soft sub hit", "airy pad tail"], ["drums"]),
    ("Groove A", 7000, ["light uplifting groove", "soft round kick", "finger snaps", "santoor motif"], []),
    ("Groove B", 8400, ["fuller groove with a gentle lift", "claps on 2 and 4", "piano chords", "warm bass",
                         "leaves room for a voice-over"], []),
    ("Breakdown", 7400, ["drums drop out", "pads and piano only", "tender and emotional", "quiet, leaves room for another song on top"],
     ["drums", "loud"]),
    ("Celebration", 9200, ["uplifting full groove returns", "bright plucks and claps", "joyful but elegant"], []),
    ("Resolution", 4400, ["one clean resolving final D major chord on the first beat", "the chord rings out naturally to the end"],
     ["new melody", "drums"]),
]
plan = {"positive_global_styles": GLOBAL, "negative_global_styles": NEG,
        "sections": [{"section_name": n, "positive_local_styles": p, "negative_local_styles": ng, "duration_ms": d, "lines": []}
                     for n, d, p, ng in SECTIONS]}
SFX = {"gift-open": ("a gift box lid lifting off with soft paper rustle and a magical warm shimmer", 2.0),
       "card-flick": ("a quick soft whoosh flick of a photo card, short and clean", 0.6)}
if __name__ == "__main__":
    what = sys.argv[1:] or ["music", "sfx"]
    with client(timeout=600) as c:
        if "music" in what:
            print("plan length", sum(s["duration_ms"] for s in plan["sections"]) / 1000, "s")
            r = c.post("/v1/music", params={"output_format": "mp3_44100_192"}, json={"composition_plan": plan, "model_id": "music_v1"})
            print("music", r.status_code, "" if r.status_code == 200 else r.text[:400])
            if r.status_code == 200:
                (AUDIO / "music.mp3").write_bytes(r.content); (AUDIO / "music-plan.json").write_text(json.dumps(plan, indent=1))
        if "sfx" in what:
            for name, (prompt, sec) in SFX.items():
                r = c.post("/v1/sound-generation", json={"text": prompt, "duration_seconds": sec, "prompt_influence": 0.5})
                print(name, r.status_code, "" if r.status_code == 200 else r.text[:200])
                if r.status_code == 200: (AUDIO / "sfx" / f"{name}.mp3").write_bytes(r.content)
