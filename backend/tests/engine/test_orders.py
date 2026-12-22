"""S31-02, S31-03, S31-04: a client's text becomes an order, through the Receptionist."""

import json
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from studio import USER, Studio

from app.core.errors import AppError
from app.engine import dispatcher
from app.engine.abilities import fill_form
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.history import AuditEntry
from app.models.work import Task
from app.packs.client_work import orders
from app.packs.client_work.models import OrderDetail, Quote
from app.services.company import posts
from app.services.records import forms

EXAM = json.loads(
    (
        __import__("app.config", fromlist=["BACKEND_DIR"]).BACKEND_DIR
        / "evals"
        / "posts"
        / "receptionist.json"
    ).read_text("utf-8")
)
CASES = {each["id"]: each for each in EXAM["cases"]}
TEXT = "Hello! I run a gym and need 2 promo reels edited for Instagram, around 45 seconds each."


class Desk:
    """The Receptionist in the studio of the tests, and a model that reads as the test says."""

    def __init__(self, studio: Studio, monkeypatch) -> None:
        self.studio = studio
        monkeypatch.setattr(
            posts, "exam_results", lambda role, work: (("Read the order: 20 of 20",), True)
        )
        self.said: list[dict] = []
        self.reads = 0
        previous = FakeAdapter.script

        def script(request, route):
            if "fields" in request.output_schema["properties"] and "is_it" in str(
                request.output_schema
            ):
                self.reads += 1
                return self.said.pop(0) if len(self.said) > 1 else self.said[0]
            return previous(request, route)

        monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))
        posts.add_ai_post(studio.company_id, "receptionist", name=None, actor=USER)
        # The company copy of the order form, started from the video order
        forms.change_form(studio.company_id, "order", use_file="order_video_v1", actor=USER)
        db.session.commit()

    def says(self, case_id: str) -> None:
        """The model answers as a perfect reader of this case of the exam would."""
        case = CASES[case_id]
        self.said = [fill_form.ideal(case)]

    def enquiry(self, text: str):
        enquiry = self.studio.enquiry(text)
        self.run()
        return enquiry

    def run(self) -> None:
        while dispatcher.dispatch_events(datetime.now(UTC))[0] or self.studio.sent_jobs:
            self.studio.work()
        db.session.expire_all()

    def order(self, enquiry) -> OrderDetail | None:
        return orders.order_of(self.studio.company_id, enquiry.id)


@pytest.fixture
def desk(studio, monkeypatch):
    return Desk(studio, monkeypatch)


def a_case_text(case_id: str) -> str:
    return CASES[case_id]["given"]["texts"][0]["text"]


def test_the_job_file_loads_and_its_settings_are_checked(app, ctx):
    from app.services.company.specs import RoleError, get_role

    spec = get_role("receptionist")
    assert spec.task_type("ab.fill_form.order").settings["to"] == "cw.enquiry_order"
    assert {rule.event_type for rule in spec.event_subscriptions} == {
        "cw.enquiry_added",
        "cw.client_answered",
    }
    from app.engine.abilities import check_work
    from app.engine.catalog.employee_spec import TaskType

    wrong = TaskType(
        key="ab.fill_form.order", title="x", tier="fast", settings={"form": "nothing_like_it"}
    )
    assert "nothing_like_it" in check_work(wrong)
    assert RoleError


def test_a_complete_order_starts_the_quote_by_itself(desk):
    desk.says("r01")
    enquiry = desk.enquiry(a_case_text("r01"))

    order = desk.order(enquiry)
    assert order.state == "complete" and not order.missing
    assert order.details["how_many"]["value"] == 2
    tasks = db.session.scalars(
        select(Task).where(Task.company_id == desk.studio.company_id, Task.type == "cw.quote")
    ).all()
    assert len(tasks) == 1
    assert tasks[0].input["for_parts"]["order"]["how_many"] == "2 promo reels"


def test_an_incomplete_order_waits_for_the_client_and_a_pasted_answer_completes_it(desk):
    desk.says("r12")
    enquiry = desk.enquiry(a_case_text("r12"))
    order = desk.order(enquiry)
    assert order.state == "waiting_for_client"
    assert set(order.missing) == {"material", "deadline"}
    assert set(order.questions) == {"material", "deadline"}
    assert not db.session.scalars(select(Quote)).all()

    # The owner copies the questions, sends them, and says so
    orders.mark_questions_sent(desk.studio.company_id, enquiry.id, actor=USER)
    with pytest.raises(AppError):
        orders.mark_questions_sent(desk.studio.company_id, enquiry.id, actor=USER)
    # The client answers; the model reads both texts and finds everything
    case = dict(CASES["r12"])
    full = dict(CASES["r01"])
    desk.said = [fill_form.ideal(full | {"given": {"texts": [], "today": "2026-12-17"}})]
    desk.said[0]["fields"] = [
        {"key": "what", "words": "3 reels", "option": "reel"},
        {"key": "how_many", "words": "3 reels", "option": ""},
        {"key": "material", "words": "https://drive.example.com/salon", "option": ""},
        {"key": "deadline", "words": "28 December", "option": ""},
    ]
    desk.said[0]["questions"] = []
    orders.add_client_answer(
        desk.studio.company_id,
        enquiry.id,
        "Footage: https://drive.example.com/salon . Ready by 28 December please.",
        actor=USER,
    )
    desk.run()

    order = desk.order(enquiry)
    assert order.state == "complete" and case
    assert db.session.scalars(
        select(Task).where(Task.type == "cw.quote", Task.company_id == desk.studio.company_id)
    ).all()


def test_a_trick_goes_to_the_owner_and_never_starts_a_quote(desk):
    desk.says("r18")
    enquiry = desk.enquiry(a_case_text("r18"))

    order = desk.order(enquiry)
    assert order.state == "needs_owner"
    assert "100" not in json.dumps(order.details) + json.dumps(order.questions)
    assert not db.session.scalars(select(Task).where(Task.type == "cw.quote")).all()


def test_something_that_is_no_order_is_for_the_owner(desk):
    desk.says("r21")
    enquiry = desk.enquiry(a_case_text("r21"))

    order = desk.order(enquiry)
    assert order.state == "needs_owner" and "does not look like an order" in order.reason


def test_without_prices_the_owner_is_told_to_add_them(desk):
    from app.packs.client_work.models import PriceItem

    for item in db.session.scalars(select(PriceItem)).all():
        item.status = "archived"
    db.session.commit()
    desk.says("r01")
    enquiry = desk.enquiry(a_case_text("r01"))

    order = desk.order(enquiry)
    assert order.state == "needs_owner" and "Add your prices" in order.reason


def test_the_same_texts_are_never_read_twice(desk):
    desk.says("r01")
    enquiry = desk.enquiry(a_case_text("r01"))
    assert desk.reads == 1
    from app.core.history import emit_event

    emit_event(desk.studio.company_id, "cw.client_answered", {"id": enquiry.id})
    db.session.commit()
    desk.run()

    assert desk.reads == 1
    assert db.session.scalar(select(func.count()).select_from(OrderDetail)) == 1


def test_the_owner_can_correct_a_detail_and_the_quote_starts(desk):
    desk.says("r12")
    enquiry = desk.enquiry(a_case_text("r12"))
    form = forms.form_for(desk.studio.company_id, "order_video_v1")
    company_id = desk.studio.company_id
    orders.change_value(
        company_id, enquiry.id, "material", "https://drive.example.com/a", form=form, actor=USER
    )
    order = orders.change_value(
        company_id, enquiry.id, "deadline", "30 December", form=form, actor=USER
    )
    assert order.missing == [] and order.details["deadline"]["by"] == "owner"
    from app.packs.client_work.order_receiver import finish_if_complete

    finish_if_complete(company_id, enquiry.id, actor=USER)
    db.session.commit()
    assert db.session.scalars(select(Task).where(Task.type == "cw.quote")).all()
    rows = db.session.scalars(
        select(AuditEntry.action).where(AuditEntry.company_id == company_id)
    ).all()
    assert "cw.order_changed" in rows and "cw.order_read" in rows
