"""Unit and render smoke tests for the internal 2D video feature."""
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from app import asgi
from app.config import config

from app.controllers.v1 import animation2d as api
from app.models.exception import HttpException
from app.services.animation2d_engine import render_mp4, scenes_from_script


def request():
    return SimpleNamespace(headers={"x-task-id": "request-2d"})


def test_animation_request_is_bounded():
    for invalid in ("", "x" * 851):
        with pytest.raises(ValidationError):
            api.Animation2DRequest(topic="Original", script=invalid)
    for duration in (0, 7, 17, 100):
        with pytest.raises(ValidationError):
            api.Animation2DRequest(topic="Original", script="A new song", duration_seconds=duration)


def test_script_partition_and_title_limits(tmp_path):
    assert len(scenes_from_script("A short original story")) == 1
    assert len(scenes_from_script("story " * 120)) <= 4
    with pytest.raises(ValueError):
        render_mp4("", "A story", tmp_path / "no.mp4")


def test_private_animation_is_disabled_without_operator_opt_in():
    with patch.dict("os.environ", {"PLUTEVIRAL_2D_RENDERING_ENABLED": "false"}):
        with patch.object(api.jobs, "submit") as mock:
            with pytest.raises(HttpException) as error:
                api.create_animation(request(), api.Animation2DRequest(topic="Song", script="A new journey"))
            assert error.value.status_code == 503
            mock.assert_not_called()


def test_2d_opt_in_is_independent_of_paid_ai_video_services():
    with patch.dict("os.environ", {
        "PLUTEVIRAL_2D_RENDERING_ENABLED": "true",
        "PLUTEVIRAL_RENDERING_ENABLED": "false",
        "PLUTEVIRAL_AI_REQUESTS_ENABLED": "false",
    }):
        with patch.object(api.jobs, "submit", return_value="12345678-1234-1234-1234-123456789012"):
            result = api.create_animation(request(), api.Animation2DRequest(topic="Song", script="New beginnings"))
            assert result["data"]["task_id"] == "12345678-1234-1234-1234-123456789012"


def test_2d_status_download_remains_authenticated_and_task_scoped():
    task_id = "12345678-1234-1234-1234-123456789012"
    mock_job = {"state": 1, "progress": 100, "path": "/tmp/example.mp4", "error": None}
    with patch.dict("os.environ", {"PLUTEVIRAL_2D_RENDERING_ENABLED": "true"}):
        with patch.object(api.jobs, "get", return_value=mock_job):
            status = api.animation_status(request(), task_id)["data"]
            assert status["videos"] == [f"/api/v1/animation2d/{task_id}/download"]
            result = api.animation_download(request(), task_id)
            assert result.media_type == "video/mp4"
        with pytest.raises(HttpException):
            api.animation_status(request(), "../private")
        with patch.object(api.jobs, "get", return_value=None):
            with pytest.raises(HttpException):
                api.animation_download(request(), task_id)


@pytest.mark.skipif(subprocess.call(["sh", "-c", "command -v ffmpeg >/dev/null"]) != 0, reason="FFmpeg unavailable")
def test_generates_valid_h264_video(tmp_path):
    video = tmp_path / "2d-animation.mp4"
    render_mp4("My first song", "A new day brings a new opportunity.", video, duration_seconds=8, fps=3)
    assert video.stat().st_size > 3000
    assert b"ftyp" in video.read_bytes()[:64]
    details = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                              "stream=codec_name,width,height", "-of", "default=noprint_wrappers=1",
                              str(video)], capture_output=True, text=True, check=True).stdout
    assert "codec_name=h264" in details
    assert "width=360" in details and "height=640" in details

def test_http_authentication_blocks_untrusted_animation_calls():
    client = TestClient(asgi.app)
    with patch.dict(config.app, {"api_key": "internal-test-only-secret"}):
        with patch.dict("os.environ", {"PLUTEVIRAL_2D_RENDERING_ENABLED": "false"}):
            missing = client.post("/api/v1/animation2d", json={"topic": "Song", "script": "Our story"})
            wrong = client.get("/api/v1/animation2d/12345678-1234-1234-1234-123456789012",
                               headers={"x-api-key": "bad-key"})
            accepted = client.post("/api/v1/animation2d",
                                   json={"topic": "Song", "script": "Our story"},
                                   headers={"x-api-key": "internal-test-only-secret"})
            assert missing.status_code == 401
            assert wrong.status_code == 401
            assert accepted.status_code == 503
