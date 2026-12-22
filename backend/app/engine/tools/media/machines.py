"""The computers that do media work, what each one can do, and who may be sent a job.

A media worker writes a row when it starts and every minute (``heartbeat``). Code derives
``can`` from what the machine found out about itself (``derive_can``): nobody types it in. A job
with ``needs`` is sent only when a machine seen lately can do it, and else it waits and says why;
it is never skipped quietly (D185).
"""

from __future__ import annotations

import ctypes
import hashlib
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from flask import current_app
from sqlalchemy import select

from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.engine.tools.media import ffmpeg, store
from app.extensions import db
from app.models.media import MediaMachine

# A machine not heard from for this long is taken as gone
SEEN_WITHIN = timedelta(minutes=3)
# A graphics card with this much memory runs the large model
GPU_MB_FOR_LARGE = 6000
ABILITIES = (
    "probe",
    "render",
    "words:small",
    "words:large",
    "shots",
    "pictures",
    "reframe",
    "big_captions",
    "voice_copy",
    "speakers",
)


def face_model_path() -> Path | None:
    """The face model, when the setting names a file whose sha256 is the one in the data file."""
    chosen = current_app.config.get("MEDIA_FACE_MODEL") or ""
    if not chosen or not Path(chosen).is_file():
        return None
    wanted = json.loads(catalog_file("video", "reframe.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(Path(chosen).read_bytes()).hexdigest()
    return Path(chosen) if digest == wanted["face_model"]["sha256"] else None


def words() -> dict[str, Any]:
    return json.loads(catalog_file("video", "machine_words.json").read_text(encoding="utf-8"))


# --- What a machine finds out about itself ----------------------------------------------------


def _module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _ram_gb() -> float | None:
    try:
        if sys.platform == "win32":

            class Memory(ctypes.Structure):
                _fields_ = [
                    ("length", ctypes.c_ulong),
                    ("load", ctypes.c_ulong),
                    ("total", ctypes.c_ulonglong),
                    ("free", ctypes.c_ulonglong),
                    ("page_total", ctypes.c_ulonglong),
                    ("page_free", ctypes.c_ulonglong),
                    ("virtual_total", ctypes.c_ulonglong),
                    ("virtual_free", ctypes.c_ulonglong),
                    ("extended", ctypes.c_ulonglong),
                ]

            memory = Memory()
            memory.length = ctypes.sizeof(Memory)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory))
            return round(memory.total / 1024**3, 1)
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return round(int(line.split()[1]) / 1024**2, 1)
    except (OSError, ValueError, AttributeError):
        pass
    return None


def _gpu() -> dict[str, Any] | None:
    """The first NVIDIA card, from ``nvidia-smi``, if the machine has one."""
    if not shutil.which("nvidia-smi"):
        return None
    try:
        done = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        name, memory = done.stdout.strip().splitlines()[0].rsplit(",", 1)
        return {"name": name.strip(), "memory_mb": int(memory)}
    except (OSError, subprocess.TimeoutExpired, IndexError, ValueError):
        return None


def _cached_whisper_sizes() -> list[str]:
    """The sizes of faster-whisper models already downloaded (they are not fetched here)."""
    home = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface")
    hub = home / "hub" if (home / "hub").exists() else home
    found = [
        folder.name.rsplit("faster-whisper-", 1)[1]
        for folder in hub.glob("models--*faster-whisper-*")
        if (folder / "snapshots").exists() and any((folder / "snapshots").iterdir())
    ]
    return sorted(found)


def _voice_weights_here() -> bool:
    """The voice model's files are in the Hugging Face cache (fetched once, never by a run)."""
    from app.engine.tools.media.voice_settings import voice_settings

    local = voice_settings().local
    home = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface")
    hub = home / "hub" if (home / "hub").exists() else home
    for folder in hub.glob(f"models--{local.repo.replace('/', '--')}/snapshots/*"):
        if all((folder / name).exists() for name in local.files):
            return True
    return False


def _python_has(python: str | None, module: str) -> bool:
    """Whether the Python of an own environment has a package (the engine runs as a subprocess)."""
    if not python or not Path(python).exists():
        return False
    try:
        done = subprocess.run(
            [
                python,
                "-c",
                f"import importlib.util as u,sys;sys.exit(u.find_spec('{module}') is None)",
            ],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def gather_info() -> dict[str, Any]:
    """Everything the machine can say about itself. Never a key, only whether there is one."""
    config = current_app.config
    root = store.media_root()
    root.mkdir(parents=True, exist_ok=True)
    whisper_python = config.get("WHISPER_PYTHON")
    voice_python = config.get("VOICE_PYTHON")
    return {
        "ffmpeg": ffmpeg.version(),
        "cores": os.cpu_count(),
        "ram_gb": _ram_gb(),
        "gpu": _gpu(),
        "free_disk_gb": round(shutil.disk_usage(root).free / 1024**3, 1),
        "whisper": _module("faster_whisper") or _python_has(whisper_python, "faster_whisper"),
        "whisper_through_python": bool(whisper_python) and not _module("faster_whisper"),
        "whisper_models_cached": _cached_whisper_sizes(),
        "voice_local": (_module("chatterbox") or _python_has(voice_python, "chatterbox"))
        and _voice_weights_here(),
        "voice_through_python": bool(voice_python) and not _module("chatterbox"),
        "voice_engine": config.get("VOICE_ENGINE", "auto"),
        "scenedetect": _module("scenedetect"),
        "opencv": _module("cv2"),
        "face_model": face_model_path() is not None,
        "libass": ffmpeg.has_filter("ass"),
        "elevenlabs_key": bool(config.get("ELEVENLABS_API_KEY")),
    }


def derive_can(info: dict[str, Any]) -> list[str]:
    """What a machine can do. Code reads facts and decides; nobody types this in."""
    can: list[str] = []
    ffmpeg_here = bool(info.get("ffmpeg"))
    if ffmpeg_here:
        can += ["probe", "render", "pictures"]
    if info.get("whisper"):
        can.append("words:small")
        gpu = info.get("gpu") or {}
        if gpu.get("memory_mb", 0) >= GPU_MB_FOR_LARGE:
            can.append("words:large")
    if ffmpeg_here and info.get("scenedetect") and info.get("opencv"):
        can.append("shots")
    if ffmpeg_here and info.get("opencv") and info.get("face_model"):
        can.append("reframe")
    if ffmpeg_here and info.get("libass"):
        can.append("big_captions")
    if info.get("voice_engine") != "off" and (
        info.get("voice_local") or info.get("elevenlabs_key")
    ):
        can.append("voice_copy")
    if info.get("elevenlabs_key"):
        can.append("speakers")
    return [each for each in ABILITIES if each in can]


def cannot(can: list[str]) -> list[dict[str, str]]:
    """What a machine cannot do, with the fix, in the words of the data file."""
    known = words()["abilities"]
    return [
        {"ability": each, "label": known[each]["label"], "fix": known[each]["fix"]}
        for each in ABILITIES
        if each not in can
    ]


# --- The table --------------------------------------------------------------------------------


def machine_name() -> str:
    return f"media@{socket.gethostname()}"


def heartbeat(now: datetime, name: str | None = None) -> MediaMachine:
    """Write this machine's row. Called when the media worker starts and every minute."""
    info = gather_info()
    can = derive_can(info)
    with transaction():
        row = db.session.scalar(
            select(MediaMachine).where(MediaMachine.name == (name or machine_name()))
        )
        if row is None:
            row = MediaMachine(name=name or machine_name())
            db.session.add(row)
        row.last_seen, row.info, row.can = now, info, can
    return row


def machines() -> list[MediaMachine]:
    return list(db.session.scalars(select(MediaMachine).order_by(MediaMachine.name)))


def seen_lately(now: datetime) -> list[MediaMachine]:
    return [each for each in machines() if each.last_seen >= now - SEEN_WITHIN]


def waiting_reason(needs: tuple[str, ...], now: datetime) -> str | None:
    """None when a machine seen lately can do all of ``needs``; else why the job has to wait."""
    if not needs:
        return None
    alive = seen_lately(now)
    text = words()["no_machine"]
    if not alive:
        return text["none"]
    if any(set(needs) <= set(each.can) for each in alive):
        return None
    missing = next(ability for ability in needs if all(ability not in each.can for each in alive))
    known = words()["abilities"][missing]
    return text["cannot"].format(label=known["label"], fix=known["fix"])
