"""S38-07: the doubts go to the client in one message, only after "I sent it"; the answers are
used only after the owner's press; late doubts take their default and the client is told."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from studio import USER

from app.core.errors import AppError
from app.core.history import Actor
from app.extensions import db
from app.models.history import Event
from app.packs.video import doubting, finding
from app.packs.video.finding import Found
from app.packs.video.models import VideoDoubt, VideoDoubtMessage

FOUND = [
    Found(
        "two_takes", ("P001", "P002"), (("where", "01:18 and 01:29"), ("words", "Now the seeds."))
    ),
    Found("private", ("P009",), (("where", "02:40"), ("kinds", "phone"))),
    Found("music_short", (), (("music", "1 min 0 s"), ("video", "3 min 0 s"))),
]


def _events(name):
    return db.session.scalars(select(Event).where(Event.type == name)).all()


@pytest.fixture
def order(studio):
    enquiry = studio.enquiry()
    finding.write_doubts(studio.company_id, enquiry.id, FOUND, actor=Actor.system())
    db.session.commit()
    return studio.company_id, enquiry.id


def _ask(order):
    company_id, enquiry_id = order
    message = doubting.write_ask_message(company_id, enquiry_id)
    db.session.commit()
    return message


def test_one_message_holds_every_question_with_choices_and_what_happens_without_an_answer(order):
    message = _ask(order)
    text = message.text
    assert text.count("\n1. ") == 1 and "\n2. " in text and "\n3. " in text
    assert "a) Keep the later, complete one" in text
    assert "If we do not hear from you, we will keep the later, complete take." in text
    assert "within 2 days" in text
    assert not any(sign in text for sign in ("₹", "Rs", "price", "$"))
    again = _ask(order)
    assert again.id == message.id and len(db.session.scalars(select(VideoDoubtMessage)).all()) == 1


def test_nothing_is_asked_before_i_sent_it(order):
    _ask(order)
    assert {each.state for each in db.session.scalars(select(VideoDoubt))} == {"found"}
    assert not _events("video.doubts_asked")
    doubting.mark_sent(*order, actor=Actor.system())
    db.session.commit()
    rows = db.session.scalars(select(VideoDoubt)).all()
    assert {each.state for each in rows} == {"asked"} and all(each.asked_on for each in rows)
    assert _events("video.doubts_asked")


def test_i_sent_it_without_a_message_is_refused(studio):
    enquiry = studio.enquiry()
    with pytest.raises(AppError):
        doubting.mark_sent(studio.company_id, enquiry.id, actor=USER)


def test_an_answer_cannot_be_pasted_before_the_questions_were_sent(order):
    _ask(order)
    with pytest.raises(AppError):
        doubting.paste_answer(*order, "1 a", actor=USER)


def test_the_answers_are_written_only_after_the_press_and_the_wait_ends_when_all_are_in(order):
    _ask(order)
    doubting.mark_sent(*order, actor=USER)
    doubting.paste_answer(*order, "1 b, 2 a, 3 a", actor=USER)
    db.session.commit()
    rows = db.session.scalars(select(VideoDoubt).order_by(VideoDoubt.seq)).all()
    # The Support agent proposes; nothing is used yet
    for row, choice in zip(rows, ("earlier", "cut", "fade_out"), strict=True):
        row.proposed = choice
    db.session.commit()
    assert all(each.answer is None and each.state == "asked" for each in rows)
    assert not _events("video.doubts_answered")
    doubting.use_answers(*order, actor=USER)
    db.session.commit()
    rows = db.session.scalars(select(VideoDoubt).order_by(VideoDoubt.seq)).all()
    assert [each.answer for each in rows] == ["earlier", "cut", "fade_out"]
    assert all(each.state == "answered" and not each.defaulted for each in rows)
    assert len(_events("video.doubts_answered")) == 1


def test_the_owner_may_change_one_answer_and_a_wrong_choice_is_refused(order):
    _ask(order)
    doubting.mark_sent(*order, actor=USER)
    rows = db.session.scalars(select(VideoDoubt).order_by(VideoDoubt.seq)).all()
    for row in rows:
        row.proposed = row.default
    db.session.commit()
    with pytest.raises(AppError):
        doubting.use_answers(*order, chosen={rows[0].id: "nonsense"}, actor=USER)
    doubting.use_answers(*order, chosen={rows[0].id: "earlier"}, actor=USER)
    db.session.commit()
    assert db.session.get(VideoDoubt, rows[0].id).answer == "earlier"


def test_a_partial_answer_leaves_the_rest_open_so_the_wait_goes_on(order):
    _ask(order)
    doubting.mark_sent(*order, actor=USER)
    first = db.session.scalars(select(VideoDoubt).order_by(VideoDoubt.seq)).first()
    first.proposed = "later"
    db.session.commit()
    doubting.use_answers(*order, actor=USER)
    db.session.commit()
    assert not _events("video.doubts_answered")
    assert (
        len([each for each in db.session.scalars(select(VideoDoubt)) if each.state == "asked"]) == 2
    )


def test_doubts_that_nobody_answers_take_their_default_after_the_time_and_the_client_is_told(order):
    _ask(order)
    doubting.mark_sent(*order, actor=USER)
    db.session.commit()
    company_id, _ = order
    soon = datetime.now(UTC) + timedelta(hours=47)
    assert doubting.apply_defaults(company_id, now=soon) == 0
    late = datetime.now(UTC) + timedelta(hours=49)
    assert doubting.apply_defaults(company_id, now=late) == 3
    db.session.commit()
    rows = db.session.scalars(select(VideoDoubt)).all()
    assert all(each.answer == each.default and each.defaulted for each in rows)
    note = db.session.scalars(
        select(VideoDoubtMessage).where(VideoDoubtMessage.kind == "note")
    ).one()
    assert "did not hear back" in note.text and note.sent_on is None
    assert len(_events("video.doubts_answered")) == 1
    assert doubting.apply_defaults(company_id, now=late) == 0
    doubting.mark_note_sent(*order, actor=USER)
    db.session.commit()
    assert db.session.get(VideoDoubtMessage, note.id).sent_on is not None


def test_a_doubt_that_is_only_found_never_takes_a_default(order):
    _ask(order)
    db.session.commit()
    assert doubting.apply_defaults(order[0], now=datetime.now(UTC) + timedelta(days=30)) == 0


def _support_reads(studio, monkeypatch, order, reply, fields):
    """The Support agent (an AI post) is asked to read the client's answer; the stand-in model
    answers with ``fields``."""
    from app.engine.execution import execute_task
    from app.engine.gateway.adapters.fake import FakeAdapter
    from app.services.company import posts
    from app.services.work.tasks import create_task

    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
    posts.add_ai_post(studio.company_id, "support_agent", name=None, actor=USER)
    doubting.mark_sent(*order, actor=USER)
    doubting.paste_answer(*order, reply, actor=USER)
    db.session.commit()
    inner = FakeAdapter.script

    def script(request, route):
        if "fields" in request.output_schema["properties"]:
            return {
                "fields": fields,
                "questions": [],
                "for_the_owner": "",
                "language": "en",
            }
        return inner(request, route)

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))
    task, _ = create_task(
        studio.company_id,
        type="ab.fill_form.doubts",
        title="Read the answer",
        member=studio.member("support_agent"),
        actor=USER,
        input={"event": {"enquiry_id": str(order[1])}},
    )
    db.session.commit()
    execute_task(task.id)


def test_the_answer_is_read_into_the_doubts_but_only_proposed(studio, monkeypatch, order):
    _ask(order)
    _support_reads(
        studio,
        monkeypatch,
        order,
        "1 b, 2 a",
        [
            {"key": "q1", "words": "1 b", "option": "earlier"},
            {"key": "q2", "words": "2 a", "option": "cut"},
        ],
    )
    rows = db.session.scalars(select(VideoDoubt).order_by(VideoDoubt.seq)).all()
    assert [each.proposed for each in rows] == ["earlier", "cut", None]
    assert all(each.answer is None and each.state == "asked" for each in rows)


def test_a_made_up_option_is_never_proposed(studio, monkeypatch, order):
    _ask(order)
    _support_reads(
        studio,
        monkeypatch,
        order,
        "1 z",
        [{"key": "q1", "words": "1 z", "option": "do_everything"}],
    )
    rows = db.session.scalars(select(VideoDoubt)).all()
    assert all(each.proposed is None for each in rows)
