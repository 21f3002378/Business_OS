"""S32-03, S32-04: an accepted quote gives a brief and planned steps; the editor sees only the
work, ticks and hands in a link; the hand-in is checked; the morning list names late pieces."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from studio import USER, Studio

from app.engine import dispatcher
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.org import Department, Member
from app.packs.client_work import job_view, pieces
from app.packs.client_work.models import JobBrief, JobPiece, OrderDetail
from app.services.company import people, people_work, posts

TEXT = (
    "What: promo reel\nHow many: 2 promo reels\n"
    "Material: https://drive.example.com/gym-footage\nDeadline: 15 January"
)
DETAILS = {
    "what": {"words": "promo reels", "value": "promo", "by": "ai"},
    "how_many": {"words": "2 promo reels", "value": 2, "by": "ai"},
    "material": {"words": "https://drive.example.com/gym-footage", "value": "x", "by": "ai"},
    "captions": {"words": "Captions chahiye", "value": True, "by": "ai"},
    "deadline": {"words": "15 January", "value": "2027-01-15", "by": "ai"},
    "budget": {"words": "around 20000 rupees", "value": "x", "by": "ai"},
}
ALWAYS = ["check_files", "log_footage", "choose_parts", "first_cut", "export", "check_brief"]


class Lead:
    def __init__(self, studio: Studio, monkeypatch) -> None:
        self.studio = studio
        self.asked: list[dict] = []
        self.note_says = {}
        monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
        previous = FakeAdapter.script

        def script(request, route):
            props = request.output_schema["properties"]
            self.asked.append(props)
            if set(props) == {"text"}:
                return {"text": TEXT}
            if set(props) == {"steps"}:
                steps = [{"key": key, "words": ""} for key in ALWAYS]
                steps.insert(5, {"key": "captions", "words": "Captions chahiye"})
                return {"steps": steps}
            if set(props) == {"items"}:
                return {"items": self.note_says["items"]}
            if set(props) == {"lines", "messages"}:
                return self.note_says["chase"]
            return previous(request, route)

        monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))
        posts.add_ai_post(studio.company_id, "studio_lead", name=None, actor=USER)
        db.session.commit()

    def run(self) -> None:
        while dispatcher.dispatch_events(datetime.now(UTC))[0] or self.studio.sent_jobs:
            self.studio.work()
        db.session.expire_all()


@pytest.fixture
def lead(studio, monkeypatch):
    return Lead(studio, monkeypatch)


def editor(studio):
    dep = db.session.scalar(select(Department.id).where(Department.company_id == studio.company_id))
    head = db.session.scalars(
        select(Member).where(Member.company_id == studio.company_id, Member.reports_to_id.is_(None))
    ).first()
    return people.add_person(
        studio.company_id,
        name="Ravi",
        title="Editor",
        department_id=dep,
        reports_to_id=head.id,
        skills=["editor"],
        actor=USER,
    )


def owner_id(studio) -> int:
    from app.models.company import Membership

    return db.session.scalar(
        select(Membership.user_id).where(
            Membership.company_id == studio.company_id, Membership.role == "owner"
        )
    )


def an_accepted_job(lead, form_key="order_video_v1"):
    studio = lead.studio
    enquiry = studio.enquiry()
    db.session.add(
        OrderDetail(
            company_id=studio.company_id,
            enquiry_id=enquiry.id,
            form_key=form_key,
            form_version=1,
            details=DETAILS,
            missing=[],
            questions={},
            state="complete",
            texts_hash="x",
            data_origin="entered",
        )
    )
    db.session.commit()
    quote = studio.quote(enquiry)
    studio.says(quote)
    lead.run()
    return quote


def test_an_accepted_quote_gives_a_brief_and_planned_steps_with_dates(lead):
    editor(lead.studio)
    quote = an_accepted_job(lead)
    brief = db.session.scalars(select(JobBrief).where(JobBrief.quote_id == quote.id)).one()
    assert "promo reel" in brief.text and "20000" not in brief.text
    assert "Captions: Captions chahiye" in brief.must_haves
    steps = pieces.pieces_of(lead.studio.company_id, quote.id)
    assert [each.source for each in steps][:2] == ["step:check_files", "step:log_footage"]
    assert "step:captions" in {each.source for each in steps}
    assert all(each.status == "planned" and each.starts_on and each.due_on for each in steps)
    assert all(each.person_id is not None for each in steps)


def test_an_order_read_with_the_company_form_gets_the_steps_of_its_file(lead):
    """A real order keeps the key of the company's own copy ("order"); the steps are those of
    the file the copy was made from (S34-03)."""
    from app.models.company import Company
    from app.services.records import forms

    company = db.session.get_one(Company, lead.studio.company_id)
    forms.ensure_order_form(company, actor=USER, data_origin="entered", file_key="order_video_v1")
    db.session.commit()
    editor(lead.studio)
    quote = an_accepted_job(lead, form_key="order")
    steps = pieces.pieces_of(lead.studio.company_id, quote.id)
    assert [each.source for each in steps][:2] == ["step:check_files", "step:log_footage"]
    assert all(each.person_id is not None for each in steps)


def test_the_budget_never_reaches_the_model(lead):
    an_accepted_job(lead)
    # The brief and the steps were asked, and nothing asked holds the amount
    assert lead.asked and not any("budget" in str(each) for each in lead.asked)


def test_an_accepted_quote_told_twice_gives_one_brief_and_one_plan(lead):
    quote = an_accepted_job(lead)
    from app.core.history import emit_event

    emit_event(lead.studio.company_id, "cw.quote_accepted", {"id": quote.id})
    lead.run()
    assert len(db.session.scalars(select(JobBrief)).all()) == 1
    steps = pieces.pieces_of(lead.studio.company_id, quote.id)
    assert len({each.id for each in steps}) == len(steps)


def test_the_editor_gets_work_ticks_and_hands_in_a_link_that_is_checked(lead, app):
    editor(lead.studio)
    quote = an_accepted_job(lead)
    owner = owner_id(lead.studio)
    pieces.give(lead.studio.company_id, quote.id, user_id=owner)
    db.session.commit()
    piece = pieces.pieces_of(lead.studio.company_id, quote.id)[0]
    view = job_view.view_of(lead.studio.company_id, piece.task_id)
    assert view["brief"] and view["checklist"]
    assert "budget" not in str(view).lower() and "20000" not in str(view)

    lead.note_says["items"] = [
        {"key": "length_as_asked", "state": "done", "words": "Both reels are 45 seconds"},
    ]
    people_work.take_step(lead.studio.company_id, piece.task_id, "start", user_id=owner)
    people_work.take_step(
        lead.studio.company_id,
        piece.task_id,
        "hand_in",
        user_id=owner,
        note="Both reels are 45 seconds.",
        link="https://drive.example.com/out",
    )
    lead.run()
    checked = db.session.get(JobPiece, piece.id, populate_existing=True).check
    states = {each["key"]: each["state"] for each in checked["items"]}
    assert states["link_given"] == "done" and states["length_as_asked"] == "done"
    assert states["formats"] == "cannot_tell" and checked["all_done"] is False


def test_a_hand_in_needs_a_web_link_when_a_link_is_given(lead):
    from app.core.errors import ValidationFailedError

    editor(lead.studio)
    quote = an_accepted_job(lead)
    owner = owner_id(lead.studio)
    pieces.give(lead.studio.company_id, quote.id, user_id=owner)
    db.session.commit()
    piece = pieces.pieces_of(lead.studio.company_id, quote.id)[0]
    people_work.take_step(lead.studio.company_id, piece.task_id, "start", user_id=owner)
    with pytest.raises(ValidationFailedError):
        people_work.take_step(
            lead.studio.company_id, piece.task_id, "hand_in", user_id=owner, link="not a link"
        )


def test_ticks_are_kept_for_the_points_of_the_list_only(lead):
    from app.core.errors import ValidationFailedError

    editor(lead.studio)
    quote = an_accepted_job(lead)
    owner = owner_id(lead.studio)
    pieces.give(lead.studio.company_id, quote.id, user_id=owner)
    db.session.commit()
    piece = pieces.pieces_of(lead.studio.company_id, quote.id)[0]
    job_view.set_ticks(lead.studio.company_id, piece.task_id, {"formats": True}, user_id=owner)
    assert db.session.get(JobPiece, piece.id, populate_existing=True).ticks == {"formats": True}
    with pytest.raises(ValidationFailedError):
        job_view.set_ticks(lead.studio.company_id, piece.task_id, {"nothing": True}, user_id=owner)


def test_the_morning_list_names_only_late_pieces(lead):
    editor(lead.studio)
    quote = an_accepted_job(lead)
    owner = owner_id(lead.studio)
    pieces.give(lead.studio.company_id, quote.id, user_id=owner)
    db.session.commit()
    first = pieces.pieces_of(lead.studio.company_id, quote.id)[0]
    first.due_on = lead.studio.day - timedelta(days=3)
    db.session.commit()
    lead.studio.days_later(0)
    from app.packs.client_work import studio_receivers as rec

    class Context:
        company_id = lead.studio.company_id

    found = rec._late_facts(Context, None)["late"]
    assert [each["id"] for each in found] == [str(first.id)] or str(first.id) in [
        each["id"] for each in found
    ]
    assert all(each["days_late"] >= 1 for each in found)


def test_the_ticks_route_keeps_them_for_the_person_and_knows_no_other_work(lead, app):
    from talking import Browser

    editor(lead.studio)
    quote = an_accepted_job(lead)
    owner = owner_id(lead.studio)
    pieces.give(lead.studio.company_id, quote.id, user_id=owner)
    db.session.commit()
    piece = pieces.pieces_of(lead.studio.company_id, quote.id)[0]
    base = f"/api/v1/companies/{lead.studio.company_id}/person-work"
    web = Browser(app)
    done = web.put(f"{base}/{piece.task_id}/ticks", {"ticks": {"formats": True}})
    assert done.status_code == 200
    assert done.json["job"]["checklist"][1]["ticked"] is True
    assert web.put(f"{base}/{piece.task_id}/ticks", {"ticks": {"nothing": True}}).status_code == 422
