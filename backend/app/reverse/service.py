"""Video analyzer job. Started by Supabase: video_analyses row (status 'queued') -> trigger -> pg_net -> /internal/analyses/{id}/run.

Stages (column `stage`), each safe to run twice (the row is claimed queued -> running with a compare-and-set):
  prepare  a new upload waits here (status 'ready', no backend work) for the admin to choose the part (max 30 s) and the
           9:16 area; their "Analyze this part" queues stage analyze.
  analyze  download the reference video, measure it (analyze.py), store the contact sheets       (OpenCV, ~5-15 s, free)
  crop     only when the picture area is uncertain (frame.py): the job stops, the admin confirms or moves the 9:16 area
           in the admin (status 'ready'); confirming goes on to design, moving it measures again with the admin's area
  design   Claude reads sheets + measurements and writes breakdown, form and template (design.py) (one vision call)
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
from ..db import TEMPLATE_BUCKET, db, one, public_url, upload_bytes
from ..providers import claude
from ..services import json_fix
from ..video import fonts, overlays
from . import analyze as analyze_mod
from . import design as design_mod
from . import frame as frame_mod

log = logging.getLogger("geetzy.analyzer")

BUCKET = "reference-videos"          # PRIVATE: reference videos and their contact sheets (admin only)
MAX_VIDEO_BYTES = 100 * 1024 * 1024
REVIEW_BUDGET_SEC = 250             # from the first Claude call; measuring (~10-20 s) runs before it, Vercel stops at 300 s
REVIEW_MIN_SEC = 60                 # not worth starting with less time than this
DESIGN_TIMEOUT_SEC = 240             # one vision call; analysis takes ~10 s, Vercel allows 300 s
EST_COST_USD = 0.55                  # rough, for the admin cost dashboard (Claude Opus 5.5 standard speed, ~8 pictures + thinking)
PROVIDER = "anthropic"               # ai_requests.provider (cost dashboard + daily cap)
# Copied in public.sweep_due() (the cron only wakes the sweep when there is work): change both together.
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
        "provider": PROVIDER, "ok": ok, "latency_ms": int((time.monotonic() - started) * 1000), "error": error[:300] if error else None,
    }).execute()


def _designs_today() -> int:
    return db().table("ai_requests").select("id", count="exact", head=True).eq("kind", "analyze").eq("provider", PROVIDER) \
        .gte("created_at", _ago(timedelta(days=1))).execute().count or 0


# ───────────────────────────────────────────────────────────── stages
def _analyze(aid: str, row: dict) -> tuple[dict, list[tuple[str, bytes]]]:
    data = db().storage.from_(BUCKET).download(row["video_path"])
    if len(data) > MAX_VIDEO_BYTES:
        raise analyze_mod.AnalysisError("The video is bigger than 100 MB.")
    suffix = os.path.splitext(row["video_path"])[1] or ".mp4"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(data)
        path = f.name
    try:
        kw: dict[str, Any] = {"crop": row.get("crop") or None}
        if row.get("trim_end"):
            kw.update(start=float(row.get("trim_start") or 0), end=float(row["trim_end"]))
        result = analyze_mod.analyze(path, **kw)
    finally:
        os.unlink(path)
    store = db().storage.from_(BUCKET)
    paths = []
    for name, jpeg in result.images:
        p = f"analyses/{aid}/{name}"
        store.upload(p, jpeg, {"content-type": "image/jpeg", "upsert": "true"})
        paths.append(p)
    measurements = result.measurements
    # stickers (a heart over the photos) go to the PUBLIC template bucket: Shotstack loads them like any image
    links = {name: public_url(TEMPLATE_BUCKET, upload_bytes(TEMPLATE_BUCKET, f"analyses/{aid}/{name}", png, "image/png"))
             for name, png in result.stickers}
    for o in measurements.get("overlays") or []:
        if o.get("sticker") in links:
            o["sticker"] = links[o["sticker"]]
        else:
            o.pop("sticker", None)
    if result.source_frame:
        # the uncropped frame for the admin's area editor: NOT in sheet_paths, so Claude never sees the whole 16:9 file
        p = f"analyses/{aid}/source_frame.jpg"
        store.upload(p, result.source_frame, {"content-type": "image/jpeg", "upsert": "true"})
        measurements = {**measurements, "content_box": {**measurements.get("content_box", {}), "frame_image": p}}
    _set(aid, measurements=measurements, sheet_paths=paths, stage="design", error=None)
    return measurements, result.images


def needs_area_check(measurements: dict, row: dict) -> bool:
    """Stop before Claude (no cost) when the picture area is uncertain, so the admin confirms or moves it first:
    the detector is not sure, or a non-vertical file showed no 9:16 part (the middle would be cut out blindly)."""
    if row.get("crop"):
        return False
    box = measurements.get("content_box") or {}
    if not box:
        return False
    if float(box.get("confidence", 1.0)) < frame_mod.SURE:
        return True
    aspect = float(box.get("source_aspect") or frame_mod.TARGET)
    return box.get("method") == "full" and abs(aspect - frame_mod.TARGET) / frame_mod.TARGET > 0.04


def _images(paths: list[str]) -> list[tuple[str, bytes]]:
    store = db().storage.from_(BUCKET)
    return [(p.rsplit("/", 1)[-1], store.download(p)) for p in paths]


def _design(aid: str, row: dict, measurements: dict, images: list[tuple[str, bytes]]) -> str:
    s = get_settings()
    if not s.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set on the backend, so the analyzer cannot design templates.")
    if s.analyses_per_day > 0 and _designs_today() >= s.analyses_per_day:
        raise RuntimeError(f"The daily analyzer limit ({s.analyses_per_day}) is reached. Try again tomorrow, or raise ANALYSES_PER_DAY.")
    model = s.ai_design_model or s.ai_model
    started = time.monotonic()
    first = design_mod.messages(measurements, images, bpm=row.get("bpm"), direction=row.get("direction") or "")
    try:
        reply = claude.chat_json(design_mod.SYSTEM, first, model=model, effort=s.ai_design_effort, timeout=DESIGN_TIMEOUT_SEC,
                                 speed=s.ai_design_speed)
        _log_ai(model, True, started, None)
    except claude.ClaudeError as e:
        _log_ai(model, False, started, str(e))
        raise
    result = design_mod.build(reply, measurements=measurements, bpm=row.get("bpm"))
    result = _review(result, reply, first, measurements, row, model, started)
    if result.movie is not None:  # Claude sometimes guesses font links that do not exist: Shotstack would refuse the render
        result.movie, dropped = fonts.without_broken(result.movie)
        if dropped:
            result.breakdown["notes"] = [*(result.breakdown.get("notes") or []),
                                         f"Removed font links that do not open: {', '.join(dropped)}."]
        try:  # the film strip / frame / light-leak graphics must exist in storage before a preview renders
            overlays.ensure_in(result.movie)
        except Exception as e:  # noqa: BLE001 — the design is still useful; the admin can retry the preview
            log.warning("overlay upload failed for analysis %s: %s", aid, e)
            result.breakdown.setdefault("notes", []).append("Could not upload the effect graphics; a preview may miss them.")
    form = {**result.form, "movie_format": "shotstack"}  # results made before the Shotstack switch have no such mark
    fields: dict[str, Any] = {"breakdown": result.breakdown, "form": form, "movie_json": result.movie,
                              "validation_errors": result.errors, "model": model}
    if result.movie is not None and result.errors:
        _set(aid, **fields, stage="repair", status="queued")  # the trigger starts the repair in a fresh invocation
        return "repair"
    _set(aid, **fields, stage="done", status="ready" if result.movie is not None else "error",
         error=None if result.movie is not None else "Claude did not return a template. Press Retry.")
    return "ready"


def _review(result: "design_mod.Design", reply: str, first: list, measurements: dict, row: dict, model: str,
            started: float) -> "design_mod.Design":
    """Second look: when the design still leaves out measured parts of the reference (call-screen buttons, the texts over a
    photo), Claude gets the list and returns a corrected template. Only when there is time left in this invocation (Vercel
    allows 300 s), and the new design is used only if it is valid and leaves out less."""
    if result.movie is None or result.errors:
        return result
    missing = design_mod.gaps(result.movie, measurements)
    left = REVIEW_BUDGET_SEC - (time.monotonic() - started)
    if not missing or left < REVIEW_MIN_SEC:
        return result
    t = time.monotonic()
    try:
        again = claude.chat_json(design_mod.SYSTEM, design_mod.review_messages(first, reply, missing), model=model,
                                 effort=get_settings().ai_design_effort, timeout=left, speed=get_settings().ai_design_speed)
        _log_ai(model, True, t, None)
        better = design_mod.build(again, measurements=measurements, bpm=row.get("bpm"))
    except (claude.ClaudeError, design_mod.DesignError) as e:
        _log_ai(model, False, t, str(e))
        return result
    still = design_mod.gaps(better.movie, measurements) if better.movie is not None else missing
    if better.movie is None or better.errors or len(still) >= len(missing):
        result.breakdown.setdefault("notes", []).append(f"Second look did not improve the design ({len(missing)} part(s) "
                                                        "of the reference may still be missing).")
        return result
    better.breakdown.setdefault("notes", []).append(f"Second look: added {len(missing) - len(still)} part(s) Claude first left out.")
    return better


def _repair(aid: str, row: dict) -> str:
    form = row.get("form") or {}
    n = int(form.get("photos_max") or design_mod.photos_used(row.get("movie_json")) or 1)
    try:
        res = json_fix.fix(row["movie_json"], photos_min=n, photos_max=n)
    except (claude.ClaudeError, RuntimeError) as e:
        # keep Claude's design: the admin can still open it and use Fix with AI / edit by hand in the template form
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
        if stage == "prepare":  # nothing to do until the admin presses "Analyze this part"
            _set(aid, status="ready")
            return "prepare"
        if stage == "repair" and row.get("movie_json"):
            return _repair(aid, row)
        fresh = int((row.get("measurements") or {}).get("version") or 1) >= analyze_mod.MEASURE_VERSION
        if row.get("measurements") and row.get("sheet_paths") and fresh:
            measurements, images = row["measurements"], _images(row["sheet_paths"])
        else:
            measurements, images = _analyze(aid, row)
            if needs_area_check(measurements, row):
                _set(aid, stage="crop", status="ready", error=None)
                return "crop"
        return _design(aid, row, measurements, images)
    except analyze_mod.AnalysisError as e:
        _set(aid, status="error", error=str(e))
        return "error"
    except (claude.ClaudeError, design_mod.DesignError, RuntimeError) as e:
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
        _set(r["id"], status="error", error="Timed out (Claude can be slow with pictures). Press Retry: finished steps are kept.")
        done["timed_out"] += 1
    return done
