"""Promo v5 audio master: female Hinglish voice-over + romantic party-pop music (ducked under the voice, lifted for the
hero in S7) + camera / UI sound effects on the visual hits. No song from the template: its preview soundtrack is a sung song
taken from a reference video (copyright unknown), so the hero plays over our own ElevenLabs music.
Then -14 LUFS integrated, true peak <= -1.5 dBTP (two-pass loudnorm).
  python audio_master.py [--stems]   -> audio/master.wav (48 kHz, 24-bit, 45 s) [+ edit/stems/*.wav for FilmCraft]"""
import json, pathlib, re, subprocess, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = str(ROOT.parents[1] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
AUD = ROOT / "audio"
TL = json.load(open(ROOT / "script/timeline.json"))
SR, DUR = 48000, TL["duration"]
MOFF = TL.get("music_offset", 0.0)
LIFT = (36.5, 39.85)                                   # hero: music up, no voice

# (sfx, time the LOUDEST moment lands on, gain dB) - times match render.py
CUES = [
    # S1 gallery -> photos with a shutter on every cut -> freeze
    ("tap-1", 1.0, -12), ("camera-shutter", 1.3, -9), ("camera-shutter", 1.78, -10), ("camera-shutter", 2.24, -10),
    ("camera-shutter", 2.7, -10), ("camera-shutter", 3.16, -10), ("camera-shutter", 3.62, -10), ("flash-whine", 4.3, -11),
    ("camera-shutter", 4.3, -7), ("film-wind", 4.75, -12),
    # S2 floating frames -> collage -> video glimpse
    ("card-flick", 5.05, -16), ("card-flick", 5.2, -16), ("card-flick", 5.35, -16), ("card-flick", 5.5, -16), ("shimmer", 5.3, -15),
    ("whoosh-1", 6.85, -14), ("camera-shutter", 7.7, -11), ("shimmer", 7.75, -14),
    # S3 logo + phone
    ("sparkle-chime", 9.15, -10), ("whoosh-1", 10.6, -14),
    # S4 Couple -> Camera Love Story -> photos
    ("tap-1", 12.8, -10), ("whoosh-2", 12.9, -18), ("tap-2", 14.2, -11), ("whoosh-1", 15.1, -16), ("tap-3", 16.5, -10),
    ("tap-1", 18.0, -10), ("whoosh-2", 18.2, -17), ("tap-2", 18.5, -11), ("tap-3", 19.0, -11),
    ("chip-pop", 19.7, -17), ("chip-pop", 19.82, -17), ("chip-pop", 19.94, -17), ("chip-pop", 20.06, -17), ("chip-pop", 20.18, -17),
    ("chip-pop", 20.3, -17), ("chip-pop", 20.42, -17), ("tap-1", 20.9, -10),
    # S5 photos fill the template, favourite moments pop out
    ("shimmer", 21.15, -15), ("camera-shutter", 22.05, -12), ("card-flick", 22.1, -15), ("camera-shutter", 23.1, -12),
    ("card-flick", 23.15, -15), ("camera-shutter", 24.2, -12), ("card-flick", 24.25, -15), ("camera-shutter", 25.15, -12),
    ("card-flick", 25.2, -15),
    # S6 song -> Use this song -> making; the phone opens into the video
    ("tap-2", 27.3, -11), ("tap-3", 27.65, -11), ("tap-1", 29.05, -10), ("whoosh-2", 29.9, -16), ("camera-burst", 31.3, -11),
    ("whoosh-1", 31.65, -12),
    # S7 the hero
    ("camera-shutter", 32.25, -9), ("shimmer", 32.4, -13), ("sparkle-chime", 36.55, -15),
    # S8 preview -> save / share
    ("whoosh-1", 39.85, -14), ("chip-pop", 40.6, -14), ("chip-pop", 40.72, -15), ("chip-pop", 40.84, -14),
    # S9 end card
    ("whoosh-1", 42.05, -14), ("sparkle-chime", 42.9, -10),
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

def main(stems=False):
    N = int(DUR * SR)
    vo = np.zeros((N, 2), np.float32); v = decode(AUD / "vo-placed.wav"); vo[:min(N, len(v))] = v[:N]
    vo *= 10 ** (2 / 20)                                             # voice sits on top
    music = np.zeros((N, 2), np.float32); m = decode(AUD / "music.mp3", MOFF); music[:min(N, len(m))] = m[:N]
    music[: int(0.03 * SR)] *= np.linspace(0, 1, int(0.03 * SR))[:, None]
    fo = int(0.5 * SR); music[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 2
    talk = np.clip(envelope(vo) / 0.02, 0, 1)                         # 0 = silence, 1 = speaking
    lift = ramp(LIFT[0], LIFT[0] + 0.3, N) * (1 - ramp(LIFT[1] - 0.3, LIFT[1], N))
    music *= (10 ** (-9 * talk / 20) * 10 ** (4 * lift / 20))[:, None]
    sfx = np.zeros((N, 2), np.float32); cache = {}
    for name, t, g in CUES:
        if name not in cache:
            c = decode(AUD / "sfx" / f"{name}.mp3"); cache[name] = (c, peak_time(c))
        c, pk = cache[name]; place(sfx, c, t - pk, g)
    music *= 10 ** (-6 / 20)
    mix = vo + music + sfx
    write_wav(AUD / "premaster.wav", mix)
    if stems:
        for k, x in (("music-ducked", music), ("sfx", sfx), ("voice", vo)):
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
