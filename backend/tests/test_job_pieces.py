"""S18-05: the product manager splits a job into pieces; nothing is given before the yes."""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy import select
from studio import USER

from app.core.errors import AppError, PostMissingError
from app.core.history import Actor
from app.extensions import db
from app.models.org import Department, Member
from app.models.work import Task
from app.packs.client_work import pieces, splitting
from app.packs.client_work.models import JobPiece
from app.services.company import people, people_work, posts

FRIDAY = date(2026, 12, 18)


def person(studio, name, title, skills=()):
    owner = db.session.scalar(
        select(Department.id).where(Department.company_id == studio.company_id)
    )
    head = db.session.scalars(
        select(Member).where(Member.company_id == studio.company_id, Member.reports_to_id.is_(None))
    ).first()
    return people.add_person(
        studio.company_id,
        name=name,
        title=title,
        department_id=owner,
        reports_to_id=head.id,
        skills=list(skills),
        actor=USER,
    )


def accepted(studio):
    quote = studio.quote()
    studio.says(quote)
    return quote


def owner_id(studio) -> int:
    from app.models.company import Membership

    return db.session.scalar(
        select(Membership.user_id).where(
            Membership.company_id == studio.company_id, Membership.role == "owner"
        )
    )


# --- Dates: code ------------------------------------------------------------------------------


def test_dates_skip_the_sunday():
    assert FRIDAY.weekday() == 4
    [(start, due)] = pieces.plan_dates([3], [None], FRIDAY)
    # Friday, Saturday, then Monday
    assert (start, due) == (FRIDAY, date(2026, 12, 21))


def test_a_piece_starts_after_the_one_it_waits_for():
    first, second = pieces.plan_dates([2, 2], [None, 1], FRIDAY)

    assert first == (FRIDAY, date(2026, 12, 19))
    assert second == (date(2026, 12, 21), date(2026, 12, 22))


def test_a_piece_cannot_wait_for_a_later_one():
    with pytest.raises(AppError):
        pieces.plan_dates([1, 1], [2, None], FRIDAY)


# --- People: code -----------------------------------------------------------------------------


def test_the_person_with_the_skill_and_less_work_comes_first(studio):
    busy = person(studio, "Busy", "Developer", ["frontend"])
    free = person(studio, "Free", "Developer", ["frontend"])
    other = person(studio, "Tess", "Tester", ["testing"])
    people_work.give_work(
        studio.company_id, busy.id, title="Old", note=None, user_id=owner_id(studio)
    )

    found = pieces.propose_people(studio.company_id, ["frontend", "testing", "legal"])

    assert found == [free.id, other.id, None]


def test_a_person_without_the_skill_is_not_proposed(studio):
    person(studio, "Tess", "Tester", ["testing"])
    assert pieces.propose_people(studio.company_id, ["backend"]) == [None]


# --- What a model may propose -----------------------------------------------------------------


def test_a_piece_from_nowhere_is_dropped():
    answer = {
        "pieces": [
            {"title": "Home page", "skill": "frontend", "days": 3, "after": 0,
             "source": "quote_line:1", "words": ""},
            {"title": "Move to Mars", "skill": "", "days": 3, "after": 0,
             "source": "quote_line:9", "words": ""},
            {"title": "Test it", "skill": "testing", "days": 2, "after": 1,
             "source": "owner_words", "words": "test everything twice"},
            {"title": "Free gift", "skill": "", "days": 2, "after": 0,
             "source": "owner_words", "words": "a free gift"},
            {"title": "Too long", "skill": "", "days": 99, "after": 0,
             "source": "quote_line:1", "words": ""},
        ]
    }  # fmt: skip

    kept = splitting.kept_pieces(2, "Please test everything twice before the launch.", answer)

    assert [(each.title, each.after) for each in kept] == [("Home page", None), ("Test it", 1)]


# --- The whole way ------------------------------------------------------------------------------


def with_product_manager(studio):
    posts.add_ai_post(studio.company_id, "product_manager", name=None, actor=USER)


def test_the_product_manager_proposes_and_nobody_gets_work_before_the_yes(studio):
    quote = accepted(studio)
    with_product_manager(studio)
    dev = person(studio, "Ravi", "Developer", ["website"])
    studio.splits = [
        {
            "pieces": [
                {"title": "Design the logo", "skill": "design", "days": 3, "after": 0,
                 "source": "quote_line:1", "words": ""},
                {"title": "Build the pages", "skill": "website", "days": 5, "after": 1,
                 "source": "quote_line:2", "words": ""},
            ]
        }
    ]  # fmt: skip

    task, _ = splitting.ask_to_split(studio.company_id, quote.id, "Logo first", actor=USER)
    studio.work()

    db.session.refresh(task)
    assert task.status == "done", task.status_reason
    plan = pieces.pieces_of(studio.company_id, quote.id)
    assert [(each.title, each.status) for each in plan] == [
        ("Design the logo", "planned"),
        ("Build the pages", "planned"),
    ]
    assert plan[1].after_id == plan[0].id and plan[1].person_id == dev.id
    assert plan[0].person_id is None
    assert db.session.scalars(select(Task).where(Task.type == people_work.TYPE)).all() == []


def test_giving_needs_a_person_for_every_piece_and_then_gives_the_work(studio):
    quote = accepted(studio)
    dev = person(studio, "Ravi", "Developer", ["website"])
    plan = pieces.save_plan(
        studio.company_id,
        quote.id,
        [pieces.Wanted("Build", 4, "website"), pieces.Wanted("Check", 1, "qa", 1)],
        created_by="user:1",
        actor=USER,
    )
    assert [each.person_id for each in plan] == [dev.id, None]

    with pytest.raises(AppError) as error:
        pieces.give(studio.company_id, quote.id, user_id=owner_id(studio))
    assert error.value.code == "no_person"
    assert db.session.scalars(select(Task).where(Task.type == people_work.TYPE)).all() == []

    pieces.choose_person(studio.company_id, quote.id, plan[1].id, dev.id)
    pieces.give(studio.company_id, quote.id, user_id=owner_id(studio))

    work = db.session.scalars(select(Task).where(Task.type == people_work.TYPE)).all()
    assert sorted(each.title for each in work) == ["Build", "Check"]
    assert {each.status for each in pieces.pieces_of(studio.company_id, quote.id)} == {"given"}
    with pytest.raises(AppError) as again:
        pieces.save_plan(
            studio.company_id, quote.id, [pieces.Wanted("New", 1)], created_by="x", actor=USER
        )
    assert again.value.code == "pieces_given"


def test_without_a_product_manager_the_missing_post_is_named(studio):
    quote = accepted(studio)
    with pytest.raises(PostMissingError) as error:
        splitting.ask_to_split(studio.company_id, quote.id, "", actor=USER)
    assert "Product Manager" in error.value.message


def test_the_owner_writes_the_pieces_without_any_model(studio):
    quote = accepted(studio)
    asked = len(studio.asked)

    pieces.save_plan(
        studio.company_id,
        quote.id,
        [pieces.Wanted("Everything", 10)],
        created_by="user:1",
        actor=Actor(kind="user", id="1"),
    )

    [piece] = db.session.scalars(select(JobPiece)).all()
    assert (piece.title, piece.source, piece.created_by) == ("Everything", "owner_words", "user:1")
    assert len(studio.asked) == asked


# --- The ten cases of the check ---------------------------------------------------------------


def test_the_check_has_ten_cases_that_can_be_judged():
    from app.cli.splits import load_cases, mistakes_of

    cases = load_cases()

    assert len(cases) == 10
    for case in cases:
        assert case["quote"] and case["must"] and case["must_not"]
        good = [f"Do the {word}" for word in case["must"]]
        assert mistakes_of(case, good) == []
        assert mistakes_of(case, [])[0] == "no piece came out"
        assert mistakes_of(case, [*good, case["must_not"][0]])
