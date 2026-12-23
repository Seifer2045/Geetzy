"""Music bed (ElevenLabs Music, backend key) + sound effects (promo key)."""
import pathlib, sys
from el import client

AUDIO = pathlib.Path(__file__).resolve().parents[1] / "audio"
(AUDIO / "sfx").mkdir(parents=True, exist_ok=True)

MUSIC_PROMPT = (
    "Premium cinematic tech-launch underscore for a 9:16 app advert, exactly 100 BPM, 4/4, key of D major. "
    "Warm modern pop with a light Indian touch: a soft santoor pluck motif, airy synth pads, gentle felt piano, "
    "subtle finger snaps and claps, a soft round kick entering at 4 seconds. Uplifting, elegant, optimistic, "
    "never busy, leaves room for a voice-over. Structure: 0-4 s airy intro with a rising swell; 4-11 s motif with "
    "light groove; 11-20 s fuller groove with a gentle lift; 20-33 s steady confident groove; 33-38 s small lift "
    "into a clean resolving final chord at 38 s that rings out to 40 s. Instrumental only, no vocals, no choir, "
    "polished studio mix, wide stereo, controlled low end."
)

SFX = {  # name: (prompt, seconds)
    "riser-hit": ("short cinematic soft riser into a deep sub-bass impact, premium tech advert, clean, no reverb tail", 1.6),
    "whoosh-1": ("soft airy whoosh transition, smooth and premium, short", 0.8),
    "whoosh-2": ("quick light swish transition, subtle, premium app advert", 0.6),
    "tap-1": ("single soft UI tap click on a glass phone screen, clean, subtle", 0.5),
    "tap-2": ("soft muted user interface tap, crisp and gentle", 0.5),
    "tap-3": ("gentle digital touch click, modern app, very short", 0.5),
    "chip-pop": ("tiny soft bubbly pop, selecting an option in an app, subtle and pleasant", 0.5),
    "sparkle-chime": ("delicate magical sparkle chime, single bright shimmer, logo reveal, premium", 1.2),
    "clock-tick": ("soft clock ticking, four light ticks, modern and clean", 1.5),
    "success-ding": ("soft pleasant success ding, modern notification, warm, not cartoonish", 1.0),
    "shimmer": ("soft gentle shimmer swell, elegant and warm, subtle sparkle", 1.2),
    "confetti-pop": ("soft party popper pop with light falling confetti rustle, gentle, premium", 1.2),
}

which = sys.argv[1:] or ["music", "sfx"]
if "music" in which:
    with client(timeout=600, key_name="ELEVENLABS_PROMO_KEY") as c:
        for fmt in ("mp3_44100_192", "mp3_44100_128"):
            r = c.post("/v1/music", params={"output_format": fmt},
                       json={"prompt": MUSIC_PROMPT, "music_length_ms": 40000, "model_id": "music_v1", "force_instrumental": True})
            if r.status_code == 200:
                (AUDIO / "music.mp3").write_bytes(r.content); print("music ok", fmt, len(r.content) // 1024, "KB"); break
            print("music", fmt, r.status_code, r.text[:300])
if "sfx" in which:
    with client(timeout=120) as c:
        for name, (prompt, sec) in SFX.items():
            r = c.post("/v1/sound-generation", json={"text": prompt, "duration_seconds": sec, "prompt_influence": 0.5})
            if r.status_code != 200:
                print(name, "FAILED", r.status_code, r.text[:200]); continue
            (AUDIO / "sfx" / f"{name}.mp3").write_bytes(r.content); print("sfx", name, "ok")
