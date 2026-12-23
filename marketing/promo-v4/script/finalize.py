"""Mux the rendered scenes with audio/master.wav -> final/ files, plus a poster and QA numbers.

  python finalize.py
    final/geetzy-promo-v4.mp4          9:16, captions, H.264 + AAC 320k (+faststart)
    final/geetzy-promo-v4-nocaps.mp4   same without captions
    final/geetzy-promo-v4-poster.jpg   1080x1080 poster (end card)
"""
import json, pathlib, re, subprocess
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
FF = str(ROOT.parents[1] / "backend/.venv/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe")
EDIT, FIN = ROOT / "edit", ROOT / "final"
DUR = json.load(open(ROOT / "script/timeline.json"))["duration"]

def mux(video, out, kbps=7600):
    """Two-pass H.264 sized for social (< 50 MB for 45 s) + the mastered audio."""
    log = str(EDIT / "x264pass")
    v = ["-c:v", "libx264", "-preset", "slow", "-b:v", f"{kbps}k", "-maxrate", f"{int(kbps * 1.6)}k", "-bufsize", f"{kbps * 3}k",
         "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2", "-tune", "film", "-passlogfile", log]
    subprocess.run([FF, "-y", "-v", "error", "-i", str(video), "-an", *v, "-pass", "1", "-t", str(DUR), "-f", "mp4", "NUL"], check=True)
    subprocess.run([FF, "-y", "-v", "error", "-i", str(video), "-i", str(ROOT / "audio/master.wav"), "-map", "0:v", "-map", "1:a",
                    *v, "-pass", "2", "-c:a", "aac", "-b:a", "256k", "-t", str(DUR), "-movflags", "+faststart", str(out)], check=True)
    for f in EDIT.glob("x264pass*"): f.unlink()
    mb = out.stat().st_size / 1e6
    loud = subprocess.run([FF, "-v", "info", "-i", str(out), "-af", "ebur128=peak=true", "-vn", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    s = loud[loud.rindex("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1); tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", s).group(1)
    info = subprocess.run([FF, "-i", str(out)], capture_output=True, text=True).stderr
    d = re.search(r"Duration: ([\d:.]+)", info).group(1)
    print(f"{out.name}: {mb:.1f} MB, {d}, {i} LUFS, true peak {tp} dBTP")

def a_full(a, n, pad):
    import numpy as np
    out = np.zeros((n, n, 3), np.float32); out[:, pad:pad + a.shape[1]] = a
    out[:, :pad] = a[:, :1]; out[:, pad + a.shape[1]:] = a[:, -1:]
    return out

def poster():
    tmp = FIN / "_end.png"
    subprocess.run([FF, "-y", "-v", "error", "-ss", "44.6", "-i", str(EDIT / "geetzy-v4-scenes-nocaps.mp4"), "-frames:v", "1", str(tmp)], check=True)
    im = Image.open(tmp).convert("RGB")
    import cv2, numpy as np                                     # logo .. trademark line, widened to a square
    a = np.asarray(im.crop((0, 210, 1080, 1310)))
    pad = (a.shape[0] - a.shape[1]) // 2
    n = a.shape[0]
    edge = np.concatenate([a[:, :40], a[:, -40:]], 1).reshape(-1, 3).astype(np.float32).mean(0)   # the frame's own edge tone
    bg = np.empty((n, n, 3), np.float32); bg[:] = edge
    m = np.zeros(n, np.float32); m[pad + 22:pad + a.shape[1] - 22] = 1; m = cv2.GaussianBlur(m[None], (0, 0), 16)[0][None, :, None]
    a = (bg * (1 - m) + a_full(a, n, pad) * m).astype(np.uint8)
    Image.fromarray(a).resize((1080, 1080), Image.LANCZOS).save(FIN / "geetzy-promo-v4-poster.jpg", quality=92); tmp.unlink()
    print("poster ok")

if __name__ == "__main__":
    FIN.mkdir(exist_ok=True)
    mux(EDIT / "geetzy-v4-scenes.mp4", FIN / "geetzy-promo-v4.mp4")
    if (EDIT / "geetzy-v4-scenes-nocaps.mp4").exists():
        mux(EDIT / "geetzy-v4-scenes-nocaps.mp4", FIN / "geetzy-promo-v4-nocaps.mp4")
        poster()
