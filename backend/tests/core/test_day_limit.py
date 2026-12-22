"""S17-06: a limit for a day. What was done alone today counts, and the day is the company's."""

from datetime import timedelta

import pytest
from sqlalchemy import update

from app.extensions import db
from app.models.control import Approval
from crew import KIND  # noqa: F401  (the work kind of the fixtures)
from desk import Desk


@pytest.fixture
def desk(crew) -> Desk:
    return Desk(crew)


# 800 boxes at 1,000 paise each: ₹8,000
EIGHT_THOUSAND = 800
DAY_LIMIT = 2_000_000  # ₹20,000


def test_the_third_order_above_the_day_limit_is_asked(desk):
    desk.rule("allow", limit_day_minor=DAY_LIMIT)

    first = desk.request(EIGHT_THOUSAND)
    second = desk.request(EIGHT_THOUSAND)
    third = desk.request(EIGHT_THOUSAND)

    assert [first.status, second.status, third.status] == ["by_rule", "by_rule", "pending"]
    assert "a day" in third.card["over_limit"][0]


def test_the_next_day_starts_again(desk):
    desk.rule("allow", limit_day_minor=DAY_LIMIT)
    desk.request(EIGHT_THOUSAND)
    desk.request(EIGHT_THOUSAND)
    db.session.execute(update(Approval).values(decided_at=Approval.decided_at - timedelta(days=1)))
    db.session.commit()

    assert desk.request(EIGHT_THOUSAND).status == "by_rule"


def test_without_a_day_limit_nothing_changes(desk):
    desk.rule("allow")

    assert [desk.request(EIGHT_THOUSAND).status for _ in range(3)] == ["by_rule"] * 3
