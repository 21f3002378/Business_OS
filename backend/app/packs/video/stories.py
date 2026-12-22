"""A video told by a narrated voice (sprint 43): the shots of the client's pictures and clips,
the doubts of such an order, and the voice (``media.voice``).

The word for this kind of video lives only in data: this module reads ``kind.narration`` and asks
"is it there". A voice copy is made only through the consent guard (D243); a standard voice is
nobody's copy and needs no consent."""

from __future__ import annotations

import json
import shutil
import uuid
import wave
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any

from app.core.history import Actor, audit, emit_event
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.engine.tools.jobs import Job, JobFailed
from app.engine.tools.media import ffmpeg, prepare, render, speakers, store
from app.engine.tools.media import voice as voice_tool
from app.engine.tools.media.voice import Line
from app.extensions import db
from app.models.media import MediaFile
from app.packs.client_work.orders import order_of
from app.packs.video import cutting, finding, voice_consents
from app.packs.video.brief import kind_of
from app.packs.video.kinds import NarrationSettings, get_kind
from app.packs.video.rendering import MEDIA

NARRATION_LUFS = -23.0
NARRATION_GAIN_MOST = 12.0
THUMB_WIDTH = 320
CLIP, PHOTO = "clip", "photo"


def narration_of(
    company_id: uuid.UUID, enquiry_id: uuid.UUID
) -> tuple[NarrationSettings, dict[str, Any]]:
    """The narration settings of the order's kind and the brief's details; a job for a kind with
    no narration block stops with a sentence."""
    order = order_of(company_id, enquiry_id)
    details = dict(order.details) if order else {}
    kind = get_kind(kind_of(details))
    if kind is None or kind.narration is None:
        raise JobFailed("This order is not a video with a narrated voice.")
    return kind.narration, details


def _value(details: Mapping[str, Any], key: str) -> Any:
    return (details.get(key) or {}).get("value")


def narrator_mode(narration: NarrationSettings, details: Mapping[str, Any]) -> str:
    """``copy`` (a voice copy), ``standard`` (a standard AI voice) or ``recorded`` (the client's
    own recording). Nothing said: the client records it (the form's default)."""
    said = _value(details, narration.narrator_field)
    if said == narration.copy_value:
        return "copy"
    if said == narration.standard_value:
        return "standard"
    return "recorded"


def language_of(narration: NarrationSettings, details: Mapping[str, Any]) -> str:
    said = _value(details, narration.language_field)
    return said if said in ("en", "hi") else "en"


def _sentence(key: str, **slots: Any) -> str:
    return _lines()[key].format(**slots)


@cache
def _lines() -> dict[str, str]:
    found = json.loads(catalog_file("video", "stories.json").read_text(encoding="utf-8"))
    return found["lines"]


# --- The shots of the client's pictures and clips -----------------------------------------------


def order_folder(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> Path:
    folder = store.folder_of(company_id, "order", enquiry_id) / "derived" / str(enquiry_id)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _shot_files(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[MediaFile]:
    return [
        each
        for each in store.files_of(company_id, "order", enquiry_id)
        if each.role in ("extra", "unknown", "main")
        and each.kind in ("video", "picture")
        and not (each.attributes or {}).get("left_out")
    ]


def _thumb(source: Path, target: Path) -> None:
    ffmpeg.run_ffmpeg(
        [
            "-i",
            str(source),
            "-frames:v",
            "1",
            "-vf",
            f"scale={THUMB_WIDTH}:-2",
            "-q:v",
            "6",
            str(target),
        ]
    )


def story_files(
    company_id: uuid.UUID, task_id: uuid.UUID | None, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """``shots.json`` of an order: every clip's shots and every picture, numbered S01, S02 ..., each
    with a small frame to look at. Code only: no model is called."""
    enquiry_id = uuid.UUID(str(settings["enquiry_id"]))
    narration_of(company_id, enquiry_id)
    folder = order_folder(company_id, enquiry_id)
    frames = folder / "shots"
    frames.mkdir(exist_ok=True)
    found: list[dict[str, Any]] = []
    for media in _shot_files(company_id, enquiry_id):
        source = store.path_of(media)
        if not source.exists():
            raise JobFailed(f"The file {media.name} is not on this machine any more.")
        if media.kind == "picture":
            pieces = [{"start": 0.0, "end": None, "frame": source, "kind": PHOTO}]
        else:
            made = prepare.shots(company_id, task_id, {"file_id": str(media.id)})
            shots_folder = store.derived_dir(media) / "shots"
            pieces = [
                {
                    "start": each["start"],
                    "end": each["end"],
                    "frame": shots_folder / each["frame"],
                    "kind": CLIP,
                }
                for each in made["shots"]
            ]
        for piece in pieces:
            number = len(found) + 1
            name = f"S{number:02d}"
            _thumb(piece["frame"], frames / f"thumb-{name}.jpg")
            seconds = None if piece["end"] is None else round(piece["end"] - piece["start"], 3)
            found.append(
                {
                    "id": name,
                    "file_id": str(media.id),
                    "start": piece["start"],
                    "end": piece["end"],
                    "seconds": seconds,
                    "kind": piece["kind"],
                    "frame": f"shots/thumb-{name}.jpg",
                }
            )
    (folder / "shots.json").write_text(json.dumps(found, indent=1), encoding="utf-8")
    return {"shots": len(found), "clips": sum(1 for each in found if each["kind"] == CLIP)}


def shots_of(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[dict[str, Any]]:
    path = order_folder(company_id, enquiry_id) / "shots.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


# --- The doubts of a narrated video -------------------------------------------------------------


def find_story_doubts(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[finding.Found]:
    """What code can see: the voice consent, the rights, the pictures and the story text."""
    narration, details = narration_of(company_id, enquiry_id)
    order = order_of(company_id, enquiry_id)
    found: list[finding.Found] = []
    mode = narrator_mode(narration, details)
    if mode == "copy":
        from app.models.contact import Contact  # noqa: F401  (the consent is of this client)
        from app.packs.client_work.models import Enquiry

        contact = db.session.get(Enquiry, enquiry_id).contact_id
        if not voice_consents.valid_for(company_id, contact):
            found.append(finding.Found("no_voice_consent"))
    if mode == "recorded" and not any(
        each.role == "voice" for each in store.files_of(company_id, "order", enquiry_id)
    ):
        found.append(finding.Found("no_voice_file"))
    if _value(details, narration.rights_field) is False:
        found.append(finding.Found("rights_not_sure"))
    if not str(_value(details, narration.script_field) or "").strip() and not (
        order and order.for_the_owner
    ):
        found.append(finding.Found("no_story"))
    lines_most = narration.lines_most
    if shots_of(company_id, enquiry_id) and len(shots_of(company_id, enquiry_id)) < lines_most // 2:
        found.append(finding.Found("few_pictures"))
    return found


def story_doubts(
    company_id: uuid.UUID, task_id: uuid.UUID | None, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Write the doubts that code finds. With none, the run goes on at once."""
    from app.packs.video import doubting

    enquiry_id = uuid.UUID(str(settings["enquiry_id"]))
    made = finding.write_doubts(
        company_id,
        enquiry_id,
        find_story_doubts(company_id, enquiry_id),
        actor=Actor.system(),
    )
    with transaction():
        doubting._announce_if_settled(company_id, enquiry_id)
    return {"doubts": len(made)}


# --- The voice ----------------------------------------------------------------------------------


def _write_wave(path: Path, rate: int, frames: bytes) -> None:
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(frames)


def _read_wave(path: Path) -> tuple[int, bytes]:
    with wave.open(str(path), "rb") as handle:
        return handle.getframerate(), handle.readframes(handle.getnframes())


def _trimmed_and_levelled(source: Path, target: Path) -> None:
    """Silence cut at both ends, then the line at one loudness (-23 LUFS, at most 12 dB of gain)."""
    cut = target.with_suffix(".cut.wav")
    both = "silenceremove=start_periods=1:start_threshold=-45dB"
    ffmpeg.run_ffmpeg(
        ["-i", str(source), "-af", f"{both},areverse,{both},areverse",
         "-ar", str(voice_tool.RATE), "-ac", "1", str(cut)]
    )  # fmt: skip
    heard = speakers.loudness_of(cut)
    gain = (
        0.0
        if heard is None
        else max(-NARRATION_GAIN_MOST, min(NARRATION_GAIN_MOST, NARRATION_LUFS - heard))
    )
    ffmpeg.run_ffmpeg(
        ["-i", str(cut), "-af", f"volume={gain:.2f}dB", "-ar", str(voice_tool.RATE), "-ac", "1",
         str(target)]
    )  # fmt: skip
    cut.unlink(missing_ok=True)


def join_lines(
    spoken: list[tuple[str, Path]], narration: NarrationSettings, target: Path
) -> list[dict[str, Any]]:
    """The lines on one clock: ``lead_in`` of silence, each line, ``pause_between`` after each one
    (the last: ``tail``). Returns the start and end of each line in seconds."""
    rate = voice_tool.RATE
    silence = lambda seconds: bytes(2 * round(seconds * rate))  # noqa: E731
    body = silence(narration.lead_in)
    at = narration.lead_in
    timing = []
    for index, (line_id, path) in enumerate(spoken):
        found_rate, frames = _read_wave(path)
        if found_rate != rate:
            raise JobFailed("A line of the voice has the wrong sound rate.")
        seconds = len(frames) / 2 / rate
        timing.append({"id": line_id, "start": round(at, 3), "end": round(at + seconds, 3)})
        after = narration.tail if index == len(spoken) - 1 else narration.pause_between
        body += frames + silence(after)
        at += seconds + after
    _write_wave(target, rate, body)
    return timing


def _mode_and_consent(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    cut: Any,
    narration: NarrationSettings,
    details: Mapping[str, Any],
) -> tuple[str, str | None]:
    mode = (cut.plan or {}).get("voice") or narrator_mode(narration, details)
    return mode, (cut.plan or {}).get("consent_id")


def voice_job(
    company_id: uuid.UUID, task_id: uuid.UUID | None, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Speak the approved script lines, join them into one narration, and keep it beside the
    order. A copy of a voice needs a valid consent of this client, checked before and again after
    the engine worked (D243)."""
    enquiry_id = uuid.UUID(str(settings["enquiry_id"]))
    narration, details = narration_of(company_id, enquiry_id)
    cut = cutting.latest_cut(company_id, enquiry_id)
    lines = ((cut.choice or {}).get("lines") if cut else None) or []
    if cut is None or cut.state not in ("approved", "built", "rendered", "checked") or not lines:
        raise JobFailed("The script is not approved yet, so no voice is made.")
    mode, consent_id = _mode_and_consent(company_id, enquiry_id, cut, narration, details)
    if mode == "recorded":
        raise JobFailed(_sentence("client_records"))
    language = (cut.plan or {}).get("language") or language_of(narration, details)
    wants_copy = mode == "copy"
    consent = None
    if wants_copy:
        wanted = uuid.UUID(consent_id) if consent_id else None
        voice_consents.require_valid(company_id, wanted, enquiry_id)
        voice_consents.ensure_sample(company_id, wanted)
    engine = voice_tool.choose(company_id, wanted_copy=wants_copy)
    sample = (
        voice_consents.require_valid(company_id, uuid.UUID(consent_id), enquiry_id)
        if wants_copy
        else None
    )
    folder = order_folder(company_id, enquiry_id) / "voice"
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    made = engine.speak(
        [Line(each["id"], each["text"]) for each in lines], language, sample, folder
    )
    cleaned = []
    for each in made.lines:
        target = folder / f"{each.id}.clean.wav"
        _trimmed_and_levelled(each.path, target)
        cleaned.append((each.id, target))
    joined = folder / "narration.wav"
    timing = join_lines(cleaned, narration, joined)
    flac = folder / "narration.flac"
    ffmpeg.run_ffmpeg(["-i", str(joined), str(flac)])
    # A consent withdrawn while the engine worked: nothing is kept
    db.session.expire_all()
    if wants_copy:
        voice_consents.require_valid(company_id, uuid.UUID(consent_id), enquiry_id)
        consent = voice_consents.get(company_id, uuid.UUID(consent_id))
    with transaction():
        kept = render.keep_made(
            company_id,
            flac,
            owner_type="order",
            owner_id=enquiry_id,
            name="narration.flac",
            role="other",
            actor=Actor.system(),
            kind="audio",
        )
        kept.attributes = {
            **(kept.attributes or {}),
            "made_by": "voice",
            "engine": made.engine,
            "model": made.model,
            "device": made.device,
            "consent_id": consent_id if wants_copy else None,
            "speaker": consent.speaker_name if consent else None,
            "watermarked": made.watermarked,
            "lines": timing,
        }
        row = cutting.latest_cut(company_id, enquiry_id)
        row.choice = {
            **row.choice,
            "narration": {"file_id": str(kept.id), "lines": timing, "engine": made.engine},
        }
        audit(
            company_id,
            "video.voice_made",
            actor=Actor.system(),
            target_type="enquiry",
            target_id=enquiry_id,
            details={
                "engine": made.engine,
                "model": made.model,
                "consent_id": consent_id if wants_copy else None,
                "lines": len(timing),
                "characters": made.characters,
                "seconds": timing[-1]["end"] if timing else 0,
            },
        )
        emit_event(
            company_id,
            "video.voice_ready",
            {
                "enquiry_id": str(enquiry_id),
                "cut_id": str(row.id),
                "kind": cutting.kind_key(company_id, enquiry_id),
            },
        )
    return {
        "lines": [
            _sentence("line_made", number=index, seconds=round(each["end"] - each["start"], 1))
            for index, each in enumerate(timing, 1)
        ]
    }


JOBS = (
    Job("video.story_files", queue=MEDIA, run=story_files, needs=("probe", "render", "shots")),
    Job("video.story_doubts", queue="background", run=story_doubts),
    Job("media.voice", queue=MEDIA, run=voice_job, needs=("voice_copy",)),
)
