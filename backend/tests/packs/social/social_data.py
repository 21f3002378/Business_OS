"""Made-up records for the social pack's tests: finished orders, a video pack with a final cut, the
pack row and its settings. No real client, no real footage: media rows have no file behind them."""

from __future__ import annotations

import uuid
from datetime import timedelta

from studio import USER

from app.extensions import db
from app.models.company import CompanyPack
from app.models.media import MediaFile, MediaTranscript
from app.packs.client_work.models import Delivery, OrderDetail
from app.packs.social import settings as social_settings
from app.packs.video.models import VideoCut

SETTINGS = {
    "platforms": {"youtube": 2, "instagram": 4, "linkedin": 2},
    "goal": "show_work",
    "tags": ["#design", "#studio"],
    "contact_line": "Write to us on our website.",
}


def pack(company_id: uuid.UUID, key: str) -> None:
    db.session.add(
        CompanyPack(company_id=company_id, pack_key=key, version=1, data_origin="entered")
    )
    db.session.flush()


def social_on(company_id: uuid.UUID, settings: dict | None = SETTINGS) -> None:
    pack(company_id, "social")
    db.session.commit()
    if settings is not None:
        social_settings.save_settings(company_id, settings, actor=USER)
        db.session.commit()


def finished(studio, *, days_ago: int = 2, link: str = "") -> uuid.UUID:
    """A client's order, delivered and answered "ok" some days ago. The id of its enquiry."""
    quote = studio.says(studio.quote())
    db.session.add(
        Delivery(
            company_id=studio.company_id,
            quote_id=quote.id,
            round=1,
            link=link,
            text="Here it is.",
            state="ok",
            sent_on=studio.day - timedelta(days=days_ago + 1),
            answered_on=studio.day - timedelta(days=days_ago),
            data_origin="generated",
        )
    )
    db.session.commit()
    return quote.enquiry_id


def media(
    company_id: uuid.UUID,
    owner_id: uuid.UUID,
    *,
    role: str = "main",
    kind: str = "video",
    owner_type: str = "order",
    seconds: float | None = 95.0,
    size: tuple[int, int] = (1920, 1080),
) -> MediaFile:
    row = MediaFile(
        company_id=company_id,
        owner_type=owner_type,
        owner_id=owner_id,
        name=f"{role}.{'jpg' if kind == 'picture' else 'mp4'}",
        role=role,
        size=10,
        sha256="0" * 64,
        kind=kind,
        duration=seconds,
        probe={"streams": [{"codec_type": "video", "width": size[0], "height": size[1]}]},
        state="ready",
    )
    db.session.add(row)
    db.session.flush()
    return row


def video_order(company_id: uuid.UUID, enquiry_id: uuid.UUID, kind: str = "talking_head") -> None:
    db.session.add(
        OrderDetail(
            company_id=company_id,
            enquiry_id=enquiry_id,
            form_key="order_video",
            form_version=1,
            details={"kind": {"words": kind, "value": kind}},
            missing=[],
            state="complete",
            texts_hash="x",
            data_origin="entered",
        )
    )
    db.session.flush()


def final_cut(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, *, title: str | None = None, **size
) -> MediaFile:
    final = media(company_id, enquiry_id, role="other", **size)
    db.session.add(
        VideoCut(
            company_id=company_id,
            enquiry_id=enquiry_id,
            round=1,
            version=1,
            state="final",
            choice={},
            plan={},
            edit_list={},
            titles={"title": title} if title else {},
            final_file_id=final.id,
            data_origin="generated",
        )
    )
    db.session.flush()
    return final


def words_on(company_id: uuid.UUID, file: MediaFile) -> None:
    db.session.add(
        MediaTranscript(
            company_id=company_id,
            file_id=file.id,
            engine="whisper",
            model="small",
            language="en",
            words=[{"text": "hello", "start": 0.2, "end": 0.6, "confidence": 0.9}],
            data_origin="system",
        )
    )
    db.session.flush()
