"""Promo v2 audio master: placed voice-over + music bed (ducked under the voice) + SFX on the visual hits
+ the real gift's own song while it plays big in S6. Then -14 LUFS integrated, true peak <= -1.5 dBTP (two-pass loudnorm).

  python audio_master.py            -> audio/master.wav (48 kHz, 24-bit, 55 s)
"""
import json, pathlib, re, subprocess, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
FF = str(REPO / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
AUD = ROOT / "audio"
TL = json.load(open(ROOT / "script/timeline.json"))
SR, DUR = 48000, TL["duration"]

# the real gift plays big from t = 36.6 (render.py: seq("gift_big", t - 36.6 + 0.3)) -> its audio starts at file 0 on t = 36.3
GIFT_T0, GIFT_IN, GIFT_OUT = 36.3, 36.6, 41.45
VO_END_S6 = 39.88                                     # the S6 line ends here; the gift's song comes up after it

# (sfx, time the LOUDEST moment of the sound lands on, gain dB) - times match render.py
CUES = [
    # S1 quick cuts + the question
    ("card-flick", 0.05, -12), ("card-flick", 1.12, -12), ("card-flick", 2.32, -12), ("card-flick", 2.87, -13),
    ("card-flick", 3.37, -13), ("card-flick", 3.87, -13), ("clock-tick", 5.2, -17), ("clock-tick", 7.0, -18),
    ("riser-hit", 10.3, -9),
    # S2 gift opens, photos fly out, montage -> phone
    ("gift-open", 11.45, -8), ("whoosh-2", 11.7, -15), ("whoosh-2", 12.2, -16), ("shimmer", 13.6, -12),
    # S3 logo
    ("whoosh-1", 16.1, -12), ("sparkle-chime", 17.25, -9),
    # S4 template, photos, personalise
    ("whoosh-2", 18.6, -14), ("tap-1", 19.72, -10),
    ("chip-pop", 20.75, -15), ("chip-pop", 20.95, -16), ("chip-pop", 21.15, -15), ("chip-pop", 21.35, -16),
    ("tap-2", 21.92, -10), ("tap-3", 24.75, -10), ("chip-pop", 24.8, -13), ("tap-1", 25.3, -10),
    # S5 AI song | own song
    ("tap-2", 26.35, -10), ("tap-3", 27.15, -10), ("chip-pop", 27.2, -13), ("tap-1", 28.1, -10), ("shimmer", 28.7, -13),
    ("whoosh-2", 28.95, -14), ("success-ding", 29.75, -11), ("tap-2", 30.25, -10), ("tap-3", 30.7, -10), ("whoosh-1", 32.45, -12),
    # S6 making -> the gift plays big
    ("clock-tick", 34.3, -18), ("clock-tick", 35.0, -18), ("success-ding", 36.25, -10), ("whoosh-1", 36.45, -12),
    # S7 cover-flow of finished videos
    ("whoosh-2", 42.2, -15), ("whoosh-2", 43.25, -15), ("whoosh-2", 44.2, -15), ("whoosh-2", 45.15, -15), ("whoosh-2", 46.15, -15),
    # S8 preview -> share
    ("whoosh-1", 46.8, -12), ("tap-1", 49.15, -10), ("tap-2", 49.6, -10), ("chip-pop", 49.75, -13), ("chip-pop", 49.85, -14),
    # S9 end card
    ("whoosh-1", 50.6, -12), ("sparkle-chime", 51.75, -9),
]

def decode(path, start=0.0):
    raw = subprocess.run([FF, "-v", "error", "-ss", str(start), "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()

def place(buf, clip, t, gain_db=0.0):
    i = int(round(t * SR))
    if i < 0: clip, i = clip[-i:], 0
    n = min(len(clip), len(buf) - i)
    if n > 0: buf[i:i + n] += clip[:n] * 10 ** (gain_db / 20)

def peak_time(clip):
    env = np.abs(clip).max(1)
    k = int(0.01 * SR); env = np.convolve(env, np.ones(k) / k, "same")
    return float(np.argmax(env)) / SR

def write_wav(path, x):
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([FF, "-y", "-v", "error", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-", "-c:a", "pcm_f32le", str(path)],
                   input=x.astype(np.float32).tobytes(), check=True)

def ramp(t0, t1, n):
    """0 before t0, 1 after t1, smooth in between (per sample)."""
    tt = np.arange(n) / SR
    k = np.clip((tt - t0) / max(1e-6, t1 - t0), 0, 1)
    return k * k * (3 - 2 * k)

def envelope(x, attack=0.02, release=0.30):
    env = np.abs(x).max(1)
    a, r = np.exp(-1 / (attack * SR)), np.exp(-1 / (release * SR))
    e = np.empty_like(env); s = 0.0
    for i, v in enumerate(env):
        s = a * s + (1 - a) * v if v > s else r * s + (1 - r) * v
        e[i] = s
    return e

def gift_track(N):
    """The finished gift's own audio (its song + spoken name), under the voice first, then up on its own."""
    g = np.zeros((N, 2), np.float32)
    clip = decode(ROOT / "assets/gift/priya-hd.mp4")
    place(g, clip, GIFT_T0)
    lvl = 10 ** (-16 / 20) + (10 ** (-5 / 20) - 10 ** (-16 / 20)) * ramp(VO_END_S6 - 0.1, VO_END_S6 + 0.5, N)
    shape = ramp(GIFT_IN, GIFT_IN + 0.35, N) * (1 - ramp(GIFT_OUT - 0.45, GIFT_OUT, N))
    return g * (lvl * shape)[:, None]

def main(stems=False):
    N = int(DUR * SR)
    vo = np.zeros((N, 2), np.float32); v = decode(AUD / "vo-placed.wav"); vo[:min(N, len(v))] = v[:N]
    music = np.zeros((N, 2), np.float32); m = decode(AUD / "music.mp3", TL["music_trim_start"]); music[:min(N, len(m))] = m[:N]
    music[: int(0.05 * SR)] *= np.linspace(0, 1, int(0.05 * SR))[:, None]
    fo = int(1.4 * SR); music[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 2

    talk = np.clip(envelope(vo) / 0.02, 0, 1)                       # 0 = silence, 1 = speaking
    gift = gift_track(N)
    # music: -8 dB under the voice, and another -9 dB while the gift's own song is up (its breakdown section)
    thin = ramp(GIFT_IN, GIFT_IN + 0.4, N) * (1 - ramp(GIFT_OUT - 0.3, GIFT_OUT + 0.2, N))
    music *= (10 ** (-8 * talk / 20) * 10 ** (-9 * thin / 20))[:, None]

    sfx = np.zeros((N, 2), np.float32); cache = {}
    for name, t, g in CUES:
        if name not in cache:
            c = decode(AUD / "sfx" / f"{name}.mp3"); cache[name] = (c, peak_time(c))
        c, pk = cache[name]
        place(sfx, c, t - pk, g)

    music *= 10 ** (-7 / 20)
    mix = vo + music + sfx + gift
    write_wav(AUD / "premaster.wav", mix)
    if stems:                                                       # for the FilmCraft timeline
        for k, x in (("music-ducked", music), ("gift-audio", gift)):
            write_wav(ROOT / "edit" / "stems" / f"{k}.wav", x)

    p1 = subprocess.run([FF, "-v", "info", "-i", str(AUD / "premaster.wav"), "-af",
                         "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    j = json.loads(p1[p1.rindex("{"):p1.rindex("}") + 1])
    af = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:"
          f"measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000")
    subprocess.run([FF, "-y", "-v", "error", "-i", str(AUD / "premaster.wav"), "-af", af, "-c:a", "pcm_s24le", "-ar", "48000",
                    "-t", str(DUR), str(AUD / "master.wav")], check=True)
    chk = subprocess.run([FF, "-v", "info", "-i", str(AUD / "master.wav"), "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    print("input:", j["input_i"], "LUFS", j["input_tp"], "dBTP")
    print(re.sub(r"\n\s*\n", "\n", chk[chk.rindex("Summary:"):]))

if __name__ == "__main__":
    main(stems="--stems" in sys.argv)
