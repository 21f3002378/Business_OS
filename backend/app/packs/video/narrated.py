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
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.engine.tools.jobs import Job, JobFailed
from app.engine.tools.media import ffmpeg, prepare, render, speakers, store
from app.engine.tools.media import voice as voice_tool
from app.engine.tools.media.voice import Line
from app.engine.tools.receivers import Receiver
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


def answered(company_id: uuid.UUID, enquiry_id: uuid.UUID, key: str) -> str | None:
    """The answer of the newest doubt of this key (the client's, or the default when the time ran
    out), or None when there is no such doubt or no answer yet."""
    from app.packs.video.models import VideoDoubt

    return db.session.scalar(
        scoped(VideoDoubt, company_id)
        .where(VideoDoubt.enquiry_id == enquiry_id, VideoDoubt.key == key)
        .order_by(VideoDoubt.seq.desc())
        .limit(1)
        .with_only_columns(VideoDoubt.answer)
    )


def mode_of(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    narration: NarrationSettings,
    details: Mapping[str, Any],
) -> str:
    """The voice of this order: what the brief says, unless the client answered a doubt with
    "a standard voice instead". The answer changes the plan of the cut, never the brief."""
    mode = narrator_mode(narration, details)
    if mode != "standard" and "standard_voice" in (
        answered(company_id, enquiry_id, "no_voice_consent"),
        answered(company_id, enquiry_id, "no_voice_file"),
    ):
        return "standard"
    return mode


def language_of(narration: NarrationSettings, details: Mapping[str, Any]) -> str:
    said = _value(details, narration.language_field)
    return said if said in ("en", "hi") else "en"


def _sentence(key: str, **slots: Any) -> str:
    return _lines()[key].format(**slots)


@cache
def _lines() -> dict[str, str]:
    found = json.loads(catalog_file("video", "narrated.json").read_text(encoding="utf-8"))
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
    """What code can see: the voice consent, the rights, the pictures and the telling."""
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


# --- The script (Naina) ---------------------------------------------------------------------------

SCRIPT = "video.script"
TOLD_LONGEST = 1500
LANGUAGES = {"en": "English", "hi": "Hindi"}


def _enquiry_of_task(context: Any) -> uuid.UUID:
    if "enquiry_id" in context.input:
        return uuid.UUID(str(context.input["enquiry_id"]))
    return uuid.UUID(str(context.input["event"]["enquiry_id"]))


def target_seconds(details: Mapping[str, Any], default: int = 60) -> int:
    """The target length: the middle of the range of the length that the client chose."""
    from app.packs.video.doubts import length_range

    found = length_range(str(_value(details, "length") or ""))
    return round((found[0] + found[1]) / 2) if found else default


def lines_wanted(narration: NarrationSettings, seconds: int) -> tuple[int, int]:
    """How many lines: the kind's range for a short video, about one line for each 6 to 9 s for a
    longer one, at most 30."""
    if seconds <= 90:
        return narration.lines_least, narration.lines_most
    return min(30, max(narration.lines_least, round(seconds / 9))), min(
        30, max(narration.lines_most, round(seconds / 6))
    )


def split_lines(text: str, most_words: int) -> list[str]:
    """A script as lines: at the end of each sentence; a sentence over ``most_words`` is split at a
    comma, and when that is not enough, at a word. Nothing is added, dropped or changed."""
    from app.engine.abilities.write import sentences_of

    lines: list[str] = []
    for sentence in sentences_of(text):
        pieces = [sentence]
        if len(sentence.split()) > most_words:
            pieces = [
                each.strip() for each in sentence.replace("，", ",").split(",") if each.strip()
            ]
        for piece in pieces:
            words = piece.split()
            while len(words) > most_words:
                lines.append(" ".join(words[:most_words]))
                words = words[most_words:]
            if words:
                lines.append(" ".join(words))
    return lines


def own_script(narration: NarrationSettings, told: str) -> bool:
    """The client gave a full script: at least ``lines_least`` sentences."""
    from app.engine.abilities.write import sentences_of

    return len(sentences_of(told)) >= narration.lines_least


def gather_script(context: Any, settings: Any) -> dict[str, Any] | None:
    from app.core.task_kinds import NeedsHelp
    from app.models.company import Company
    from app.packs.client_work.models import Enquiry
    from app.services.records.contacts import without_people

    company_id, enquiry_id = context.company_id, _enquiry_of_task(context)
    narration, details = narration_of(company_id, enquiry_id)
    if mode_of(company_id, enquiry_id, narration, details) == "recorded":
        raise NeedsHelp(_sentence("client_records"))
    told = " ".join(str(_value(details, narration.script_field) or "").split())[:TOLD_LONGEST]
    if not told and answered(company_id, enquiry_id, "no_story") == "send_story":
        raise NeedsHelp(_sentence("waiting_for_telling"))
    seconds = target_seconds(details)
    fewest, most = lines_wanted(narration, seconds)
    enquiry = db.session.get(Enquiry, enquiry_id)
    from app.models.contact import Contact

    contact = db.session.get(Contact, enquiry.contact_id)
    language = language_of(narration, details)
    facts = {
        narration.script_field: without_people(company_id, told) if told else "",
        "client": contact.name,
        "studio": db.session.get(Company, company_id).name,
        "language": LANGUAGES[language],
        "seconds": str(seconds),
        "lines": f"{fewest} to {most}",
        "mood": str(_value(details, "music_mood") or ""),
    }
    last = cutting.latest_cut(company_id, enquiry_id)
    if last is not None and (last.plan or {}).get("change"):
        facts["change"] = str(last.plan["change"])
    given: dict[str, Any] = {
        "facts": {key: value for key, value in facts.items() if value},
        "language": language,
        "sentences": {"fewest": fewest, "most": most},
    }
    if told and own_script(narration, told) and "change" not in facts:
        given["text"] = told
    return given


def keep_script(context: Any, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    from app.core.task_kinds import NeedsHelp
    from app.engine.abilities.lists import get_plan

    company_id, enquiry_id = context.company_id, _enquiry_of_task(context)
    narration, details = narration_of(company_id, enquiry_id)
    if result.get("plain") or result.get("problems"):
        raise NeedsHelp(_sentence("script_not_written"))
    plan = get_plan("story_script")
    most_words = (plan.most_words_a_sentence if plan else None) or 24
    texts = split_lines(result["text"], most_words)
    if not texts:
        raise NeedsHelp(_sentence("script_not_written"))
    lines = [
        {
            "id": f"L{number:02d}",
            "text": text,
            "seconds_expected": round(len(text.split()) / narration.words_a_second, 1),
        }
        for number, text in enumerate(texts, 1)
    ]
    cut = save_script(
        company_id,
        enquiry_id,
        lines,
        own=bool(result.get("own")),
        actor=Actor(kind="member", id=str(context.member_id)),
    )
    return {"cut_id": str(cut.id), "lines": len(lines)}


def _plan_text(lines: list[dict[str, Any]], language: str, *, own: bool) -> str:
    seconds = round(sum(each["seconds_expected"] for each in lines))
    text = _sentence("plan", count=len(lines), seconds=seconds, language=LANGUAGES[language])
    return text + (" " + _sentence("own_script") if own else "")


def save_script(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    lines: list[dict[str, Any]],
    *,
    own: bool,
    actor: Actor,
) -> Any:
    """The lines become a new round of the cut; the card is written by code (D31) and the owner
    is asked to approve (D81)."""
    from app.packs.video.models import VideoCut

    narration, details = narration_of(company_id, enquiry_id)
    mode = mode_of(company_id, enquiry_id, narration, details)
    language = language_of(narration, details)
    last = cutting.latest_cut(company_id, enquiry_id)
    plan: dict[str, Any] = {"voice": mode, "language": language, "own_script": own}
    if mode == "copy":
        from app.packs.client_work.models import Enquiry

        contact_id = db.session.get(Enquiry, enquiry_id).contact_id
        valid = voice_consents.valid_for(company_id, contact_id)
        wanted = str(_value(details, narration.name_field) or "").strip().casefold()
        named = [each for each in valid if each.speaker_name.casefold() == wanted]
        pick = named[0] if named else (valid[0] if len(valid) == 1 else None)
        if pick is not None:
            plan["consent_id"] = str(pick.id)
    sections = [
        {"title": " ".join(each["text"].split()[:5]), "first": each["id"], "last": each["id"]}
        for each in lines
    ]
    with transaction():
        cut = VideoCut(
            company_id=company_id,
            enquiry_id=enquiry_id,
            round=(last.round + 1) if last else 1,
            version=1,
            state="planned",
            choice={"lines": lines, "sections": sections},
            plan=plan,
            data_origin="entered",
        )
        db.session.add(cut)
        db.session.flush()
        audit(
            company_id,
            cutting.CHOSEN,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"cut_id": str(cut.id), "round": cut.round, "lines": len(lines)},
        )
        emit_event(company_id, cutting.CHOSEN, cutting.event_payload(company_id, enquiry_id, cut))
    return cutting.keep_plan(
        company_id, enquiry_id, _plan_text(lines, language, own=own), actor=actor
    )


def edit_line(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, line_id: str, text: str, *, actor: Actor
) -> Any:
    """The owner or staff edits one line of a script that waits for Approve. The checks of the
    script apply; the edit is audited. Nothing is approved by it (D81)."""
    from app.core.errors import AppError
    from app.engine.abilities.lists import get_plan

    narration, details = narration_of(company_id, enquiry_id)
    cut = cutting.latest_cut(company_id, enquiry_id)
    if cut is None or cut.state != "planned" or not (cut.choice or {}).get("lines"):
        raise AppError("The script can only change while it waits.", code="late", status=409)
    words = " ".join(text.split())
    plan = get_plan("story_script")
    most = (plan.most_words_a_sentence if plan else None) or 24
    if not words or len(words.split()) > most:
        raise AppError(f"A line has from 1 to {most} words.", code="bad_line", status=422)
    if not any(each["id"] == line_id for each in cut.choice["lines"]):
        raise AppError("That is not a line of the script.", code="no_such_line", status=422)
    with transaction():
        lines = [
            {
                **each,
                "text": words if each["id"] == line_id else each["text"],
                "seconds_expected": round(len(words.split()) / narration.words_a_second, 1)
                if each["id"] == line_id
                else each["seconds_expected"],
            }
            for each in cut.choice["lines"]
        ]
        cut.choice = {**cut.choice, "lines": lines}
        cut.plan = {
            **cut.plan,
            "text": _plan_text(
                lines, cut.plan.get("language", "en"), own=bool(cut.plan.get("own_script"))
            ),
            "edited": [*cut.plan.get("edited", []), line_id],
        }
        audit(
            company_id,
            "video.script_line_edited",
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"cut_id": str(cut.id), "line": line_id},
        )
    return cut


SCRIPT_RECEIVER = Receiver(SCRIPT, gather_script, keep_script)


# --- The pictures for the lines (Naina) ---------------------------------------------------------

SHOTS = "video.shots"


def _line_seconds(cut: Any) -> dict[str, float]:
    """How long each line lasts: the voice's own times when the voice is made, else the guess."""
    heard = {
        each["id"]: round(each["end"] - each["start"], 2)
        for each in ((cut.choice or {}).get("narration") or {}).get("lines", [])
    }
    return {
        line["id"]: heard.get(line["id"], line["seconds_expected"]) for line in cut.choice["lines"]
    }


def gather_shots(context: Any, settings: Any) -> dict[str, Any] | None:
    from app.core.task_kinds import NeedsHelp

    company_id, enquiry_id = context.company_id, _enquiry_of_task(context)
    cut = cutting.latest_cut(company_id, enquiry_id)
    if cut is None or not (cut.choice or {}).get("lines"):
        raise NeedsHelp(_sentence("no_script_yet"))
    shots = shots_of(company_id, enquiry_id)
    if not shots:
        raise NeedsHelp(_sentence("no_shots_yet"))
    folder = order_folder(company_id, enquiry_id)
    seconds = _line_seconds(cut)
    return {
        "lines": [
            {"id": line["id"], "text": line["text"], "seconds": seconds[line["id"]]}
            for line in cut.choice["lines"]
        ],
        "shots": [
            {
                "id": each["id"],
                "seconds": each["seconds"] or 0,
                "kind": each["kind"],
                "path": str(folder / each["frame"]),
            }
            for each in shots
        ],
    }


def keep_shots(context: Any, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    """The picks are stored with the cut. A wrong answer was already replaced by code's pick, so
    the owner reads the same card whatever happened; the card says who picked."""
    company_id, enquiry_id = context.company_id, _enquiry_of_task(context)
    cut = cutting.latest_cut(company_id, enquiry_id)
    picks = {each["line"]: list(each["shots"]) for each in result.get("picks", [])}
    with transaction():
        cut.choice = {
            **cut.choice,
            "picks": picks,
            "picked_by_model": bool(result.get("by_model")),
            "picked_why_not": result.get("reason") or "",
        }
        audit(
            company_id,
            "video.shots_picked",
            actor=Actor(kind="member", id=str(context.member_id)),
            target_type="enquiry",
            target_id=enquiry_id,
            details={
                "cut_id": str(cut.id),
                "lines": len(picks),
                "by_model": bool(result.get("by_model")),
                "reason": result.get("reason") or "",
            },
        )
        emit_event(
            company_id,
            "video.shots_picked",
            {"enquiry_id": str(enquiry_id), "cut_id": str(cut.id)},
        )
    return {"cut_id": str(cut.id), "lines": len(picks)}


SHOTS_RECEIVER = Receiver(SHOTS, gather_shots, keep_shots)


# --- The edit list of a narrated video (S43-09) -----------------------------------------------


def _frame_grid(seconds: float, fps: int) -> float:
    return max(1, round(seconds * fps)) / fps


def _pieces_of_line(
    picked: list[dict[str, Any]], seconds: float, narration: NarrationSettings
) -> list[tuple[dict[str, Any], float]]:
    """The shots shown while one line is spoken, each with its share of the line's seconds. A
    second shot is used only when both shots can be shown at least ``shot_least`` seconds."""
    if len(picked) < 2:
        return [(picked[0], seconds)]
    weights = [each["seconds"] or 0 for each in picked]
    known = [each for each in weights if each]
    weights = [each or (max(known) if known else 1.0) for each in weights]
    first = _frame_grid(seconds * weights[0] / sum(weights), narration.fps)
    if first < narration.shot_least or seconds - first < narration.shot_least:
        return [(picked[0], seconds)]
    return [(picked[0], first), (picked[1], seconds - first)]


def build_edit(
    *,
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    cut: Any,
    details: Mapping[str, Any],
    music: MediaFile | None,
) -> dict[str, Any]:
    """The edit list of a narrated video, on the clock of the voice: one range for each line (from
    half the pause before to half the pause after it), cut at the shots of the line, the pictures
    and the captions from the written lines. Code only."""
    from app.core.errors import AppError
    from app.engine.tools.media import edit_list

    narration, _ = narration_of(company_id, enquiry_id)
    kind = get_kind(kind_of(dict(details)))
    heard = (cut.choice or {}).get("narration")
    if not heard:
        raise AppError("The voice is not made yet.", code="no_voice", status=409)
    timing = {each["id"]: each for each in heard["lines"]}
    lines = cut.choice["lines"]
    shots = {each["id"]: each for each in shots_of(company_id, enquiry_id)}
    if not shots:
        raise AppError("There are no pictures to show.", code="no_shots", status=409)
    order = list(shots)
    picks = (cut.choice or {}).get("picks") or {}
    settings = edit_list.edit_settings()
    half = narration.pause_between / 2
    ranges: list[dict[str, Any]] = []
    spoken: list[dict[str, Any]] = []
    cursor = 0.0
    for number, line in enumerate(lines):
        t = timing[line["id"]]
        begin = 0.0 if number == 0 else round(t["start"] - half, 3)
        stop = round(t["end"] + (narration.tail if number == len(lines) - 1 else half), 3)
        chosen = [shots[each] for each in picks.get(line["id"], []) if each in shots]
        if not chosen:
            chosen = [shots[order[number % len(order)]]]
        parts = _pieces_of_line(chosen, stop - begin, narration)
        at, out = begin, cursor
        for index, (shot, length) in enumerate(parts):
            last = index == len(parts) - 1
            end = stop if last else round(at + length, 3)
            piece: dict[str, Any] = {
                "source": str(heard["file_id"]),
                "start": round(at, 3),
                "end": end,
                "out_start": round(out, 3),
                "out_end": round(out + (end - at), 3),
                "phrases": [line["id"]],
                "zoom": False,
            }
            seen: dict[str, Any] = {"file_id": shot["file_id"], "shot": shot["id"]}
            if shot["kind"] == PHOTO:
                seen |= {"shift": 0.0, "photo": True}
            else:
                seen["shift"] = round(float(shot["start"]) - at, 3)
                missing = round((end - at) - float(shot["seconds"]), 3)
                if missing > 0.04:
                    seen["hold"] = missing
            piece["picture"] = seen
            if index:
                piece["split_before"] = True
            if not last:
                piece["split_after"] = True
            ranges.append(piece)
            out = piece["out_end"]
            at = end
        first_out = ranges[-len(parts)]["out_start"]
        spoken.append(
            {
                "text": line["text"],
                "start": round(first_out + (t["start"] - begin), 3),
                "end": round(first_out + (t["end"] - begin), 3),
            }
        )
        cursor = out
    captions = str(_value(details, "captions") or "simple")
    wanted = captions not in ("none", "no")
    block = max(1, -(-len(lines) // 10))
    sections = []
    for at_line in range(0, len(lines), block):
        group = lines[at_line : at_line + block]
        mine = [each for each in ranges if each["phrases"][0] in {g["id"] for g in group}]
        sections.append(
            {
                "title": " ".join(group[0]["text"].split()[:5]),
                "first": group[0]["id"],
                "last": group[-1]["id"],
                "start": mine[0]["out_start"],
                "end": mine[-1]["out_end"],
            }
        )
    longest = max(
        narration.pause_between, narration.pause_after_section, narration.lead_in, narration.tail
    )
    return {
        "version": 1,
        "source": str(heard["file_id"]),
        "pace": "normal",
        "ranges": ranges,
        "sections": sections,
        "captions": edit_list.captions_from_lines(spoken, settings) if wanted else [],
        "burn": captions not in ("none", "no", "srt_only"),
        "grade": "none",
        "grade_filter": settings.grades["none"],
        "zoom_percent": settings.zoom_percent,
        "fade_seconds": settings.fade_seconds,
        "overlays": [],
        "music": (
            {
                "file_id": str(music.id),
                "volume": settings.music_volume,
                "duck": True,
                "total": round(cursor, 3),
            }
            if music
            else None
        ),
        "loudness": kind.loudness if kind else settings.loudness_lufs,
        "longest_pause": longest,
        "frame": {"width": narration.frame[0], "height": narration.frame[1]},
        "fps": narration.fps,
        "total": round(cursor, 3),
        "told": {
            "speaker": (cut.plan or {}).get("voice"),
            "engine": heard.get("engine"),
            "copy": (cut.plan or {}).get("voice") == "copy",
            "lines": [{"id": each["id"], "heard": None, "low": False} for each in lines],
            "limits": {"shot_least": narration.shot_least, "photo_most": narration.photo_most},
        },
    }


# --- The labels of a narrated video (S43-11) ------------------------------------------------------


def _labels(language: str) -> dict[str, str]:
    return _all_lines()["labels"].get(language) or _all_lines()["labels"]["en"]


@cache
def _all_lines() -> dict[str, Any]:
    return json.loads(catalog_file("video", "narrated.json").read_text(encoding="utf-8"))


def _speaker_and_day(company_id: uuid.UUID, cut: Any) -> tuple[str, str]:
    consent_id = (cut.plan or {}).get("consent_id")
    if not consent_id:
        return "", ""
    found = voice_consents.get(company_id, uuid.UUID(str(consent_id)))
    day = found.checked_at.date().isoformat() if found.checked_at else ""
    return found.speaker_name, day


def is_narrated(cut: Any) -> bool:
    return bool((cut.choice or {}).get("lines") and (cut.edit_list or {}).get("told"))


def delivery_lines(company_id: uuid.UUID, cut: Any) -> list[str]:
    """What the delivery notes say about the narration: a copy names the speaker and the day of
    the consent, a standard voice says that it is nobody's copy."""
    if not is_narrated(cut):
        return []
    labels = _labels((cut.plan or {}).get("language", "en"))
    told = cut.edit_list["told"]
    if told.get("copy"):
        speaker, day = _speaker_and_day(company_id, cut)
        found = [labels["copy"].format(speaker=speaker, day=day)]
    else:
        found = [labels["standard"]]
    engine = labels.get(f"engine_{told.get('engine')}")
    return found + ([engine] if engine else [])


def description_label(company_id: uuid.UUID, cut: Any) -> str:
    """The line that code adds to the description when the narration copies a voice."""
    if not is_narrated(cut) or not cut.edit_list["told"].get("copy"):
        return ""
    speaker, _ = _speaker_and_day(company_id, cut)
    return _labels((cut.plan or {}).get("language", "en"))["description"].format(speaker=speaker)


def reminder_for(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[str]:
    """The reminder for the message that sends the finished video: only an AI voice needs it."""
    cut = cutting.latest_cut(company_id, enquiry_id)
    if cut is None or not is_narrated(cut):
        return []
    return [_labels((cut.plan or {}).get("language", "en"))["reminder"]]


def reminder_for_quote(company_id: uuid.UUID, quote_id: uuid.UUID) -> list[str]:
    from app.packs.client_work.quotes import get_quote

    return reminder_for(company_id, get_quote(company_id, quote_id).enquiry_id)


def label_checks(company_id: uuid.UUID, cut: Any) -> list[dict[str, Any]]:
    """The check ``labels``: for a copy, the delivery notes and the description say so."""
    if not is_narrated(cut) or not cut.edit_list["told"].get("copy"):
        return []
    from app.packs.video import reviewing

    notes = reviewing.delivery_notes(company_id, cut.enquiry_id)
    missing = []
    if not all(each in notes for each in delivery_lines(company_id, cut)):
        missing.append("the delivery notes")
    wanted = description_label(company_id, cut)
    written = str((cut.titles or {}).get("description") or "")
    # The description is written after the checks (the workflow's last step before Final): until
    # then there is nothing to check, and code adds the line when it is written
    if wanted and written and wanted not in written:
        missing.append("the description")
    return [
        {
            "key": "labels",
            "ok": not missing,
            "reason": "The narration is labelled as an AI copy in the notes"
            + (" and the description." if written else "; the description is not written yet.")
            if not missing
            else f"The label of the AI voice is missing from {' and '.join(missing)}.",
        }
    ]


# --- What the owner's page shows, and the owner's two choices (S43-12) ---------------------


def _contact_of(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> uuid.UUID:
    from app.packs.client_work.models import Enquiry

    return db.session.get(Enquiry, enquiry_id).contact_id


def panel(cut: Any) -> dict[str, Any] | None:
    """The lines with their times, the pictures each line shows, and the voices the owner may pick
    (only a valid consent of this client, or a standard voice). Nothing here is a path."""
    if not (cut.choice or {}).get("lines"):
        return None
    company_id, enquiry_id = cut.company_id, cut.enquiry_id
    heard = {each["id"]: each for each in ((cut.choice.get("narration") or {}).get("lines") or [])}
    picks = cut.choice.get("picks") or {}
    shots = {each["id"]: each for each in shots_of(company_id, enquiry_id)}
    valid = voice_consents.valid_for(company_id, _contact_of(company_id, enquiry_id))
    options = [{"consent_id": None, "label": "A standard AI voice"}] + [
        {"consent_id": each.id, "label": f"Copy of {each.speaker_name} ({each.language})"}
        for each in valid
    ]
    return {
        "mode": (cut.plan or {}).get("voice"),
        "language": (cut.plan or {}).get("language", "en"),
        "may_edit": cut.state == "planned",
        "chosen": (cut.plan or {}).get("consent_id"),
        "options": options,
        "narration_file_id": (cut.choice.get("narration") or {}).get("file_id"),
        "engine": (cut.choice.get("narration") or {}).get("engine"),
        "picked_by_model": bool(cut.choice.get("picked_by_model")),
        "lines": [
            {
                "id": each["id"],
                "text": each["text"],
                "seconds": round(
                    (heard[each["id"]]["end"] - heard[each["id"]]["start"])
                    if each["id"] in heard
                    else each["seconds_expected"],
                    1,
                ),
                "start": heard.get(each["id"], {}).get("start"),
                "end": heard.get(each["id"], {}).get("end"),
                "shots": [
                    {"id": key, "kind": shots[key]["kind"]}
                    for key in picks.get(each["id"], [])
                    if key in shots
                ],
            }
            for each in cut.choice["lines"]
        ],
    }


def choose_voice(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, consent_id: uuid.UUID | None, *, actor: Actor
) -> Any:
    """The owner picks the voice while the script waits: a valid consent of this client, or a
    standard voice. The guard still checks again when the voice is made (D243)."""
    from app.core.errors import AppError

    cut = cutting.latest_cut(company_id, enquiry_id)
    if cut is None or cut.state != "planned" or not (cut.choice or {}).get("lines"):
        raise AppError("The voice can only change while the script waits.", code="late", status=409)
    plan = {key: value for key, value in (cut.plan or {}).items() if key != "consent_id"}
    if consent_id is None:
        plan["voice"] = "standard"
    else:
        valid = voice_consents.valid_for(company_id, _contact_of(company_id, enquiry_id))
        if consent_id not in {each.id for each in valid}:
            raise AppError(
                "That consent is not valid for this client.", code="bad_consent", status=422
            )
        plan |= {"voice": "copy", "consent_id": str(consent_id)}
    with transaction():
        cut.plan = plan
        audit(
            company_id,
            "video.voice_chosen",
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"cut_id": str(cut.id), "voice": plan["voice"]},
        )
    return cut


def shot_path(company_id: uuid.UUID, enquiry_id: uuid.UUID, shot_id: str) -> Path | None:
    for each in shots_of(company_id, enquiry_id):
        if each["id"] == shot_id:
            found = order_folder(company_id, enquiry_id) / each["frame"]
            return found if found.exists() else None
    return None
