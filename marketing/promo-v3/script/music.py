"""Promo v3 music: 45 s Bollywood-pop birthday party instrumental (ElevenLabs Music, composition plan timed to the 9 scenes)
+ a confetti-pop sound effect.   python music.py [music] [sfx]  -> audio/music.mp3, audio/music-plan.json, audio/sfx/confetti-pop.mp3"""
import json, pathlib, sys
from el import client

AUDIO = pathlib.Path(__file__).resolve().parents[1] / "audio"
GLOBAL = ["original modern Bollywood pop birthday party instrumental", "122 BPM", "4/4", "E major", "Indian dhol percussion",
          "punchy warm electronic kick", "tight claps and snare", "energetic warm bass groove", "bright synth plucks",
          "festive melodic hook", "short celebratory brass stabs", "uplifting chord progression", "clean modern commercial mix",
          "headroom for a voice-over", "instrumental"]
NEG = ["vocals", "lyrics", "spoken words", "choir", "chanting", "harsh distortion", "dubstep", "generic EDM drop", "overcrowded mix"]
SECTIONS = [  # name, ms, positive, negative   (scene times in brackets)
    ("Curious intro", 4000, ["intriguing rhythmic pluck pattern", "light shaker and finger snaps", "a question in the melody",
                             "soft riser in the last second"], ["kick", "full drums", "bass"]),
    ("Beat enters", 4000, ["dhol and kick enter on the first beat", "warm bass", "claps", "celebratory energy rising"], []),
    ("Reveal", 3000, ["a bright brass stab and sparkle on the first beat", "short dhol fill", "groove continues"], []),
    ("Groove", 8000, ["steady party groove", "dhol rhythm", "bright synth plucks", "festive hook played softly",
                      "leaves room for a voice-over"], ["busy lead"]),
    ("Variation", 8000, ["small musical variation", "drums thin out to kick and claps", "plucked hook answers itself",
                         "a short transition fill at the end"], ["loud lead"]),
    ("Build", 6000, ["energy builds", "dhol rolls", "rising synth", "claps on every beat in the last bar"], []),
    ("Peak celebration", 7000, ["the strongest, catchiest full party groove", "festive hook loud and proud", "brass stabs",
                                 "full dhol and drums", "joyful"], []),
    ("Finish", 8000, ["one big uplifting final E major chord with a brass and dhol hit on the very first beat of this section",
                      "the chord is held and keeps ringing with warm pads and a soft sparkle for the whole section",
                      "sound continues until the last second"], ["new melody", "silence", "early ending", "groove"]),
]
plan = {"positive_global_styles": GLOBAL, "negative_global_styles": NEG,
        "sections": [{"section_name": n, "positive_local_styles": pz, "negative_local_styles": ng, "duration_ms": d, "lines": []}
                     for n, d, pz, ng in SECTIONS]}
SFX = {"confetti-pop": ("a festive party popper burst with confetti falling, bright and short", 1.4)}

if __name__ == "__main__":
    what = sys.argv[1:] or ["music", "sfx"]
    with client(timeout=600) as c:
        if "music" in what:
            print("plan length", sum(s["duration_ms"] for s in plan["sections"]) / 1000, "s")
            r = c.post("/v1/music", params={"output_format": "mp3_44100_128"}, json={"composition_plan": plan, "model_id": "music_v1"})
            print("music", r.status_code, "" if r.status_code == 200 else r.text[:400])
            if r.status_code == 200:
                (AUDIO / "music.mp3").write_bytes(r.content); (AUDIO / "music-plan.json").write_text(json.dumps(plan, indent=1))
        if "sfx" in what:
            for name, (prompt, sec) in SFX.items():
                r = c.post("/v1/sound-generation", json={"text": prompt, "duration_seconds": sec, "prompt_influence": 0.5})
                print(name, r.status_code, "" if r.status_code == 200 else r.text[:200])
                if r.status_code == 200: (AUDIO / "sfx" / f"{name}.mp3").write_bytes(r.content)
