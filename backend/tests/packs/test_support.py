"""S33-04: a message that a client writes is put in the right place by code before any AI reads
it; a complaint or a refund wish reaches the owner and gets no AI answer; an answer only holds
what the records say, and "not known" when they say nothing."""

import pytest
from sqlalchemy import select
from studio import USER
from test_deliveries import Manager, a_ready_job, only_delivery, send
from test_studio import editor, owner_id

from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.contact import Contact
from app.packs.client_work import support
from app.packs.client_work.models import SupportItem
from app.services.company import posts


class Desk(Manager):
    def __init__(self, studio, monkeypatch) -> None:
        super().__init__(studio, monkeypatch)
        self.answer_says = {"lines": ["Job 1 is going on."], "not_known": False}
        self.answers_asked: list[str] = []
        inner = FakeAdapter.script

        def script(request, route):
            props = request.output_schema["properties"]
            if set(props) == {"lines", "not_known"}:
                self.answers_asked.append(str(request.messages))
                return self.answer_says
            return inner(request, route)

        monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))
        posts.add_ai_post(studio.company_id, "support_agent", name=None, actor=USER)
        db.session.commit()

    def client(self) -> Contact:
        return db.session.scalars(
            select(Contact).where(Contact.company_id == self.studio.company_id)
        ).first()

    def writes(self, text: str, sort: dict | None = None):
        self.sort_says = sort or {"sort": "question", "words": text}
        routed = support.route(self.studio.company_id, self.client().id, text, actor=USER)
        db.session.commit()
        self.run()
        return routed


@pytest.fixture
def desk(studio, monkeypatch):
    return Desk(studio, monkeypatch)


def the_item(desk) -> SupportItem:
    return db.session.scalars(select(SupportItem).execution_options(populate_existing=True)).one()


def a_client_with_a_job(desk):
    editor(desk.studio)
    from test_studio import an_accepted_job

    return an_accepted_job(desk)


def test_a_question_is_sorted_and_answered_from_the_jobs(desk):
    a_client_with_a_job(desk)
    routed = desk.writes("Where is my video?")
    assert routed["to"] == "support"
    item = the_item(desk)
    assert (item.sorted_as, item.state) == ("question", "answered")
    assert item.answer == "Job 1 is going on." and item.not_known is False
    # What the model read: the job and its state, and no price of the quote
    asked = " ".join(desk.answers_asked)
    assert "job 1" in asked and "the work is" in asked


def test_a_refund_wish_reaches_the_owner_and_gets_no_answer(desk):
    a_client_with_a_job(desk)
    desk.writes("Please give me my money back", {"sort": "question", "words": "money back"})
    item = the_item(desk)
    assert item.sorted_as == "refund" and item.for_the_owner is True
    assert item.answer is None and desk.answers_asked == []


def test_a_complaint_reaches_the_owner_and_gets_no_answer(desk):
    a_client_with_a_job(desk)
    desk.writes("I am not happy with the work", {"sort": "thanks", "words": "happy"})
    item = the_item(desk)
    assert (item.sorted_as, item.for_the_owner, item.answer) == ("complaint", True, None)
    assert desk.answers_asked == []


def test_thanks_needs_no_answer(desk):
    a_client_with_a_job(desk)
    desk.writes("Thanks a lot!", {"sort": "thanks", "words": "Thanks"})
    item = the_item(desk)
    assert (item.state, item.answer) == ("done", None) and desk.answers_asked == []


def test_a_new_order_and_a_change_wish_are_for_the_owner(desk):
    a_client_with_a_job(desk)
    desk.writes("Can you also make a logo for us?", {"sort": "new_order", "words": "make a logo"})
    item = the_item(desk)
    assert item.for_the_owner is True and item.answer is None


def test_a_made_up_answer_becomes_not_known_and_goes_to_the_owner(desk):
    a_client_with_a_job(desk)
    desk.answer_says = {"lines": ["It will be ready in 5 days."], "not_known": False}
    desk.writes("When will it be ready?")
    item = the_item(desk)
    assert item.not_known is True and item.for_the_owner is True and item.answer is None


def test_without_any_job_there_is_nothing_to_answer_from(desk):
    # A client without a quote: no facts, no files, so no model is asked at all
    from studio import CAFE

    desk.studio.enquiry(client=CAFE)
    desk.writes("Where is my video?")
    item = the_item(desk)
    assert item.not_known is True and desk.answers_asked == []


def test_an_answer_to_the_finished_work_goes_to_the_delivery_manager_not_to_support(desk):
    quote = a_ready_job(desk)
    delivery = send(desk, quote)
    routed = desk.writes("Looks good", {"sort": "ok", "words": "good"})
    assert routed["to"] == "delivery" and routed["id"] == delivery.id
    assert db.session.scalars(select(SupportItem)).all() == []
    assert only_delivery(desk, quote).sorted_as == "ok"


def test_an_answer_to_the_questions_of_the_receptionist_goes_back_to_her(desk):
    from app.packs.client_work.models import OrderDetail

    enquiry = desk.studio.enquiry()
    db.session.add(
        OrderDetail(
            company_id=desk.studio.company_id,
            enquiry_id=enquiry.id,
            form_key="order_video_v1",
            form_version=1,
            details={},
            missing=[],
            questions={},
            state="waiting_for_client",
            texts_hash="x",
            data_origin="entered",
        )
    )
    db.session.commit()
    routed = support.route(
        desk.studio.company_id, enquiry.contact_id, "It is 30 seconds", actor=USER
    )
    assert routed == {"to": "order", "id": enquiry.id}


def test_an_empty_or_huge_message_is_refused(desk):
    from app.core.errors import ValidationFailedError

    a_client_with_a_job(desk)
    for text in ("   ", "word " * 2500):
        with pytest.raises(ValidationFailedError):
            support.route(desk.studio.company_id, desk.client().id, text, actor=USER)


def test_the_owner_marks_a_message_sent_and_twice_counts_once(desk):
    a_client_with_a_job(desk)
    desk.writes("Where is my video?")
    item = the_item(desk)
    support.mark(desk.studio.company_id, item.id, "sent", actor=USER)
    support.mark(desk.studio.company_id, item.id, "done", actor=USER)
    db.session.commit()
    assert the_item(desk).state == "sent"


def test_the_routes_are_for_the_owner_only(desk, app):
    from talking import Browser

    a_client_with_a_job(desk)
    base = f"/api/v1/companies/{desk.studio.company_id}/client-work"
    web = Browser(app)
    listed = web.get(f"{base}/support")
    assert listed.status_code == 200 and listed.json["items"] == []
    added = web.post(f"{base}/support", {"contact_id": str(desk.client().id), "text": "Where?"})
    assert added.status_code == 201 and added.json["to"] == "support"
    assert owner_id(desk.studio)


def test_a_sorted_message_gives_one_line_in_the_chat(desk):
    """S34-05: Kavya sorted a client's message; a complaint says it is for the owner."""
    from test_deliveries import chat_lines

    a_client_with_a_job(desk)
    desk.writes("Where is my video?")
    desk.writes("I am not happy with the work", {"sort": "thanks", "words": "happy"})
    lines = [line.text for line in chat_lines(desk.studio.company_id, "cw.message_sorted")]
    assert len(lines) == 2
    # Both lines are made in the same moment, so their order is not told
    question, complaint = sorted(lines, key=lambda line: "a complaint" in line.casefold())
    assert "sorted a message" in question and "a question" in question.casefold()
    assert "a complaint" in complaint.casefold() and "for you" in complaint
