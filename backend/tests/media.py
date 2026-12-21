"""Tiny media files for the tests, made by ffmpeg itself. No real footage is ever used."""

from pathlib import Path

import pytest

from app.engine.tools.media import ffmpeg

needs_ffmpeg = pytest.mark.skipif(
    not __import__("shutil").which("ffmpeg"), reason="ffmpeg is not installed here"
)


def clip(path: Path, *, seconds: float = 2.0, size: str = "320x240", quiet: bool = False) -> Path:
    """A short video with a picture and a sine tone (or silence, when ``quiet``)."""
    sound = "anullsrc=r=16000:cl=mono" if quiet else "sine=frequency=440:sample_rate=16000"
    ffmpeg.run_ffmpeg(
        [
            "-f", "lavfi", "-i", f"testsrc2=size={size}:rate=25",
            "-f", "lavfi", "-i", sound,
            "-t", str(seconds), "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "aac", "-shortest", str(path),
        ]
    )  # fmt: skip
    return path


def tone(path: Path, *, seconds: float = 1.0) -> Path:
    ffmpeg.run_ffmpeg(["-f", "lavfi", "-i", "sine=frequency=330", "-t", str(seconds), str(path)])
    return path


def picture(path: Path, *, size: str = "64x48") -> Path:
    ffmpeg.run_ffmpeg(["-f", "lavfi", "-i", f"testsrc2=size={size}", "-frames:v", "1", str(path)])
    return path
