"""Promo v3 audio master: male Hinglish voice-over + party music (ducked under the voice) + SFX on the visual hits
+ a short sample of the REAL AI birthday song (the Priya gift's own song) during the music-choice scene.
Then -14 LUFS integrated, true peak <= -1.5 dBTP (two-pass loudnorm).
  python audio_master.py [--stems]   -> audio/master.wav (48 kHz, 24-bit, 45 s) [+ edit/stems/*.wav for FilmCraft]"""
import json, pathlib, re, subprocess, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = str(ROOT.parents[1] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
AUD = ROOT / "audio"
TL = json.load(open(ROOT / "script/timeline.json"))
SR, DUR = 48000, TL["duration"]
GIFT = ROOT.parent / "promo-v2/assets/gift/priya-hd.mp4"
SONG_SRC, SONG_LEN, SONG_AT = 2.1, 2.9, 24.2         # "Happy Birthday Priya, aaj jashn manao" (gift 2.1-5.0 s) while the AI phone plays it

# (sfx, time the LOUDEST moment lands on, gain dB) - times match render.py
CUES = [
    # S1 quick cuts
    ("card-flick", 0.55, -13), ("card-flick", 1.05, -13), ("card-flick", 1.55, -13), ("card-flick", 2.05, -13), ("card-flick", 2.6, -12),
    ("clock-tick", 3.2, -19),
    # S2 prints fly in, snap, become the gift
    ("whoosh-2", 4.15, -15), ("card-flick", 4.5, -16), ("card-flick", 4.8, -16), ("card-flick", 5.1, -16), ("whoosh-1", 5.75, -14),
    ("shimmer", 6.1, -13), ("confetti-pop", 6.5, -11), ("whoosh-2", 7.9, -16),
    # S3 logo + phone
    ("sparkle-chime", 9.15, -10), ("whoosh-1", 9.75, -14),
    # S4 template, photos, name
    ("tap-1", 11.6, -10), ("whoosh-2", 12.0, -18), ("tap-2", 13.37, -10), ("whoosh-1", 13.55, -16), ("tap-3", 15.63, -10),
    ("chip-pop", 15.95, -15), ("chip-pop", 16.15, -16), ("chip-pop", 16.35, -15), ("chip-pop", 16.55, -16), ("tap-1", 17.12, -10),
    # S5 AI song | own song
    ("tap-2", 19.6, -10), ("tap-3", 20.75, -10), ("shimmer", 21.2, -14), ("success-ding", 21.85, -12), ("whoosh-2", 22.3, -15),
    ("tap-1", 22.6, -11), ("tap-2", 22.95, -11),
    # S6 photos -> template -> making -> the screen opens into the video
    ("whoosh-1", 27.05, -14), ("card-flick", 27.35, -16), ("card-flick", 27.6, -16), ("card-flick", 27.85, -16), ("shimmer", 28.45, -14),
    ("whoosh-2", 29.1, -16), ("tap-3", 29.5, -10), ("success-ding", 30.8, -12), ("whoosh-1", 31.5, -12), ("confetti-pop", 31.75, -10),
    # S7 glimpses
    ("whoosh-2", 37.45, -16), ("whoosh-2", 38.1, -16), ("whoosh-2", 38.75, -16), ("whoosh-2", 39.35, -16),
    # S8 preview -> share
    ("whoosh-1", 40.0, -14), ("tap-1", 41.15, -10), ("tap-2", 41.5, -10), ("chip-pop", 41.6, -14), ("chip-pop", 41.72, -15),
    # S9 end card
    ("whoosh-1", 42.05, -14), ("sparkle-chime", 42.9, -10), ("confetti-pop", 43.35, -13),
]

def decode(path, start=0.0, dur=None):
    a = [FF, "-v", "error", "-ss", str(start)] + (["-t", str(dur)] if dur else []) + ["-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]
    return np.frombuffer(subprocess.run(a, capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).copy()

def place(buf, clip, t, gain_db=0.0):
    i = int(round(t * SR))
    if i < 0: clip, i = clip[-i:], 0
    n = min(len(clip), len(buf) - i)
    if n > 0: buf[i:i + n] += clip[:n] * 10 ** (gain_db / 20)

def peak_time(clip):
    env = np.abs(clip).max(1); k = int(0.01 * SR); env = np.convolve(env, np.ones(k) / k, "same")
    return float(np.argmax(env)) / SR

def write_wav(path, x):
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([FF, "-y", "-v", "error", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-", "-c:a", "pcm_f32le", str(path)],
                   input=x.astype(np.float32).tobytes(), check=True)

def ramp(t0, t1, n):
    tt = np.arange(n) / SR; k = np.clip((tt - t0) / max(1e-6, t1 - t0), 0, 1)
    return k * k * (3 - 2 * k)

def envelope(x, attack=0.02, release=0.30):
    env = np.abs(x).max(1); a, r = np.exp(-1 / (attack * SR)), np.exp(-1 / (release * SR))
    e = np.empty_like(env); s = 0.0
    for i, v in enumerate(env):
        s = a * s + (1 - a) * v if v > s else r * s + (1 - r) * v
        e[i] = s
    return e

def song_sample(N):
    g = np.zeros((N, 2), np.float32); clip = decode(GIFT, SONG_SRC, SONG_LEN); place(g, clip, SONG_AT)
    shape = ramp(SONG_AT, SONG_AT + 0.15, N) * (1 - ramp(SONG_AT + SONG_LEN - 0.6, SONG_AT + SONG_LEN, N))
    return g * shape[:, None] * 10 ** (-5 / 20)

def main(stems=False):
    N = int(DUR * SR)
    vo = np.zeros((N, 2), np.float32); v = decode(AUD / "vo-placed.wav"); vo[:min(N, len(v))] = v[:N]
    vo *= 10 ** (2 / 20)                                             # voice sits on top
    music = np.zeros((N, 2), np.float32); m = decode(AUD / "music.mp3"); music[:min(N, len(m))] = m[:N]
    music[: int(0.03 * SR)] *= np.linspace(0, 1, int(0.03 * SR))[:, None]
    fo = int(0.5 * SR); music[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 2
    talk = np.clip(envelope(vo) / 0.02, 0, 1)                         # 0 = silence, 1 = speaking
    song = song_sample(N)
    thin = ramp(SONG_AT - 0.1, SONG_AT + 0.2, N) * (1 - ramp(SONG_AT + SONG_LEN - 0.5, SONG_AT + SONG_LEN, N))
    music *= (10 ** (-9 * talk / 20) * 10 ** (-10 * thin / 20))[:, None]
    sfx = np.zeros((N, 2), np.float32); cache = {}
    for name, t, g in CUES:
        if name not in cache:
            c = decode(AUD / "sfx" / f"{name}.mp3"); cache[name] = (c, peak_time(c))
        c, pk = cache[name]; place(sfx, c, t - pk, g)
    music *= 10 ** (-6 / 20)
    mix = vo + music + sfx + song
    write_wav(AUD / "premaster.wav", mix)
    if stems:
        for k, x in (("music-ducked", music), ("ai-song-sample", song)):
            write_wav(ROOT / "edit" / "stems" / f"{k}.wav", x)
    p1 = subprocess.run([FF, "-v", "info", "-i", str(AUD / "premaster.wav"), "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                         "-f", "null", "-"], capture_output=True, text=True).stderr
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
