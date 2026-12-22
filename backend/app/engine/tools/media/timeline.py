"""The cut as a file that a person can open in an editing program (S39-07).

``to_otio`` writes an OpenTimelineIO file (Apache 2.0, the ``media`` extra): the ranges as clips,
the sections as markers, the music on a second track. ``to_edl`` is our own text writer of a
CMX 3600 list, for programs and machines where the package is not there. Both read the same edit
list and write times in frames of the source."""

from __future__ import annotations

from typing import Any

DEFAULT_FPS = 25.0


def to_frames(seconds: float, fps: float) -> int:
    """Whole frames, a half frame rounds up (never to the even one)."""
    return int(seconds * fps + 0.5)


def timecode(seconds: float, fps: float = DEFAULT_FPS) -> str:
    frames_in_second = round(fps)
    total = to_frames(seconds, fps)
    hours, rest = divmod(total, 3600 * frames_in_second)
    minutes, rest = divmod(rest, 60 * frames_in_second)
    secs, frames = divmod(rest, frames_in_second)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}:{frames:02d}"


def to_edl(
    edit: dict[str, Any], *, title: str = "Cut", clip_name: str = "talk", fps: float = DEFAULT_FPS
) -> str:
    """A CMX 3600 list: one event for each range, the sections as comments."""
    lines = [f"TITLE: {title}", "FCM: NON-DROP FRAME", ""]
    markers = {each["start"]: each["title"] for each in edit.get("sections", [])}
    for number, each in enumerate(edit["ranges"], start=1):
        lines.append(
            f"{number:03d}  AX       AA/V  C        "
            f"{timecode(each['start'], fps)} {timecode(each['end'], fps)} "
            f"{timecode(each['out_start'], fps)} {timecode(each['out_end'], fps)}"
        )
        lines.append(f"* FROM CLIP NAME: {clip_name}")
        for at, name in markers.items():
            if each["out_start"] - 1e-6 <= at < each["out_end"] - 1e-6:
                lines.append(f"* SECTION: {name} ({timecode(at, fps)})")
        lines.append("")
    return "\n".join(lines)


def to_otio(
    edit: dict[str, Any],
    *,
    title: str = "Cut",
    clip_name: str = "talk",
    music_name: str | None = None,
    fps: float = DEFAULT_FPS,
) -> str:
    """The OTIO JSON text. Raises ImportError when the package is not installed."""
    import opentimelineio as otio

    def at(seconds: float) -> otio.opentime.RationalTime:
        return otio.opentime.RationalTime(to_frames(seconds, fps), fps)

    timeline = otio.schema.Timeline(name=title)
    video = otio.schema.Track(name="Talk", kind=otio.schema.TrackKind.Video)
    audio = otio.schema.Track(name="Talk sound", kind=otio.schema.TrackKind.Audio)
    for each in edit["ranges"]:
        source = otio.opentime.TimeRange(at(each["start"]), at(each["end"] - each["start"]))
        reference = otio.schema.ExternalReference(target_url=clip_name)
        video.append(
            otio.schema.Clip(name=clip_name, media_reference=reference, source_range=source)
        )
        audio.append(
            otio.schema.Clip(
                name=clip_name,
                media_reference=otio.schema.ExternalReference(target_url=clip_name),
                source_range=source,
            )
        )
    for section in edit.get("sections", []):
        marker = otio.schema.Marker(
            name=section["title"],
            marked_range=otio.opentime.TimeRange(at(section["start"]), at(0)),
        )
        video.markers.append(marker)
    timeline.tracks.append(video)
    timeline.tracks.append(audio)
    if music_name and edit.get("music"):
        music = otio.schema.Track(name="Music", kind=otio.schema.TrackKind.Audio)
        music.append(
            otio.schema.Clip(
                name=music_name,
                media_reference=otio.schema.ExternalReference(target_url=music_name),
                source_range=otio.opentime.TimeRange(at(0), at(edit["total"])),
            )
        )
        timeline.tracks.append(music)
    return otio.adapters.write_to_string(timeline, "otio_json")
