"""The clip order of a talk (S42-09): short clips are another team's work on the finished talk.

When a talk is final and the client asked for clips, the video workflow starts the clip workflow
as a child run. This is the subject maker that makes what the child is about: an internal order
(no quote, no bill) with its own brief, the final file of the talk as its main file, and the words
of the talk moved onto the times of that file. Words a client reads (the title, the kind of the
order, the captions) come from the step's settings in the workflow file (D194)."""

from __future__ import annotations

import os
import shutil
import uuid
from collections.abc import Mapping
from typing import Any

from app.core.history import Actor
from app.core.scope import scoped
from app.core.task_kinds import NeedsHelp
from app.core.transaction import transaction
from app.engine.tools.media import render, store, transcribe
from app.extensions import db
from app.models.media import MediaFile, MediaTranscript
from app.packs.client_work import enquiries
from app.packs.client_work.models import Enquiry, OrderDetail
from app.packs.client_work.orders import order_of
from app.packs.video import cutting, finding
from app.services.company.companies import get_company, origin_for

ASKED_BY = "asked_by"
ASKED_WORDS = "asked for by the talk"
# The words of the brief that the clip order takes from the talk's order
COPIED = ("posted_on", "captions_language")


def clip_order_of(company_id: uuid.UUID, parent_id: uuid.UUID) -> Enquiry | None:
    """The clip order that the talk asked for, if one was made."""
    return db.session.scalar(
        scoped(Enquiry, company_id)
        .where(Enquiry.attributes[ASKED_BY].astext == str(parent_id))
        .order_by(Enquiry.created_at)
        .limit(1)
    )


def _value(details: Mapping[str, Any], key: str) -> Any:
    found = details.get(key)
    return found.get("value") if isinstance(found, Mapping) else found


def mapped_words(
    words: list[dict[str, Any]], edit: Mapping[str, Any], fps: float
) -> list[dict[str, Any]]:
    """The words of the talk on the times of the made video, with who said them. Every piece is
    as long as the render made it (whole frames), so the times land on the sound that is there."""
    lengths = render.piece_lengths(list(edit["ranges"]), fps)
    moved: list[dict[str, Any]] = []
    at = 0.0
    for each, length in zip(edit["ranges"], lengths, strict=True):
        moved.append({**each, "out_start": at, "out_end": at + length})
        at += length
    out: list[dict[str, Any]] = []
    for each in moved:  # the same rule as edit_list.words_out: the middle of the word is inside
        shift = each["out_start"] - float(each["start"])
        for word in words:
            middle = (float(word["start"]) + float(word["end"])) / 2
            if float(each["start"]) <= middle <= float(each["end"]) and str(word["text"]).strip():
                out.append(
                    {
                        "text": str(word["text"]).strip(),
                        "start": round(float(word["start"]) + shift, 3),
                        "end": round(float(word["end"]) + shift, 3),
                        "confidence": float(word.get("confidence") or 1.0),
                        "speaker": word.get("speaker"),
                    }
                )
    return out


def _link_or_copy(source: Any, target: Any) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


def clip_order(
    company_id: uuid.UUID, settings: Mapping[str, Any], parent: Mapping[str, str]
) -> dict[str, str]:
    """The subject of the child run: ``{"enquiry_id": ...}``. Made once for each talk."""
    parent_id = uuid.UUID(parent["enquiry_id"])
    cut = cutting.latest_cut(company_id, parent_id)
    if cut is None or cut.final_file_id is None:
        raise NeedsHelp("The talk has no final file yet, so no clips can be made.")
    found = clip_order_of(company_id, parent_id)
    if found is not None:
        return {"enquiry_id": str(found.id)}
    final = store.get_media(company_id, cut.final_file_id)
    order = order_of(company_id, parent_id)
    details = dict(order.details) if order else {}
    main = finding.main_file(store.files_of(company_id, "order", parent_id))
    spoken = transcribe.latest(company_id, main) if main else None
    edit = cut.edit_list or {}
    fps = _fps_of(final)
    made = enquiries.make_internal_order(
        company_id, {"title": settings.get("title")}, {"enquiry_id": str(parent_id)}
    )
    clip_id = uuid.UUID(made["enquiry_id"])
    with transaction():
        row = db.session.get(Enquiry, clip_id)
        row.attributes = {**(row.attributes or {}), ASKED_BY: str(parent_id)}
        company = get_company(company_id)
        words = ASKED_WORDS
        brief: dict[str, Any] = {
            "kind": {"words": words, "value": str(settings["kind"])},
            "captions": {"words": words, "value": str(settings["captions"])},
        }
        count = _value(details, str(settings["count_field"]))
        brief["shorts_count"] = {"words": words, "value": int(count or 0)}
        for key in COPIED:
            if _value(details, key) not in (None, ""):
                brief[key] = {"words": words, "value": _value(details, key)}
        db.session.add(
            OrderDetail(
                company_id=company_id,
                enquiry_id=clip_id,
                form_key=order.form_key if order else "order_video",
                form_version=order.form_version if order else 1,
                details=brief,
                missing=[],
                questions={},
                state="complete",
                texts_hash=str(settings.get("title") or "")[:64],
                data_origin=origin_for(company, Actor.system()),
            )
        )
        media = MediaFile(
            id=uuid.uuid4(),
            company_id=company_id,
            owner_type="order",
            owner_id=clip_id,
            name=final.name,
            role="main",
            size=final.size,
            sha256=final.sha256,
            kind=final.kind,
            duration=final.duration,
            probe=dict(final.probe or {}),
            state="ready",
            keep_until=None,
            data_origin=origin_for(company, Actor.system()),
        )
        db.session.add(media)
        db.session.flush()
        _link_or_copy(store.path_of(final), store.path_of(media))
        if spoken is not None and edit.get("ranges"):
            db.session.add(
                MediaTranscript(
                    company_id=company_id,
                    file_id=media.id,
                    engine="mapped",
                    model="edit_list",
                    language=spoken.language,
                    words=mapped_words(spoken.words, edit, fps),
                    data_origin=origin_for(company, Actor.system()),
                )
            )
    return {"enquiry_id": str(clip_id)}


def _fps_of(final: MediaFile) -> float:
    streams = (final.probe or {}).get("streams") or []
    video = next((each for each in streams if each.get("codec_type") == "video"), {})
    top, _, bottom = str(video.get("avg_frame_rate") or "25/1").partition("/")
    try:
        return float(top) / float(bottom or 1)
    except (ValueError, ZeroDivisionError):
        return 25.0
