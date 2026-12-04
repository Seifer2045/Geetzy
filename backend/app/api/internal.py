"""Called by Supabase (pg_net / pg_cron) and by Shotstack. Never by the app."""
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import pipeline
from ..auth import check_webhook_secret, require_internal
from ..providers import claude
from ..reverse import service as analyzer
from ..services import json_fix, notify, song_design
from ..studio import service as studio_service
from ..video import fonts, presets, shotstack_template, song_spec
from ..video.shotstack import DONE, FAILED

router = APIRouter()


@router.post("/internal/gifts/{gid}/run", dependencies=[Depends(require_internal)])
def internal_run(gid: str):
    return {"result": pipeline.run_gift(gid)}


@router.post("/internal/templates/{tid}/art", dependencies=[Depends(require_internal)])
def internal_template_art(tid: str):
    return {"result": studio_service.run_art(tid)}


@router.post("/internal/templates/{tid}/preview", dependencies=[Depends(require_internal)])
def internal_template_preview(tid: str):
    return {"result": studio_service.run_preview(tid)}


@router.post("/internal/analyses/{aid}/run", dependencies=[Depends(require_internal)])
def internal_analysis_run(aid: str):
    """Video analyzer job (admin): measure the reference video, let Claude write the template, repair it if needed."""
    return {"result": analyzer.run(aid)}


@router.post("/internal/templates/{tid}/song", dependencies=[Depends(require_internal)])
def internal_template_song(tid: str):
    return {"result": song_design.generate(tid)}


class ValidateSongInput(BaseModel):
    spec: dict | list | str | int | float | bool | None
    duration_sec: int | None = Field(default=None, ge=3, le=60)


@router.post("/internal/song/validate", dependencies=[Depends(require_internal)])
def internal_validate_song(body: ValidateSongInput):
    """Admin's song JSON editor: same rules on Save as when the song is generated."""
    return {"errors": song_spec.validate(body.spec, duration_sec=body.duration_sec)}


class ValidateMovieInput(BaseModel):
    movie: dict | list | str | int | float | bool | None  # whatever the admin pasted; validate() says what is wrong
    photos_min: int = Field(default=1, ge=1, le=10)
    photos_max: int = Field(default=5, ge=1, le=10)


@router.post("/internal/movie/validate", dependencies=[Depends(require_internal)])
def internal_validate_movie(body: ValidateMovieInput):
    """Used by the admin's Validate button and Save: Shotstack JSON (from Shotstack Studio / a starter / the analyzer)."""
    errs = shotstack_template.validate(body.movie, photos_min=body.photos_min, photos_max=min(body.photos_max, 10))
    return {"errors": errs or fonts.errors(body.movie)}  # dead font links fail the render on Shotstack (422)


class FixMovieInput(BaseModel):
    movie: dict | list | str | int | float | bool | None  # the admin's text (or object); the fixer checks it first
    photos_min: int = Field(default=1, ge=1, le=10)
    photos_max: int = Field(default=5, ge=1, le=10)


@router.post("/internal/movie/fix", dependencies=[Depends(require_internal)])
def internal_fix_movie(body: FixMovieInput):
    """"Fix with AI": Claude repairs a pasted design. Always 200: `error` is a plain message the admin can read."""
    try:
        res = json_fix.fix(body.movie, photos_min=body.photos_min, photos_max=min(body.photos_max, 10))
    except (claude.ClaudeError, RuntimeError) as e:
        return {"movie": None, "errors": [], "changed": False, "note": "", "error": str(e)[:300]}
    return {"movie": res.movie, "errors": res.errors, "changed": res.changed, "note": res.note, "error": None}


@router.get("/internal/presets", dependencies=[Depends(require_internal)])
def internal_presets():
    """Starter templates for the admin: id, name, description, photo counts (no JSON, which is fetched one at a time)."""
    return {"presets": presets.summaries()}


@router.get("/internal/presets/{pid}", dependencies=[Depends(require_internal)])
def internal_preset(pid: str):
    preset = presets.get(pid)
    if not preset:
        raise HTTPException(404, "Starter template not found")
    return preset


@router.post("/internal/campaigns/{cid}/send", dependencies=[Depends(require_internal)])
def internal_campaign_send(cid: str):
    """Admin notification: started by the insert trigger (send now) or the sweep (scheduled / continuing)."""
    return {"result": notify.send_campaign(cid)}


@router.post("/internal/campaigns/{cid}/test", dependencies=[Depends(require_internal)])
def internal_campaign_test(cid: str, user: str):
    """Admin "Send test to me": the push to one user's phones."""
    return notify.send_test(cid, user)


@router.post("/internal/sweep", dependencies=[Depends(require_internal)])
def internal_sweep():
    return pipeline.sweep()


@router.post("/webhooks/shotstack")
def shotstack_webhook(secret: str, job: str, type: str = "gift", payload: dict[str, Any] = Body(default_factory=dict)):
    """Shotstack callback: {"type": "edit", "action": "render", "id", "status": "done"|"failed", "url", "error"}."""
    check_webhook_secret(secret)
    if payload.get("test"):
        return {"ok": True}
    status = payload.get("status")
    if status not in (DONE, FAILED):  # Shotstack may also report in-between steps: only the end matters
        return {"result": "ignored"}
    done = {"success": status == DONE, "video_url": payload.get("url"), "error": payload.get("error") or None}
    if type == "template":  # admin's template preview
        return {"result": studio_service.on_template_preview_done(job, **done)}
    return {"result": pipeline.on_render_done(job, **done)}
