"""S18-04: the owner talks to a top post, and tells the head a line of it word for word."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from talking import Browser, ask

from app.core.errors import AppError, NotFoundError
from app.extensions import db
from app.models.history import AuditEntry
from app.models.org import Member
from app.services.talk import talk
from conftest import make_staff
from shop import USER


def second_contact(company_id) -> Member:
    others = db.session.scalars(
        select(Member).where(
            Member.company_id == company_id, Member.kind == "ai", Member.reports_to_id.is_not(None)
        )
    ).all()
    # Only an employee who can answer a talk may be a contact
    for other in others:
        other.owner_contact = True
        if not talk.cannot_ask(other):
            db.session.commit()
            return other
        other.owner_contact = False
    raise AssertionError("nobody can be asked")


def test_nothing_changes_for_the_head(money, model, user_id):
    head = talk.head_of(money.company_id)
    ask(money.company_id, user_id=user_id)
    model.work()

    found = talk.read(money.company_id, user_id)
    assert found.head.id == head.id
    assert [each.member_id for each in found.messages] == [None, None]


def test_each_one_has_a_talk_of_their_own(money, model, user_id):
    other = second_contact(money.company_id)
    assert [each.id for each in talk.contacts(money.company_id)][0] == talk.head_of(
        money.company_id
    ).id
    ask(money.company_id, "To the head", user_id=user_id)
    model.work()
    talk.say(
        money.company_id, user_id, "To the other", str(uuid.uuid4()), actor=USER, member_id=other.id
    )

    mine = talk.read(money.company_id, user_id, member_id=other.id)
    assert [each.text for each in mine.messages] == ["To the other"]
    assert mine.head.id == other.id
    assert "To the other" not in [
        each.text for each in talk.read(money.company_id, user_id).messages
    ]


def test_somebody_who_is_no_contact_is_not_found(money, user_id):
    other = db.session.scalars(
        select(Member).where(
            Member.company_id == money.company_id, Member.reports_to_id.is_not(None)
        )
    ).first()
    other.owner_contact = False
    db.session.commit()

    with pytest.raises(NotFoundError):
        talk.contact_of(money.company_id, other.id)
    with pytest.raises(NotFoundError):
        talk.say(
            money.company_id, user_id, "Hello", str(uuid.uuid4()), actor=USER, member_id=other.id
        )


def test_the_head_is_told_the_line_word_for_word(money, user_id):
    other = second_contact(money.company_id)
    line, _ = talk.say(
        money.company_id,
        user_id,
        "Give   Ravi the “home” page, 3 days",
        str(uuid.uuid4()),
        actor=USER,
        member_id=other.id,
    )

    told = talk.tell_head(money.company_id, user_id, line.id, actor=USER)

    assert told.member_id is None
    assert told.text == f"Agreed with {other.display_name} ({other.title}): «{line.text}»"
    assert line.text in told.text
    audited = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "talk.told_head")
    ).all()
    assert len(audited) == 1


def test_a_line_of_the_head_is_not_told_to_the_head(money, user_id):
    line = ask(money.company_id, user_id=user_id)
    with pytest.raises(AppError) as error:
        talk.tell_head(money.company_id, user_id, line.id, actor=USER)
    assert error.value.code == "already_with_head"


def test_staff_cannot_use_it(app, money, user_id):
    base = f"/api/v1/companies/{money.company_id}/talk/tell-head"
    make_staff(app, money.company_id)
    staff = Browser(app, "staff@example.com")
    assert staff.post(base, {"message_id": str(uuid.uuid4())}).status_code == 403


def test_the_product_manager_offers_to_split_a_job(money, user_id):
    other = second_contact(money.company_id)
    other.role_key = "product_manager"
    db.session.commit()

    offers = talk.offers_for(other)

    assert ("split_job", "/clients") in [(each.key, each.to) for each in offers]
    assert "quote" not in [each.key for each in offers]
