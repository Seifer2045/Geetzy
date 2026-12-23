"""Transcribe takes with ElevenLabs Scribe and compare with the script (romanised words): prints the transcript + word match %."""
import sys, re, difflib, pathlib
from el import client
from vo import LINES
ROOT = pathlib.Path(__file__).resolve().parents[1]
norm = lambda s: re.sub(r"[^\wऀ-ॿ ]", " ", s.lower()).split()
ref = norm(" ".join(t for t, _ in LINES))
with client(300) as c:
    for n in sys.argv[1:]:
        p = ROOT / "audio/takes" / f"{n}.mp3"
        r = c.post("/v1/speech-to-text", data={"model_id": "scribe_v1", "language_code": "hi"}, files={"file": (p.name, p.read_bytes(), "audio/mpeg")})
        txt = r.json().get("text", r.text[:200]); hyp = norm(txt)
        print(f"== {n}: match {difflib.SequenceMatcher(None, ref, hyp).ratio():.2f}\n{txt}\n")
