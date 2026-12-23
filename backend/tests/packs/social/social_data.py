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


def a_plan(company_id: uuid.UUID, rows: list[dict], *, state: str = "accepted", month=None):
    """A plan with its posts, as the receiver and **Use this plan** leave them. Each row may give
    platform, format, day, material, new_clip, state, texts, clip_file_id."""
    from datetime import date

    from app.packs.social.models import SocialPlan, SocialPost

    month = month or date(2026, 12, 1)
    plan = SocialPlan(
        id=uuid.uuid4(),
        company_id=company_id,
        month=month,
        goals=[{"id": "G1", "key": "show_work", "text": "Show finished work"}],
        state=state,
        data_origin="entered",
    )
    db.session.add(plan)
    db.session.flush()
    made = []
    for row in rows:
        post = SocialPost(
            id=uuid.uuid4(),
            company_id=company_id,
            plan_id=plan.id,
            platform=row.get("platform", "instagram"),
            format=row.get("format", "photo"),
            day=row.get("day", month.replace(day=16)),
            at=row.get("at", "19:00"),
            material=row.get(
                "material",
                {
                    "kind": "photo",
                    "title": "Gift box",
                    "about": "Three pieces in a paper box.",
                    "text": "photo, 'Gift box'",
                    "source": {"type": "item", "id": str(uuid.uuid4()), "file_ids": []},
                },
            ),
            new_clip=row.get("new_clip", False),
            clip_file_id=row.get("clip_file_id"),
            texts=row.get("texts", {}),
            because=["Show finished work"],
            state=row.get("state", "planned"),
            data_origin="entered",
        )
        db.session.add(post)
        made.append(post)
    db.session.commit()
    return plan, made


def with_team(company_id: uuid.UUID, monkeypatch, posts=("social_manager", "post_writer")):
    """Zoya and Nikhil (and their workflows and rules), as **Add these** sets them up."""
    from app.services.company import posts as company_posts
    from app.services.company import team_setup

    monkeypatch.setattr(company_posts, "exam_results", lambda role, work: (("ok",), True))
    team_setup.apply(
        company_id, "social_media", uuid.uuid4(), [{"key": key} for key in posts], actor=USER
    )
    db.session.commit()


def dispatch(studio, *, skip=()) -> list:
    """Events into tasks, and the tasks done, until nothing is left; tasks of the workflows in
    ``skip`` are put aside (returned) and not done."""
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.engine import dispatcher
    from app.engine.execution import execute_task
    from app.models.work import Task, Workflow, WorkflowRun

    aside = []
    while dispatcher.dispatch_events(datetime.now(UTC), company_id=studio.company_id)[0] or (
        studio.sent_jobs
    ):
        while studio.sent_jobs:
            task_id = studio.sent_jobs.pop(0)[0]
            key = db.session.scalar(
                select(Workflow.key)
                .join(WorkflowRun, WorkflowRun.workflow_id == Workflow.id)
                .join(Task, Task.workflow_run_id == WorkflowRun.id)
                .where(Task.id == task_id)
            )
            if key in skip:
                aside.append(task_id)
                continue
            execute_task(task_id)
    db.session.expire_all()
    return aside
