"""CPU-only 2D character animation service. No paid external AI providers."""
import math
import os
import re
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, FPS = 360, 640, 12
DURATION = 12
MAX_OUTSTANDING = 2
TTL_SECONDS = 3600
OUTPUT_DIR = Path(tempfile.gettempdir()) / "pluteviral_2d"


def _font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/" + name, size)
    except OSError:
        return ImageFont.load_default()


def _lines(draw, value, font, max_width, max_lines=3):
    words = " ".join(value.split()).split(" ")
    lines, current = [], ""
    for word in words:
        next_line = (current + " " + word).strip()
        if draw.textbbox((0, 0), next_line, font=font)[2] <= max_width:
            current = next_line
            continue
        if current:
            lines.append(current)
            current = ""
        for char in word:
            trial = current + char
            if current and draw.textbbox((0, 0), trial, font=font)[2] > max_width:
                lines.append(current)
                current = char
            else:
                current = trial
    if current:
        lines.append(current)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        final = lines[-1]
        while final and draw.textbbox((0, 0), final + "...", font=font)[2] > max_width:
            final = final[:-1]
        lines[-1] = final + "..."
    return lines


def scenes_from_script(script):
    script = " ".join(script.split())
    if not script or len(script) > 850:
        raise ValueError("Script must contain 1 to 850 characters")
    words = script.split(" ")
    scenes, current = [], ""
    for word in words:
        if current and len(current) + len(word) + 1 > 112:
            scenes.append(current)
            current = ""
        current += (" " if current else "") + word
    if current:
        scenes.append(current)
    if len(scenes) > 4:
        scenes = [scenes[0], " ".join(scenes[1:-2])[:145], scenes[-2], scenes[-1]]
    return scenes


def frame(topic, script, second, duration=DURATION):
    scenes = scenes_from_script(script)
    index = min(len(scenes) - 1, int(second / duration * len(scenes)))
    palettes = [((12, 24, 50), (34, 59, 90), (180, 242, 139)),
                ((42, 19, 70), (77, 46, 102), (250, 183, 110)),
                ((8, 53, 60), (18, 91, 88), (165, 234, 206))]
    top, bottom, accent = palettes[index % len(palettes)]
    img = Image.new("RGB", (WIDTH, HEIGHT), top)
    dr = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        mix = y / HEIGHT
        dr.line((0, y, WIDTH, y),
                fill=tuple(int(a * (1 - mix) + b * mix) for a, b in zip(top, bottom)))
    dr.ellipse((225, 91, 315, 181), fill=(251, 203, 119))
    for n in range(3):
        x = (45 + n * 135 + second * (8 + n)) % 460 - 50
        y = 147 + n * 39
        dr.ellipse((x - 25, y - 8, x + 30, y + 11), fill=(159, 164, 185))
        dr.ellipse((x - 12, y - 19, x + 10, y + 8), fill=(205, 207, 223))
    dr.polygon([(0, 442), (52, 398), (104, 440), (162, 387), (236, 448),
                (303, 407), (WIDTH, 442), (WIDTH, HEIGHT), (0, HEIGHT)], fill=(20, 37, 57))
    dr.ellipse((-90, 494, WIDTH + 100, 782), fill=(17, 41, 48))
    dr.line((0, 524, WIDTH, 524), fill=accent, width=4)
    # Original flat cartoon with head, moving arm, eyes and smile.
    x = 121 + int(math.sin(second * 1.1) * 14)
    y = 380 + int(math.sin(second * 5) * 6)
    dr.ellipse((x - 52, 492, x + 59, 505), fill=(6, 21, 30))
    dr.line((x - 13, y + 95, x - 25, y + 152), fill=(39, 74, 107), width=16)
    dr.line((x + 13, y + 95, x + 25, y + 152), fill=(39, 74, 107), width=16)
    dr.ellipse((x - 43, y + 144, x - 8, y + 161), fill=(245, 245, 247))
    dr.ellipse((x + 8, y + 144, x + 43, y + 161), fill=(245, 245, 247))
    dr.rounded_rectangle((x - 35, y + 13, x + 36, y + 103), radius=20, fill=accent)
    dr.line((x - 27, y + 44, x - 56, y + 85), fill=(181, 113, 78), width=13)
    wave = int(math.sin(second * 6) * 23)
    dr.line((x + 27, y + 43, x + 55, y + wave), fill=(181, 113, 78), width=13)
    dr.ellipse((x + 46, y - 10 + wave, x + 66, y + 10 + wave), fill=(205, 139, 103))
    dr.ellipse((x - 34, y - 68, x + 37, y + 20), fill=(180, 117, 78))
    dr.pieslice((x - 35, y - 80, x + 39, y - 2), 180, 360, fill=(18, 25, 37))
    for eye in (-12, 15):
        if abs(math.sin(second * 1.7)) > 0.987:
            dr.line((x + eye - 3, y - 29, x + eye + 3, y - 29), fill=(22, 25, 31), width=3)
        else:
            dr.ellipse((x + eye - 3, y - 35, x + eye + 4, y - 25), fill=(22, 25, 31))
    dr.arc((x - 12, y - 18, x + 17, y + 4), 0, 180, fill=(45, 29, 31), width=3)
    dr.rounded_rectangle((20, 31, WIDTH - 20, 117), radius=16, fill=(8, 23, 39), outline=accent, width=2)
    for n, txt in enumerate(_lines(dr, topic, _font(23, True), WIDTH - 70, 2)):
        dr.text((34, 42 + n * 29), txt, fill=(252, 252, 255), font=_font(23, True))
    dr.rounded_rectangle((20, 525, WIDTH - 20, 620), radius=17, fill=(5, 19, 37),
                         outline=(80, 120, 140), width=2)
    dr.text((36, 532), f"SCENE {index + 1:02d} / {len(scenes):02d}",
            font=_font(11, True), fill=accent)
    for n, txt in enumerate(_lines(dr, scenes[index], _font(15, True), WIDTH - 70, 3)):
        dr.text((36, 556 + n * 18), txt, fill=(245, 249, 251), font=_font(15, True))
    dr.rounded_rectangle((208, 280, 339, 342), radius=17, fill=(250, 249, 239))
    dr.polygon([(245, 342), (254, 357), (263, 342)], fill=(250, 249, 239))
    dr.text((220, 293), ("HELLO!", "WATCH THIS", "LET'S GO!")[index % 3],
            fill=(30, 38, 50), font=_font(15, True))
    return img


def render_mp4(topic, script, output, duration_seconds=DURATION, fps=FPS):
    if not 1 <= len(topic.strip()) <= 120:
        raise ValueError("Title must contain 1–120 characters")
    if not 8 <= duration_seconds <= 16:
        raise ValueError("Duration must be 8–16 seconds")
    scenes_from_script(script)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo",
           "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(fps),
           "-i", "pipe:0", "-an", "-c:v", "libx264", "-threads", "1",
           "-preset", "ultrafast", "-crf", "28", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(output)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE)
    try:
        for n in range(duration_seconds * fps):
            if proc.poll() is not None:
                raise RuntimeError("Video encoder exited unexpectedly")
            proc.stdin.write(frame(topic, script, n / fps, duration_seconds).tobytes())
        proc.stdin.close()
        exit_code = proc.wait(timeout=35)
        errors = proc.stderr.read(512).decode("utf-8", "replace")
        if exit_code != 0:
            raise RuntimeError("Video encoding failed: " + errors[:120])
        if not output.is_file() or output.stat().st_size < 3000:
            raise RuntimeError("Video encoder returned an empty file")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
        if proc.stderr:
            proc.stderr.close()


class QueueFull(Exception):
    pass


class AnimationJobs:
    """At most one active and one queued render, with time-limited MP4 files."""
    def __init__(self, folder=OUTPUT_DIR):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.folder.chmod(0o700)
        self.lock = threading.RLock()
        self.slots = threading.BoundedSemaphore(MAX_OUTSTANDING)
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="2d-video")
        self.jobs = {}

    def cleanup(self):
        now = time.monotonic()
        with self.lock:
            for key, job in list(self.jobs.items()):
                if job["state"] != 0 and now - job["created"] > TTL_SECONDS:
                    if job["path"]:
                        Path(job["path"]).unlink(missing_ok=True)
                    del self.jobs[key]

    def submit(self, topic, script, duration):
        self.cleanup()
        scenes_from_script(script)
        if not self.slots.acquire(blocking=False):
            raise QueueFull("2D rendering queue is full")
        task_id = str(uuid4())
        with self.lock:
            self.jobs[task_id] = {"state": 0, "progress": 0, "path": None,
                                  "created": time.monotonic(), "error": None}
        try:
            self.executor.submit(self._run, task_id, topic, script, duration)
        except Exception:
            with self.lock:
                self.jobs.pop(task_id, None)
            self.slots.release()
            raise
        return task_id

    def _run(self, task_id, topic, script, duration):
        target = self.folder / (task_id + ".mp4")
        try:
            render_mp4(topic, script, target, duration)
            with self.lock:
                self.jobs[task_id].update(state=1, progress=100, path=str(target))
        except Exception:
            target.unlink(missing_ok=True)
            with self.lock:
                self.jobs[task_id].update(state=-1, error="2D render failed")
        finally:
            self.slots.release()

    def get(self, task_id):
        self.cleanup()
        with self.lock:
            item = self.jobs.get(task_id)
            return dict(item) if item else None


jobs = AnimationJobs()
