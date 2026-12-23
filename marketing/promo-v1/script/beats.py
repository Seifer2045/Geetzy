"""Measure tempo + beat grid of audio/music.mp3 (numpy only): onset envelope -> autocorrelation -> phase."""
import json, pathlib, subprocess
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = str(pathlib.Path(__file__).resolve().parents[3] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
SR, HOP = 22050, 256
pcm = subprocess.run([FF, "-v", "error", "-i", str(ROOT / "audio/music.mp3"), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                     capture_output=True, check=True).stdout
x = np.frombuffer(pcm, np.float32)
dur = len(x) / SR
# spectral flux onset envelope
n = (len(x) - 1024) // HOP
frames = np.lib.stride_tricks.as_strided(x, (n, 1024), (x.strides[0] * HOP, x.strides[0])) * np.hanning(1024)
mag = np.log1p(np.abs(np.fft.rfft(frames, axis=1)))
flux = np.maximum(np.diff(mag, axis=0), 0).sum(1)
flux = (flux - flux.mean()) / (flux.std() + 1e-9)
fps = SR / HOP
# tempo 70-160 BPM by autocorrelation
ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
lags = np.arange(len(ac))
bpm_of = lambda lag: 60 * fps / lag
cands = [(ac[l], bpm_of(l)) for l in range(int(60 * fps / 160), int(60 * fps / 70) + 1)]
score, bpm = max(cands)
# refine bpm in 0.1 steps + phase by comb sum
best = None
for b in np.arange(bpm - 2, bpm + 2, 0.05):
    period = 60 / b * fps
    for ph in np.arange(0, period, 0.5):
        idx = (ph + period * np.arange(int((len(flux) - ph) / period))).astype(int)
        s = flux[idx].mean()
        if best is None or s > best[0]: best = (s, b, ph / fps)
_, bpm, phase = best; bpm, phase = float(bpm), float(phase)
beats = [round(phase + i * 60 / bpm, 3) for i in range(int((dur - phase) / (60 / bpm)) + 1)]
# loudness per second (RMS dB) to see structure / where it ends
rms = [round(float(20 * np.log10(np.sqrt(np.mean(x[i * SR:(i + 1) * SR] ** 2)) + 1e-9)), 1) for i in range(int(dur))]
json.dump({"duration": dur, "bpm": bpm, "first_beat": phase, "beats": beats, "rms_db_per_s": rms},
          open(ROOT / "audio/music-beats.json", "w"), indent=1)
print(f"duration {dur:.2f}s  bpm {bpm:.2f}  first beat {phase:.3f}s  beats {len(beats)}")
print("rms/s:", rms)
