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


def talk_with_a_pause(path: Path) -> Path:
    """1 s of tone, 1.5 s of silence, 1 s of tone, with a picture the whole time."""
    ffmpeg.run_ffmpeg(
        [
            "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=16000:duration=1",
            "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono:d=1.5",
            "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=16000:duration=1",
            "-filter_complex", "[1][2][3]concat=n=3:v=0:a=1[a]",
            "-map", "0:v", "-map", "[a]", "-t", "3.5",
            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            str(path),
        ]
    )  # fmt: skip
    return path


def two_scenes(path: Path) -> Path:
    """Two very different pictures, one after the other, for the shot finder."""
    ffmpeg.run_ffmpeg(
        [
            "-f", "lavfi", "-i", "color=c=red:size=320x240:rate=25:d=2",
            "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:d=2",
            "-filter_complex", "[0][1]concat=n=2:v=1:a=0[v]", "-map", "[v]",
            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(path),
        ]
    )  # fmt: skip
    return path
