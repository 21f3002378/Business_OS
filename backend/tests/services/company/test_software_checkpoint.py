"""Sprint 18, the checkpoint: a software firm from the quote to the morning list."""

from __future__ import annotations

from sqlalchemy import select
from studio import USER
from test_job_pieces import accepted, owner_id, person, with_product_manager

from app.extensions import db
from app.models.org import Member
from app.models.work import Task
from app.packs.client_work import morning_list, pieces, splitting
from app.services.company import attendance, people_work, posts
from app.services.talk import talk


def test_the_checkpoint_of_sprint_18(studio):
    company_id = studio.company_id
    owner = owner_id(studio)
    # The team: the product manager and the scrum master are AI, four posts are for people
    with_product_manager(studio)
    posts.add_ai_post(company_id, "scrum_master", name=None, actor=USER)
    posts.mark_person(company_id, "tester", name="Tess", actor=USER)
    ravi = person(studio, "Ravi", "Developer", ["website", "frontend"])
    kavya = person(studio, "Kavya", "Developer", ["backend"])
    tess = db.session.scalar(select(Member).where(Member.display_name == "Tess"))
    tess.skills = ["testing"]
    db.session.commit()
    pm = posts.holder_of(company_id, "product_manager")

    # The owner talks to the product manager directly
    assert pm.id in [each.id for each in talk.contacts(company_id)]
    quote = accepted(studio)

    # The product manager splits the job; nobody has work before the yes
    studio.splits = [
        {
            "pieces": [
                {"title": "Build the pages", "skill": "frontend", "days": 2, "after": 0,
                 "source": "quote_line:2", "words": ""},
                {"title": "Build the login", "skill": "backend", "days": 2, "after": 0,
                 "source": "quote_line:1", "words": ""},
                {"title": "Try everything", "skill": "testing", "days": 1, "after": 1,
                 "source": "owner_words", "words": "try everything"},
            ]
        }
    ]  # fmt: skip
    task, _ = splitting.ask_to_split(
        company_id, quote.id, "Please try everything twice.", actor=USER
    )
    studio.work()
    plan = pieces.pieces_of(company_id, quote.id)
    assert [each.person_id for each in plan] == [ravi.id, kavya.id, tess.id]
    assert db.session.scalars(select(Task).where(Task.type == people_work.TYPE)).all() == []

    # After the yes, each person has the work in "My work"
    pieces.give(company_id, quote.id, user_id=owner)
    for who in (ravi, kavya, tess):
        assert len(people_work.work_of(company_id, who.id)) == 1

    # The next morning: what is late, what waits for it, and who is on leave
    attendance.set_day(company_id, kavya.id, studio.day, "present", None, user_id=owner)
    studio.days_later(3)
    attendance.set_day(company_id, tess.id, studio.day, "leave", None, user_id=owner)
    lines = morning_list.lines_of(company_id, studio.day)

    assert lines[0].startswith("Ravi: “Build the pages” is ")
    assert "Tess is on leave today." in lines
