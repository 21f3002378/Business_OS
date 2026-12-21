"""S33-02, S33-03: the finished work goes to the client as a message for the owner to send; the
client's answer is sorted; the owner writes down yes or gives a round of changes; nobody
answering is noticed. Nothing is sent and nothing is approved by a sentence."""

import pytest
from sqlalchemy import select
from studio import USER
from test_studio import Lead, an_accepted_job, editor, owner_id

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.history import AuditEntry as AuditLog
from app.packs.client_work import deliveries, jobs, pieces
from app.packs.client_work.models import Delivery, JobPart
from app.services.company import people_work, posts

DELIVERY_TEXT = (
    "Hello! Your work is ready: 1.00 Logo, 7.00 Website page, 3.00 Social media "
    "(the first cut). Please look at the link."
)


class Manager(Lead):
    """The studio lead and the delivery manager, and a model that says what the test wants."""

    def __init__(self, studio, monkeypatch) -> None:
        super().__init__(studio, monkeypatch)
        self.note_says = {"items": [], "chase": {"lines": [], "messages": []}}
        self.sort_says = {"sort": "ok", "words": "great"}
        self.chase_says = None
        inner = FakeAdapter.script

        def script(request, route):
            props = request.output_schema["properties"]
            asked = str(request.messages)
            if set(props) == {"text"} and "round_label" in asked:
                return {"text": DELIVERY_TEXT}
            if set(props) == {"sort", "words"}:
                return self.sort_says
            return inner(request, route)

        monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))
        posts.add_ai_post(studio.company_id, "delivery_manager", name=None, actor=USER)
        db.session.commit()


@pytest.fixture
def manager(studio, monkeypatch):
    return Manager(studio, monkeypatch)


def finish_all(manager, quote) -> None:
    """Every piece of the job is started, handed in and accepted by the owner."""
    company_id, owner = manager.studio.company_id, owner_id(manager.studio)
    for piece in pieces.pieces_of(company_id, quote.id):
        for step in ("start", "hand_in", "accept"):
            extra = (
                {"note": "Done.", "link": "https://drive.example.com/out"}
                if step == "hand_in"
                else {}
            )
            people_work.take_step(company_id, piece.task_id, step, user_id=owner, **extra)
    db.session.commit()
    manager.run()


def a_ready_job(manager):
    editor(manager.studio)
    quote = an_accepted_job(manager)
    pieces.give(manager.studio.company_id, quote.id, user_id=owner_id(manager.studio))
    db.session.commit()
    finish_all(manager, quote)
    return quote


def only_delivery(manager, quote) -> Delivery:
    return db.session.scalars(
        select(Delivery)
        .where(Delivery.quote_id == quote.id)
        .execution_options(populate_existing=True)
    ).one()


def test_the_last_accepted_piece_gives_a_message_for_the_owner_to_send(manager):
    quote = a_ready_job(manager)
    delivery = only_delivery(manager, quote)
    assert (delivery.round, delivery.state) == (1, "drafted")
    assert delivery.text == DELIVERY_TEXT and delivery.link == "https://drive.example.com/out"
    assert delivery.sent_on is None and delivery.plain is False


def test_a_text_with_a_promise_is_replaced_by_a_plain_one(manager, monkeypatch):
    monkeypatch.setitem(
        globals(),
        "DELIVERY_TEXT",
        "Your work is ready: 1.00 Logo (the first cut). We guarantee a full refund.",
    )
    quote = a_ready_job(manager)
    delivery = only_delivery(manager, quote)
    assert delivery.plain is True and "refund" not in delivery.text


def test_a_job_that_is_not_finished_gives_no_message(manager):
    editor(manager.studio)
    quote = an_accepted_job(manager)
    company_id, owner = manager.studio.company_id, owner_id(manager.studio)
    pieces.give(company_id, quote.id, user_id=owner)
    first = pieces.pieces_of(company_id, quote.id)[0]
    for step in ("start", "hand_in", "accept"):
        people_work.take_step(company_id, first.task_id, step, user_id=owner, note="x")
    db.session.commit()
    manager.run()
    assert db.session.scalars(select(Delivery)).all() == []


def test_told_twice_it_is_one_message(manager):
    quote = a_ready_job(manager)
    deliveries.job_ready(manager.studio.company_id, quote.id, actor=Actor.system())
    manager.run()
    assert len(db.session.scalars(select(Delivery)).all()) == 1


def test_the_owner_can_say_the_work_is_finished(manager):
    editor(manager.studio)
    quote = an_accepted_job(manager)
    assert deliveries.job_ready(manager.studio.company_id, quote.id, actor=USER, force=True)
    manager.run()
    assert only_delivery(manager, quote).state == "drafted"
    with pytest.raises(AppError):
        deliveries.job_ready(manager.studio.company_id, quote.id, actor=USER, force=True)


def test_sent_is_what_the_owner_says_and_it_is_kept_once(manager):
    quote = a_ready_job(manager)
    delivery = only_delivery(manager, quote)
    deliveries.mark_sent(manager.studio.company_id, delivery.id, actor=USER, text="Hi, ready!")
    deliveries.mark_sent(manager.studio.company_id, delivery.id, actor=USER, text="Other")
    db.session.commit()
    delivery = only_delivery(manager, quote)
    assert (delivery.state, delivery.text) == ("sent", "Hi, ready!")
    assert delivery.sent_on == manager.studio.day
    actions = db.session.scalars(
        select(AuditLog.action).where(AuditLog.action == "cw.delivery_sent")
    )
    assert len(actions.all()) == 1


def send(manager, quote) -> Delivery:
    delivery = only_delivery(manager, quote)
    deliveries.mark_sent(manager.studio.company_id, delivery.id, actor=USER)
    db.session.commit()
    return delivery


def paste(manager, delivery, words, says) -> Delivery:
    manager.sort_says = says
    deliveries.client_answered(manager.studio.company_id, delivery.id, words, actor=USER)
    db.session.commit()
    manager.run()
    return db.session.get(Delivery, delivery.id, populate_existing=True)


def test_an_answer_is_sorted_and_nothing_moves_by_the_sentence(manager):
    quote = a_ready_job(manager)
    delivery = send(manager, quote)
    after = paste(manager, delivery, "Looks great, thanks!", {"sort": "ok", "words": "great"})
    assert after.sorted_as == "ok" and after.state == "sent"
    assert all(
        not part.client_ok_on for part in manager.studio.parts(quote).values() if part.key == "end"
    )


def test_an_answer_before_anything_was_sent_is_refused(manager):
    quote = a_ready_job(manager)
    delivery = only_delivery(manager, quote)
    with pytest.raises(AppError) as error:
        deliveries.client_answered(manager.studio.company_id, delivery.id, "Hi", actor=USER)
    assert error.value.code == "not_sent"


def test_a_complaint_goes_to_the_owner_whatever_the_model_says(manager):
    quote = a_ready_job(manager)
    delivery = send(manager, quote)
    after = paste(
        manager, delivery, "I am not happy, this is unacceptable", {"sort": "ok", "words": "happy"}
    )
    assert after.sorted_as == "complaint" and after.attributes["sorted_by_cue"] is True


def test_yes_of_the_owner_finishes_the_job_and_prepares_the_last_bill(manager):
    quote = a_ready_job(manager)
    studio = manager.studio
    parts = list(studio.parts(quote).values())
    for part in parts[:-1]:
        studio.done(quote, part.key)
        jobs.client_said_yes(studio.company_id, part.id, actor=USER)
    delivery = send(manager, quote)
    deliveries.write_down_ok(studio.company_id, delivery.id, actor=USER, user_id=owner_id(studio))
    db.session.commit()
    last = db.session.get(JobPart, parts[-1].id, populate_existing=True)
    assert last.done_on and last.client_ok_on
    assert db.session.get(Delivery, delivery.id, populate_existing=True).state == "ok"
    # Twice counts once
    deliveries.write_down_ok(studio.company_id, delivery.id, actor=USER, user_id=owner_id(studio))


def test_changes_give_the_editor_a_new_piece_at_once_and_the_next_round_opens(manager):
    quote = a_ready_job(manager)
    studio = manager.studio
    delivery = paste_changes(manager, quote)
    piece = pieces.pieces_of(studio.company_id, quote.id)[-1]
    assert piece.title == "Changes, round 1" and piece.status == "given" and piece.task_id
    assert piece.due_on > studio.day
    assert db.session.get(Delivery, delivery.id, populate_existing=True).state == "changes"
    owner = owner_id(studio)
    for step in ("start", "hand_in", "accept"):
        people_work.take_step(studio.company_id, piece.task_id, step, user_id=owner, note="Done")
    db.session.commit()
    manager.run()
    rounds = db.session.scalars(
        select(Delivery.round).where(Delivery.quote_id == quote.id).order_by(Delivery.round)
    ).all()
    assert rounds == [1, 2]


def paste_changes(manager, quote) -> Delivery:
    delivery = send(manager, quote)
    paste(
        manager,
        delivery,
        "Please change the music",
        {"sort": "changes", "words": "change the music"},
    )
    deliveries.give_round(
        manager.studio.company_id, delivery.id, actor=USER, user_id=owner_id(manager.studio)
    )
    db.session.commit()
    return delivery


def test_a_round_beyond_the_quote_needs_free_or_a_price_first(manager):
    quote = a_ready_job(manager)
    studio = manager.studio
    owner = owner_id(studio)
    paste_changes(manager, quote)
    piece = pieces.pieces_of(studio.company_id, quote.id)[-1]
    for step in ("start", "hand_in", "accept"):
        people_work.take_step(studio.company_id, piece.task_id, step, user_id=owner, note="Done")
    db.session.commit()
    manager.run()
    second = db.session.scalars(
        select(Delivery).where(Delivery.quote_id == quote.id, Delivery.round == 2)
    ).one()
    deliveries.mark_sent(studio.company_id, second.id, actor=USER)
    db.session.commit()
    assert quote.rounds_included == 2
    with pytest.raises(AppError) as error:
        deliveries.give_round(studio.company_id, second.id, actor=USER, user_id=owner)
    assert error.value.code == "round_costs"
    last = list(studio.parts(quote).values())[-1]
    before = last.amount_minor
    deliveries.give_round(
        studio.company_id, second.id, actor=USER, user_id=owner, extra_minor=1500_00
    )
    db.session.commit()
    assert db.session.get(JobPart, last.id, populate_existing=True).amount_minor == before + 1500_00
    assert db.session.scalars(
        select(AuditLog).where(AuditLog.action == "cw.extra_round_charged")
    ).all()


def test_an_extra_round_cannot_be_added_to_a_bill_that_was_made(manager):
    quote = a_ready_job(manager)
    quote.rounds_included = 1
    db.session.commit()
    delivery = send(manager, quote)
    last = list(manager.studio.parts(quote).values())[-1]
    last.invoice_number = 99
    db.session.commit()
    with pytest.raises(AppError) as error:
        deliveries.give_round(
            manager.studio.company_id,
            delivery.id,
            actor=USER,
            user_id=owner_id(manager.studio),
            extra_minor=500_00,
        )
    assert error.value.code == "already_invoiced"
    # Nothing was given: the transaction was undone
    assert all(
        each.title != "Changes, round 1"
        for each in pieces.pieces_of(manager.studio.company_id, quote.id)
    )


def test_nobody_answering_is_noticed_after_three_days(manager):
    quote = a_ready_job(manager)
    delivery = send(manager, quote)
    inner = FakeAdapter.script

    def script(request, route):
        props = request.output_schema["properties"]
        if set(props) == {"lines", "messages"}:
            asked = str(request.messages)
            ident = str(delivery.id)
            assert ident in asked
            return {
                "lines": [{"id": ident, "line": "No answer for 4 days."}],
                "messages": [{"who": f"Job {quote.number}", "text": "Did you get time to look?"}],
            }
        return inner(request, route)

    manager.studio.monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))
    manager.studio.days_later(2)
    assert deliveries.due_for_a_nudge(manager.studio.company_id, manager.studio.day) == []
    manager.studio.days_later(2)
    from app.packs.client_work import delivery_receivers as rec

    class Context:
        company_id = manager.studio.company_id
        member_id = None

    facts = rec._nudge_facts(Context, None)
    assert facts["late"][0]["days_late"] == 4
    assert "Hello!" in facts["late"][0]["plain_message"]


def test_the_routes_walk_the_owner_through_the_delivery(manager, app):
    from talking import Browser

    quote = a_ready_job(manager)
    enquiry_id = quote.enquiry_id
    base = f"/api/v1/companies/{manager.studio.company_id}/client-work"
    web = Browser(app)
    panel = web.get(f"{base}/enquiries/{enquiry_id}/delivery").json
    assert panel["rounds_included"] == 2 and panel["can_deliver_now"] is False
    assert [each["state"] for each in panel["deliveries"]] == ["drafted"]
    delivery_id = panel["deliveries"][0]["id"]
    sent = web.post(f"{base}/deliveries/{delivery_id}/sent", {"link": "https://x.example.com/v"})
    assert sent.json["deliveries"][0]["state"] == "sent"
    assert sent.json["deliveries"][0]["link"] == "https://x.example.com/v"
    manager.sort_says = {"sort": "changes", "words": "shorter"}
    answered = web.post(f"{base}/deliveries/{delivery_id}/answer", {"text": "Make it shorter"})
    assert answered.status_code == 200
    manager.run()
    changes = web.post(f"{base}/deliveries/{delivery_id}/changes", {})
    assert changes.status_code == 200
    assert changes.json["deliveries"][0]["state"] == "changes"
    again = web.post(f"{base}/deliveries/{delivery_id}/changes", {})
    assert again.status_code == 409


def chat_lines(company_id, event: str) -> list:
    from app.models.chat import ChatMessage

    return [
        line
        for line in db.session.scalars(
            select(ChatMessage)
            .where(ChatMessage.company_id == company_id)
            .execution_options(populate_existing=True)
        )
        if line.details.get("event") == event
    ]


def test_the_delivery_message_gives_one_line_in_the_chat_without_amounts(manager):
    """S34-05: Sana wrote the message for the finished work; the owner reads it in the chat."""
    a_ready_job(manager)
    lines = chat_lines(manager.studio.company_id, "cw.delivery_drafted")
    assert len(lines) == 1
    line = lines[0]
    assert "wrote the message for the finished work" in line.text
    assert line.owner_only is True and line.by_member_id is not None
    assert "₹" not in line.text and not any(ch.isdigit() for ch in line.text.split(":")[0])
