"""Promo v5 music: 45 s modern Bollywood romantic pop x party-pop instrumental, 118 BPM (ElevenLabs Music, composition plan timed
to the 9 scenes) + camera sound effects.   python music.py [music] [sfx]  -> audio/music.mp3, audio/music-plan.json, audio/sfx/*.mp3"""
import json, pathlib, sys
from el import client

AUDIO = pathlib.Path(__file__).resolve().parents[1] / "audio"
GLOBAL = ["original modern Bollywood romantic pop mixed with contemporary party-pop production", "118 BPM", "4/4", "A major",
          "soft but punchy electronic drums", "warm rhythmic bass", "light dhol percussion", "finger snaps and claps",
          "bright synth plucks", "airy synthesizer pads", "subtle piano accents", "catchy original instrumental melodic motif",
          "romantic, youthful, playful, happy, nostalgic and warm", "polished modern commercial mix", "gentle low end",
          "smooth highs", "headroom for a female voice-over", "instrumental"]
NEG = ["vocals", "lyrics", "singing", "spoken words", "choir", "humming", "sad", "melancholic", "aggressive nightclub",
       "harsh highs", "heavy sub bass", "distortion", "dubstep", "chaotic"]
SECTIONS = [  # name, ms, positive, negative   (scene times in brackets)
    ("Curious start", 5000, ["subtle rhythmic pattern of finger snaps and a soft muted pluck", "a light sparkling camera-flash-like accent",
                             "airy pad", "curious and playful", "short soft riser in the last half second"], ["kick", "full drums", "bass"]),
    ("Groove arrives", 7000, ["the rhythmic groove enters on the first beat", "warm bass", "soft electronic drums",
                              "warm piano chords", "the melodic motif is introduced gently"], ["loud lead"]),
    ("Main beat", 9000, ["the main beat", "soft dhol percussion", "warm bass", "bright synth plucks play the motif",
                         "claps on 2 and 4", "steady and happy", "leaves room for a voice-over"], ["busy lead"]),
    ("Memories", 6000, ["slightly softer melodic section", "drums thin out to kick, snaps and light dhol", "piano and pads carry the motif",
                        "tender and nostalgic but still happy"], ["sad", "loud drums"]),
    ("Build", 5000, ["rhythmic build-up", "dhol rolls and claps", "plucks rise", "a short riser into the next section"], []),
    ("Memory comes alive", 8000, ["the most uplifting and beautiful section", "full motif on bright synths and piano",
                                  "full drums, dhol and bass", "romantic party joy, a special memory coming alive"], []),
    ("Resolution", 5000, ["a warm uplifting resolution", "the motif one last time, softly", "ends on one clean final A major chord",
                          "the chord rings out to the very end"], ["new melody", "abrupt ending", "silence"]),
]
plan = {"positive_global_styles": GLOBAL, "negative_global_styles": NEG,
        "sections": [{"section_name": n, "positive_local_styles": pz, "negative_local_styles": ng, "duration_ms": d, "lines": []}
                     for n, d, pz, ng in SECTIONS]}
SFX = {"camera-shutter": ("a crisp DSLR camera shutter click, single shot, clean, no voice", 0.5),
       "camera-burst": ("a fast burst of three camera shutter clicks, crisp, clean", 0.8),
       "flash-whine": ("a vintage camera flash charging whine followed by a soft flash pop", 1.2),
       "film-wind": ("a short film camera advance lever wind, mechanical click and ratchet", 0.6)}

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
