"""Sprint 23: a budget of credits a month for each company."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from talking import Browser
from test_credits import turn_on

from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.tick import run_tick
from app.extensions import db
from app.models.credits import CreditEntry
from app.models.history import Event
from app.services.work import budgets, credits
from conftest import make_company, make_staff, make_user
from crew import reload

PRICE = 2


def set_up(crew, budget=10):
    owner, _ = turn_on(crew.company_id, start=1000, price=PRICE)
    budgets.set_budget(crew.company_id, budget, actor=Actor.system())
    return owner


def do(crew, member, times):
    ids = [crew.task(member) for _ in range(times)]
    db.session.commit()
    for task_id in ids:
        execute_task(task_id)
        db.session.commit()
    return ids


def test_work_over_the_budget_waits_and_says_why(crew):
    set_up(crew)
    ids = do(crew, crew.hire(), 6)
    assert [reload(i).status for i in ids] == ["done"] * 5 + ["waiting_credits"]
    assert reload(ids[5]).status_reason == budgets.USED_UP
    assert budgets.of(crew.company_id).spent == 10


def test_free_work_is_never_stopped(crew):
    owner = set_up(crew, budget=0)
    assert credits.hold(crew.task(crew.hire()), crew.company_id, "nothing.known", None)
    assert budgets.allows(crew.company_id, 0)
    assert owner


def test_without_a_budget_or_without_credits_nothing_is_stopped(crew):
    budgets.set_budget(crew.company_id, 0, actor=Actor.system())
    ids = do(crew, crew.hire(), 1)
    assert reload(ids[0]).status == "done"  # credits are off


def test_a_higher_budget_wakes_the_work_once(crew):
    set_up(crew)
    ids = do(crew, crew.hire(), 6)
    crew.sent.clear()
    budgets.set_budget(crew.company_id, 20, actor=Actor.system())
    assert reload(ids[5]).status == "ready"
    assert [sent for sent, _ in crew.sent].count(ids[5]) == 1


def test_a_budget_that_is_still_used_up_wakes_nothing(crew):
    owner = set_up(crew)
    ids = do(crew, crew.hire(), 6)
    assert credits.wake_waiting(owner) == 0
    assert reload(ids[5]).status == "waiting_credits"


def test_the_first_of_the_next_month_wakes_the_work(crew):
    set_up(crew)
    ids = do(crew, crew.hire(), 6)
    last_month = datetime.now(UTC) - timedelta(days=40)
    db.session.execute(update(CreditEntry).values(created_at=last_month))
    db.session.commit()
    run_tick()
    assert reload(ids[5]).status != "waiting_credits"


def test_the_owner_is_told_once_at_eighty_percent(crew):
    set_up(crew)
    member = crew.hire()

    def told():
        return db.session.scalar(
            select(func.count()).select_from(Event).where(Event.type == "budget.near")
        )

    do(crew, member, 3)
    assert told() == 0
    do(crew, member, 1)
    assert told() == 1
    do(crew, member, 1)
    assert told() == 1


def test_what_another_company_spent_does_not_count(app, crew, owner_id):
    set_up(crew)
    other = make_company(app, owner_id, name="Second")
    wallet = credits.wallet_of(owner_id)
    db.session.add(CreditEntry(wallet_id=wallet.id, kind="booked", credits=-500, company_id=other))
    db.session.commit()
    ids = do(crew, crew.hire(), 1)
    assert reload(ids[0]).status == "done"


def test_a_used_up_budget_changes_no_employees_level(crew):
    set_up(crew, budget=0)
    member = crew.hire()
    before = member.model_level
    do(crew, member, 1)
    db.session.refresh(member)
    assert member.model_level == before


def test_only_the_owner_sets_it(app, ctx, owner_id):
    company = make_company(app, owner_id)
    make_staff(app, company, email="staff@example.com")
    make_user(app, email="other@example.com")
    url = f"/api/v1/companies/{company}/budget"
    body = {"monthly_credits": 30}

    answer = Browser(app).put(url, body)
    assert answer.status_code == 200, answer.get_json()
    assert answer.get_json() == {"monthly_credits": 30, "spent": 0, "near": False}
    assert Browser(app, "staff@example.com").put(url, body).status_code in (403, 404)
    assert Browser(app, "other@example.com").put(url, body).status_code == 404
    assert Browser(app).put(url, {"monthly_credits": -1}).status_code == 422
    cleared = Browser(app).put(url, {"monthly_credits": None}).get_json()
    assert cleared["monthly_credits"] is None
