"""Music take 2: ElevenLabs Music with a composition plan timed to the scenes (100 BPM, 0.6 s/beat, 16 bars = 38.4 s)."""
import json, pathlib
from el import client

AUDIO = pathlib.Path(__file__).resolve().parents[1] / "audio"
GLOBAL = ["premium cinematic tech-launch advert underscore", "100 BPM", "4/4", "D major",
          "warm modern pop with a light Indian touch", "soft santoor pluck motif", "airy synth pads", "gentle felt piano",
          "polished studio mix", "wide stereo", "controlled low end", "instrumental", "uplifting and elegant"]
NEG = ["vocals", "choir", "spoken words", "fade in", "silence", "harsh distortion", "aggressive drums", "cheesy"]
SECTIONS = [  # durations follow the scene plan in script.md (beats of 0.6 s)
    ("Hook", 3600, ["starts instantly at full presence, no fade in", "shimmering pad and santoor motif from the first beat",
                    "soft riser landing on a deep sub hit at beat 2"], ["quiet intro"]),
    ("Reveal", 3000, ["sparkling bell accent", "short breath, pads only, then the motif returns"], ["drums"]),
    ("Groove A", 4800, ["light groove", "soft round kick", "finger snaps", "santoor motif"], []),
    ("Lift", 8400, ["fuller groove with a gentle lift", "claps on 2 and 4", "piano chords", "warm bass"], []),
    ("Groove B", 13800, ["steady confident groove", "bright plucks", "same energy as Lift, never busier", "leaves room for a voice-over"], []),
    ("Finale", 4800, ["small lift for the last bars", "ends on one clean, resolving final D major chord at 2.4 seconds into this section",
                      "the chord rings out naturally to the end"], ["fade out early", "new melody"]),
]
plan = {"positive_global_styles": GLOBAL, "negative_global_styles": NEG,
        "sections": [{"section_name": n, "positive_local_styles": p, "negative_local_styles": ng, "duration_ms": d, "lines": []}
                     for n, d, p, ng in SECTIONS]}
print("plan length", sum(s["duration_ms"] for s in plan["sections"]) / 1000, "s")
with client(timeout=600) as c:
    r = c.post("/v1/music", params={"output_format": "mp3_44100_192"},
               json={"composition_plan": plan, "model_id": "music_v1"})
    print(r.status_code, "" if r.status_code == 200 else r.text[:500])
    if r.status_code == 200:
        (AUDIO / "music.mp3").write_bytes(r.content)
        (AUDIO / "music-plan.json").write_text(json.dumps(plan, indent=1))
