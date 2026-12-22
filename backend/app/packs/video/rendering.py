"""The jobs ``media.render`` and ``media.check`` of a cut (S39-05, S39-06).

The ffmpeg work and the checks are the engine's (``app/engine/tools/media/render.py`` and
``check.py``), which know nothing of a cut. Here they read a cut's edit list and write back the
file, the state and the checklist, each in one transaction. No model is called.
"""

from __future__ import annotations

import shutil
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from sqlalchemy import select

from app.core.errors import AppError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.tools.jobs import Job, JobFailed
from app.engine.tools.media import check, render, store
from app.extensions import db
from app.models.media import MediaFile, MediaTranscript
from app.packs.video.models import VideoCut

MEDIA = "media"
ROLE_MADE = "other"


def _cut(company_id: uuid.UUID, settings: Mapping[str, Any]) -> VideoCut:
    if "cut_id" not in settings and "enquiry_id" in settings:
        # A workflow says which order it is about: the newest cut of it
        from app.packs.video.cutting import latest_cut

        try:
            found = latest_cut(company_id, uuid.UUID(str(settings["enquiry_id"])))
        except ValueError as error:
            raise JobFailed("This step was not told which cut to work on.") from error
        if found is None:
            raise JobFailed("This order has no cut yet.")
        return found
    try:
        cut_id = uuid.UUID(str(settings["cut_id"]))
    except (KeyError, ValueError) as error:
        raise JobFailed("This step was not told which cut to work on.") from error
    cut = db.session.scalar(scoped(VideoCut, company_id).where(VideoCut.id == cut_id))
    if cut is None:
        raise JobFailed("We could not find this cut.")
    return cut


def _media(company_id: uuid.UUID, file_id: Any, what: str) -> MediaFile:
    try:
        return store.get_media(company_id, uuid.UUID(str(file_id)))
    except (ValueError, AppError) as error:
        raise JobFailed(f"We could not find the {what} of this cut.") from error


def _on_disk(media: MediaFile) -> Path:
    path = store.path_of(media)
    if not path.exists():
        raise JobFailed(f"The file {media.name} is not on this machine any more.")
    return path


def build_cut(
    company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Code turns the approved choice into the edit list. No machine, no model."""
    from app.core.errors import AppError
    from app.core.history import Actor
    from app.packs.video import cutting

    try:
        enquiry_id = uuid.UUID(str(settings["enquiry_id"]))
        cut = cutting.build_edit_list(company_id, enquiry_id, actor=Actor.system())
    except (KeyError, ValueError) as error:
        raise JobFailed("This step was not told which order to work on.") from error
    except AppError as error:
        raise JobFailed(error.message) from error
    return {
        "cut_id": str(cut.id),
        "total": cut.edit_list["total"],
        "headline": "The edit list is made.",
    }


def render_cut(
    company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Settings ``{cut_id, quality: preview|final}``. Keeps the file beside the order's files."""
    cut = _cut(company_id, settings)
    quality = str(settings.get("quality") or "preview")
    if quality not in render.QUALITIES:
        raise JobFailed("The quality must be preview or final.")
    edit = dict(cut.edit_list or {})
    ranges = edit.get("ranges") or []
    if not ranges:
        raise JobFailed("This cut has no edit list yet, so there is nothing to render.")
    files = {str(each["source"]): _media(company_id, each["source"], "video") for each in ranges}
    # The camera of a piece is a source too: its picture is read from there
    for each in ranges:
        if each.get("picture"):
            camera = str(each["picture"]["file_id"])
            files.setdefault(camera, _media(company_id, camera, "video"))
    sources = {key: _on_disk(media) for key, media in files.items()}
    music = None
    if edit.get("music") and edit["music"].get("file_id"):
        music = _on_disk(_media(company_id, edit["music"]["file_id"], "music"))
    owner = files[str(ranges[0]["source"])]
    work = render.work_folder()
    try:
        made_path = work / "made.mp4"
        report = render.render(edit, sources, made_path, quality=quality, music=music, work=work)
        name = f"cut-{cut.seq}-round-{cut.round}-v{cut.version}-{quality}.mp4"
        with transaction():
            made = render.keep_made(
                company_id,
                made_path,
                owner_type=owner.owner_type,
                owner_id=owner.owner_id,
                name=name,
                role=ROLE_MADE,
                actor=Actor.system(),
            )
            row = db.session.get_one(VideoCut, cut.id)
            if quality == "final":
                row.final_file_id, row.state = made.id, "final"
            else:
                row.preview_file_id, row.state = made.id, "rendered"
            audit(
                company_id,
                "video.cut_rendered",
                actor=Actor.system(),
                target_type="video_cut",
                target_id=row.id,
                details={"quality": quality, "file_id": str(made.id)},
            )
            if quality == "final":
                # The job is ready: the Delivery manager writes the message (S40-06)
                emit_event(company_id, "video.final_ready", {"enquiry_id": str(row.enquiry_id)})
    finally:
        shutil.rmtree(work, ignore_errors=True)
    srt = render.write_srt(made, edit.get("captions") or [])
    return {
        **report,
        "headline": f"The {quality} video is made: {report['duration']:.1f} seconds.",
        "file_id": str(made.id),
        "srt": srt.name if srt else None,
    }


def _words_of(company_id: uuid.UUID, file_ids: set[str]) -> dict[str, list[dict[str, Any]]]:
    """The newest words of each source file."""
    found: dict[str, list[dict[str, Any]]] = {}
    for key in file_ids:
        try:
            file_id = uuid.UUID(key)
        except ValueError:
            continue
        row = db.session.scalar(
            select(MediaTranscript)
            .where(MediaTranscript.company_id == company_id, MediaTranscript.file_id == file_id)
            .order_by(MediaTranscript.created_at.desc())
            .limit(1)
        )
        found[key] = list(row.words) if row else []
    return found


def check_cut(
    company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Settings ``{cut_id}``. Checks the preview by code and writes the checklist on the cut."""
    cut = _cut(company_id, settings)
    if cut.preview_file_id is None:
        raise JobFailed("This cut has no preview video yet, so there is nothing to check.")
    preview = _on_disk(_media(company_id, cut.preview_file_id, "preview"))
    edit = dict(cut.edit_list or {})
    plan = dict(cut.plan or {})
    sources = {str(each["source"]) for each in edit.get("ranges") or []}
    lines = check.checklist(
        preview,
        edit,
        words=_words_of(company_id, sources),
        target_seconds=float(plan["target_seconds"]) if plan.get("target_seconds") else None,
        shape=plan.get("shape"),
        height=plan.get("height"),
    )
    from app.packs.video import narrated

    lines += narrated.label_checks(company_id, cut)
    all_ok = all(each["ok"] for each in lines)
    with transaction():
        row = db.session.get_one(VideoCut, cut.id)
        row.checks = lines
        if all_ok:
            row.state = "checked"
        audit(
            company_id,
            "video.cut_checked",
            actor=Actor.system(),
            target_type="video_cut",
            target_id=row.id,
            details={"ok": all_ok, "red": [each["key"] for each in lines if not each["ok"]]},
        )
    red = [each for each in lines if not each["ok"]]
    headline = (
        "Every check is green."
        if all_ok
        else f"{len(red)} of {len(lines)} checks are red: {red[0]['reason']}"
    )
    return {
        "ok": all_ok,
        "checks": lines,
        "red": [each["key"] for each in red],
        "headline": headline,
    }


JOBS = (
    Job("video.build", queue="background", run=build_cut),
    Job("media.render", queue=MEDIA, run=render_cut, needs=("render",)),
    Job("media.check", queue=MEDIA, run=check_cut, needs=("render",)),
)
