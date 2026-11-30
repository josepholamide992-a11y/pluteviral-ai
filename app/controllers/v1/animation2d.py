"""Authenticated opt-in cartoon animation service for private PluteViral use."""
import os
import re

from fastapi import Depends, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.controllers import base
from app.controllers.v1.base import new_router
from app.models.exception import HttpException
from app.services.animation2d_engine import QueueFull, jobs, scenes_from_script
from app.utils import utils

router = new_router(dependencies=[Depends(base.verify_token)])
UUID_PATTERN = re.compile(r"^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$")


class Animation2DRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=120)
    script: str = Field(min_length=1, max_length=850)
    duration_seconds: int = Field(default=12, ge=8, le=16)


def require_enabled(request):
    if os.getenv("PLUTEVIRAL_2D_RENDERING_ENABLED") != "true":
        raise HttpException(task_id=base.get_task_id(request), status_code=503,
                            message="2D animation is disabled by the operator")


def require_id(request, task_id):
    if not UUID_PATTERN.fullmatch(task_id):
        raise HttpException(task_id=base.get_task_id(request), status_code=404,
                            message="Animation not found")


@router.post("/animation2d", summary="Create an original 2D cartoon MP4")
def create_animation(request: Request, body: Animation2DRequest):
    require_enabled(request)
    try:
        scenes_from_script(body.script)
        task_id = jobs.submit(body.topic.strip(), body.script.strip(), body.duration_seconds)
    except (ValueError, QueueFull) as exc:
        raise HttpException(task_id=base.get_task_id(request),
                            status_code=429 if isinstance(exc, QueueFull) else 400,
                            message=str(exc))
    return utils.get_response(200, {"task_id": task_id})


@router.get("/animation2d/{task_id}", summary="Check a cartoon animation job")
def animation_status(request: Request, task_id: str):
    require_enabled(request)
    require_id(request, task_id)
    job = jobs.get(task_id)
    if job is None:
        raise HttpException(task_id=base.get_task_id(request), status_code=404,
                            message="Animation not found")
    return utils.get_response(200, {
        "task_id": task_id, "state": job["state"], "progress": job["progress"],
        "videos": [f"/api/v1/animation2d/{task_id}/download"] if job["state"] == 1 else [],
        "error": job["error"],
    })


@router.get("/animation2d/{task_id}/download", summary="Authenticated MP4 download")
def animation_download(request: Request, task_id: str):
    require_enabled(request)
    require_id(request, task_id)
    job = jobs.get(task_id)
    if job is None or job["state"] != 1 or not job["path"]:
        raise HttpException(task_id=base.get_task_id(request), status_code=404,
                            message="Animation not ready")
    return FileResponse(job["path"], media_type="video/mp4",
                        filename="pluteviral-2d-" + task_id + ".mp4",
                        headers={"Cache-Control": "private, no-store"})
