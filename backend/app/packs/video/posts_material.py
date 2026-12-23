"""What the social media team may post from, as the video pack knows it (S46-04, D288).

The details of a finished order (its final file, its length and shape, its title, whether a talk
can give short clips) and the final short clips. A talk can give clips only with a final cut and
the words of its main file. Nothing here names a client; the words of the kinds come from data.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select

from app.engine.tools.media import store, transcribe
from app.extensions import db
from app.models.media import MediaFile
from app.packs.client_work.models import Enquiry
from app.packs.client_work.orders import order_of
from app.packs.client_work.posts_material import contact_names, may_post_of, without_name
from app.packs.social.readers import Material, shape_of_probe
from app.packs.video import cutting, finding
from app.packs.video.brief import kind_of
from app.packs.video.kinds import get_kind
from app.packs.video.models import VideoClip, VideoCut

SHAPES = {"landscape": "16:9", "portrait": "9:16", "square": "1:1"}


def _final(company_id: uuid.UUID, file_id: uuid.UUID | None) -> MediaFile | None:
    if file_id is None:
        return None
    found = db.session.get(MediaFile, file_id)
    return found if found is not None and found.company_id == company_id else None


def can_give_clips(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> bool:
    """A talk with a final cut and the words of its main file, which is no clip order itself."""
    order = order_of(company_id, enquiry_id)
    kind = get_kind(kind_of(order.details if order else {}))
    if kind is not None and kind.clips is not None:
        return False
    cut = cutting.latest_cut(company_id, enquiry_id)
    if cut is None or cut.final_file_id is None:
        return False
    main = finding.main_file(store.files_of(company_id, "order", enquiry_id))
    return main is not None and transcribe.latest(company_id, main) is not None


def order_details(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> dict[str, Any] | None:
    order = order_of(company_id, enquiry_id)
    cut = cutting.latest_cut(company_id, enquiry_id)
    if order is None and cut is None:
        return None
    kind = get_kind(kind_of(order.details if order else {}) if order else None)
    found: dict[str, Any] = {"label": kind.label if kind else ""}
    if kind is not None and kind.clips is not None and _has_final_clips(company_id, cut):
        # A clip order is posted as its clips, each on its own
        return found | {"skip": True}
    final = _final(company_id, cut.final_file_id if cut else None)
    if final is not None:
        found["file_ids"] = [str(final.id)]
        found["seconds"] = final.duration
        found["shape"] = shape_of_probe(final.probe)
    if not found.get("shape") and kind is not None:
        found["shape"] = SHAPES.get(kind.shape)
    found["kind"] = "clip" if found.get("shape") == "9:16" else "video"
    title = (cut.titles or {}).get("title") if cut is not None else None
    if title:
        found["title"] = str(title)
    found["can_give_clips"] = can_give_clips(company_id, enquiry_id)
    return found


def _has_final_clips(company_id: uuid.UUID, cut: VideoCut | None) -> bool:
    if cut is None:
        return False
    return (
        db.session.scalar(
            select(VideoClip.id).where(
                VideoClip.company_id == company_id,
                VideoClip.cut_id == cut.id,
                VideoClip.state == "final",
                VideoClip.final_file_id.is_not(None),
            )
        )
        is not None
    )


def final_clips(company_id: uuid.UUID, today: date, days: Mapping[str, int]) -> list[Material]:
    """The final short clips of the last days, newest first, with the switch of their order."""
    since = today - timedelta(days=int(days.get("finished", 180)))
    rows = db.session.execute(
        select(VideoClip, VideoCut.enquiry_id, Enquiry.internal, Enquiry.contact_id)
        .join(VideoCut, VideoCut.id == VideoClip.cut_id)
        .join(Enquiry, Enquiry.id == VideoCut.enquiry_id)
        .where(
            VideoClip.company_id == company_id,
            VideoClip.state == "final",
            VideoClip.final_file_id.is_not(None),
            Enquiry.received_on >= since,
        )
        .order_by(VideoClip.updated_at.desc(), VideoClip.number)
    ).all()
    switches = may_post_of(company_id, [row[1] for row in rows])
    names = contact_names(company_id, {row[3] for row in rows})
    found = []
    for clip, enquiry_id, internal, contact_id in rows:
        hide = [] if internal else names.get(contact_id, [])
        title = without_name(clip.title, hide)
        if not title:
            continue
        final = _final(company_id, clip.final_file_id)
        if final is None:
            continue
        found.append(
            Material(
                type="clip",
                id=str(clip.id),
                kind="clip",
                title=title,
                about=without_name(clip.hook, hide),
                shape=shape_of_probe(final.probe) or "9:16",
                seconds=round(float(clip.seconds or final.duration or 0), 1),
                finished_on=clip.updated_at.date() if clip.updated_at else None,
                file_ids=[str(final.id)],
                client_work=not internal,
                may_post=switches.get(enquiry_id, False),
                from_id=str(enquiry_id),
            )
        )
    return found
