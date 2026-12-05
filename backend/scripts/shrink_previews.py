"""Make the template preview videos small (2026-12-05). They were 5-12 MB each at 1080x1920, and every phone downloads them
(Supabase "Cached Egress"). New previews are rendered small by Shotstack already (video/shotstack.py SMALL_PREVIEW);
this script shrinks the existing ones on THIS computer with ffmpeg: no Shotstack credits.

Run from D:\\Geetzy\\backend (uses backend/.env, the secret key; needs `pip install imageio-ffmpeg`, in requirements-dev):
    .venv\\Scripts\\python.exe -m scripts.shrink_previews --dry-run     # only lists sizes
    .venv\\Scripts\\python.exe -m scripts.shrink_previews               # shrink + switch the templates to the small file
    .venv\\Scripts\\python.exe -m scripts.shrink_previews --delete-old  # later (a day after): delete preview MP4s no template uses

Each preview: 540x960 H.264 (CRF 28) + AAC 96k, "faststart" (plays while it downloads) -> templates/{id}/preview_sm_{ts}.mp4,
uploaded with a one-year cache header, then preview_video_path + preview_url point to it. Files already 600 px wide or less
are skipped, so running it again is safe. The old big files are kept until --delete-old: apps that still have the old
catalogue cached (up to a few minutes) keep working.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

from app.db import IMMUTABLE, TEMPLATE_BUCKET, db, public_url, upload_bytes

SMALL_WIDTH = 540
SKIP_AT_OR_BELOW = 600  # already small (e.g. rendered with SMALL_PREVIEW: 576 px)


def _ffmpeg() -> str:
    try:
        import imageio_ffmpeg
    except ImportError:
        sys.exit("Install ffmpeg for Python first:  .venv\\Scripts\\python.exe -m pip install imageio-ffmpeg")
    return imageio_ffmpeg.get_ffmpeg_exe()


def _width(ffmpeg: str, file: Path) -> int:
    info = subprocess.run([ffmpeg, "-hide_banner", "-i", str(file)], capture_output=True, text=True).stderr
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", info)
    return int(m.group(1)) if m else 0


def _shrink(ffmpeg: str, src: Path, dst: Path) -> None:
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
           "-vf", f"scale={SMALL_WIDTH}:-2", "-c:v", "libx264", "-preset", "slow", "-crf", "28",
           "-profile:v", "main", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(dst)]
    subprocess.run(cmd, check=True)


def shrink(dry_run: bool) -> None:
    ffmpeg = _ffmpeg()
    rows = db().table("templates").select("id, name, preview_video_path").order("id").execute().data
    before = after = 0
    with tempfile.TemporaryDirectory() as tmp:
        for t in rows:
            path = t.get("preview_video_path") or ""
            if not path.endswith(".mp4"):
                continue
            src = Path(tmp) / f"{t['id']}.mp4"
            src.write_bytes(httpx.get(public_url(TEMPLATE_BUCKET, path), timeout=180, follow_redirects=True).raise_for_status().content)
            size, width = src.stat().st_size, _width(ffmpeg, src)
            if width and width <= SKIP_AT_OR_BELOW:
                print(f"  = {t['id']:12} {size / 1e6:5.1f} MB  {width}px  already small")
                continue
            if dry_run:
                print(f"  ~ {t['id']:12} {size / 1e6:5.1f} MB  {width}px  would shrink  ({t['name']})")
                before += size
                continue
            dst = Path(tmp) / f"{t['id']}_sm.mp4"
            _shrink(ffmpeg, src, dst)
            new_path = upload_bytes(TEMPLATE_BUCKET, f"templates/{t['id']}/preview_sm_{int(time.time())}.mp4",
                                    dst.read_bytes(), "video/mp4", IMMUTABLE)
            db().table("templates").update({"preview_video_path": new_path,
                                            "preview_url": public_url(TEMPLATE_BUCKET, new_path)}).eq("id", t["id"]).execute()
            before, after = before + size, after + dst.stat().st_size
            print(f"  + {t['id']:12} {size / 1e6:5.1f} MB -> {dst.stat().st_size / 1e6:4.1f} MB  ({t['name']})")
    if dry_run:
        print(f"\n{before / 1e6:.1f} MB would be shrunk. Run again without --dry-run to do it.")
    else:
        print(f"\n{before / 1e6:.1f} MB -> {after / 1e6:.1f} MB. Old files kept: run --delete-old in a day.")


def delete_old() -> None:
    """Deletes preview MP4s under templates/{id}/ that no template points to (old big files, earlier re-renders)."""
    store = db().storage.from_(TEMPLATE_BUCKET)
    used = {t["preview_video_path"] for t in db().table("templates").select("preview_video_path").execute().data}
    for t in db().table("templates").select("id").execute().data:
        folder = f"templates/{t['id']}"
        old = [f"{folder}/{f['name']}" for f in store.list(folder, {"limit": 1000})
               if f.get("id") and f["name"].startswith("preview_") and f["name"].endswith(".mp4")
               and f"{folder}/{f['name']}" not in used]
        if old:
            store.remove(old)
            print(f"  - {t['id']}: deleted {len(old)} old preview file(s)")
    print("Done.")


if __name__ == "__main__":
    if "--delete-old" in sys.argv:
        delete_old()
    else:
        shrink(dry_run="--dry-run" in sys.argv)
