"""Open the promo as an editable timeline in the live FilmCraft app (bridge 127.0.0.1:47800).

Tracks:  V1 = 8 scene clips (no captions, cut from edit/geetzy-scenes-nocaps.mp4)
         A1 = voice-over, one clip per line      A2 = music (starts 0.55 s into music.mp3, ducked under the voice)
         A3-A6 = sound effects                   C1 = caption text (word groups, editable)
         markers = scene names
Run after: render.py --video ../edit/geetzy-scenes-nocaps.mp4 --nocaps   and   audio_master.py
  python build_filmcraft.py <sequence_id> <scene_video_item_id>
"""
import json, pathlib, subprocess, sys
import numpy as np
import audio_master as am

FC = r"C:\Program Files\ArtCraft\FilmCraft\filmcraft-cli.exe"
ROOT = pathlib.Path(__file__).resolve().parents[1]
EDIT = ROOT / "edit"
TL = json.load(open(ROOT / "script/timeline.json"))
WORDS = json.load(open(ROOT / "audio/words-timeline.json", encoding="utf-8"))

def fc(cid, params=None):
    r = subprocess.run([FC, "--bridge", "127.0.0.1:47800", "exec", cid, json.dumps(params or {})], capture_output=True, text=True)
    out = (r.stdout or "").strip()
    if r.returncode != 0:
        raise SystemExit(f"{cid} failed: {r.stderr.strip() or out}")
    try: return json.loads(out) if out else {}
    except json.JSONDecodeError: return {"raw": out}

def ids(res, key):
    v = res.get(key) or res.get(key + "s") or []
    return v if isinstance(v, list) else [v]

def main(seq, scene_item):
    # ---- V1: one clip per scene
    for i, s in enumerate(TL["scenes"]):
        r = fc("timeline.place", {"item": scene_item, "track": "V1", "seconds": s["start"], "insert": False, "audio": False,
                "sourceIn": {"seconds": s["start"]}, "duration": {"seconds": round(s["end"] - s["start"], 4)}})
        for c in ids(r, "clip"):
            fc("clip.rename", {"clip": c, "name": f"{s['id']} {s['name']}"})
        print("V1", s["id"], r)

    # ---- A1: voice-over lines (cut from the placed VO so timing stays exact)
    vo = am.decode(ROOT / "audio/vo-placed.wav"); paths = []
    for ln in range(8):
        ws = [w for w in WORDS if w["line"] == ln]
        a, b = max(0, ws[0]["start"] - 0.08), ws[-1]["end"] + 0.3
        p = EDIT / "vo" / f"vo-{ln + 1}-{TL['scenes'][ln]['id']}.wav"
        am.write_wav(p, vo[int(a * am.SR):int(b * am.SR)]); paths.append((p, a, " ".join(w["word"] for w in ws)))
    items = ids(fc("file.import", {"paths": [str(p) for p, _, _ in paths]}), "item")
    for it, (p, a, text) in zip(items, paths):
        r = fc("timeline.place", {"item": it, "track": "A1", "seconds": a, "insert": False, "video": False})
        print("A1", p.name, a)

    # ---- A2: music, from 0.55 s of the file, 37.8 s long, -7 dB
    mu = ids(fc("file.import", {"paths": [str(ROOT / "audio/music.mp3")]}), "item")[0]
    r = fc("timeline.place", {"item": mu, "track": "A2", "seconds": 0, "insert": False, "video": False,
                              "sourceIn": {"seconds": TL["music_trim_start"]}, "duration": {"seconds": TL["duration"]}})
    music_clips = ids(r, "clip"); print("A2 music", r)
    for c in music_clips:
        fc("clip.audioGain", {"clips": [c], "mode": "set", "db": -7})

    # ---- A3-A6: sound effects at their cues (peak lands on the cue), spread over 4 tracks so none overlap
    names = sorted({n for n, _, _ in am.CUES})
    sfx_items = dict(zip(names, ids(fc("file.import", {"paths": [str(ROOT / "audio/sfx" / f"{n}.mp3") for n in names]}), "item")))
    busy = {f"A{k}": 0.0 for k in range(3, 7)}
    for n, t, g in am.CUES:
        clip = am.decode(ROOT / "audio/sfx" / f"{n}.mp3"); start = max(0.0, t - am.peak_time(clip)); end = start + len(clip) / am.SR
        tr = next((k for k, v in busy.items() if v <= start + 1e-3), None)
        if tr is None: print("no free track for", n, t); continue
        busy[tr] = end
        r = fc("timeline.place", {"item": sfx_items[n], "track": tr, "seconds": round(start, 4), "insert": False, "video": False})
        for c in ids(r, "clip"):
            fc("clip.audioGain", {"clips": [c], "mode": "set", "db": g})
        print(tr, n, round(start, 2), g)

    # ---- ducking: voice = dialogue, music = music, auto-duck ~8 dB
    try:
        print(fc("essentialSound.setType", {"clips": music_clips, "type": "music"}))
        print(fc("essentialSound.set", {"clips": music_clips, "key": "ducking.reduceDb", "value": 8}))
        print(fc("essentialSound.generateDucking", {"clips": music_clips}))
    except SystemExit as e:
        print("ducking skipped:", e)

    # ---- markers (one per scene, at the playhead) + caption track (word groups as shown on screen)
    for sc in TL["scenes"]:
        fc("playhead.set", {"seconds": sc["start"]})
        fc("markers.add", {"target": "program", "name": f"{sc['id']} {sc['name']}", "comment": f"{sc['start']}-{sc['end']} s"})
    print("markers ok")
    import render
    fc("captions.newTrack", {"format": "Subtitle", "name": "Captions (kinetic in final)", "language": "en"})
    fc("captions.setStyle", {"track": "C1", "font": "Inter", "fontStyle": "ExtraBold", "size": 34, "color": "#FFFFFF",
                             "background": True, "backgroundColor": "#0A0A0FB0", "align": "center", "anchor": "bottom", "margin": 0.23})
    for a, b, words in render.build_captions():
        text = " ".join(w for w, _, _ in words)
        fc("captions.add", {"track": "C1", "text": text, "seconds": round(a, 3), "durationSeconds": round(b - a, 3)})
    print("captions ok")
    fc("playhead.set", {"seconds": 0})

if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
