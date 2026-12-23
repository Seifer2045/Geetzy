"""Audio master: placed voice-over + music bed (ducked under the voice) + SFX on the visual hits.
Then loudness to -14 LUFS integrated, true peak <= -1 dBTP (two-pass loudnorm).

  python audio_master.py            -> audio/master.wav (48 kHz, 24-bit, 37.8 s)
"""
import json, pathlib, re, subprocess
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
FF = str(REPO / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
AUD = ROOT / "audio"
SR, DUR = 48000, 37.8
TL = json.load(open(ROOT / "script/timeline.json"))

# (sfx, time the LOUDEST moment of the sound should land on, gain dB) — times match render.py
CUES = [
    ("riser-hit", 0.62, -6), ("whoosh-1", 3.85, -10), ("sparkle-chime", 5.05, -9),
    ("whoosh-2", 6.8, -12), ("tap-1", 7.2, -10), ("whoosh-2", 7.47, -18), ("tap-2", 7.84, -10), ("whoosh-2", 8.12, -18),
    ("chip-pop", 8.4, -14), ("chip-pop", 8.6, -15), ("chip-pop", 8.8, -14), ("chip-pop", 9.0, -15),
    ("whoosh-2", 11.55, -14), ("tap-3", 12.17, -10), ("chip-pop", 12.72, -12), ("whoosh-2", 14.1, -14),
    ("tap-1", 15.02, -10), ("success-ding", 16.0, -14),
    ("chip-pop", 16.3, -11), ("chip-pop", 17.45, -11), ("chip-pop", 18.3, -11),
    ("whoosh-2", 19.95, -14), ("clock-tick", 20.4, -16), ("clock-tick", 21.9, -17), ("success-ding", 23.32, -9),
    ("whoosh-2", 24.15, -14), ("chip-pop", 24.6, -10), ("shimmer", 25.55, -11),
    ("whoosh-1", 27.3, -12), ("whoosh-2", 29.75, -14), ("tap-2", 30.92, -9), ("confetti-pop", 31.05, -9), ("tap-3", 31.97, -10),
    ("whoosh-1", 33.0, -11), ("sparkle-chime", 34.08, -9),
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
    subprocess.run([FF, "-y", "-v", "error", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-", "-c:a", "pcm_f32le", str(path)],
                   input=x.astype(np.float32).tobytes(), check=True)

def main():
    N = int(DUR * SR)
    vo = np.zeros((N, 2), np.float32); v = decode(AUD / "vo-placed.wav"); vo[:min(N, len(v))] = v[:N]
    music = np.zeros((N, 2), np.float32); m = decode(AUD / "music.mp3", TL["music_trim_start"]); music[:min(N, len(m))] = m[:N]
    # gentle fade-in on the first 50 ms + fade-out over the last 1.2 s (the chord has almost died by then)
    music[: int(0.05 * SR)] *= np.linspace(0, 1, int(0.05 * SR))[:, None]
    fo = int(1.2 * SR); music[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 2

    # ducking: follow the voice envelope (20 ms attack, 300 ms release), pull the music down ~8 dB under it
    env = np.abs(vo).max(1)
    a, r = np.exp(-1 / (0.02 * SR)), np.exp(-1 / (0.30 * SR))
    e = np.empty_like(env); s = 0.0
    for i, x in enumerate(env):                       # one pass, fast enough for 1.8 M samples
        s = a * s + (1 - a) * x if x > s else r * s + (1 - r) * x
        e[i] = s
    talk = np.clip(e / 0.02, 0, 1)                     # 0 = silence, 1 = speaking
    gain = 10 ** (-8 * talk / 20)
    music *= gain[:, None]

    sfx = np.zeros((N, 2), np.float32); cache = {}
    for name, t, g in CUES:
        if name not in cache:
            c = decode(AUD / "sfx" / f"{name}.mp3"); cache[name] = (c, peak_time(c))
        c, pk = cache[name]
        place(sfx, c, t - pk, g)

    mix = vo * 1.0 + music * 10 ** (-7 / 20) + sfx
    write_wav(AUD / "premaster.wav", mix)

    # two-pass loudnorm -> -14 LUFS / -1 dBTP
    p1 = subprocess.run([FF, "-v", "info", "-i", str(AUD / "premaster.wav"), "-af",
                         "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    j = json.loads(p1[p1.rindex("{"):p1.rindex("}") + 1])
    af = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:"
          f"measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true,aresample=48000")
    subprocess.run([FF, "-y", "-v", "error", "-i", str(AUD / "premaster.wav"), "-af", af, "-c:a", "pcm_s24le", "-ar", "48000",
                    "-t", str(DUR), str(AUD / "master.wav")], check=True)
    chk = subprocess.run([FF, "-v", "info", "-i", str(AUD / "master.wav"), "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    summ = chk[chk.rindex("Summary:"):]
    print("input:", j["input_i"], "LUFS", j["input_tp"], "dBTP")
    print(re.sub(r"\n\s*\n", "\n", summ))

if __name__ == "__main__":
    main()
