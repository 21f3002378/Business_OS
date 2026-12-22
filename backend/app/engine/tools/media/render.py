"""Turn an edit list into one video file with ffmpeg (S39-05). Code only: no model, no AI.

The steps, each its own ffmpeg run so that a long video never has to sit in memory:

1. each range is cut from its source, with its zoom and colour and a short sound fade at both
   edges, into a piece of the same size, frame rate and sound format as every other piece;
2. the pieces are joined by the concat demuxer, without encoding them again;
3. one pass adds the name line, the music (ducked under the voice) and, last, the captions;
4. the loudness is measured, then set to the target in a second ``loudnorm`` pass.

A font is looked for before any text is drawn: ffmpeg draws nothing, and says nothing, when a
font is missing. The engine does not know the table of a cut; a pack calls ``render`` and keeps
the file with ``keep_made``.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from flask import current_app

from app.core.errors import AppError
from app.core.history import Actor, audit
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.engine.tools.jobs import JobFailed
from app.engine.tools.media import captions_ass, ffmpeg, store
from app.engine.tools.media.edit_list import to_srt
from app.engine.tools.media.reframe import crop_x, reframe_settings
from app.extensions import db
from app.models.media import MEDIA_KINDS, MediaFile
from app.services.company.companies import get_company, origin_for


@dataclass(frozen=True)
class Quality:
    # None: the height of the source
    height: int | None
    preset: str
    crf: int
    # The quality number of the hardware encoder
    cq: int


QUALITIES = {
    "preview": Quality(height=720, preset="veryfast", crf=28, cq=30),
    "final": Quality(height=None, preset="medium", crf=20, cq=21),
}
AUDIO_RATE = 48000
TRUE_PEAK = -2.0  # leaves room for the AAC step, which adds up to 1 dB (check.HIGHEST_PEAK is -1)
LOUDNESS_RANGE = 11
# The most that the limiter may take off the highest peaks before the gain (dB)
LIMIT_AT_MOST = 6.0
MUSIC_FADE_SECONDS = 2.0
FONT_SUFFIXES = (".ttf", ".otf", ".ttc")
# Noto Sans (SIL Open Font License) first; a font the system has when Noto is not installed
WANTED_FONTS = {
    "latin": ("NotoSans-Regular.ttf",),
    "devanagari": ("NotoSansDevanagari-Regular.ttf",),
}
FALLBACK_FONTS = {
    "latin": (
        "DejaVuSans.ttf",
        "LiberationSans-Regular.ttf",
        "Arial.ttf",
        "Helvetica.ttc",
        "segoeui.ttf",
    ),
    "devanagari": ("Nirmala.ttc", "Nirmala.ttf", "mangal.ttf", "Lohit-Devanagari.ttf"),
}
# The bold fonts of the big captions: Noto first, then what systems have
WANTED_BOLD = {
    "latin": ("NotoSans-Bold.ttf",),
    "devanagari": ("NotoSansDevanagari-Bold.ttf",),
}
FALLBACK_BOLD = {
    "latin": ("DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "arialbd.ttf", "segoeui.ttf"),
    "devanagari": ("Nirmala.ttc", "Nirmala.ttf", "mangal.ttf", "Lohit-Devanagari.ttf"),
}


# --- fonts ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FontChoice:
    path: Path
    # True when it is the font we want (Noto); False when it is one the system had
    wanted: bool
    note: str | None


def font_folders() -> list[Path]:
    """Where fonts are looked for: the folder in the settings first, then the system's."""
    chosen = current_app.config.get("MEDIA_FONT_DIR") or os.environ.get("MEDIA_FONT_DIR")
    folders = [Path(chosen)] if chosen else []
    home = Path.home()
    if sys.platform == "win32":
        folders += [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"]
        if os.environ.get("LOCALAPPDATA"):
            folders.append(Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "Windows" / "Fonts")
    elif sys.platform == "darwin":
        folders += [Path("/Library/Fonts"), Path("/System/Library/Fonts"), home / "Library/Fonts"]
    else:
        folders += [
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
            home / ".local/share/fonts",
            home / ".fonts",
        ]
    return folders


def _fonts_in(folders: list[Path]) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for folder in folders:
        if not folder.is_dir():
            continue
        for path in folder.rglob("*"):
            if path.suffix.lower() in FONT_SUFFIXES:
                found.setdefault(path.name.lower(), path)
    return found


def script_of(text: str) -> str:
    return "devanagari" if any("\u0900" <= each <= "\u097f" for each in text) else "latin"


def family_of(path: Path) -> str:
    """The family name that libass asks for, from the data file (``catalog/video/fonts.json``)."""
    families = json.loads(catalog_file("video", "fonts.json").read_text(encoding="utf-8"))
    return str(families["families"].get(path.name, path.stem))


def find_font(text: str, folders: list[Path] | None = None, *, bold: bool = False) -> FontChoice:
    """The font for this text. Noto Sans when it is here, else a system font, which is said."""
    script = script_of(text)
    known = _fonts_in(font_folders() if folders is None else folders)
    wanted = (WANTED_BOLD if bold else WANTED_FONTS)[script]
    fallback = (FALLBACK_BOLD if bold else FALLBACK_FONTS)[script]
    for name in wanted:
        if name.lower() in known:
            return FontChoice(known[name.lower()], True, None)
    for name in fallback:
        if name.lower() in known:
            return FontChoice(
                known[name.lower()],
                False,
                f"Noto Sans was not found on this machine, so the text uses {name} instead.",
            )
    raise JobFailed(
        "No font was found on this machine, so the text cannot be drawn on the video. "
        "Install Noto Sans, or set MEDIA_FONT_DIR to a folder with it."
    )


# --- small helpers ----------------------------------------------------------------------------


def filter_path(path: Path) -> str:
    """A file path inside an ffmpeg filter: forward slashes, the drive colon escaped, quoted."""
    text = path.resolve().as_posix().replace(":", "\\:").replace("'", "'\\''")
    return f"'{text}'"


def _even(number: float) -> int:
    return max(2, int(round(number / 2)) * 2)


def _wrapped(call, *args, **kwargs):
    try:
        return call(*args, **kwargs)
    except subprocess.TimeoutExpired as error:
        raise JobFailed("ffmpeg took too long on this video.") from error
    except AppError as error:
        raise JobFailed(error.message) from error


@dataclass(frozen=True)
class SourceInfo:
    width: int
    height: int
    fps: float
    has_audio: bool
    duration: float


def source_info(path: Path) -> SourceInfo:
    found = _wrapped(ffmpeg.probe_json, path)
    streams = found.get("streams", [])
    video = next((each for each in streams if each.get("codec_type") == "video"), None)
    if video is None:
        raise JobFailed(f"The file {path.name} has no picture, so it cannot be cut into a video.")
    top, _, bottom = str(video.get("avg_frame_rate") or "30/1").partition("/")
    try:
        fps = float(top) / float(bottom or 1)
    except (ValueError, ZeroDivisionError):
        fps = 30.0
    width, height = int(video["width"]), int(video["height"])
    rotation = int((video.get("tags") or {}).get("rotate", 0) or 0)
    for side in video.get("side_data_list", []) or []:
        rotation = int(side.get("rotation", rotation) or 0)
    if abs(rotation) % 180 == 90:  # ffmpeg turns the picture upright when it decodes it
        width, height = height, width
    return SourceInfo(
        width=width,
        height=height,
        fps=round(fps, 3) if 1 <= fps <= 120 else 30.0,
        has_audio=any(each.get("codec_type") == "audio" for each in streams),
        duration=float(found.get("format", {}).get("duration") or 0),
    )


def sound_info(path: Path) -> SourceInfo:
    """A file whose picture is not used (a talk of sound only, or one whose picture comes from
    other files): it needs sound; its size is not asked."""
    found = _wrapped(ffmpeg.probe_json, path)
    streams = found.get("streams", [])
    if not any(each.get("codec_type") == "audio" for each in streams):
        raise JobFailed(f"The file {path.name} has no sound, so it cannot be cut into a video.")
    return SourceInfo(
        width=0, height=0, fps=0.0, has_audio=True,
        duration=float(found.get("format", {}).get("duration") or 0),
    )  # fmt: skip


def output_size(
    info: SourceInfo, quality: Quality, frame: dict[str, Any] | None = None
) -> tuple[int, int]:
    """The size of the video made. With a ``frame`` (an upright clip): ``final`` is the frame,
    ``preview`` keeps its shape with the short side at the preview height (720x1280)."""
    if frame:
        width, height = int(frame["width"]), int(frame["height"])
        short = min(width, height)
        scale = min(1.0, quality.height / short) if quality.height else 1.0
        return _even(width * scale), _even(height * scale)
    height = min(quality.height, info.height) if quality.height else info.height
    return _even(info.width * height / info.height), _even(height)


def _encoder() -> str:
    from app.engine.tools.media.prepare import _hardware_encoder

    return _hardware_encoder() or "libx264"


def _video_codec(encoder: str, quality: Quality) -> list[str]:
    if encoder == "h264_nvenc":
        return ["-c:v", encoder, "-cq", str(quality.cq), "-pix_fmt", "yuv420p"]
    return [
        "-c:v", encoder, "-preset", quality.preset, "-crf", str(quality.crf), "-pix_fmt", "yuv420p",
    ]  # fmt: skip


# --- 1. the pieces ----------------------------------------------------------------------------


def piece_filters(
    each: dict[str, Any], edit: dict[str, Any], size: tuple[int, int], fps: float, length: float
) -> tuple[str, str]:
    """The picture and the sound filters of one range."""
    width, height = size
    video: list[str] = []
    seen = each.get("picture") or {}
    if seen.get("hold"):
        # A clip shorter than its piece stays on its last frame (S43-09)
        video.append(f"tpad=stop_mode=clone:stop_duration={float(seen['hold']):.3f}")
    if seen.get("photo"):
        # A still picture covers the whole frame
        video += [
            f"scale={width}:{height}:force_original_aspect_ratio=increase",
            f"crop={width}:{height}",
        ]
    elif each.get("reframe") and edit.get("frame"):
        # An upright clip: the crop (or the blurred fit) gives the frame; no zoom here
        video.append(reframe_filter(each["reframe"], float(each["start"]), size))
    else:
        if each.get("zoom") and edit.get("zoom_percent"):
            keep = 1 - float(edit["zoom_percent"]) / 100
            video.append(f"crop=trunc(iw*{keep:.4f}/2)*2:trunc(ih*{keep:.4f}/2)*2")
        video += [
            f"scale={width}:{height}:force_original_aspect_ratio=decrease",
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2",
        ]
    if edit.get("grade_filter"):
        video.append(str(edit["grade_filter"]))
    video += [f"fps={fps}", "setsar=1", "format=yuv420p"]
    fade = min(float(edit.get("fade_seconds") or 0), length / 4)
    sound = [f"aresample={AUDIO_RATE}", "aformat=channel_layouts=stereo"]
    if fade > 0:
        # A range split by the crop goes on without a break: no fade at that edge
        if not each.get("split_before"):
            sound.append(f"afade=t=in:st=0:d={fade:.3f}")
        if not each.get("split_after"):
            sound.append(f"afade=t=out:st={length - fade:.3f}:d={fade:.3f}")
    return ",".join(video), ",".join(sound)


def reframe_filter(plan: dict[str, Any], start: float, size: tuple[int, int]) -> str:
    """The picture of an upright clip from a wide source (S41-04). ``crop``: a 9:16 window whose
    left edge follows the plan in time (the piece starts at t = 0), scaled to the frame.
    ``blur``: the whole picture fitted, on a blurred copy that fills the frame."""
    width, height = size
    if plan.get("mode") == "blur":
        strength = reframe_settings().blur
        return (
            f"split=2[back][front];[back]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},boxblur={strength}:2[blurred];"
            f"[front]scale={width}:{height}:force_original_aspect_ratio=decrease[fitted];"
            "[blurred][fitted]overlay=(main_w-overlay_w)/2:(main_h-overlay_h)/2"
        )
    crop_w, crop_h = (int(each) for each in plan["size"])
    edge = crop_x(plan.get("crop") or [], start) if plan.get("crop") else f"(iw-{crop_w})/2"
    return (
        f"setpts=PTS-STARTPTS,crop=w={crop_w}:h={crop_h}:x='{edge}':y='(ih-{crop_h})/2',"
        f"scale={width}:{height}"
    )


def piece_length(each: dict[str, Any], fps: float) -> float:
    """The length of one piece as it is rendered: whole frames, so that picture and sound of a
    piece are equally long."""
    return max(1, round((float(each["end"]) - float(each["start"])) * fps)) / fps


def piece_lengths(ranges: list[dict[str, Any]], fps: float) -> list[float]:
    """The lengths of all the pieces as they are rendered (S42-09: words of a made video are
    mapped on these times)."""
    return [piece_length(each, fps) for each in ranges]


# Windows takes 32,000 letters on a command line; a talk of an hour has hundreds of captions
LONGEST_GRAPH = 6000


def graph_args(graph: str, work: Path) -> list[str]:
    """The filter graph for ffmpeg: on the command line when it is short, else in a file."""
    if len(graph) <= LONGEST_GRAPH:
        return ["-filter_complex", graph]
    path = work / "graph.txt"
    path.write_text(graph, encoding="utf-8")
    return ["-filter_complex_script", str(path)]


def _piece(
    number: int,
    each: dict[str, Any],
    edit: dict[str, Any],
    source: Path,
    info: SourceInfo,
    size: tuple[int, int],
    fps: float,
    codec: list[str],
    work: Path,
    picture: tuple[Path, float] | None = None,
) -> tuple[Path, float]:
    """One piece. ``picture`` (path, start in that file): the picture comes from another file than
    the sound (a camera); with the edit's ``still`` there is no picture file at all."""
    start = float(each["start"])
    # On the frame grid, so that picture and sound of a piece are equally long
    length = piece_length(each, fps)
    frames = round(length * fps)
    video, sound = piece_filters(each, edit, size, fps, length)
    target = work / f"piece{number:04d}.mkv"
    args = ["-ss", f"{start:.3f}", "-t", f"{length + 0.5:.3f}", "-i", str(source)]
    audio_input = "0:a:0"
    picture_input = "0:v:0"
    if picture is not None or edit.get("still"):
        # The sound is the first input, the picture the second
        if picture is not None:
            path, at = picture
            if (each.get("picture") or {}).get("photo"):
                args += ["-loop", "1", "-framerate", f"{fps}", "-t", f"{length + 0.5:.3f}"]
                args += ["-i", str(path)]
            else:
                args += ["-ss", f"{max(0.0, at):.3f}", "-t", f"{length + 0.5:.3f}", "-i", str(path)]
        else:
            colour, (still_w, still_h) = edit["still"]["colour"], edit["still"]["frame"]
            args += [
                "-f", "lavfi", "-t", f"{length:.3f}",
                "-i", f"color=c=0x{colour}:s={still_w}x{still_h}:r={fps}",
            ]  # fmt: skip
        picture_input = "1:v:0"
    elif not info.has_audio:
        args += ["-f", "lavfi", "-t", f"{length:.3f}", "-i", f"anullsrc=r={AUDIO_RATE}:cl=stereo"]
        audio_input = "1:a:0"
    args += [
        "-map", picture_input, "-map", audio_input, "-vf", video, "-af", sound,
        *codec, "-c:a", "pcm_s16le", "-frames:v", str(frames), "-t", f"{length:.3f}", str(target),
    ]  # fmt: skip
    _wrapped(ffmpeg.run_ffmpeg, args)
    return target, length


# --- 3. text, music, captions -----------------------------------------------------------------


def _between(start: float, end: float) -> str:
    return f"'between(t,{start:.3f},{end:.3f})'"


def _text_filter(text_file: Path, font: Path, start: float, end: float, *, caption: bool) -> str:
    common = (
        f"drawtext=fontfile={filter_path(font)}:textfile={filter_path(text_file)}"
        ":expansion=none:fontcolor=white:line_spacing=6"
    )
    if caption:
        place = ":fontsize=h/18:borderw=3:bordercolor=black@0.8:x=(w-text_w)/2:y=h*0.92-text_h"
    else:
        place = ":fontsize=h/16:box=1:boxcolor=black@0.55:boxborderw=14:x=w*0.06:y=h*0.72-text_h"
    return f"{common}{place}:enable={_between(start, end)}"


def text_filters(
    edit: dict[str, Any], work: Path, folders: list[Path] | None = None
) -> tuple[list[str], list[dict[str, Any]]]:
    """The name line first, the captions last, each with a font that was found first."""
    wanted: list[tuple[str, float, float, bool]] = [
        (str(each["text"]), float(each["start"]), float(each["end"]), False)
        for each in edit.get("overlays") or []
        if str(each.get("text") or "").strip()
    ]
    if edit.get("burn"):
        wanted += [
            (str(each["text"]), float(each["start"]), float(each["end"]), True)
            for each in edit.get("captions") or []
            if str(each.get("text") or "").strip()
        ]
    filters: list[str] = []
    fonts: dict[str, FontChoice] = {}
    for number, (text, start, end, caption) in enumerate(wanted):
        script = script_of(text)
        if script not in fonts:
            fonts[script] = find_font(text, folders)
        text_file = work / f"text{number:04d}.txt"
        text_file.write_text(text, encoding="utf-8")
        filters.append(_text_filter(text_file, fonts[script].path, start, end, caption=caption))
    used = [
        {"script": script, "font": each.path.name, "wanted": each.wanted, "note": each.note}
        for script, each in fonts.items()
    ]
    return filters, used


def music_filters(music: dict[str, Any], music_seconds: float, total: float) -> str:
    """The music: as long as the video at most, quieter, ducked under the voice, faded out."""
    end = min(music_seconds, total) if music_seconds > 0 else total
    fade = min(MUSIC_FADE_SECONDS, end / 2)
    volume = float(music.get("volume") or 0.2)
    chain = (
        f"[1:a]aresample={AUDIO_RATE},aformat=channel_layouts=stereo,atrim=0:{end:.3f},"
        f"asetpts=PTS-STARTPTS,volume={volume:.3f},afade=t=out:st={end - fade:.3f}:d={fade:.3f}"
        "[music]"
    )
    if music.get("duck", True):
        return (
            f"{chain};[0:a]asplit=2[voice][key];"
            "[music][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[ducked];"
            "[voice][ducked]amix=inputs=2:duration=first:normalize=0[a]"
        )
    return f"{chain};[0:a][music]amix=inputs=2:duration=first:normalize=0[a]"


# --- 4. loudness ------------------------------------------------------------------------------


def _loudnorm(target: float) -> str:
    return f"loudnorm=I={target}:TP={TRUE_PEAK}:LRA={LOUDNESS_RANGE}"


def parse_loudnorm(report: str) -> dict[str, str]:
    """The JSON block that ``loudnorm`` prints at the end of the first pass."""
    blocks = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", report)
    if not blocks:
        raise JobFailed("ffmpeg did not say how loud the video is, so it could not be evened out.")
    return json.loads(blocks[-1])


def measure_loudness(path: Path, target: float) -> dict[str, str]:
    done = _wrapped(
        ffmpeg.run_ffmpeg,
        [
            "-i",
            str(path),
            "-vn",
            "-af",
            f"{_loudnorm(target)}:print_format=json",
            "-f",
            "null",
            "-",
        ],
    )
    return parse_loudnorm(done.stderr)


def _second_pass(measured: dict[str, str], target: float) -> str | None:
    try:
        level = float(measured["input_i"])
    except (KeyError, ValueError):
        return None
    if level == float("-inf") or level < -70:  # nothing to hear: nothing to even out
        return None
    # The straight gain keeps the sound as it is, but the peaks must stay under the limit after
    # the gain. When they would not, a short limiter takes the few dB off the highest peaks first
    # (S41-11); when that would be a lot, the dynamic way of the filter is used instead.
    limiter = ""
    way = "true"
    try:
        excess = float(measured["input_tp"]) + (target - level) - TRUE_PEAK
    except (KeyError, ValueError):
        excess = 0.0
    if excess > 0:
        if excess <= LIMIT_AT_MOST:
            ceiling = 10 ** ((float(measured["input_tp"]) - excess) / 20)
            limiter = f"alimiter=limit={ceiling:.3f}:attack=5:release=50:level=disabled,"
        else:
            way = "false"
    return (
        f"{limiter}{_loudnorm(target)}:measured_I={measured['input_i']}"
        f":measured_TP={measured['input_tp']}:measured_LRA={measured['input_lra']}"
        f":measured_thresh={measured['input_thresh']}:offset={measured['target_offset']}"
        f":linear={way},aresample={AUDIO_RATE}"
    )


# --- the whole render -------------------------------------------------------------------------


def render(
    edit: dict[str, Any],
    sources: dict[str, Path],
    target: Path,
    *,
    quality: str = "preview",
    music: Path | None = None,
    work: Path,
    font_folders_: list[Path] | None = None,
) -> dict[str, Any]:
    """Render ``edit`` into ``target`` (an .mp4). ``sources`` maps each range's source to a path.

    Returns what was made: length, size, encoder, the fonts used (with a note when Noto was not
    found), the loudness before and after."""
    if quality not in QUALITIES:
        raise JobFailed("The quality must be preview or final.")
    ranges = edit.get("ranges") or []
    if not ranges:
        raise JobFailed("The edit list has no parts to keep, so there is nothing to render.")
    chosen = QUALITIES[quality]
    still = edit.get("still")
    pictures = {str(each["picture"]["file_id"]) for each in ranges if each.get("picture")}
    infos = {
        key: (sound_info(path) if still or key not in pictures and pictures else source_info(path))
        for key, path in sources.items()
    }
    if still:
        first = SourceInfo(width=int(still["frame"][0]), height=int(still["frame"][1]), fps=25.0,
                           has_audio=True, duration=0.0)  # fmt: skip
    elif ranges[0].get("picture"):
        first = infos[str(ranges[0]["picture"]["file_id"])]
    else:
        first = infos[str(ranges[0]["source"])]
    size = output_size(first, chosen, edit.get("frame"))
    fps = float(edit.get("fps") or first.fps)
    encoder = _encoder()
    codec = _video_codec(encoder, chosen)
    work.mkdir(parents=True, exist_ok=True)

    # 1. the pieces
    pieces: list[tuple[Path, float]] = []
    for number, each in enumerate(ranges):
        key = str(each["source"])
        if key not in sources:
            raise JobFailed("A part of the edit list comes from a file that is not on this order.")
        if float(each["end"]) <= float(each["start"]):
            raise JobFailed("A part of the edit list ends before it begins.")
        seen = None
        if each.get("picture"):
            camera = str(each["picture"]["file_id"])
            if camera not in sources:
                raise JobFailed("A camera of the edit list is not a file of this order.")
            seen = (sources[camera], float(each["start"]) + float(each["picture"]["shift"]))
        pieces.append(
            _piece(number, each, edit, sources[key], infos[key], size, fps, codec, work, seen)
        )
    total = sum(length for _, length in pieces)

    # 2. join them, without encoding again
    listing = work / "pieces.txt"
    listing.write_text("".join(f"file '{path.name}'\n" for path, _ in pieces), encoding="utf-8")
    joined = work / "joined.mkv"
    _wrapped(
        ffmpeg.run_ffmpeg,
        ["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(joined)],
    )

    # 3. the name line, the music, then the captions
    texts, fonts = text_filters(edit, work, font_folders_)
    burn = big_captions_filter(edit, work, size, font_folders_)
    if burn:
        texts.append(burn["filter"])
    graph: list[str] = []
    args = ["-i", str(joined)]
    if music is not None and edit.get("music"):
        music_seconds = source_duration(music)
        args += ["-i", str(music)]
        graph.append(music_filters(edit["music"], music_seconds, total))
        audio_map = "[a]"
    else:
        audio_map = "0:a:0"
    if texts:
        graph.append(f"[0:v]{','.join(texts)}[v]")
        video_map, video_codec = "[v]", codec
    else:
        video_map, video_codec = "0:v:0", ["-c:v", "copy"]
    mixed = work / "mixed.mkv"
    if graph:
        args += graph_args(";".join(graph), work)
    args += ["-map", video_map, "-map", audio_map, *video_codec, "-c:a", "pcm_s16le"]
    args += ["-t", f"{total:.3f}", str(mixed)]
    # libass says which fonts it really used when it is asked for the verbose log
    done = _wrapped(ffmpeg.run_ffmpeg, ["-v", "verbose", *args], cwd=work if burn else None)
    used = captions_ass.families_used(done.stderr) if burn else []

    # 4. the loudness, in two passes
    goal = float(edit.get("loudness") or -14)
    measured = measure_loudness(mixed, goal)
    second = _second_pass(measured, goal)
    sound = ["-af", second] if second else []
    _wrapped(
        ffmpeg.run_ffmpeg,
        [
            "-i", str(mixed), "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy", *sound,
            "-c:a", "aac", "-b:a", "192k", "-ar", str(AUDIO_RATE),
            "-movflags", "+faststart", str(target),
        ],
    )  # fmt: skip
    return {
        "quality": quality,
        "duration": round(source_duration(target), 3),
        "width": size[0],
        "height": size[1],
        "fps": fps,
        "encoder": encoder,
        "pieces": len(pieces),
        "fonts": fonts,
        "font_note": " ".join(
            each["note"] for each in [*fonts, *(burn["fonts"] if burn else [])] if each["note"]
        )
        or None,
        "caption_fonts_used": used,
        "caption_font_note": _caption_font_note(burn, used),
        "loudness_before": _number(measured.get("input_i")),
        "loudness_target": goal,
        "evened_out": second is not None,
    }


def big_captions_filter(
    edit: dict[str, Any], work: Path, size: tuple[int, int], folders: list[Path] | None
) -> dict[str, Any] | None:
    """The big word-by-word captions (S41-05): ``captions.ass`` and the fonts go into the work
    folder; the filter is the last one of the picture. None when the edit list has none."""
    style = edit.get("caption_style")
    words = [
        (str(each["text"]), float(each["start"]), float(each["end"]))
        for each in edit.get("caption_words") or []
    ]
    hook = edit.get("hooks") or edit.get("hook")
    if not style or not (words or hook):
        return None
    if not ffmpeg.has_filter("ass"):
        raise JobFailed("This machine cannot burn in big captions: ffmpeg has no libass.")
    hook_text = " ".join(
        str(each.get("text") or "") for each in ([hook] if isinstance(hook, dict) else hook or [])
    )
    spoken = " ".join(each[0] for each in words) or hook_text
    caption_font = find_font(spoken, folders, bold=True)
    hook_font = find_font(hook_text or spoken, folders, bold=True)
    margins = _margins(edit, size)
    text = captions_ass.build_ass(
        words,
        frame=size,
        margins=margins,
        families={"caption": family_of(caption_font.path), "hook": family_of(hook_font.path)},
        hook=hook,
        style_name=str(style),
    )
    found = {caption_font.path, hook_font.path}
    return {
        "filter": captions_ass.prepare_burn(work, text, sorted(found)),
        "paths": sorted(found),
        "fonts": [
            {"path": str(each.path), "wanted": each.wanted, "note": each.note}
            for each in (caption_font, hook_font)
        ],
    }


def _margins(edit: dict[str, Any], size: tuple[int, int]) -> dict[str, float]:
    """The safe area as shares of the frame: from pixels in the edit list, else the default."""
    given = edit.get("safe_area")
    if not given:
        return captions_ass.safe_margins(None)
    width, height = size
    return {
        "top": float(given["top"]) / height,
        "bottom": float(given["bottom"]) / height,
        "left": float(given["left"]) / width,
        "right": float(given["right"]) / width,
    }


def _caption_font_note(burn: dict[str, Any] | None, used: list[str]) -> str | None:
    """A note when libass did not use the font that code found (it fell back to another)."""
    if not burn or not used:
        return None
    seen = " ".join(used).lower()
    missing = [each.stem for each in burn["paths"] if each.stem.lower() not in seen]
    if not missing:
        return None
    return "The big captions used another font than " + ", ".join(missing) + "."


def _number(text: Any) -> float | None:
    try:
        return round(float(text), 2)
    except (TypeError, ValueError):
        return None


def source_duration(path: Path) -> float:
    found = _wrapped(ffmpeg.probe_json, path)
    return float(found.get("format", {}).get("duration") or 0)


# --- keeping the file -------------------------------------------------------------------------


def work_folder() -> Path:
    """A folder for the pieces, inside the media folder, removed when the render is done."""
    folder = store.media_root() / ".work" / uuid.uuid4().hex
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def keep_made(
    company_id: uuid.UUID,
    path: Path,
    *,
    owner_type: str,
    owner_id: uuid.UUID,
    name: str,
    role: str,
    actor: Actor,
    kind: str = "video",
) -> MediaFile:
    """Keep a file a job made, beside the files of its owner. ``keep_until`` stays empty: the
    pack sets it when the order is closed. Joins the caller's transaction when there is one.
    ``kind`` is one of ``MEDIA_KINDS``: a thumbnail is a "picture" (S41-09)."""
    if kind not in MEDIA_KINDS:
        raise JobFailed(f"A made file cannot be of the kind {kind!r}.")
    size = path.stat().st_size
    try:
        store.check_limits(company_id, size)
    except AppError as error:
        raise JobFailed(error.message) from error
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(store.MB):
            digest.update(block)
    found = _wrapped(ffmpeg.probe_json, path)
    duration = None if kind == "picture" else float(found.get("format", {}).get("duration") or 0)
    with transaction():
        company = get_company(company_id)
        media = MediaFile(
            id=uuid.uuid4(),
            company_id=company_id,
            owner_type=owner_type,
            owner_id=owner_id,
            name=store.clean_name(name),
            role=role,
            size=size,
            sha256=digest.hexdigest(),
            kind=kind,
            duration=duration or None,
            probe=found,
            state="ready",
            keep_until=None,
            data_origin=origin_for(company, actor),
        )
        db.session.add(media)
        db.session.flush()
        stored = store.path_of(media)
        stored.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(stored))
        audit(
            company_id,
            "media.file_made",
            actor=actor,
            target_type="media_file",
            target_id=media.id,
            details={"kind": kind, "size": size, "owner_type": owner_type},
        )
    return media


def write_srt(media: MediaFile, captions: list[dict[str, Any]]) -> Path | None:
    """The captions as an SRT file beside the made video (in its folder of derived files)."""
    if not captions:
        return None
    folder = store.derived_dir(media)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "captions.srt"
    target.write_text(to_srt(captions), encoding="utf-8")
    return target
