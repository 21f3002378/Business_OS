"""The clips of a cut: their edit lists, where each frame is cropped, and the render (S41-06).

``video.build_clips`` (code only) turns the approved moments into clips and one review video.
``media.reframe_clips`` asks the face finder where to crop. ``media.render_clips`` makes the review
video (preview) or one file for each clip (final). No model is called."""

from __future__ import annotations

import re
import shutil
import uuid
from collections.abc import Mapping
from typing import Any

from app.core.errors import AppError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.tools.jobs import Job, JobFailed
from app.engine.tools.media import (
    captions_ass,
    edit_list,
    prepare,
    reframe,
    render,
    store,
    transcribe,
)
from app.engine.tools.media.phrases import phrase_list
from app.extensions import db
from app.packs.video import clipping, cutting, finding
from app.packs.video.kinds import get_kind
from app.packs.video.models import VideoClip, VideoCut
from app.packs.video.rendering import MEDIA, ROLE_MADE, _media, _on_disk

NO_CAPTIONS = ("none", "no")


def clips_of(company_id: uuid.UUID, cut_id: uuid.UUID) -> list[VideoClip]:
    return list(
        db.session.scalars(
            scoped(VideoClip, company_id)
            .where(VideoClip.cut_id == cut_id)
            .order_by(VideoClip.number)
        )
    )


def _caption_style(value: Any, clips: Any) -> str | None:
    said = str(value or clips.captions_default)
    if said in NO_CAPTIONS:
        return None
    return clipping.words()["caption_styles"].get(said, "big_word")


def build_clips(company_id: uuid.UUID, enquiry_id: uuid.UUID, *, actor: Actor) -> VideoCut:
    """Code turns the approved moments into clips and the review video. No machine, no model."""
    cut = cutting.latest_cut(company_id, enquiry_id)
    if cut is None or cut.state != "approved":
        raise AppError("The plan is not approved yet.", code="not_approved", status=409)
    clips = clipping.settings_of_kind(cutting.kind_key(company_id, enquiry_id))
    if clips is None or not cut.choice.get("moments"):
        raise AppError("This cut has no moments to make clips from.", code="no_moments", status=409)
    material = finding.material_of(company_id, enquiry_id)
    main = finding.main_file(material.files)
    transcript = transcribe.latest(company_id, main) if main else None
    if main is None or transcript is None or not transcript.phrases:
        raise AppError("The words of the main talk are not ready.", code="no_words", status=409)
    phrases = phrase_list(transcript)
    platforms = material.value("posted_on")
    margins = captions_ass.safe_margins(platforms if isinstance(platforms, list) else None)
    style = _caption_style(material.value("captions"), clips)
    own_hook = str(material.value(clips.hook_field) or "").strip() or None
    loudness = get_kind(cutting.kind_key(company_id, enquiry_id)).loudness
    built = []
    for moment in cut.choice["moments"]:
        built.append(
            edit_list.build_clip(
                source=str(main.id),
                words=transcript.words,
                phrases=phrases,
                first=moment["first"],
                last=moment["last"],
                drop=list(moment.get("drop") or []),
                title=moment["title"],
                hook=own_hook or moment.get("hook"),
                frame=clips.frame,
                margins=margins,
                caption_style=style,
                loudness=loudness,
                hook_seconds=float(clipping.words().get("hook_seconds", 3.0)),
            )
        )
    review = edit_list.join_clips(built)
    with transaction():
        row = db.session.get_one(VideoCut, cut.id)
        for number, (moment, one) in enumerate(zip(cut.choice["moments"], built, strict=True), 1):
            db.session.add(
                VideoClip(
                    company_id=company_id,
                    cut_id=row.id,
                    number=number,
                    first=moment["first"],
                    last=moment["last"],
                    drop=list(moment.get("drop") or []),
                    title=moment["title"],
                    hook=str(one.get("hook", {}).get("text") or ""),
                    seconds=one["total"],
                    edit_list=one,
                    state="built",
                    data_origin="entered",
                )
            )
        row.edit_list = review
        row.state = "cut"
        audit(
            company_id,
            cutting.CUT_BUILT,
            actor=actor,
            target_type="enquiry",
            target_id=enquiry_id,
            details={"cut_id": str(row.id), "total": review["total"], "clips": len(built)},
        )
        emit_event(
            company_id, cutting.CUT_BUILT, cutting.event_payload(company_id, enquiry_id, row)
        )
    return cut


def build_clips_job(
    company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]
) -> dict[str, Any]:
    try:
        enquiry_id = uuid.UUID(str(settings["enquiry_id"]))
        cut = build_clips(company_id, enquiry_id, actor=Actor.system())
    except (KeyError, ValueError) as error:
        raise JobFailed("This step was not told which order to work on.") from error
    except AppError as error:
        raise JobFailed(error.message) from error
    return {
        "cut_id": str(cut.id),
        "total": cut.edit_list["total"],
        "headline": f"{len(cut.choice['moments'])} clips are planned.",
    }


def _latest(company_id: uuid.UUID, settings: Mapping[str, Any]) -> VideoCut:
    try:
        cut = cutting.latest_cut(company_id, uuid.UUID(str(settings["enquiry_id"])))
    except (KeyError, ValueError) as error:
        raise JobFailed("This step was not told which order to work on.") from error
    if cut is None or not (cut.edit_list or {}).get("ranges"):
        raise JobFailed("This order has no clips yet.")
    return cut


def reframe_clips(
    company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Settings ``{enquiry_id}``: where to crop each clip, from the faces inside its parts."""
    cut = _latest(company_id, settings)
    done = []
    for clip in clips_of(company_id, cut.id):
        if clip.reframe:
            continue
        by_source: dict[str, list[dict[str, float]]] = {}
        for each in clip.edit_list["ranges"]:
            by_source.setdefault(str(each["source"]), []).append(
                {"start": each["start"], "end": each["end"]}
            )
        plans: dict[str, Any] = {}
        for source, spans in by_source.items():
            made = prepare.faces(company_id, uuid.uuid4(), {"file_id": source, "spans": spans})
            media = store.get_media(company_id, uuid.UUID(source))
            plans[source] = prepare.read_plan(media, made["plan_file"])
        with transaction():
            row = db.session.get_one(VideoClip, clip.id)
            row.reframe = plans
            row.state = "reframed"
        done.append(clip.number)
    return {"clips": done, "headline": f"{len(done)} clips have their crop."}


def _name(clip: VideoClip) -> str:
    title = re.sub(r"[^A-Za-z0-9]+", "-", clip.title).strip("-").lower()[:40] or "clip"
    return clipping.words()["file_name"].format(number=clip.number, title=title)


def _clip_edit(clip: VideoClip) -> dict[str, Any]:
    """The clip's edit list, with its crop plan when it has one."""
    edit = dict(clip.edit_list)
    if clip.reframe:
        edit = reframe.apply_plan(edit, clip.reframe, edit["frame"])
    return edit


def render_clips(
    company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Settings ``{enquiry_id, quality}``. ``preview``: the review video only. ``final``: each
    clip in its own file, and its SRT beside it."""
    cut = _latest(company_id, settings)
    quality = str(settings.get("quality") or "preview")
    if quality not in render.QUALITIES:
        raise JobFailed("The quality must be preview or final.")
    clips = clips_of(company_id, cut.id)
    if not clips:
        raise JobFailed("This order has no clips yet.")
    edits = [_clip_edit(each) for each in clips]
    source_ids = {str(r["source"]) for one in edits for r in one["ranges"]}
    files = {key: _media(company_id, key, "video") for key in source_ids}
    sources = {key: _on_disk(media) for key, media in files.items()}
    owner = next(iter(files.values()))
    made_files: list[dict[str, Any]] = []
    if quality == "preview":
        jobs = [(edit_list.join_clips(edits), f"cut-{cut.seq}-round-{cut.round}-review.mp4", None)]
    else:
        jobs = [(one, _name(clip), clip) for one, clip in zip(edits, clips, strict=True)]
    for edit, name, clip in jobs:
        work = render.work_folder()
        try:
            path = work / "made.mp4"
            report = render.render(edit, sources, path, quality=quality, work=work)
            with transaction():
                made = render.keep_made(
                    company_id,
                    path,
                    owner_type=owner.owner_type,
                    owner_id=owner.owner_id,
                    name=name,
                    role=ROLE_MADE,
                    actor=Actor.system(),
                )
                if clip is None:
                    row = db.session.get_one(VideoCut, cut.id)
                    row.preview_file_id, row.state = made.id, "rendered"
                else:
                    db.session.get_one(VideoClip, clip.id).final_file_id = made.id
                    db.session.get_one(VideoClip, clip.id).state = "final"
                audit(
                    company_id,
                    "video.clip_rendered",
                    actor=Actor.system(),
                    target_type="video_cut",
                    target_id=cut.id,
                    details={"quality": quality, "file_id": str(made.id), "name": name},
                )
        finally:
            shutil.rmtree(work, ignore_errors=True)
        render.write_srt(made, edit.get("captions") or [])
        made_files.append({"file_id": str(made.id), "name": name, **report})
    return {
        "files": made_files,
        "headline": f"{len(made_files)} video file(s) made.",
    }


JOBS = (
    Job("video.build_clips", queue="background", run=build_clips_job),
    Job("media.reframe_clips", queue=MEDIA, run=reframe_clips, needs=("reframe",)),
    Job("media.render_clips", queue=MEDIA, run=render_clips, needs=("render", "big_captions")),
)
