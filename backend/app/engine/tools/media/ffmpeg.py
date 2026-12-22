"""Finding and running ffmpeg and ffprobe. Every other media module goes through here."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from flask import current_app

from app.core.errors import AppError

# A probe of a damaged file must not hang the worker
PROBE_SECONDS = 60


class MediaToolMissing(AppError):
    status = 503
    code = "ffmpeg_missing"
    message = "ffmpeg is not installed on this machine, so media work cannot be done here."


def _tool(name: str) -> str:
    chosen = current_app.config.get("FFMPEG_PATH")
    if chosen:
        folder = Path(chosen)
        beside = (folder if folder.is_dir() else folder.parent) / name
        for candidate in (beside, beside.with_suffix(".exe")):
            if candidate.exists():
                return str(candidate)
        if folder.is_file() and folder.stem == "ffmpeg" and name == "ffmpeg":
            return str(folder)
    found = shutil.which(name)
    if found:
        return found
    if name == "ffmpeg":
        try:  # the development fallback (the package imageio-ffmpeg)
            import imageio_ffmpeg

            return imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            pass
    raise MediaToolMissing()


def ffmpeg_path() -> str:
    return _tool("ffmpeg")


def ffprobe_path() -> str:
    return _tool("ffprobe")


def have_tools() -> bool:
    try:
        ffmpeg_path()
        ffprobe_path()
    except MediaToolMissing:
        return False
    return True


def version() -> str | None:
    """The first line of ``ffmpeg -version``, or none when it is not here."""
    try:
        out = subprocess.run(
            [ffmpeg_path(), "-version"], capture_output=True, text=True, timeout=20, check=False
        )
    except (MediaToolMissing, OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.splitlines()[0] if out.stdout else None


def has_filter(name: str) -> bool:
    """Whether this ffmpeg has a filter (the ``ass`` filter needs libass)."""
    try:
        out = subprocess.run(
            [ffmpeg_path(), "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (MediaToolMissing, OSError, subprocess.TimeoutExpired):
        return False
    return any(line.split()[1:2] == [name] for line in out.stdout.splitlines())


def run_ffmpeg(
    args: list[str], *, timeout: int = 3600, cwd: Path | None = None
) -> subprocess.CompletedProcess:
    """ffmpeg without questions and without a banner. A failure says what ffmpeg said last."""
    command = [ffmpeg_path(), "-hide_banner", "-nostdin", "-y", *args]
    done = subprocess.run(
        command, capture_output=True, text=True, timeout=timeout, check=False, cwd=cwd
    )
    if done.returncode != 0:
        last = (done.stderr.strip().splitlines() or ["ffmpeg stopped"])[-1]
        raise AppError(f"ffmpeg could not do this: {last}", code="ffmpeg_failed", status=422)
    return done


def probe_json(path: Path) -> dict[str, Any]:
    """What ffprobe says about a file, or an error with a sentence when it cannot read it."""
    command = [
        ffprobe_path(),
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    try:
        done = subprocess.run(
            command, capture_output=True, text=True, timeout=PROBE_SECONDS, check=False
        )
    except subprocess.TimeoutExpired as error:
        raise AppError(NOT_READABLE, code="unreadable_media", status=422) from error
    try:
        found = json.loads(done.stdout or "{}")
    except ValueError:
        found = {}
    if done.returncode != 0 or not found.get("streams"):
        raise AppError(NOT_READABLE, code="unreadable_media", status=422)
    return found


NOT_READABLE = (
    "This file cannot be read as video, sound or a picture. Check that it is not damaged, "
    "and try another file."
)
