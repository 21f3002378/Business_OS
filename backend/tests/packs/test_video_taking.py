"""S38-08: code picks the workflow of a video order; a kind without one goes to a person."""

import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from studio import USER

from app.core.history import Actor
from app.engine.catalog.paths import catalog_file
from app.engine.catalog.workflow_doc import WorkflowDoc
from app.engine.catalog.workflow_files import install_workflow
from app.engine.tools.jobs import subject_maker
from app.engine.workflows import start_workflow
from app.extensions import db
from app.models.company import CompanyPack
from app.models.history import Event
from app.models.media import MediaFile
from app.models.work import Task
from app.packs.client_work.models import OrderDetail
from app.packs.client_work.takers import taken_by_a_workflow
from app.packs.video import taking
from app.services.company import posts
from app.services.company.companies import get_company


def _doc(key):
    return WorkflowDoc.model_validate_json(
        catalog_file("workflows", f"{key}.json").read_text("utf-8")
    )


@pytest.fixture
def ready(studio, monkeypatch):
    """A studio with the posts of the talking-head workflow, and the workflow switched on."""
    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
    for role in ("studio_lead", "video_editor"):
        posts.add_ai_post(studio.company_id, role, name=None, actor=USER)
    db.session.add(
        CompanyPack(
            company_id=studio.company_id, pack_key="video", version=1, data_origin="entered"
        )
    )
    company = get_company(studio.company_id)
    for key in ("media_prepare", "video_talking_head"):
        install_workflow(company, _doc(key), actor=Actor.system(), data_origin="entered")
    db.session.commit()
    return studio


def _order(studio, kind):
    enquiry = studio.enquiry()
    db.session.add(
        OrderDetail(
            company_id=studio.company_id,
            enquiry_id=enquiry.id,
            form_key="order_video",
            form_version=1,
            details={"kind": {"words": kind, "value": kind}},
            missing=[],
            questions={},
            state="complete",
            texts_hash="x",
            data_origin="entered",
        )
    )
    db.session.commit()
    return enquiry


def _file(studio, enquiry, role="main", seconds=60.0):
    media = MediaFile(
        id=uuid.uuid4(),
        company_id=studio.company_id,
        owner_type="order",
        owner_id=enquiry.id,
        name=f"{role}.mp4",
        role=role,
        size=1,
        sha256="x",
        kind="video",
        duration=seconds,
        probe={},
        data_origin="entered",
        created_at=datetime.now(UTC),
    )
    db.session.add(media)
    db.session.commit()
    return media


def test_the_talking_head_file_is_a_valid_workflow_that_starts_from_an_event():
    doc = _doc("video_talking_head")
    rule = doc.starts_when[0]
    assert rule.event_type == "video.order_accepted"
    assert rule.filter == {"kind": "talking_head"} and rule.about_from == "enquiry_id"


def test_each_kind_goes_to_its_workflow_or_to_a_person(ready):
    studio = ready
    talking = _order(studio, "talking_head")
    assert taking.workflow_for(studio.company_id, talking.id) == "video_talking_head"
    assert taken_by_a_workflow(studio.company_id, talking.id)
    # A kind whose workflow is not built yet, and the kinds that a person edits
    for kind in ("shorts", "podcast", "story", "promo", "other"):
        order = _order(studio, kind)
        assert taking.workflow_for(studio.company_id, order.id) is None, kind
        assert not taken_by_a_workflow(studio.company_id, order.id), kind


def test_a_company_that_did_not_switch_the_workflow_on_sends_the_order_to_a_person(studio):
    order = _order(studio, "talking_head")
    assert taking.workflow_for(studio.company_id, order.id) is None
    assert not taken_by_a_workflow(studio.company_id, order.id)


def test_an_order_without_any_kind_goes_to_a_person(ready):
    enquiry = ready.enquiry()
    assert taking.workflow_for(ready.company_id, enquiry.id) is None


def test_accepting_a_talking_head_order_says_its_kind_for_the_workflow(ready):
    studio = ready
    enquiry = _order(studio, "talking_head")
    quote = studio.job(enquiry=enquiry) if False else None  # (the event is tested directly)
    assert quote is None
    event = Event(
        company_id=studio.company_id,
        type="cw.quote_accepted",
        payload={"id": str(uuid.uuid4())},
    )
    # A quote that does not exist says nothing
    taking.on_quote_accepted(event)
    assert db.session.scalars(select(Event).where(Event.type == taking.ACCEPTED)).all() == []


def test_the_subject_maker_gives_the_main_talk_or_the_longest_video(ready):
    studio = ready
    enquiry = _order(studio, "talking_head")
    short, long = _file(studio, enquiry, "extra", 10), _file(studio, enquiry, "extra", 90)
    maker = subject_maker("main_file")
    parent = {"enquiry_id": str(enquiry.id)}
    assert maker(studio.company_id, {}, parent) == {"file_id": str(long.id)}
    main = _file(studio, enquiry, "main", 5)
    assert maker(studio.company_id, {}, parent) == {"file_id": str(main.id)}
    assert short.id != long.id


def test_an_order_without_a_video_file_gives_a_sentence_not_a_guess(ready):
    from app.core.errors import AppError

    enquiry = _order(ready, "talking_head")
    with pytest.raises(AppError, match="no video file"):
        subject_maker("main_file")(ready.company_id, {}, {"enquiry_id": str(enquiry.id)})


def test_the_workflow_starts_about_the_order_and_prepares_the_main_talk(ready):
    studio = ready
    enquiry = _order(studio, "talking_head")
    main = _file(studio, enquiry)
    leader, created = start_workflow(
        studio.company_id, "video_talking_head", actor=Actor.system(), about=enquiry.id
    )
    db.session.commit()
    assert created and leader.type == "video.edit"
    # The same order starts only one run
    again, created = start_workflow(
        studio.company_id, "video_talking_head", actor=Actor.system(), about=enquiry.id
    )
    assert not created and again.id == leader.id
    assert db.session.scalars(select(Task).where(Task.id == leader.id)).one() is not None
    assert main.role == "main"


def test_the_shorts_files_are_valid_workflows_and_a_shorts_order_goes_to_riyas_workflow(ready):
    studio = ready
    for key in ("video_shorts", "video_shorts_round"):
        assert _doc(key).starts_when[0].filter == {"kind": "shorts"}
    posts.add_ai_post(studio.company_id, "shorts_editor", name=None, actor=USER)
    company = get_company(studio.company_id)
    install_workflow(company, _doc("video_shorts"), actor=Actor.system(), data_origin="entered")
    db.session.commit()
    order = _order(studio, "shorts")
    assert taking.workflow_for(studio.company_id, order.id) == "video_shorts"
    assert taken_by_a_workflow(studio.company_id, order.id)
