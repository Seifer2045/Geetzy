"""Promo v4 audio master: male Hinglish voice-over + party music (ducked under the voice, a record-scratch stop at "Ruko!")
+ SFX on the visual hits + the REAL AI birthday song of the gift, in sync with the hero video in S7.
Then -14 LUFS integrated, true peak <= -1.5 dBTP (two-pass loudnorm).
  python audio_master.py [--stems]   -> audio/master.wav (48 kHz, 24-bit, 45 s) [+ edit/stems/*.wav for FilmCraft]"""
import json, pathlib, re, subprocess, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = str(ROOT.parents[1] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
AUD = ROOT / "audio"
TL = json.load(open(ROOT / "script/timeline.json"))
SR, DUR = 48000, TL["duration"]
GIFT = ROOT.parent / "promo-v2/assets/gift/priya-hd.mp4"   # the real HD gift shown in S7 (Birthday Pop Collage)
SONG_AT, SONG_SRC, SONG_LEN = 37.05, 2.1, 2.95         # = render.py hero_t(): gift 2.1 s ("Happy Birthday Priya ...") at 37.05 s
MOFF = TL.get("music_offset", 0.0)
STOP = (4.9, 5.32)                                    # music cut by the record scratch

# (sfx, time the LOUDEST moment lands on, gain dB) - times match render.py
CUES = [
    # S1 group chat, gift panic, record scratch
    ("chat-ping", 0.25, -12), ("chat-ping", 0.8, -12), ("chat-ping", 1.35, -12),
    ("card-flick", 1.95, -13), ("card-flick", 2.45, -13), ("card-flick", 2.75, -14), ("card-flick", 3.05, -14), ("card-flick", 3.35, -14),
    ("card-flick", 3.65, -13), ("clock-tick", 4.2, -18), ("record-scratch", 4.9, -8),
    # S2 Ruko! photos -> montage -> the real video
    ("shimmer", 5.35, -12), ("card-flick", 5.8, -16), ("card-flick", 5.95, -16), ("card-flick", 6.1, -16), ("card-flick", 6.25, -16),
    ("whoosh-1", 6.7, -14), ("confetti-pop", 7.4, -11), ("shimmer", 7.5, -15),
    # S3 logo + phone
    ("sparkle-chime", 9.15, -10), ("whoosh-1", 10.6, -14),
    # S4 template, photos, name
    ("tap-1", 12.35, -10), ("whoosh-2", 12.6, -18), ("tap-2", 13.85, -11), ("whoosh-2", 14.45, -17), ("whoosh-1", 15.35, -16),
    ("chip-pop", 15.55, -15), ("chip-pop", 15.73, -16), ("chip-pop", 15.91, -15), ("chip-pop", 16.09, -16), ("tap-3", 16.65, -10),
    ("tap-1", 19.35, -10), ("chip-pop", 19.42, -15),
    # S5 AI song | own song
    ("tap-2", 20.4, -10), ("chip-pop", 20.45, -16), ("tap-3", 21.3, -10), ("tap-1", 21.95, -10), ("shimmer", 22.3, -14),
    ("success-ding", 23.05, -12), ("whoosh-2", 23.8, -15), ("tap-2", 24.72, -11), ("tap-1", 25.6, -12), ("tap-3", 26.03, -11),
    ("whoosh-1", 26.5, -17), ("tap-2", 26.75, -11), ("sparkle-chime", 26.9, -16),
    # S6 photos + name + song -> one video; the real making screen
    ("whoosh-1", 27.95, -15), ("card-flick", 27.95, -16), ("card-flick", 28.03, -16), ("card-flick", 28.11, -16), ("chip-pop", 28.15, -14),
    ("whoosh-2", 28.6, -14), ("shimmer", 28.9, -12), ("whoosh-1", 29.65, -15), ("tap-3", 29.95, -10), ("success-ding", 32.1, -12),
    ("whoosh-1", 32.6, -13),
    # S7 reveal + glimpses
    ("confetti-pop", 32.95, -10), ("whoosh-2", 38.35, -16), ("whoosh-2", 38.8, -16), ("whoosh-2", 39.25, -16), ("whoosh-2", 39.65, -16),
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
    return g * shape[:, None] * 10 ** (-3 / 20)

def main(stems=False):
    N = int(DUR * SR)
    vo = np.zeros((N, 2), np.float32); v = decode(AUD / "vo-placed.wav"); vo[:min(N, len(v))] = v[:N]
    vo *= 10 ** (2 / 20)                                             # voice sits on top
    music = np.zeros((N, 2), np.float32); m = decode(AUD / "music.mp3", MOFF); music[:min(N, len(m))] = m[:N]
    stop = 1 - ramp(STOP[0] - 0.02, STOP[0] + 0.03, N) * (1 - ramp(STOP[1], STOP[1] + 0.25, N))
    music *= stop[:, None]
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
