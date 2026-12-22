"""A talk of several people (S42): its files, who is who, and who speaks when.

``video.talk_files`` mixes the sound files of the people when there is no main file, and puts
every sound file and camera in step with the main sound. ``video.speakers`` finds who speaks when
(from the loudness of each person's file, or from an engine's speaker ids) and writes a new
transcript with a speaker on each word. Code only: no model is called."""

from __future__ import annotations

import json
import re
import shutil
import uuid
from collections.abc import Mapping
from typing import Any

from app.core.history import Actor, audit
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.tools.jobs import Job, JobFailed
from app.engine.tools.media import ffmpeg, render, speakers, store, transcribe
from app.engine.tools.media import phrases as phrase_tool
from app.extensions import db
from app.models.media import MediaFile, MediaTranscript
from app.packs.client_work.orders import order_of
from app.packs.video import finding
from app.packs.video.brief import kind_of
from app.packs.video.kinds import TalkSettings, get_kind
from app.packs.video.models import VideoDoubt
from app.packs.video.rendering import MEDIA, _on_disk

MIX_NAME = "mix-of-tracks.flac"
ENVELOPE = "envelope-10ms.npy"
_SPLIT = re.compile(r"\s*(?:,|;|/|&|\band\b|\baur\b|\bऔर\b)\s*", re.IGNORECASE)
NAME_LONGEST = 40
PEOPLE_MOST = 4


def talk_of(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> tuple[TalkSettings, dict[str, Any]]:
    """The talk settings of the order's kind and the brief's details; a job for a kind with no
    talk block stops with a sentence."""
    order = order_of(company_id, enquiry_id)
    details = dict(order.details) if order else {}
    kind = get_kind(kind_of(details))
    if kind is None or kind.talk is None:
        raise JobFailed("This order is not a talk of several people.")
    return kind.talk, details


def _value(details: Mapping[str, Any], key: str) -> Any:
    return (details.get(key) or {}).get("value")


def split_names(text: Any, unnamed: str = "Speaker {number}", count: int = 0) -> list[str]:
    """The names of the speakers from the brief's words: split at commas, "and", "&", "aur", "/";
    at most four, at most 40 letters each. With none, "Speaker 1", "Speaker 2" for ``count``."""
    found = [each.strip()[:NAME_LONGEST] for each in _SPLIT.split(str(text or "")) if each.strip()]
    names = list(dict.fromkeys(found))[:PEOPLE_MOST]
    wanted = min(max(count, len(names)), PEOPLE_MOST)
    while len(names) < wanted:
        names.append(unnamed.format(number=len(names) + 1))
    return names


def people_count(talk: TalkSettings, details: Mapping[str, Any]) -> int:
    asked = _value(details, talk.count_field)
    named = split_names(_value(details, talk.names_field))
    try:
        number = int(asked) if asked not in (None, "") else 0
    except (TypeError, ValueError):
        number = 0
    return min(PEOPLE_MOST, max(number, len(named)))


def names_of(talk: TalkSettings, details: Mapping[str, Any], unnamed: str) -> list[str]:
    return split_names(_value(details, talk.names_field), unnamed, people_count(talk, details))


def _attributes(file_id: uuid.UUID, **more: Any) -> None:
    row = db.session.get_one(MediaFile, file_id)
    row.attributes = {**row.attributes, **more}


def _curve(media: MediaFile) -> Any:
    settings = speakers.speaker_settings()
    return speakers.envelope(
        _on_disk(media), settings.frame_seconds, cache_to=store.derived_dir(media) / ENVELOPE
    )


def _has_sound(media: MediaFile) -> bool:
    """Whether the file has a sound track. The probe job runs later, so the streams that the
    upload kept are read (and, failing those, ffprobe)."""
    if media.kind == "audio":
        return True
    probe = media.probe or {}
    streams = probe.get("streams")
    if streams is None:
        streams = ffmpeg.probe_json(_on_disk(media)).get("streams", [])
    return any(each.get("codec_type") == "audio" for each in streams)


# --- video.talk_files -------------------------------------------------------------------------


def _mix_of_tracks(company_id: uuid.UUID, tracks: list[MediaFile]) -> MediaFile:
    settings = speakers.speaker_settings()
    work = render.work_folder()
    try:
        made = work / MIX_NAME
        gains = speakers.mix_tracks([_on_disk(each) for each in tracks], made, settings)
        with transaction():
            kept = render.keep_made(
                company_id,
                made,
                owner_type=tracks[0].owner_type,
                owner_id=tracks[0].owner_id,
                name=MIX_NAME,
                role="main",
                kind="audio",
                actor=Actor.system(),
            )
            for each, gain in zip(tracks, gains, strict=True):
                _attributes(each.id, gain_db=gain)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return kept


def talk_files(
    company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Settings ``{enquiry_id}``. See the module's words."""
    try:
        enquiry_id = uuid.UUID(str(settings["enquiry_id"]))
    except (KeyError, ValueError) as error:
        raise JobFailed("This step was not told which order to work on.") from error
    talk, details = talk_of(company_id, enquiry_id)
    files = store.files_of(company_id, "order", enquiry_id)
    tracks = [
        each for each in files if each.role == "track" and not each.attributes.get("left_out")
    ]
    cameras = [each for each in files if each.role == "camera"]
    mains = [each for each in files if each.role == "main"]
    said: list[str] = []
    if len(tracks) >= 2 and not mains:
        mix = next((each for each in files if each.name == MIX_NAME and each.role == "main"), None)
        mains = [mix or _mix_of_tracks(company_id, tracks)]
        said.append(f"The sound of {len(tracks)} people is mixed into one main file.")
    if not mains:
        raise JobFailed("There is no main sound or video yet. Add the files to the order.")
    main = mains[0]
    config = speakers.speaker_settings()
    if _has_sound(main):
        reference = _curve(main)
        for each in [*tracks, *cameras]:
            if not _has_sound(each):
                found = {"in_step": False, "reason": "no_sound"}
                said.append(f"{each.name} has no sound to put it in step.")
            else:
                found = speakers.starts_at(reference, _curve(each), config)
                said.append(
                    f"{each.name} is {'in step' if found['in_step'] else 'not in step'}"
                    f", starts at {found['starts_at']:g} s."
                )
            with transaction():
                _attributes(each.id, **found)
    people = people_count(talk, details)
    if people >= 2 and len(tracks) < 2:
        with transaction():
            _attributes(main.id, speakers_wanted=True)
        said.append(f"One sound file for {people} people: the speakers are told apart later.")
    return {
        "main_file": str(main.id),
        "tracks": len(tracks),
        "cameras": len(cameras),
        "headline": " ".join(said) or "The files of the talk are ready.",
    }


# --- video.speakers ---------------------------------------------------------------------------


def _answered(company_id: uuid.UUID, enquiry_id: uuid.UUID, key: str) -> str | None:
    return db.session.scalar(
        scoped(VideoDoubt, company_id)
        .where(VideoDoubt.enquiry_id == enquiry_id, VideoDoubt.key == key)
        .order_by(VideoDoubt.seq.desc())
        .limit(1)
        .with_only_columns(VideoDoubt.answer)
    )


def _remap_doubts(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, before: list[Any], after: list[Any]
) -> None:
    """The phrases are cut again at each change of speaker, so their numbers move. A doubt keeps
    pointing at the same words: each old number becomes the new phrases that overlap its time."""
    old = {each.id: (each.start, each.end) for each in before}
    for doubt in db.session.scalars(
        scoped(VideoDoubt, company_id).where(VideoDoubt.enquiry_id == enquiry_id)
    ):
        moved: list[str] = []
        for one in doubt.about or []:
            start, end = old.get(one, (None, None))
            if start is None:
                moved.append(one)
                continue
            moved += [
                each.id
                for each in after
                if min(end, each.end) - max(start, each.start) > 0 and each.id not in moved
            ]
        if moved != list(doubt.about or []):
            doubt.about = moved


def _speaker_names(
    keys: list[str], people: list[str], tracks: list[MediaFile], from_tracks: bool, unnamed: str
) -> dict[str, str]:
    names: dict[str, str] = {}
    for number, key in enumerate(keys):
        who = tracks[number].attributes.get("who") if from_tracks and number < len(tracks) else None
        names[key] = who or (
            people[number] if number < len(people) else unnamed.format(number=number + 1)
        )
    return names


def apply_file_answers(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> None:
    """What the client chose about a file that is not in step: leave it out, or use it from its
    start (not checked). Safe to repeat."""
    for doubt in db.session.scalars(
        scoped(VideoDoubt, company_id).where(
            VideoDoubt.enquiry_id == enquiry_id, VideoDoubt.key == "not_in_step"
        )
    ):
        for one in doubt.about or []:
            try:
                file_id = uuid.UUID(one)
            except ValueError:
                continue
            if doubt.answer == "leave_out":
                with transaction():
                    _attributes(file_id, left_out=True)
            elif doubt.answer == "from_start":
                with transaction():
                    _attributes(file_id, starts_at=0.0, in_step=True, trust=None, from_start=True)


def speakers_job(
    company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Settings ``{enquiry_id}``. Who speaks when, and a new transcript with a speaker on each
    word. The old transcript stays (no record is changed or deleted)."""
    try:
        enquiry_id = uuid.UUID(str(settings["enquiry_id"]))
    except (KeyError, ValueError) as error:
        raise JobFailed("This step was not told which order to work on.") from error
    talk, details = talk_of(company_id, enquiry_id)
    files = store.files_of(company_id, "order", enquiry_id)
    main = next((each for each in files if each.role == "main"), None)
    transcript = transcribe.latest(company_id, main) if main else None
    if main is None or transcript is None or not transcript.words:
        raise JobFailed("The words of the main file are not written yet.")
    config = speakers.speaker_settings()
    unnamed = _unnamed()
    people = names_of(talk, details, unnamed)
    words = list(transcript.words)
    tracks = [
        each
        for each in files
        if each.role == "track"
        and not each.attributes.get("left_out")
        and each.attributes.get("in_step") is not False
    ]
    left_out: list[dict[str, Any]] = []
    if any(each.get("speaker") for each in words):
        found, how = speakers.from_engine_words(words, config), "engine"
        labelled = words
    elif len(tracks) >= 2:
        curves = [_curve(each) for each in tracks]
        starts = [float(each.attributes.get("starts_at") or 0.0) for each in tracks]
        wanted = [str(each.attributes.get("who") or "") or each.name for each in tracks]
        found = speakers.find_turns(curves, config, starts, wanted)
        labelled = speakers.label_words(words, found["turns"], config, found["spoken"])
        how, left_out = "tracks", found["left_out"]
        for each in left_out:
            index = int(each["key"][1:]) - 1
            with transaction():
                _attributes(tracks[index].id, no_own_speech=True)
    else:
        if _answered(company_id, enquiry_id, "one_file_many_voices") == "send_tracks":
            raise JobFailed(
                "The client said they will send one sound file for each person. "
                "Add them to the order's files, then press Try again."
            )
        found = {"turns": [], "keys": ["T1"], "shares": {"T1": 1.0}, "overlap_seconds": 0.0}
        found["spoken"] = {}
        labelled, how = None, "one voice"
    names = _speaker_names(found["keys"], people, tracks, how == "tracks", unnamed)
    summary = {
        "how": how,
        "keys": found["keys"],
        "names": names,
        "shares": found["shares"],
        "overlap_seconds": found["overlap_seconds"],
        "left_out": left_out,
    }
    if labelled is not None:
        before = phrase_tool.phrase_list(transcript) if transcript.phrases else []
        with transaction():
            row = MediaTranscript(
                company_id=company_id,
                file_id=main.id,
                engine=transcript.engine,
                model=f"{transcript.model}+speakers"[:60],
                language=transcript.language,
                words=labelled if how == "tracks" else [dict(each) for each in labelled],
                seconds=transcript.seconds,
                data_origin="system",
            )
            db.session.add(row)
            db.session.flush()
        phrase_tool.phrases(company_id, task_id, {"file_id": str(main.id)})
        row = db.session.get_one(MediaTranscript, row.id)
        _remap_doubts(company_id, enquiry_id, before, phrase_tool.phrase_list(row))
    folder = store.derived_dir(main)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "turns.json").write_text(
        json.dumps({**{k: v for k, v in found.items()}, "names": names}), encoding="utf-8"
    )
    with transaction():
        _attributes(main.id, speakers=summary)
        db.session.get_one(MediaFile, main.id)
        audit(
            company_id,
            "video.speakers_found",
            actor=Actor.system(),
            target_type="media_file",
            target_id=main.id,
            details={"how": how, "keys": found["keys"]},
        )
    return {**summary, "headline": _headline(summary)}


def _unnamed() -> str:
    from app.engine.catalog.paths import catalog_file

    path = catalog_file("video", "talks.json")
    return json.loads(path.read_text("utf-8"))["unnamed"]


def _headline(summary: Mapping[str, Any]) -> str:
    if summary["how"] == "one voice":
        return "One voice: the speakers were not told apart."
    shares = ", ".join(
        f"{summary['names'][key]} {round(100 * share)}%" for key, share in summary["shares"].items()
    )
    return f"Who speaks: {shares}."


# --- the chapters of a talk -------------------------------------------------------------------


def _lines() -> dict[str, Any]:
    from app.engine.catalog.paths import catalog_file

    return json.loads(catalog_file("video", "talks.json").read_text("utf-8"))


def _removed(phrases: list[Any], plain: Mapping[str, Any]) -> set[str]:
    """Phrases that never reach the cut: the client's must-cut ones, and private ones that the
    client did not ask to keep."""
    keep_private = set(plain.get("keep_private") or [])
    gone = set(plain.get("must_cut") or [])
    gone |= {
        each.id for each in phrases if each.marks.get("private") and each.id not in keep_private
    }
    return gone - set(plain.get("must_keep") or [])


def given_for_chapters(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> dict[str, Any] | None:
    """What ``ab.pick_sections`` reads: the parts that stay (private parts and the parts the
    client wants cut are not given at all), with who speaks, and the brief's names."""
    from app.packs.video import cutting

    plain = cutting.given_for(company_id, enquiry_id)
    if plain is None:
        return None
    talk, details = talk_of(company_id, enquiry_id)
    material = finding.material_of(company_id, enquiry_id)
    main = finding.main_file(material.files)
    summary = ((main.attributes or {}).get("speakers") or {}) if main else {}
    names = summary.get("names") or {}
    phrases = material.by_file.get(str(main.id), []) if main else []
    gone = _removed(phrases, plain)
    parts = [
        {
            "id": each.id,
            "start": round(each.start, 2),
            "seconds": round(each.end - each.start, 2),
            "speaker": names.get(each.speaker or "", each.speaker or ""),
            "text": each.text,
        }
        for each in phrases
        if each.id not in gone
    ]
    last = cutting.latest_cut(company_id, enquiry_id)
    language = material.value("captions_language") or "the language of the talk"
    return {
        "parts": parts,
        "names": split_names(_value(details, talk.names_field)),
        "brief": {"kind": kind_of(details), "language": str(language)},
        "must_start": plain.get("must_start", []),
        "change": ((last.plan or {}).get("change") or "") if last else "",
    }


def chapter_lines(sections: list[dict[str, Any]]) -> list[str]:
    from app.packs.video.finding import clock

    line = _lines()["chapter_line"]
    return [
        line.format(
            number=number,
            title=each["title"],
            start=clock(each["start"]),
            minutes=f"{each['seconds'] / 60:.1f}",
        )
        for number, each in enumerate(sections, 1)
    ]


def keep_chapters(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, result: Mapping[str, Any], *, actor: Actor
) -> Any:
    """The chapters become a new round of the cut: every phrase stays except the ones removed, the
    plan is written by code from the chapters and who speaks, and the owner is asked to approve."""
    from app.packs.video import cutting

    plain = cutting.given_for(company_id, enquiry_id) or {}
    phrases = cutting.phrases_of_main(company_id, enquiry_id)
    gone = _removed(phrases, plain)
    sections = [
        {
            "title": each["title"],
            "first": each["first"],
            "last": each["last"],
            "start": each["start"],
            "seconds": each["seconds"],
        }
        for each in result["sections"]
    ]
    kept = [each for each in phrases if each.id not in gone]
    reasons = {
        each.id: ("private" if each.marks.get("private") else "asked_to_cut")
        for each in phrases
        if each.id in gone
    }
    chosen = {
        "keep": [each.id for each in kept],
        "cut": reasons,
        "sections": sections,
        "seconds": round(sum(each.end - each.start for each in kept), 1),
    }
    cut = cutting.keep_choice(company_id, enquiry_id, chosen, actor=actor)
    main = finding.main_file(store.files_of(company_id, "order", enquiry_id))
    summary = ((main.attributes or {}).get("speakers") or {}) if main else {}
    text = card_text(result["sections"], summary)
    return cutting.keep_plan(company_id, enquiry_id, text, actor=actor) or cut


def card_text(sections: list[dict[str, Any]], summary: Mapping[str, Any]) -> str:
    """The plan of a talk, written by code: the chapters and who speaks."""
    text = "\n".join(chapter_lines(sections))
    if summary.get("shares"):
        names = summary.get("names") or {}
        shares = ", ".join(
            f"{names.get(key, key)} {round(100 * share)}%"
            for key, share in summary["shares"].items()
        )
        how = _lines()["how"].get(summary.get("how", ""), "")
        text += "\n" + _lines()["speakers_line"].format(shares=shares, how=how)
    return text


def swap_names(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, names: Mapping[str, str], *, actor: Actor
) -> Any:
    """The owner says who is who: only for a plan that waits. The card is written again by code;
    nothing is approved by it (D81)."""
    from app.core.errors import AppError
    from app.packs.video import cutting

    cut = cutting.latest_cut(company_id, enquiry_id)
    main = finding.main_file(store.files_of(company_id, "order", enquiry_id))
    summary = ((main.attributes or {}).get("speakers") or {}) if main else {}
    if cut is None or main is None or not summary.get("names"):
        raise AppError("Nobody is told apart in this talk.", code="no_speakers", status=409)
    if cut.state != "planned":
        raise AppError("The names can only change while the plan waits.", code="late", status=409)
    wrong = [key for key in names if key not in summary["names"]]
    if wrong:
        raise AppError("That is not one of the speakers.", code="no_such_speaker", status=422)
    chosen = {key: str(value).strip()[:40] for key, value in names.items() if str(value).strip()}
    if len(
        set(chosen.values()) | {v for k, v in summary["names"].items() if k not in chosen}
    ) < len(summary["names"]):
        raise AppError("Two speakers cannot have the same name.", code="same_name", status=422)
    with transaction():
        main.attributes = {
            **(main.attributes or {}),
            "speakers": {**summary, "names": {**summary["names"], **chosen}},
        }
        sections = (cut.choice or {}).get("sections") or []
        if sections and (cut.plan or {}).get("text") and "start" in sections[0]:
            cut.plan = {**cut.plan, "text": card_text(sections, main.attributes["speakers"])}
        audit(
            company_id,
            "video.speakers_named",
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"cut_id": str(cut.id)},
        )
    return cut


def panel(cut: Any) -> dict[str, Any] | None:
    """What the owner's page shows of a talk: who speaks, the cameras, the notes, the clips."""
    from app.packs.video import clip_orders

    built = cut.edit_list or {}
    talk = built.get("talk")
    main = finding.main_file(store.files_of(cut.company_id, "order", cut.enquiry_id))
    summary = ((main.attributes or {}).get("speakers") or {}) if main else {}
    if not talk and not summary:
        return None
    names = summary.get("names") or {}
    cameras = [
        {
            "file_id": each.id,
            "who": (each.attributes or {}).get("who") or "",
            "in_step": bool((each.attributes or {}).get("in_step")),
            "starts_at": (each.attributes or {}).get("starts_at"),
        }
        for each in store.files_of(cut.company_id, "order", cut.enquiry_id)
        if each.role == "camera"
    ]
    asked = clip_orders.clip_order_of(cut.company_id, cut.enquiry_id)
    return {
        "how": summary.get("how", ""),
        "speakers": [
            {"key": key, "name": name, "share": (summary.get("shares") or {}).get(key, 0.0)}
            for key, name in names.items()
        ],
        "overlap_seconds": float(summary.get("overlap_seconds") or 0.0),
        "may_swap": cut.state == "planned" and bool(names),
        "cameras": cameras,
        "notes": (cut.titles or {}).get("notes"),
        "sound_only": bool(built.get("still")),
        "clip_order_id": asked.id if asked else None,
    }


def _clock(seconds: float) -> str:
    whole = int(seconds)
    return f"{whole // 60}:{whole % 60:02d}"


def chapters_text(cut: Any) -> str:
    """The chapter list for the platform: one line per chapter, the times made by code."""
    from app.engine.tools.media import edit_list

    sections = (cut.edit_list or {}).get("sections") or []
    if not sections or "start" not in sections[0]:
        return ""
    return "\n".join(
        f"{_clock(each['start'])} {each['title']}" for each in edit_list.chapters(sections)
    )


def notes_text(cut: Any) -> str:
    """The show notes as a text: the model's summary and points, then code's chapter list."""
    notes = (cut.titles or {}).get("notes") or {}
    if not notes:
        return ""
    parts = [notes.get("summary", "")]
    if notes.get("points"):
        parts.append("\n".join(f"- {each}" for each in notes["points"]))
    chapters = "\n".join(
        f"{_clock(each['start'])} {each['title']}" for each in notes.get("chapters") or []
    )
    if chapters:
        parts.append(chapters)
    return "\n\n".join(each for each in parts if each)


def delivery_lines(cut: Any) -> list[str]:
    """The lines of the delivery notes about a talk of several people, from data."""
    talk = (cut.edit_list or {}).get("talk")
    if not talk:
        return []
    said = _lines()["delivery_ai_lines"]
    found = [said["speakers"]]
    if (cut.choice or {}).get("sections"):
        found.append(said["chapters"])
    return found


# --- the show notes of a talk -------------------------------------------------------------------

SAID_AT_MOST = 12000


def notes_facts(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> dict[str, Any] | None:
    """What the notes are written from, made by code: who speaks, the chapter titles and what was
    said by the parts that stay. Private text is never given."""
    from app.packs.video import cutting

    cut = cutting.latest_cut(company_id, enquiry_id)
    if cut is None or not cut.choice.get("sections"):
        return None
    talk, details = talk_of(company_id, enquiry_id)
    main = finding.main_file(store.files_of(company_id, "order", enquiry_id))
    summary = ((main.attributes or {}).get("speakers") or {}) if main else {}
    names = summary.get("names") or {}
    keep = set(cut.choice["keep"])
    lines = [
        f"{names.get(each.speaker or '', each.speaker) or '-'}: {each.text}"
        for each in cutting.phrases_of_main(company_id, enquiry_id)
        if each.id in keep and not each.marks.get("private")
    ]
    spoken = "\n".join(lines)
    if len(spoken) > SAID_AT_MOST:  # a long talk: every nth line, so the whole talk is there
        step = -(-len(spoken) // SAID_AT_MOST)
        spoken = "\n".join(lines[::step])
    people = split_names(_value(details, talk.names_field))
    return {
        "speakers": " and ".join(people) if people else " and ".join(names.values()),
        "chapters": "; ".join(each["title"] for each in cut.choice["sections"]),
        "what_was_said": spoken,
    }


def keep_notes(company_id: uuid.UUID, enquiry_id: uuid.UUID, text: str, *, actor: Actor) -> Any:
    """Keep the model's Summary and Points; code adds the speakers and the chapter times."""
    from app.engine.abilities.lists import get_plan
    from app.engine.abilities.write import layout_of
    from app.engine.tools.media import edit_list
    from app.packs.video import cutting

    cut = cutting.latest_cut(company_id, enquiry_id)
    plan = get_plan("show_notes")
    if cut is None or plan is None:
        return None
    found, _ = layout_of(plan, text)
    sections = (cut.edit_list or {}).get("sections") or []
    with transaction():
        kept = dict(cut.titles or {})
        kept["notes"] = {
            "summary": found.get("Summary", ""),
            "points": [each.strip() for each in found.get("Points", "").split("|") if each.strip()],
            "chapters": edit_list.chapters(sections) if sections and "start" in sections[0] else [],
        }
        cut.titles = kept
    return cut


# --- the edit of a talk -----------------------------------------------------------------------


def turns_of(main: MediaFile) -> dict[str, Any]:
    """What ``video.speakers`` kept beside the main file (empty before it ran or for one voice)."""
    path = store.derived_dir(main) / "turns.json"
    return json.loads(path.read_text("utf-8")) if path.exists() else {}


def overlap_spans(turns: Mapping[str, Any]) -> list[tuple[float, float]]:
    """Where two speak at once or someone says a little word while another speaks: a gap that
    holds one of these is never shortened."""
    return [
        (float(each["start"]), float(each["end"]))
        for each in turns.get("turns") or []
        if each.get("with")
    ]


def build_talk_edit(
    *,
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    cut: Any,
    main: MediaFile,
    transcript: MediaTranscript,
    details: Mapping[str, Any],
    music: MediaFile | None,
) -> dict[str, Any]:
    """The edit list of a talk: every kept phrase of the newest words, pauses over the kind's
    longest shortened, the kind's loudness, the chapters as sections, and the picture that follows
    who speaks when the order has cameras. Code only."""
    from app.engine.tools.media import edit_list
    from app.engine.tools.media.phrases import phrase_list

    talk, _ = talk_of(company_id, enquiry_id)
    kind = get_kind(kind_of(dict(details)))
    captions = str(_value(details, "captions") or "simple")
    turns = turns_of(main)
    built = edit_list.build(
        source=str(main.id),
        words=transcript.words,
        phrases=phrase_list(transcript),
        keep=cut.choice["keep"],
        sections=cut.choice["sections"],
        pace="normal",
        captions="none" if captions in ("none", "no") else "simple",
        burn=captions not in ("none", "no", "srt_only"),
        music={"file_id": str(music.id)} if music else None,
        longest_pause=talk.longest_pause,
        keep_spans=overlap_spans(turns),
    )
    built["loudness"] = kind.loudness
    summary = (main.attributes or {}).get("speakers") or {}
    built["talk"] = {
        "switch_at_least": talk.switch_at_least,
        "wide_every": talk.wide_every,
        "chapters_least": talk.chapters_least,
        "chapter_least_seconds": talk.chapter_least_seconds,
        "how": summary.get("how", "one voice"),
        "names": summary.get("names", {}),
        "shares": summary.get("shares", {}),
        "overlap_seconds": summary.get("overlap_seconds", 0.0),
    }
    return _with_picture(company_id, enquiry_id, built, talk, main, transcript, summary, turns)


def _with_picture(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    built: dict[str, Any],
    talk: TalkSettings,
    main: MediaFile,
    transcript: MediaTranscript,
    summary: Mapping[str, Any],
    turns: Mapping[str, Any],
) -> dict[str, Any]:
    """The picture: the camera of who speaks, a wide shot now and then, or a still with the
    chapter titles when there is no picture at all. The lines for the owner are written here."""
    from app.engine.tools.media import cameras

    files = store.files_of(company_id, "order", enquiry_id)
    own = [
        {
            "file_id": str(each.id),
            "who": (each.attributes or {}).get("who") or "",
            "starts_at": (each.attributes or {}).get("starts_at") or 0.0,
            "length": each.duration,
            "in_step": bool((each.attributes or {}).get("in_step")),
            "left_out": bool((each.attributes or {}).get("left_out")),
        }
        for each in files
        if each.role == "camera"
    ]
    usable = [each for each in own if each["in_step"] and not each["left_out"]]
    lines = _lines()
    notes: list[str] = []
    if usable and turns.get("turns"):
        rules = cameras.CameraRules.model_validate(talk, from_attributes=True)
        ranges = built["ranges"]
        shots = cameras.choose_cameras(
            cameras.turns_in_output_time(turns["turns"], ranges),
            own,
            built["total"],
            rules,
            cameras.pauses_between_words(transcript.words, ranges),
            names=summary.get("names") or {},
            ranges=ranges,
        )
        built = cameras.apply_cameras(built, shots, own)
        if not any(each["who"].strip().lower() == cameras.WIDE for each in usable):
            notes.append(lines["no_wide_line"])
        used = sorted({str(each["camera"]) for each in shots if each.get("camera")})
        built["talk"]["cameras"] = used
        built["talk"]["cameras_left"] = [
            each["who"] for each in own if not (each["in_step"] and not each["left_out"])
        ]
    elif main.kind == "audio":
        built = cameras.with_still(built, talk.still_colour, talk.still_frame)
    built["talk"]["notes"] = notes
    return built


JOBS = (
    Job("video.talk_files", queue=MEDIA, run=talk_files, needs=("render",)),
    Job("video.speakers", queue=MEDIA, run=speakers_job, needs=("render",)),
)
