"""S46-07: short clips from the video team for a plan, through ``social_clips``: one internal order
a plan, with the count of its new clips, asked by Zoya (Marketing); the final clips are put on
their posts in day order. Only after the owner's **Use this plan**. The stand-in model only; the
media files are rows with a few bytes behind them, no real footage."""

from __future__ import annotations

import uuid

import pytest
from social_data import dispatch
from sqlalchemy import func, select
from studio import USER
from test_plans import Zoya, _plans, _posts, ready, run  # noqa: F401, F811  (the fixture)

from app.core.history import Actor
from app.core.task_kinds import NeedsHelp
from app.engine.catalog.paths import catalog_file
from app.engine.catalog.workflow_doc import WorkflowDoc
from app.engine.catalog.workflow_files import install_workflow
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.tools.media import store
from app.extensions import db
from app.models.history import Event
from app.models.media import MediaFile
from app.packs.client_work.between_teams import between_teams
from app.packs.client_work.models import Enquiry, OrderDetail
from app.packs.social import clips, plans
from app.packs.social.models import SocialPost
from app.packs.video import clip_orders, cutting
from app.packs.video.models import VideoClip, VideoCut
from app.services.company import posts
from app.services.company.companies import get_company

SETTINGS = {"kind": "shorts", "captions": "big_word_by_word", "title": "Short clips for our posts"}
SHORTS = ("video_shorts", "media_prepare")


def _doc(key):
    return WorkflowDoc.model_validate_json(
        catalog_file("workflows", f"{key}.json").read_text("utf-8")
    )


@pytest.fixture
def planned(ready, monkeypatch):  # noqa: F811
    """The ready studio with the Studio lead, a shorts editor and the shorts workflow, a talk
    whose final file has bytes behind it, and an accepted plan with 2 new clips from that talk."""
    for role in ("studio_lead", "shorts_editor"):
        posts.add_ai_post(ready.company_id, role, name=None, actor=USER)
    company = get_company(ready.company_id)
    for key in SHORTS:
        install_workflow(company, _doc(key), actor=Actor.system(), data_origin="entered")
    db.session.commit()
    for cut in db.session.scalars(select(VideoCut).where(VideoCut.company_id == ready.company_id)):
        final = db.session.get(MediaFile, cut.final_file_id)
        path = store.path_of(final)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"made-up")
    Zoya(monkeypatch)
    run(ready)
    # Other writing of the team (its first-week text) gets the plain stand-in answer
    monkeypatch.setattr(FakeAdapter, "script", None)
    (plan,) = _plans(ready.company_id)
    ready.plan = plan
    ready.rows = _posts(plan)
    ready.talk_id = uuid.UUID(
        next(each for each in ready.rows if each.new_clip).material["source"]["id"]
    )
    return ready


def _accept(studio) -> None:
    plans.accept(studio.company_id, studio.plan.id, [each.id for each in studio.rows], actor=USER)
    db.session.commit()


def _internal(company_id) -> list[Enquiry]:
    return list(
        db.session.scalars(
            select(Enquiry)
            .where(Enquiry.company_id == company_id, Enquiry.internal.is_(True))
            .order_by(Enquiry.seq)
        )
    )


def test_no_order_without_the_owners_press(planned):
    dispatch(planned, skip=SHORTS)
    assert _internal(planned.company_id) == []
    starts = db.session.scalar(
        select(func.count())
        .select_from(Event)
        .where(Event.company_id == planned.company_id, Event.type == plans.ACCEPTED)
    )
    assert starts == 0
    with pytest.raises(NeedsHelp, match="not in use"):
        clips.clip_order(planned.company_id, SETTINGS, {"plan_id": str(planned.plan.id)})


def test_one_internal_order_a_plan_with_the_count_of_its_new_clips(planned):
    _accept(planned)
    dispatch(planned, skip=SHORTS)
    (order,) = _internal(planned.company_id)
    assert order.text == "Short clips for our posts"
    assert order.attributes[clip_orders.ASKED_BY] == str(planned.plan.id)
    assert order.attributes[clip_orders.CLIPS_OF] == str(planned.talk_id)
    brief = db.session.scalars(select(OrderDetail).where(OrderDetail.enquiry_id == order.id)).one()
    assert brief.details["shorts_count"]["value"] == 2
    assert brief.details["kind"]["value"] == "shorts"
    assert brief.details["posted_on"]["value"] == ["instagram"]
    # The maker again (a retried step) gives the same order
    again = clips.clip_order(planned.company_id, SETTINGS, {"plan_id": str(planned.plan.id)})
    assert again == {"enquiry_id": str(order.id)}
    assert len(_internal(planned.company_id)) == 1


def test_a_talk_with_its_own_clip_order_gets_a_second_order_for_the_plan(planned):
    own = clip_orders.make_clip_order(
        planned.company_id,
        talk_id=planned.talk_id,
        asked_by=planned.talk_id,
        count=3,
        settings=SETTINGS | {"title": "Short clips from the talk"},
    )
    db.session.commit()
    _accept(planned)
    dispatch(planned, skip=SHORTS)
    first, second = _internal(planned.company_id)
    assert str(first.id) == own["enquiry_id"] and second.id != first.id
    assert clip_orders.clip_order_of(planned.company_id, planned.talk_id).id == first.id
    assert clip_orders.clip_order_of(planned.company_id, planned.plan.id).id == second.id


def test_the_order_is_asked_by_zoya_of_marketing(planned):
    _accept(planned)
    dispatch(planned, skip=SHORTS)
    (row,) = between_teams(planned.company_id)
    assert row.asked_by.name == "Zoya" and row.asked_by.team == "Marketing"
    assert row.for_team.team is not None and row.title == "Short clips for our posts"


def test_a_talk_without_its_final_file_needs_help_with_a_sentence(planned):
    _accept(planned)
    for cut in db.session.scalars(
        select(VideoCut).where(VideoCut.company_id == planned.company_id)
    ):
        cut.final_file_id = None
    db.session.commit()
    with pytest.raises(NeedsHelp, match="no final file any more"):
        clips.clip_order(planned.company_id, SETTINGS, {"plan_id": str(planned.plan.id)})


def _final_clips(company_id, order_id, count: int) -> list[MediaFile]:
    """The video team's work, made up: a cut of the clip order with ``count`` final clips."""
    cut = VideoCut(
        company_id=company_id, enquiry_id=order_id, round=1, version=1, state="final",
        choice={}, plan={}, edit_list={}, data_origin="generated",
    )  # fmt: skip
    db.session.add(cut)
    db.session.flush()
    files = []
    for number in range(1, count + 1):
        final = MediaFile(
            company_id=company_id, owner_type="order", owner_id=order_id, name=f"clip{number}.mp4",
            role="other", size=10, sha256="0" * 64, kind="video", duration=30.0,
            probe={"streams": [{"codec_type": "video", "width": 1080, "height": 1920}]},
            state="ready",
        )  # fmt: skip
        db.session.add(final)
        db.session.flush()
        db.session.add(
            VideoClip(
                company_id=company_id,
                cut_id=cut.id,
                number=number,
                first="w1",
                last="w9",
                title=f"Light tip {number}",
                hook=f"Hook {number}",
                seconds=30.0,
                state="final",
                final_file_id=final.id,
                data_origin="generated",
            )  # fmt: skip
        )
        files.append(final)
    db.session.commit()
    return files


def test_attach_puts_each_clip_on_its_post_in_day_order_and_says_when_one_is_missing(planned):
    _accept(planned)
    dispatch(planned, skip=SHORTS)
    (order,) = _internal(planned.company_id)
    (made,) = _final_clips(planned.company_id, order.id, 1)
    assert cutting.latest_cut(planned.company_id, order.id) is not None

    result = clips.attach_clips(planned.company_id, uuid.uuid4(), {"plan_id": str(planned.plan.id)})
    db.session.commit()
    assert (result["attached"], result["missing"]) == (1, 1)
    first, second = sorted(
        (each for each in _posts(planned.plan) if each.new_clip), key=lambda each: each.day
    )
    assert (first.state, first.clip_file_id) == ("planned", made.id)
    assert first.attributes["clip"]["title"] == "Light tip 1"
    assert second.state == "waiting_for_clip"
    assert second.attributes["note"] == "The video team made fewer clips than asked."
    events = db.session.scalars(
        select(Event).where(Event.company_id == planned.company_id, Event.type == clips.CLIP_READY)
    ).all()
    assert [each.payload["post_id"] for each in events] == [str(first.id)]

    # A second final clip later: the waiting post gets it, the first keeps its own
    cut = cutting.latest_cut(planned.company_id, order.id)
    extra = MediaFile(
        company_id=planned.company_id, owner_type="order", owner_id=order.id, name="clip2.mp4",
        role="other", size=10, sha256="0" * 64, kind="video", duration=30.0, probe={},
        state="ready",
    )  # fmt: skip
    db.session.add(extra)
    db.session.flush()
    db.session.add(
        VideoClip(
            company_id=planned.company_id,
            cut_id=cut.id,
            number=2,
            first="w1",
            last="w9",
            title="Light tip 2",
            hook="",
            seconds=20.0,
            state="final",
            final_file_id=extra.id,
            data_origin="generated",
        )  # fmt: skip
    )
    db.session.commit()
    clips.attach_clips(planned.company_id, uuid.uuid4(), {"plan_id": str(planned.plan.id)})
    db.session.commit()
    first, second = (db.session.get(SocialPost, each.id) for each in (first, second))
    assert first.clip_file_id == made.id and second.clip_file_id == extra.id
    assert second.state == "planned" and "note" not in second.attributes


def test_the_workflow_file_and_the_team(planned):
    doc = _doc("social_clips")
    (start,) = doc.starts_when
    assert (start.event_type, start.filter, start.about_from) == (
        plans.ACCEPTED, {"clips": True}, "plan_id",
    )  # fmt: skip
    assert [each.key for each in doc.steps] == ["order", "attach"]
    assert doc.steps[0].subject == clips.MAKER and doc.steps[0].workflow == "video_shorts"
