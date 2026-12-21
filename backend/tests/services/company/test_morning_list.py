"""S18-08, S18-09: the morning list, written by code from the records only."""

from __future__ import annotations

from sqlalchemy import select
from studio import USER
from test_job_pieces import accepted, owner_id, person

from app.extensions import db
from app.packs.client_work import morning_list, pieces
from app.packs.client_work.looks import late_work
from app.services.company import attendance, people_work


def plan(studio, who, *items):
    quote = accepted(studio)
    made = pieces.save_plan(
        studio.company_id, quote.id, list(items), created_by="user:1", actor=USER
    )
    for each in made:
        each_person = who
        pieces.choose_person(studio.company_id, quote.id, each.id, each_person.id)
    pieces.give(studio.company_id, quote.id, user_id=owner_id(studio))
    return quote


def test_nothing_is_late_when_there_is_nothing(studio):
    assert morning_list.lines_of(studio.company_id, studio.day) == [
        "No work of the team is late today."
    ]


def test_a_late_piece_and_the_one_that_waits_for_it_are_named(studio):
    dev = person(studio, "Ravi", "Developer", ["website"])
    plan(studio, dev, pieces.Wanted("Build", 1), pieces.Wanted("Check", 1, "qa", 1))
    studio.days_later(1)

    lines = morning_list.lines_of(studio.company_id, studio.day)

    assert lines[0] == "Ravi: “Build” is 1 day late."
    assert lines[1] == "Ravi: “Check” waits for “Build”, which is late."


def test_work_that_is_done_is_not_late(studio):
    dev = person(studio, "Ravi", "Developer", ["website"])
    plan(studio, dev, pieces.Wanted("Build", 1))
    task = db.session.scalars(
        select(people_work.Task).where(people_work.Task.type == "person.work")
    ).one()
    task.status = "done"
    db.session.commit()
    studio.days_later(4)

    assert morning_list.lines_of(studio.company_id, studio.day) == [
        "No work of the team is late today."
    ]


def test_somebody_on_leave_is_named(studio):
    dev = person(studio, "Ravi", "Developer", [])
    attendance.set_day(
        studio.company_id, dev.id, studio.day, "leave", None, user_id=owner_id(studio)
    )

    assert morning_list.lines_of(studio.company_id, studio.day) == ["Ravi is on leave today."]


def test_the_owner_is_told_on_home_and_no_model_is_asked(studio):
    dev = person(studio, "Ravi", "Developer", ["website"])
    plan(studio, dev, pieces.Wanted("Build", 1))
    studio.days_later(6)
    asked = len(studio.asked)

    nudge = late_work(studio.company)

    assert nudge.sentence == "late_work"
    assert nudge.values["who"] == "Ravi" and nudge.values["what"] == "Build"
    assert len(studio.asked) == asked


def test_my_work_marks_late_work_and_the_brief_hears_what_stops_the_owner(studio):
    from app.api.people_work import _out
    from app.services.company import first_steps
    from app.services.talk.briefs import look_at_morning
    from app.workforce.brief import describe_morning

    dev = person(studio, "Ravi", "Developer", ["website"])
    plan(studio, dev, pieces.Wanted("Build", 1))
    item = people_work.work_of(studio.company_id, dev.id)[0]
    assert _out(item, owner_id(studio)).late is False

    studio.days_later(3)
    out = _out(item, owner_id(studio))
    assert out.late is True and out.due_on is not None

    company = studio.company
    company.settings = {
        **company.settings,
        first_steps.START: {first_steps.STOPS: "Writing quotes takes my evenings."},
    }
    db.session.commit()
    facts = describe_morning(studio.company_id, look_at_morning(studio.company))
    assert facts["what_stops_the_owner"] == "Writing quotes takes my evenings."
