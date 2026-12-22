"""The jobs that prepare a file: probe, proxy, audio, pauses, shots, pictures (S37-05).

Each one is a job of a workflow (``register_media_jobs``). It gets the file from the subject
of the run (``file_id``), writes what it made beside the file (``store.derived_dir``) and answers
with a small dict. The ideas of the pictures follow video-use (MIT), written by us (see
THIRD_PARTY_NOTICES.md). Words that a client reads are not here (D194).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

from app.core.task_kinds import HandOut, TaskContext, TaskKind, register_task_kinds
from app.core.transaction import transaction
from app.engine.catalog.employee_spec import TaskType
from app.engine.tools.jobs import JobFailed, register_facts, register_job
from app.engine.tools.media import ffmpeg, machines, phrases, reframe, store, transcribe
from app.engine.tools.media.settings import video_settings
from app.engine.workflows import next_parts
from app.extensions import db
from app.models.media import MediaFile

MEDIA = "media"


def _file(company_id: uuid.UUID, settings: dict[str, Any]) -> MediaFile:
    try:
        return store.get_media(company_id, uuid.UUID(str(settings["file_id"])))
    except (KeyError, ValueError) as error:
        raise JobFailed("This step was not told which file to work on.") from error


def _source(media: MediaFile) -> Path:
    path = store.path_of(media)
    if not path.exists():
        raise JobFailed(f"The file {media.name} is not on this machine any more.")
    return path


def _derived(media: MediaFile) -> Path:
    folder = store.derived_dir(media)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _wrapped(call, *args, **kwargs):
    """The job says what went wrong in a sentence, whatever ffmpeg said."""
    try:
        return call(*args, **kwargs)
    except subprocess.TimeoutExpired as error:
        raise JobFailed("ffmpeg took too long on this file.") from error
    except ffmpeg.AppError as error:
        raise JobFailed(error.message) from error


# --- probe ------------------------------------------------------------------------------------


def _fraction(text: str | None) -> float | None:
    try:
        top, _, bottom = (text or "").partition("/")
        return float(top) / float(bottom or 1) if float(bottom or 1) else None
    except ValueError:
        return None


_LUFS = re.compile(r"^\s*I:\s*(-?[\d.]+)\s*LUFS", re.MULTILINE)
_PEAK = re.compile(r"Peak:\s*(-?[\d.]+|-inf)\s*dBFS", re.MULTILINE)


def parse_loudness(report: str) -> dict[str, float | None]:
    """The integrated loudness and true peak from the summary ffmpeg prints at the end."""
    tail = report[report.rfind("Summary:") :] if "Summary:" in report else report
    lufs, peak = _LUFS.findall(tail), _PEAK.findall(tail)

    def number(found: list[str]) -> float | None:
        try:
            return float(found[-1])
        except (IndexError, ValueError):
            return None

    return {"integrated_lufs": number(lufs), "true_peak_dbfs": number(peak)}


def summarize(found: dict[str, Any]) -> dict[str, Any]:
    """Length, shape, frame rate (a variable one is flagged), turn and sound, from ffprobe."""
    streams = found.get("streams", [])
    video = next((each for each in streams if each.get("codec_type") == "video"), None)
    audio = next((each for each in streams if each.get("codec_type") == "audio"), None)
    summary: dict[str, Any] = {"duration": _fraction(found.get("format", {}).get("duration"))}
    summary["duration"] = float(found.get("format", {}).get("duration") or 0) or None
    if video:
        average, nominal = (
            _fraction(video.get("avg_frame_rate")),
            _fraction(video.get("r_frame_rate")),
        )
        rotation = 0
        for side in video.get("side_data_list", []) or []:
            rotation = int(side.get("rotation", rotation) or 0)
        rotation = int((video.get("tags") or {}).get("rotate", rotation) or 0)
        summary |= {
            "width": video.get("width"),
            "height": video.get("height"),
            "fps": round(average, 3) if average else None,
            # Phones record at a variable rate: the average and the nominal rate then differ
            "variable_frame_rate": bool(average and nominal and abs(average - nominal) > 0.5),
            "rotation": rotation % 360,
            "video_codec": video.get("codec_name"),
        }
    if audio:
        summary |= {
            "audio_channels": audio.get("channels"),
            "audio_rate": int(audio["sample_rate"]) if audio.get("sample_rate") else None,
        }
    summary["has_audio"] = audio is not None
    return summary


def probe(company_id: uuid.UUID, task_id: uuid.UUID, settings: dict[str, Any]) -> dict[str, Any]:
    media = _file(company_id, settings)
    source = _source(media)
    found = _wrapped(ffmpeg.probe_json, source)
    summary = summarize(found)
    if summary["has_audio"]:
        done = _wrapped(
            ffmpeg.run_ffmpeg,
            ["-i", str(source), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
        )
        summary |= parse_loudness(done.stderr)
    with transaction():
        row = db.session.get_one(MediaFile, media.id)
        row.probe = {**found, "summary": summary}
        row.duration = summary["duration"] or row.duration
    return summary


# --- proxy and audio --------------------------------------------------------------------------


def _hardware_encoder() -> str | None:
    """h264_nvenc when this machine has the card and ffmpeg has the encoder."""
    if not shutil.which("nvidia-smi"):
        return None
    done = subprocess.run(
        [ffmpeg.ffmpeg_path(), "-hide_banner", "-encoders"], capture_output=True, text=True
    )
    return "h264_nvenc" if "h264_nvenc" in done.stdout else None


def proxy(company_id: uuid.UUID, task_id: uuid.UUID, settings: dict[str, Any]) -> dict[str, Any]:
    """A small H.264 copy for pictures and previews."""
    media = _file(company_id, settings)
    target = _derived(media) / "proxy.mp4"
    height = video_settings().proxy_height
    encoder = _hardware_encoder() or "libx264"
    quality = ["-cq", "30"] if encoder == "h264_nvenc" else ["-preset", "veryfast", "-crf", "28"]
    _wrapped(
        ffmpeg.run_ffmpeg,
        [
            "-i", str(_source(media)),
            "-vf", f"scale=-2:'min({height},ih)'",
            "-c:v", encoder, *quality, "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(target),
        ],
    )  # fmt: skip
    return {"proxy": target.name, "encoder": encoder, "size": target.stat().st_size}


def audio(company_id: uuid.UUID, task_id: uuid.UUID, settings: dict[str, Any]) -> dict[str, Any]:
    """16 kHz mono sound, which is what the words are written from."""
    media = _file(company_id, settings)
    target = _derived(media) / "audio.wav"
    _wrapped(
        ffmpeg.run_ffmpeg,
        [
            "-i",
            str(_source(media)),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(target),
        ],
    )
    return {"audio": target.name, "size": target.stat().st_size}


# --- pauses -----------------------------------------------------------------------------------

_START = re.compile(r"silence_start:\s*(-?[\d.]+)")
_END = re.compile(r"silence_end:\s*(-?[\d.]+)\s*\|\s*silence_duration:\s*([\d.]+)")


def parse_pauses(report: str, duration: float | None) -> list[dict[str, float]]:
    """The silences ffmpeg reported. A silence that runs to the end has no end line."""
    found: list[dict[str, float]] = []
    start = None
    for line in report.splitlines():
        if (hit := _START.search(line)) is not None:
            start = max(0.0, float(hit.group(1)))
        elif (hit := _END.search(line)) is not None and start is not None:
            found.append({"start": round(start, 3), "end": round(float(hit.group(1)), 3),
                          "length": round(float(hit.group(2)), 3)})  # fmt: skip
            start = None
    if start is not None and duration and duration > start:
        found.append({"start": round(start, 3), "end": round(duration, 3),
                      "length": round(duration - start, 3)})  # fmt: skip
    return found


def pauses(company_id: uuid.UUID, task_id: uuid.UUID, settings: dict[str, Any]) -> dict[str, Any]:
    media = _file(company_id, settings)
    wanted = video_settings()
    noise = wanted.pause_threshold_db
    done = _wrapped(
        ffmpeg.run_ffmpeg,
        [
            "-i", str(_source(media)), "-vn",
            "-af", f"silencedetect=noise={noise}dB:d={wanted.pause_min_seconds}",
            "-f", "null", "-",
        ],
    )  # fmt: skip
    found = parse_pauses(done.stderr, media.duration)
    (_derived(media) / "pauses.json").write_text(json.dumps(found), encoding="utf-8")
    longest = max((each["length"] for each in found), default=0.0)
    return {"pauses": found[:500], "count": len(found), "longest": longest}


# --- shots ------------------------------------------------------------------------------------


def shots(company_id: uuid.UUID, task_id: uuid.UUID, settings: dict[str, Any]) -> dict[str, Any]:
    """The cuts between shots (PySceneDetect, content detector), and one frame for each shot."""
    try:
        from scenedetect import ContentDetector, detect
    except ImportError as error:
        raise JobFailed(
            "The shot finder is not installed here: pip install -e .[media]."
        ) from error
    media = _file(company_id, settings)
    source = _source(media)
    scenes = detect(str(source), ContentDetector())
    if not scenes:  # one shot from the first frame to the last
        scenes = [(None, None)]
    folder = _derived(media) / "shots"
    folder.mkdir(exist_ok=True)
    found = []
    for number, (begin, end) in enumerate(scenes, 1):
        start = begin.seconds if begin else 0.0
        stop = end.seconds if end else (media.duration or start)
        middle = start + (stop - start) / 2
        frame = folder / f"S{number:03d}.jpg"
        _wrapped(
            ffmpeg.run_ffmpeg,
            ["-ss", f"{middle:.3f}", "-i", str(source), "-frames:v", "1", "-q:v", "4", str(frame)],
        )
        found.append(
            {"number": number, "start": round(start, 3), "end": round(stop, 3), "frame": frame.name}
        )
    return {"shots": found[:500], "count": len(found)}


# --- pictures ---------------------------------------------------------------------------------


def times_in(start: float, end: float, count: int) -> list[float]:
    """``count`` moments spread over the range, each in the middle of its own part."""
    part = (end - start) / count
    return [round(start + part * (number + 0.5), 3) for number in range(count)]


def pictures(company_id: uuid.UUID, task_id: uuid.UUID, settings: dict[str, Any]) -> dict[str, Any]:
    """A strip of frames of a range, with the shape of the sound under it, to look at."""
    media = _file(company_id, settings)
    wanted = video_settings()
    count = int(settings.get("count") or wanted.pictures_count)
    start = float(settings.get("start") or 0)
    end = float(settings.get("end") or media.duration or 0)
    if end <= start:
        raise JobFailed("There is nothing between the start and the end of this range.")
    folder = _derived(media)
    look_at = folder / "proxy.mp4"
    source = look_at if look_at.exists() else _source(media)
    sound = folder / "audio.wav"
    width = 240
    strip, wave = folder / "strip.png", folder / "wave.png"
    length = end - start
    _wrapped(
        ffmpeg.run_ffmpeg,
        [
            "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(source),
            "-vf", f"fps={count}/{length:.3f},scale={width}:-2,tile={count}x1",
            "-frames:v", "1", str(strip),
        ],
    )  # fmt: skip
    audio_source = sound if sound.exists() else source
    _wrapped(
        ffmpeg.run_ffmpeg,
        [
            "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(audio_source),
            "-filter_complex", f"showwavespic=s={width * count}x80:colors=0x10b981",
            "-frames:v", "1", str(wave),
        ],
    )  # fmt: skip
    target = folder / f"range-{start:.0f}-{end:.0f}.png"
    _wrapped(
        ffmpeg.run_ffmpeg,
        [
            "-i",
            str(strip),
            "-i",
            str(wave),
            "-filter_complex",
            "vstack=inputs=2",
            "-frames:v",
            "1",
            str(target),
        ],
    )
    return {"picture": target.name, "times": times_in(start, end, count)}


# --- faces, for an upright crop -----------------------------------------------------------------


def spans_of(settings: dict[str, Any], duration: float | None) -> list[tuple[float, float]]:
    """The parts of the file to look at: ``spans`` [{start, end}], or one ``start`` and ``end``."""
    raw = settings.get("spans")
    if raw is None and settings.get("end") is not None:
        raw = [{"start": settings.get("start") or 0, "end": settings["end"]}]
    try:
        spans = [(float(each["start"]), float(each["end"])) for each in raw or []]
    except (KeyError, TypeError, ValueError) as error:
        raise JobFailed("The parts to look at must each have a start and an end.") from error
    if duration:
        spans = [(max(0.0, start), min(end, duration)) for start, end in spans]
    spans = sorted((start, end) for start, end in spans if end > start)
    if not spans:
        raise JobFailed("This step was not told which parts of the video to look at.")
    return spans


def read_plan(media: MediaFile, plan_file: str) -> dict[str, Any]:
    """The crop plan that ``faces`` kept beside the file."""
    return json.loads((_derived(media) / plan_file).read_text(encoding="utf-8"))


def faces(company_id: uuid.UUID, task_id: uuid.UUID, settings: dict[str, Any]) -> dict[str, Any]:
    """Where to crop the file to an upright frame, from the faces inside the given spans only
    (S41-04). The plan is kept beside the file; the answer is a short summary of it."""
    model = machines.face_model_path()
    if model is None:
        raise JobFailed(
            "The face model is not on this machine, so it cannot make a wide video narrow."
        )
    media = _file(company_id, settings)
    try:
        import cv2  # noqa: F401
    except ImportError as error:
        raise JobFailed("OpenCV is not installed here: pip install -e .[media].") from error
    source = _source(media)
    summary = summarize(_wrapped(ffmpeg.probe_json, source))
    width, height = int(summary.get("width") or 0), int(summary.get("height") or 0)
    if not width or not height:
        raise JobFailed(f"The file {media.name} has no picture, so it cannot be cropped.")
    if summary.get("rotation") in (90, 270):  # ffmpeg turns the picture upright when it reads it
        width, height = height, width
    spans = spans_of(settings, summary.get("duration"))
    wanted = reframe.reframe_settings()
    folder = _derived(media)
    smaller = folder / "proxy.mp4"
    reader = reframe.frame_reader(
        smaller if smaller.exists() else source, (width, height), wanted.detect_width
    )
    plan = _wrapped(
        reframe.look_at, spans, (width, height), reframe.yunet_finder(model, wanted), reader, wanted
    )
    key = hashlib.sha256(json.dumps(plan["spans"]).encode()).hexdigest()[:12]
    target = folder / f"faces-{key}.json"
    target.write_text(json.dumps(plan), encoding="utf-8")
    return {"plan_file": target.name, **reframe.summary(plan)}


# --- the workflow that prepares a file ---------------------------------------------------------

# Files with these roles have something said in them: their words and pauses are worked out
SPEAKING_ROLES = ("main", "voice", "unknown")


def file_facts(company_id: uuid.UUID, subject: dict[str, str]) -> dict[str, Any]:
    """What the conditions of ``media_prepare`` read: the role and kind of the file."""
    media = store.get_media(company_id, uuid.UUID(subject["file_id"]))
    speech = media.kind in ("video", "audio") and media.role in SPEAKING_ROLES
    return {
        "role": media.role,
        "kind": media.kind,
        "speech": speech,
        # A file that came with its words (a made video mapped from another) is not heard again
        "words_wanted": speech and transcribe.latest(company_id, media) is None,
    }


def run_prepare(context: TaskContext) -> dict[str, Any]:
    """The leader of ``media_prepare``: hands out the steps, then tells what was made. No AI."""
    if not context.parts:
        raise HandOut(next_parts(context))
    made = {key: part.result for key, part in context.parts.items() if part.result}
    return {"headline": f"The file is prepared: {len(made)} steps made something.", "steps": made}


PREPARE_KIND = TaskKind(
    "media.prepare",
    run_prepare,
    built_in=TaskType(key="media.prepare", title="Preparing a media file", tier="fast"),
    asks="Please prepare this media file.",
)


# --- what the pack of media registers ---------------------------------------------------------


def register_media_jobs() -> None:
    register_task_kinds(PREPARE_KIND)
    register_facts("media_file", file_facts)
    register_job("media.probe", queue=MEDIA, run=probe, needs=("probe",))
    register_job("media.proxy", queue=MEDIA, run=proxy, needs=("render",))
    register_job("media.audio", queue=MEDIA, run=audio, needs=("render",))
    register_job("media.words", queue=MEDIA, run=transcribe.words, needs=("words:small",))
    register_job("media.phrases", queue=MEDIA, run=phrases.phrases, needs=("probe",))
    register_job("media.pauses", queue=MEDIA, run=pauses, needs=("render",))
    register_job("media.shots", queue=MEDIA, run=shots, needs=("shots",))
    register_job("media.pictures", queue=MEDIA, run=pictures, needs=("pictures",))
    register_job("media.faces", queue=MEDIA, run=faces, needs=("reframe",))
