"""Sprint 23: what the AI did in a company, for its owner."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select
from talking import Browser

from app.extensions import db
from app.models.admin import AppSetting
from app.models.credits import CreditEntry, Wallet
from app.models.org import Member
from app.models.work import Run, RunStep, Task
from app.services.work import use
from conftest import make_company, make_staff, make_user

TODAY = date(2026, 12, 16)


@pytest.fixture
def two(app, ctx, owner_id):
    mine = make_company(app, owner_id)
    other = make_user(app, email="other@example.com")
    theirs = make_company(app, other, name="Theirs")
    return owner_id, mine, theirs


def members_of(company_id):
    return db.session.scalars(
        select(Member)
        .where(Member.company_id == company_id, Member.kind == "ai")
        .order_by(Member.sort_order)
    ).all()


def call(company_id, member, at, tokens_in=100, tokens_out=20, kind="test.report"):
    task = Task(
        company_id=company_id,
        type=kind,
        title="Test report",
        assignee_id=member.id,
        created_by_kind="system",
        created_by_id="test",
        status="done",
        data_origin="system",
    )
    db.session.add(task)
    db.session.flush()
    run = Run(
        company_id=company_id,
        task_id=task.id,
        member_id=member.id,
        attempt=1,
        status="done",
        started_at=at,
        data_origin="system",
    )
    db.session.add(run)
    db.session.flush()
    db.session.add(
        RunStep(
            company_id=company_id,
            run_id=run.id,
            seq=1,
            kind="model",
            name="answer",
            tier="fast",
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            created_at=at,
            data_origin="system",
        )
    )
    db.session.commit()
    return task


def at(day, hour=6):
    return datetime(2026, 12, day, hour, tzinfo=UTC)


def test_the_numbers_are_those_of_the_rows(two):
    _, mine, theirs = two
    first, second = members_of(mine)[:2]
    call(mine, first, at(16))
    call(mine, first, at(10), tokens_in=50, tokens_out=5)
    call(mine, second, at(10))
    call(theirs, members_of(theirs)[0], at(16))

    found = use.company_use(mine, today=TODAY)

    assert found["today"] == {"calls": 1, "tokens": 120, "credits": 0}
    assert found["month"] == {"calls": 3, "tokens": 295, "credits": 0}
    assert found["forecast"] == round(3 / 16 * 31)
    assert len(found["by_day"]) == 30
    days = {row["day"]: row["calls"] for row in found["by_day"]}
    assert days[date(2026, 12, 10)] == 2 and days[date(2026, 12, 11)] == 0
    people = {row["name"]: row["calls"] for row in found["by_member"]}
    assert people == {first.display_name: 2, second.display_name: 1}
    assert sum(row["calls"] for row in found["by_department"]) == 3
    assert found["by_kind"] == [{"name": "Test report", "calls": 3, "tokens": 295, "credits": 0}]


def test_a_day_is_the_day_on_the_companys_clock(two):
    _, mine, _ = two
    # 20:00 UTC on the 15th is already the 16th in India
    call(mine, members_of(mine)[0], at(15, hour=20))
    assert use.company_use(mine, today=TODAY)["today"]["calls"] == 1


def test_credits_are_those_of_the_book(two):
    owner, mine, _ = two
    member = members_of(mine)[0]
    task = call(mine, member, at(16))
    db.session.add(AppSetting(key="credits_on", value=True))
    wallet = Wallet(user_id=owner)
    db.session.add(wallet)
    db.session.flush()
    for kind, credits in (("booked", -5), ("given_back", 2)):
        db.session.add(
            CreditEntry(
                wallet_id=wallet.id,
                kind=kind,
                credits=credits,
                task_id=task.id,
                company_id=mine,
                created_at=at(16, hour=7),
            )
        )
    db.session.commit()

    found = use.company_use(mine, today=TODAY)

    assert found["credits_on"] is True
    assert found["month"]["credits"] == 3
    assert found["forecast"] == round(3 / 16 * 31)
    assert found["by_member"][0]["credits"] == 3


def test_only_the_owner_reads_it_and_no_dollar_is_in_it(app, two):
    _, mine, theirs = two
    make_staff(app, mine, email="staff@example.com")
    url = f"/api/v1/companies/{mine}/use"

    answer = Browser(app).get(url)
    assert answer.status_code == 200, answer.get_json()
    assert "cost" not in answer.get_data(as_text=True)
    assert Browser(app, "staff@example.com").get(url).status_code in (403, 404)
    assert Browser(app, "other@example.com").get(url).status_code == 404
    assert Browser(app).get(f"/api/v1/companies/{theirs}/use").status_code == 404


def test_the_month_of_a_login_is_all_its_companies(app, two):
    owner, mine, theirs = two
    second = make_company(app, owner, name="Second")
    now = datetime.now(UTC)
    call(mine, members_of(mine)[0], now)
    call(second, members_of(second)[0], now)
    call(theirs, members_of(theirs)[0], now)

    answer = Browser(app).get("/api/v1/wallet/use").get_json()

    assert answer == {"credits_on": False, "calls": 2, "credits": 0}
