"""What the video pack lets a question ask about: its orders, in minutes (sprint 44).

Plain reads of this company's rows. Nothing is written here, and no trade word stands in code
(D194): the names of the kinds of video come from ``catalog/video/kinds.json``.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date

import pandas as pd

from app.core.scope import scoped
from app.engine.tools.analysis.datasets import MOST_ROWS, Dataset
from app.extensions import db
from app.models.media import MediaFile
from app.packs.client_work.datasets import _first_sent
from app.packs.client_work.models import Enquiry, Quote
from app.packs.video.cutting import kind_key
from app.packs.video.kinds import get_kind
from app.packs.video.models import VideoClip, VideoCut
from app.services.records.contacts import contact_names

PACK = "video"
# The files that come in with an order; the rest (music, logo, voice) are not material to cut
IN_ROLES = ("main", "extra", "track", "camera")


def read_video_work(company_id: uuid.UUID, first: date | None, last: date | None) -> pd.DataFrame:
    """One row a video order that has files."""
    files = db.session.scalars(
        scoped(MediaFile, company_id).where(MediaFile.owner_type == "order")
    ).all()
    by_order: dict[uuid.UUID, list[MediaFile]] = defaultdict(list)
    for each in files:
        by_order[each.owner_id].append(each)
    query = scoped(Enquiry, company_id).where(Enquiry.id.in_(set(by_order)))
    if first:
        query = query.where(Enquiry.received_on >= first)
    if last:
        query = query.where(Enquiry.received_on <= last)
    enquiries = db.session.scalars(
        query.order_by(Enquiry.received_on, Enquiry.seq).limit(MOST_ROWS + 1)
    ).all()
    names = contact_names(company_id, {each.contact_id for each in enquiries})
    cuts: dict[uuid.UUID, list[VideoCut]] = defaultdict(list)
    for cut in db.session.scalars(scoped(VideoCut, company_id).order_by(VideoCut.round)):
        cuts[cut.enquiry_id].append(cut)
    clips: dict[uuid.UUID, list[VideoClip]] = defaultdict(list)
    for clip in db.session.scalars(scoped(VideoClip, company_id)):
        clips[clip.cut_id].append(clip)
    by_id = {each.id: each for each in files}
    quotes = {
        each.enquiry_id: each
        for each in db.session.scalars(scoped(Quote, company_id).where(Quote.status == "accepted"))
    }
    sent = _first_sent(company_id)

    def minutes(items) -> float:
        return round(sum(each.duration or 0 for each in items) / 60, 2)

    rows = []
    for enquiry in enquiries:
        made = cuts.get(enquiry.id, [])
        newest = made[-1] if made else None
        final_ids = []
        if newest is not None:
            final_ids = [newest.final_file_id, *(each.final_file_id for each in clips[newest.id])]
        quote = quotes.get(enquiry.id)
        key = kind_key(company_id, enquiry.id)
        kind = get_kind(key)
        rows.append(
            {
                "day": enquiry.received_on,
                "client": names.get(enquiry.contact_id),
                "kind": kind.label if kind else key,
                "minutes_in": minutes(
                    each for each in by_order[enquiry.id] if each.role in IN_ROLES
                ),
                "minutes_out": minutes(by_id[each] for each in final_ids if each in by_id),
                "rounds": max((each.round for each in made), default=None),
                "days": (sent[quote.id] - enquiry.received_on).days
                if quote and quote.id in sent
                else None,
            }
        )
    return pd.DataFrame(rows)


DATASETS = (Dataset("video_work", PACK, read_video_work),)
