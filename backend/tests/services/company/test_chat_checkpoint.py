"""Sprint 19, the checkpoint: a job room where the work is given, handed in and accepted."""

from __future__ import annotations

from sqlalchemy import select
from studio import USER
from test_chat import dispatch, login_for
from test_job_pieces import accepted, owner_id, person, with_product_manager

from app.extensions import db
from app.models.chat import ChatMessage
from app.models.work import Task
from app.packs.client_work import chatting, pieces
from app.services.company import people_work
from app.services.talk import chat


def test_the_checkpoint_of_sprint_19(app, studio):
    company_id, owner = studio.company_id, owner_id(studio)
    with_product_manager(studio)
    ravi = person(studio, "Ravi", "Developer", ["website"])
    tess = person(studio, "Tess", "Tester")
    ravi_user = login_for(app, studio, ravi, "ravi@example.com")
    tess_user = login_for(app, studio, tess, "tess@example.com")

    # The job is accepted: it has a room
    quote = accepted(studio)
    dispatch()
    room = chatting.room_of(company_id, quote.id)
    assert room.key == f"job:{quote.id}"

    # The owner said yes to the pieces: the developer gets the work, in the room
    plan = pieces.save_plan(
        company_id, quote.id, [pieces.Wanted("Build the pages", 3, "website")],
        created_by="user:1", actor=USER,
    )  # fmt: skip
    pieces.give(company_id, quote.id, user_id=owner)
    dispatch()
    task = db.session.get(Task, plan[0].task_id)

    # He starts, hands in, the owner accepts: every step is a line in the room
    for user, step in ((ravi_user, "start"), (ravi_user, "hand_in"), (owner, "accept")):
        people_work.take_step(company_id, task.id, step, user_id=user)
        dispatch()
    db.session.refresh(task)
    assert task.status == "done"

    # The owner and the developer read the whole room; the tester is not in it
    for reader in (owner, ravi_user):
        _, lines = chat.messages(company_id, reader, room.id)
        assert [each.text for each in lines] == [
            "Ravi got work: Build the pages",
            "Ravi started: Build the pages",
            "Ravi handed in: Build the pages",
            "Accepted: Build the pages",
        ]
    assert room.id not in {each.id for each in chat.rooms_of(company_id, tess_user)}

    # The work of this task is one thread, and nothing was written twice
    dispatch()
    rows = db.session.scalars(
        select(ChatMessage).where(ChatMessage.room_id == room.id).order_by(ChatMessage.seq)
    ).all()
    assert len(rows) == 4
    assert [each.thread_id for each in rows[1:]] == [rows[0].id] * 3
