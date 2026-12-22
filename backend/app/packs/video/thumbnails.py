"""The thumbnail of a video order, from real frames (S41-09).

Three steps of ``video_talking_head`` (version 3), all after the check of the preview and beside
the owner's final press, so the final file never waits for a thumbnail:

- ``media.thumb_candidates`` (job): code looks at the kept parts of the newest cut and writes up
  to six small candidate frames, kept on ``cut.titles["thumbnail"]["candidates"]``;
- ``ab.pick_picture.thumbnail`` (work of the post that picks pictures, when the company has
  one): the receiver ``video.thumbnail`` gives it the frames and the editor's thumbnail texts,
  and keeps its pick on ``cut.titles["thumbnail"]["pick"]``;
- ``media.thumbnail`` (job): ffmpeg makes the picture from the picked frame (code's pick when
  there is none), keeps it as a file of the kind "picture", and code checks it.

The engine's ``thumbs`` module does the measuring and the drawing; here a cut is read and
written, each change with its audit row in one transaction. No model is called here.
"""

from __future__ import annotations

import shutil
import uuid
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from app.core.history import Actor, audit
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.engine.abilities.pick_picture import usable_texts
from app.engine.tools.jobs import Job, JobFailed
from app.engine.tools.media import ffmpeg, machines, reframe, render, store, thumbs
from app.engine.tools.receivers import Receiver
from app.extensions import db
from app.models.media import MediaFile
from app.packs.client_work.orders import order_of
from app.packs.video.models import VideoCut
from app.packs.video.rendering import MEDIA, ROLE_MADE, _cut, _media, _on_disk

THUMBNAIL = "video.thumbnail"
KEY = "thumbnail"


def _thumb_of(cut: VideoCut) -> dict[str, Any]:
    return dict((cut.titles or {}).get(KEY) or {})


def _folder(media: MediaFile, cut: VideoCut) -> Path:
    """Where the candidate frames of a cut are, beside the file they come from. Named by the
    cut's short number: paths on Windows must stay short."""
    return store.derived_dir(media) / f"thumbs-{cut.seq}"


def _keep_thumb(company_id: uuid.UUID, cut_id: uuid.UUID, thumb: dict[str, Any]) -> VideoCut:
    """Write the thumbnail block on the cut; the other titles stay. Inside a transaction."""
    row = db.session.get_one(VideoCut, cut_id, populate_existing=True)
    row.titles = {**(row.titles or {}), KEY: thumb}
    return row


def texts_of(cut: VideoCut) -> list[dict[str, str]]:
    """The editor's thumbnail texts that may go on a picture, ``T1`` ... by their place."""
    most = thumbs.thumb_settings().most_words
    return usable_texts(
        [
            {"id": f"T{number}", "text": text}
            for number, text in enumerate((cut.titles or {}).get("thumbnails") or [], 1)
        ],
        most,
    )


# --- 1. the candidates --------------------------------------------------------------------------


def thumb_candidates(
    company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Settings ``{enquiry_id}`` or ``{cut_id}``. Code finds up to six frames to choose from."""
    cut = _cut(company_id, settings)
    ranges = (cut.edit_list or {}).get("ranges") or []
    if not ranges:
        raise JobFailed("This cut has no edit list yet, so no frame can be picked.")
    try:
        import cv2  # noqa: F401
    except ImportError as error:
        raise JobFailed("OpenCV is not installed here: pip install -e .[media].") from error
    wanted = thumbs.thumb_settings()
    spans = thumbs.spans_of(ranges, wanted.edge_seconds)
    if not spans:
        raise JobFailed("The kept parts are too short to take a frame from.")
    files = {key: _media(company_id, key, "video") for key in dict.fromkeys(s[0] for s in spans)}
    readers = {}
    for key, media in files.items():
        path = _on_disk(media)
        info = render.source_info(path)
        readers[key] = reframe.frame_reader(path, (info.width, info.height), wanted.look_width)
    model = machines.face_model_path()
    finder = reframe.yunet_finder(model, reframe.reframe_settings()) if model else None
    try:
        looks = thumbs.look_at(spans, readers, finder, wanted)
        chosen, median = thumbs.choose(looks, wanted)
        if not chosen:
            raise JobFailed("No frame was light and sharp enough for a thumbnail.")
        main = files[chosen[0].source]
        made = thumbs.write_candidates(chosen, readers, _folder(main, cut), wanted)
    except ffmpeg.AppError as error:
        raise JobFailed(error.message) from error
    found = {
        "candidates": made,
        "in_file": str(main.id),
        "median": median,
        "looks": len(looks),
        "faces_looked": finder is not None,
    }
    with transaction():
        before = _thumb_of(cut)
        _keep_thumb(company_id, cut.id, {**before, **found})
        audit(
            company_id,
            "video.thumb_candidates",
            actor=Actor.system(),
            target_type="video_cut",
            target_id=cut.id,
            details={"candidates": len(made), "looks": len(looks)},
        )
    notes = [] if finder else [thumbs.thumb_data()["notes"]["no_faces"]]
    if thumbs.dark_video(looks, wanted):
        notes.append(thumbs.thumb_data()["notes"]["dark"])
    return {
        "headline": f"{len(made)} frames to choose from, out of {len(looks)} looks.",
        "candidates": [each["id"] for each in made],
        "faces_looked": finder is not None,
        "notes": notes,
    }


# --- 2. the pick: where the work of the picture picker goes ------------------------------------


def _enquiry_of(context: TaskContext) -> uuid.UUID:
    if "enquiry_id" in context.input:
        return uuid.UUID(str(context.input["enquiry_id"]))
    return uuid.UUID(str(context.input["event"]["enquiry_id"]))


def _gather_pick(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    """The candidate frames (as paths inside the media folder) and the texts. Nothing to pick
    when there are no candidates (for example, no thumbnail was asked for)."""
    from app.packs.video.cutting import latest_cut

    cut = latest_cut(context.company_id, _enquiry_of(context))
    thumb = _thumb_of(cut) if cut else {}
    if not thumb.get("candidates"):
        return None
    media = store.get_media(context.company_id, uuid.UUID(thumb["in_file"]))
    folder = _folder(media, cut)
    titles = cut.titles or {}
    sections = (cut.choice or {}).get("sections") or []
    return {
        "pictures": [
            {
                "id": each["id"],
                "path": str(folder / each["file"]),
                "sharpness": each["sharpness"],
                "face": bool(each.get("face")),
            }
            for each in thumb["candidates"]
        ],
        "texts": texts_of(cut),
        "about": titles.get("title") or "; ".join(each.get("title", "") for each in sections),
    }


def _keep_pick(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    from app.packs.video.cutting import latest_cut

    cut = latest_cut(context.company_id, _enquiry_of(context))
    if cut is None:
        return {}
    pick = {
        key: result.get(key)
        for key in ("picture", "text", "text_value", "why", "by_model", "reason")
    }
    with transaction():
        _keep_thumb(context.company_id, cut.id, {**_thumb_of(cut), "pick": pick})
        audit(
            context.company_id,
            "video.thumbnail_picked",
            actor=Actor(kind="member", id=str(context.member_id)),
            target_type="video_cut",
            target_id=cut.id,
            details={"picture": pick["picture"], "by_model": bool(pick["by_model"])},
        )
    return {"cut_id": str(cut.id)}


PICK_RECEIVER = Receiver(THUMBNAIL, _gather_pick, _keep_pick)


# --- 3. the picture -----------------------------------------------------------------------------


def _code_pick(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    """The sharpest frame with a face; the sharpest of all when none has one."""
    with_face = [each for each in candidates if each.get("face")] or candidates
    return max(with_face, key=lambda each: float(each["sharpness"]))


def _brand_colour(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> str:
    field = thumbs.thumb_data()["brief"]["colour_field"]
    order = order_of(company_id, enquiry_id)
    said = ((order.details if order else {}).get(field) or {}).get("value")
    return thumbs.colour_of(str(said or ""))


def make_thumbnail(
    company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]
) -> dict[str, Any]:
    """Settings ``{enquiry_id}`` or ``{cut_id}``. The 1280x720 picture with its words."""
    cut = _cut(company_id, settings)
    thumb = _thumb_of(cut)
    candidates = thumb.get("candidates") or []
    if not candidates:
        raise JobFailed("There are no frames to make a thumbnail from yet.")
    wanted = thumbs.thumb_settings()
    notes_of = thumbs.thumb_data()["notes"]
    pick = thumb.get("pick") or {}
    by_id = {each["id"]: each for each in candidates}
    chosen = by_id.get(str(pick.get("picture") or ""))
    by_model = bool(pick.get("by_model")) and chosen is not None
    notes = []
    if chosen is None:
        chosen = _code_pick(candidates)
        notes.append(notes_of["picked_by_code" if pick else "no_post"])
    elif not by_model:
        why = "not_allowed" if pick.get("reason") == "not_allowed" else "picked_by_code"
        notes.append(notes_of[why])
    if not thumb.get("faces_looked"):
        notes.append(notes_of["no_faces"])
    texts = texts_of(cut)
    text = next((each["text"] for each in texts if each["id"] == pick.get("text")), "")
    text = text or (texts[0]["text"] if texts else "")
    if not text:
        notes.append(notes_of["no_words"])
    source = _media(company_id, chosen["source"], "video")
    path = _on_disk(source)
    info = render.source_info(path)
    size = (wanted.size.width, wanted.size.height)
    font = render.find_font(text, bold=True).path if text else None
    colour = _brand_colour(company_id, cut.enquiry_id)
    work = render.work_folder()
    try:
        target = work / "thumbnail.jpg"
        drawn = thumbs.make_picture(
            path,
            float(chosen["t"]),
            target,
            source_size=(info.width, info.height),
            size=size,
            face=chosen.get("face"),
            colour=colour,
            text=text,
            font=font,
            work=work,
            settings=wanted,
        )
        lines = thumbs.check_picture(
            target, size, text, float(chosen["sharpness"]), float(thumb.get("median") or 0), wanted
        )
        with transaction():
            made = render.keep_made(
                company_id,
                target,
                owner_type=source.owner_type,
                owner_id=source.owner_id,
                name=f"thumbnail-cut-{cut.seq}-round-{cut.round}.jpg",
                role=ROLE_MADE,
                actor=Actor.system(),
                kind="picture",
            )
            done = {
                "file_id": str(made.id),
                "picture": chosen["id"],
                "t": chosen["t"],
                "text": text,
                "by_model": by_model,
                "sharpness": chosen["sharpness"],
                "colour": colour,
                "checks": lines,
                "notes": notes,
            }
            _keep_thumb(company_id, cut.id, {**_thumb_of(cut), **done})
            audit(
                company_id,
                "video.thumbnail_made",
                actor=Actor.system(),
                target_type="video_cut",
                target_id=cut.id,
                details={"file_id": str(made.id), "by_model": by_model},
            )
    finally:
        shutil.rmtree(work, ignore_errors=True)
    red = [each for each in lines if not each["ok"]]
    who = "the AI" if by_model else "code"
    return {
        **drawn,
        "headline": f"The thumbnail is made from frame {chosen['id']}, picked by {who}.",
        "file_id": done["file_id"],
        "ok": not red,
        "checks": lines,
        "notes": notes,
    }


JOBS = (
    Job("media.thumb_candidates", queue=MEDIA, run=thumb_candidates, needs=("pictures",)),
    Job("media.thumbnail", queue=MEDIA, run=make_thumbnail, needs=("render",)),
)
