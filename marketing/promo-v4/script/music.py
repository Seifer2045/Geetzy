"""Promo v4 music: 45 s Bollywood party-pop instrumental, 126 BPM (ElevenLabs Music, composition plan timed to the 9 scenes)
+ a confetti-pop sound effect.   python music.py [music] [sfx]  -> audio/music.mp3, audio/music-plan.json, audio/sfx/confetti-pop.mp3"""
import json, pathlib, sys
from el import client

AUDIO = pathlib.Path(__file__).resolve().parents[1] / "audio"
GLOBAL = ["original contemporary Bollywood party-pop instrumental mixed with modern commercial electronic music", "126 BPM", "4/4",
          "F major", "energetic dhol percussion", "punchy electronic drums", "tight claps and snare", "rhythmic warm bass",
          "bright synthesizer melodies", "festive brass stabs", "Indian percussion fills", "catchy original hook",
          "clean punchy commercial mix", "no bass distortion", "headroom for a male voice-over", "instrumental"]
NEG = ["vocals", "lyrics", "spoken words", "choir", "chanting", "harsh distortion", "dubstep", "chaotic", "overcrowded mix"]
SECTIONS = [  # name, ms, positive, negative   (scene times in brackets)
    ("Curious start", 5000, ["light rhythmic percussion", "playful curious plucked pattern", "finger snaps and shaker",
                             "a cheeky questioning melody", "short riser in the last half second"], ["kick", "full drums", "bass"]),
    ("Build up", 7000, ["bass and beat enter on the first beat", "brighter synth elements", "dhol joins",
                        "anticipation building", "a bright brass stab at the start of the last 3 seconds"], []),
    ("Party groove", 8000, ["strong steady Bollywood party groove", "dhol rhythm", "bright synth plucks", "hook played softly",
                            "leaves room for a voice-over"], ["busy lead"]),
    ("Variation", 8000, ["small melodic variation", "drums thin out to kick, claps and dhol", "plucked hook answers itself",
                         "playful and light"], ["loud lead"]),
    ("Build", 5000, ["rhythmic build-up", "dhol rolls and percussion fills", "short rising riser", "claps on every beat in the last bar"], []),
    ("Full party", 7000, ["the strongest, catchiest celebratory section", "festive hook loud and proud", "brass stabs",
                          "full dhol and drums", "a birthday party in full swing"], []),
    ("Resolution", 8000, ["one big uplifting final F major chord with a brass and dhol hit on the very first beat of this section",
                          "the chord is held and keeps ringing with warm pads and a soft sparkle for the whole section",
                          "sound continues until the last second"], ["new melody", "silence", "early ending", "groove"]),
]
plan = {"positive_global_styles": GLOBAL, "negative_global_styles": NEG,
        "sections": [{"section_name": n, "positive_local_styles": pz, "negative_local_styles": ng, "duration_ms": d, "lines": []}
                     for n, d, pz, ng in SECTIONS]}
SFX = {"confetti-pop": ("a festive party popper burst with confetti falling, bright and short", 1.4),
       "chat-ping": ("a short soft modern phone message notification ping, clean, no voice", 0.6),
       "record-scratch": ("a quick playful vinyl record scratch freeze stop, comedic", 0.8)}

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
