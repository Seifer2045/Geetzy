"""Video analyzer job. Started by Supabase: video_analyses row (status 'queued') -> trigger -> pg_net -> /internal/analyses/{id}/run.

Stages (column `stage`), each safe to run twice (the row is claimed queued -> running with a compare-and-set):
  analyze  download the reference video, measure it (analyze.py), store the contact sheets       (OpenCV, ~5-15 s, free)
  design   Grok reads sheets + measurements and writes breakdown, form and template (design.py) (one vision call)
  repair   only when the checker still finds problems: the existing "Fix with AI" loop          (text only, max 2 calls)
analyze + design run in one invocation (well inside Vercel's 300 s). A repair is a fresh invocation: the row goes back to
'queued' with stage 'repair' and the trigger starts it again. When a function dies, the sweep marks the row as an error and
the admin presses Retry; finished stages are kept, so a retry never measures or pays twice.
"""
from __future__ import annotations

import logging
import os
import tempfile
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from ..config import get_settings
from ..db import db, one
from ..providers import xai
from ..services import json_fix
from . import analyze as analyze_mod
from . import design as design_mod

log = logging.getLogger("geetzy.analyzer")

BUCKET = "reference-videos"          # PRIVATE: reference videos and their contact sheets (admin only)
MAX_VIDEO_BYTES = 50 * 1024 * 1024
DESIGN_TIMEOUT_SEC = 240             # one vision call; analysis takes ~10 s, Vercel allows 300 s
EST_COST_USD = 0.12                  # rough, for the admin cost dashboard
REDISPATCH_AFTER = timedelta(minutes=2)
STUCK_AFTER = timedelta(minutes=7)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _ago(delta: timedelta) -> str:
    return (_now() - delta).isoformat()


def _row(aid: str) -> dict | None:
    return one(db().table("video_analyses").select("*").eq("id", aid).execute())


def _set(aid: str, **fields: Any) -> None:
    db().table("video_analyses").update(fields).eq("id", aid).execute()


def _claim(aid: str) -> bool:
    return bool(one(db().table("video_analyses").update({"status": "running"}).eq("id", aid).eq("status", "queued").execute()))


def _log_ai(model: str, ok: bool, started: float, error: str | None) -> None:
    db().table("ai_requests").insert({
        "user_id": None, "gift_id": None, "kind": "analyze", "model": model, "est_cost_usd": EST_COST_USD if ok else 0,
        "provider": "xai", "ok": ok, "latency_ms": int((time.monotonic() - started) * 1000), "error": error[:300] if error else None,
    }).execute()


def _designs_today() -> int:
    return db().table("ai_requests").select("id", count="exact", head=True).eq("kind", "analyze").eq("provider", "xai") \
        .gte("created_at", _ago(timedelta(days=1))).execute().count or 0


# ───────────────────────────────────────────────────────────── stages
def _analyze(aid: str, row: dict) -> tuple[dict, list[tuple[str, bytes]]]:
    data = db().storage.from_(BUCKET).download(row["video_path"])
    if len(data) > MAX_VIDEO_BYTES:
        raise analyze_mod.AnalysisError("The video is bigger than 50 MB.")
    suffix = os.path.splitext(row["video_path"])[1] or ".mp4"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(data)
        path = f.name
    try:
        result = analyze_mod.analyze(path)
    finally:
        os.unlink(path)
    store = db().storage.from_(BUCKET)
    paths = []
    for name, jpeg in result.images:
        p = f"analyses/{aid}/{name}"
        store.upload(p, jpeg, {"content-type": "image/jpeg", "upsert": "true"})
        paths.append(p)
    _set(aid, measurements=result.measurements, sheet_paths=paths, stage="design", error=None)
    return result.measurements, result.images


def _images(paths: list[str]) -> list[tuple[str, bytes]]:
    store = db().storage.from_(BUCKET)
    return [(p.rsplit("/", 1)[-1], store.download(p)) for p in paths]


def _design(aid: str, row: dict, measurements: dict, images: list[tuple[str, bytes]]) -> str:
    s = get_settings()
    if not s.xai_api_key:
        raise RuntimeError("XAI_API_KEY is not set on the backend, so the analyzer cannot design templates.")
    if _designs_today() >= s.analyses_per_day:
        raise RuntimeError(f"The daily analyzer limit ({s.analyses_per_day}) is reached. Try again tomorrow, or raise ANALYSES_PER_DAY.")
    model = s.xai_design_model or s.xai_model
    started = time.monotonic()
    try:
        reply = xai.chat_json(design_mod.SYSTEM, design_mod.messages(measurements, images, bpm=row.get("bpm")),
                              model=model, timeout=DESIGN_TIMEOUT_SEC, temperature=0.2)
        _log_ai(model, True, started, None)
    except xai.XaiError as e:
        _log_ai(model, False, started, str(e))
        raise
    result = design_mod.build(reply, measurements=measurements, bpm=row.get("bpm"))
    fields: dict[str, Any] = {"breakdown": result.breakdown, "form": result.form, "movie_json": result.movie,
                              "validation_errors": result.errors, "model": model}
    if result.movie is not None and result.errors:
        _set(aid, **fields, stage="repair", status="queued")  # the trigger starts the repair in a fresh invocation
        return "repair"
    _set(aid, **fields, stage="done", status="ready" if result.movie is not None else "error",
         error=None if result.movie is not None else "Grok did not return a template. Press Retry.")
    return "ready"


def _repair(aid: str, row: dict) -> str:
    form = row.get("form") or {}
    n = int(form.get("photos_max") or design_mod.photos_used(row.get("movie_json")) or 1)
    try:
        res = json_fix.fix(row["movie_json"], photos_min=n, photos_max=n)
    except (xai.XaiError, RuntimeError) as e:
        # keep Grok's design: the admin can still open it and use Fix with AI / edit by hand in the template form
        _set(aid, stage="done", status="ready", error=f"Auto-repair did not run: {str(e)[:200]}")
        return "ready"
    movie = res.movie if isinstance(res.movie, dict) else row["movie_json"]
    _set(aid, movie_json=movie, validation_errors=res.errors, stage="done", status="ready", error=None,
         form={**form, "photos_min": n, "photos_max": n})
    return "ready"


def run(aid: str) -> str:
    row = _row(aid)
    if not row:
        return "missing"
    if not _claim(aid):
        return "skipped"
    try:
        stage = row.get("stage") or "analyze"
        if stage == "repair" and row.get("movie_json"):
            return _repair(aid, row)
        if row.get("measurements") and row.get("sheet_paths"):
            measurements, images = row["measurements"], _images(row["sheet_paths"])
        else:
            measurements, images = _analyze(aid, row)
        return _design(aid, row, measurements, images)
    except analyze_mod.AnalysisError as e:
        _set(aid, status="error", error=str(e))
        return "error"
    except (xai.XaiError, design_mod.DesignError, RuntimeError) as e:
        _set(aid, status="error", error=str(e)[:300])
        return "error"
    except Exception as e:  # noqa: BLE001 — never leave a row 'running'
        log.exception("analysis %s failed", aid)
        _set(aid, status="error", error=f"Something went wrong ({type(e).__name__}). Press Retry.")
        return "error"


def sweep() -> dict[str, int]:
    done = {"redispatched": 0, "timed_out": 0}
    for r in db().table("video_analyses").select("id").eq("status", "queued").lt("updated_at", _ago(REDISPATCH_AFTER)).limit(5).execute().data:
        db().rpc("call_backend", {"p_path": f"/internal/analyses/{r['id']}/run"}).execute()
        done["redispatched"] += 1
    for r in db().table("video_analyses").select("id").eq("status", "running").lt("updated_at", _ago(STUCK_AFTER)).limit(10).execute().data:
        _set(r["id"], status="error", error="Timed out (Grok can be slow with pictures). Press Retry: finished steps are kept.")
        done["timed_out"] += 1
    return done
