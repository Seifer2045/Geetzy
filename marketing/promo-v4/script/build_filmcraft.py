"""Open promo v4 as an editable timeline in the live FilmCraft app (bridge 127.0.0.1:47800).

Project edit/geetzy-promo-v4, sequence "Geetzy promo v4 Gift nobody else is giving (9:16)" (1080x1920, 30 fps, 2 video + 7 audio tracks).
Tracks:  V1 = 9 scene clips (no captions, cut from edit/geetzy-v4-scenes-nocaps.mp4)
         A1 = voice-over pieces (12, as placed on the timeline)
         A2 = music bed (already ducked under the voice, from audio_master.py --stems)
         A3-A6 = sound effects        A7 = the sample of the real AI birthday song of the gift (S7)
         C1 = caption text (word groups, editable)       markers = scene names
The finished mix is audio/master.wav (-14 LUFS); this timeline is the editable copy (not loudness-normalised).
Run after: render.py --video ../edit/geetzy-v4-scenes-nocaps.mp4 --nocaps   and   audio_master.py --stems
  python build_filmcraft.py <sequence_id>
"""
import importlib.util, json, pathlib, subprocess, sys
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

def captions():
    spec = importlib.util.spec_from_file_location("render_v4", ROOT / "script/render.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod.build_captions()

def main(seq):
    scene_item = ids(fc("file.import", {"paths": [str(EDIT / "geetzy-v4-scenes-nocaps.mp4")]}), "item")[0]
    for s in TL["scenes"]:
        r = fc("timeline.place", {"item": scene_item, "track": "V1", "seconds": s["start"], "insert": False, "audio": False,
                "sourceIn": {"seconds": s["start"]}, "duration": {"seconds": round(s["end"] - s["start"], 4)}})
        for c in ids(r, "clip"): fc("clip.rename", {"clip": c, "name": f"{s['id']} {s['name']}"})
        print("V1", s["id"])

    # A1: voice pieces cut from the placed VO (exact timing)
    vo = am.decode(ROOT / "audio/vo-placed.wav"); paths = []
    pieces = []
    for k, pl in enumerate(TL["vo"]):
        ws = [w for w in WORDS if w["line"] == pl["line"]]
        nxt = next((q["from_word"] for q in TL["vo"][k + 1:] if q["line"] == pl["line"]), len(ws))
        part = ws[pl["from_word"]:nxt]; pieces.append(part)
    for k, part in enumerate(pieces):
        a = max(0, part[0]["start"] - 0.08); b = part[-1]["end"] + 0.25
        p = EDIT / "vo" / f"vo-{k + 1:02d}.wav"; am.write_wav(p, vo[int(a * am.SR):int(b * am.SR)]); paths.append((p, a))
    items = ids(fc("file.import", {"paths": [str(p) for p, _ in paths]}), "item")
    for it, (p, a) in zip(items, paths):
        fc("timeline.place", {"item": it, "track": "A1", "seconds": round(a, 4), "insert": False, "video": False}); print("A1", p.name, round(a, 2))

    for name, track in (("music-ducked", "A2"), ("ai-song-sample", "A7")):
        it = ids(fc("file.import", {"paths": [str(EDIT / "stems" / f"{name}.wav")]}), "item")[0]
        fc("timeline.place", {"item": it, "track": track, "seconds": 0, "insert": False, "video": False}); print(track, name)

    names = sorted({n for n, _, _ in am.CUES})
    sfx_items = dict(zip(names, ids(fc("file.import", {"paths": [str(ROOT / "audio/sfx" / f"{n}.mp3") for n in names]}), "item")))
    busy = {f"A{k}": 0.0 for k in range(3, 7)}
    for n, t, g in am.CUES:
        clip = am.decode(ROOT / "audio/sfx" / f"{n}.mp3"); start = max(0.0, t - am.peak_time(clip)); end = start + len(clip) / am.SR
        tr = next((k for k, v in busy.items() if v <= start + 1e-3), None)
        if tr is None: print("no free track for", n, t); continue
        busy[tr] = end
        r = fc("timeline.place", {"item": sfx_items[n], "track": tr, "seconds": round(start, 4), "insert": False, "video": False})
        for c in ids(r, "clip"): fc("clip.audioGain", {"clips": [c], "mode": "set", "db": g})
    print("sfx", len(am.CUES))

    for sc in TL["scenes"]:
        fc("playhead.set", {"seconds": sc["start"]})
        fc("markers.add", {"target": "program", "name": f"{sc['id']} {sc['name']}", "comment": f"{sc['start']}-{sc['end']} s"})
    print("markers ok")
    fc("captions.newTrack", {"format": "Subtitle", "name": "Captions (kinetic in final)", "language": "hi-Latn"})
    fc("captions.setStyle", {"track": "C1", "font": "Inter", "fontStyle": "ExtraBold", "size": 34, "color": "#FFFFFF",
                             "background": True, "backgroundColor": "#0A0A0FB0", "align": "center", "anchor": "bottom", "margin": 0.22})
    for a, b, words in captions():
        fc("captions.add", {"track": "C1", "text": " ".join(w for w, _, _ in words), "seconds": round(a, 3), "durationSeconds": round(b - a, 3)})
    print("captions ok")
    fc("playhead.set", {"seconds": 0})
    fc("file.save", {})

if __name__ == "__main__":
    main(int(sys.argv[1]))
