"""The book of credits: booked once, given back, never below zero (sprint 13)."""

from __future__ import annotations

import threading
import uuid
from datetime import date, timedelta

from sqlalchemy import func, select

from app.core.history import Actor
from app.core.task_kinds import NeedsHelp
from app.engine.catalog.paths import catalog_dir
from app.engine.execution import execute_task
from app.engine.tick import run_tick
from app.extensions import db
from app.models.company import Membership
from app.models.credits import CreditEntry, CreditPrice
from app.services.accounts import app_settings
from app.services.work import credits
from app.services.work.tasks import create_task, now_utc
from crew import KIND, reload

PRICE = 10


def broken(context):
    raise NeedsHelp("no")


def turn_on(company_id, start=100, price=PRICE):
    owner = credits.owner_of(company_id)
    app_settings.put("credits_on", True, by_id=owner)
    app_settings.put("start_credits", start, by_id=owner)
    db.session.add(CreditPrice(kind_of_work=KIND, credits=price, valid_from=date(2020, 1, 1)))
    db.session.commit()
    return owner, credits.wallet_of(owner)


def balance_of(owner):
    db.session.commit()
    return credits.balance(credits.wallet_of(owner).id)


def entries(task_id):
    return list(db.session.scalars(select(CreditEntry).where(CreditEntry.task_id == task_id)))


def test_nothing_is_booked_while_credits_are_off(crew):
    task_id = crew.task(crew.hire())
    db.session.commit()
    assert execute_task(task_id) == "done"
    assert db.session.scalar(select(func.count()).select_from(CreditEntry)) == 0


def test_work_is_booked_once_even_when_delivered_twice(crew):
    owner, _ = turn_on(crew.company_id)
    task_id = crew.task(crew.hire())
    db.session.commit()
    assert execute_task(task_id) == "done"
    assert execute_task(task_id) == "skipped"
    assert balance_of(owner) == 100 - PRICE
    assert [e.credits for e in entries(task_id)] == [-PRICE]


def test_not_enough_credits_waits_and_goes_on_after_adding(crew):
    owner, _ = turn_on(crew.company_id, start=5)
    task_id = crew.task(crew.hire())
    db.session.commit()
    assert execute_task(task_id) == "skipped"
    task = reload(task_id)
    assert task.status == "waiting_credits" and task.attempts == 0
    assert crew.runs == []
    crew.sent.clear()
    credits.add(owner, 20, note="Paid by UPI", request_id="r1", by_id=owner)
    assert reload(task_id).status == "ready"
    assert (task_id, "background") in crew.sent
    assert execute_task(task_id) == "done"
    assert balance_of(owner) == 5 + 20 - PRICE


def test_adding_twice_with_the_same_request_counts_once(crew):
    owner, _ = turn_on(crew.company_id)
    first = credits.add(owner, 50, note="x", request_id="same", by_id=owner)
    second = credits.add(owner, 50, note="x", request_id="same", by_id=owner)
    assert first.id == second.id
    assert balance_of(owner) == 150


def test_failed_work_gives_the_price_back_once_and_booking_again_after_a_retry(crew):
    owner, _ = turn_on(crew.company_id)
    crew.work = broken
    task_id = crew.task(crew.hire())
    db.session.commit()
    assert execute_task(task_id) == "needs help"
    assert balance_of(owner) == 100 - PRICE
    credits.give_back_ended()
    credits.give_back_ended()
    assert balance_of(owner) == 100
    assert sorted(e.kind for e in entries(task_id)) == ["booked", "given_back"]


def test_work_below_the_top_costs_nothing(crew):
    owner, _ = turn_on(crew.company_id)
    member = crew.hire()
    parent_id = crew.task(member)
    child, _ = create_task(
        crew.company_id,
        type=KIND,
        title="Part",
        member=member,
        actor=Actor.system(),
        parent_id=parent_id,
    )
    db.session.commit()
    assert execute_task(child.id) == "done"
    assert balance_of(owner) == 100


def test_the_price_that_counts_is_the_one_of_that_day(crew):
    turn_on(crew.company_id)
    db.session.add(CreditPrice(kind_of_work=KIND, credits=99, valid_from=date(2999, 1, 1)))
    db.session.commit()
    assert credits.price_of(KIND, date(2026, 12, 15)) == PRICE
    assert credits.price_of(KIND, date(3000, 1, 1)) == 99
    assert credits.price_of("nothing.known") == 0


def test_two_workers_cannot_spend_the_same_credits(app, crew):
    owner, _ = turn_on(crew.company_id, start=PRICE)
    member = crew.hire()
    ids = [crew.task(member) for _ in range(2)]
    db.session.commit()
    together = threading.Barrier(2)
    outcomes = []

    def worker(task_id):
        with app.app_context():
            together.wait()
            outcomes.append(execute_task(task_id))
            db.session.remove()

    threads = [threading.Thread(target=worker, args=(i,)) for i in ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(outcomes) == ["done", "skipped"]
    assert balance_of(owner) == 0
    states = sorted(reload(i).status for i in ids)
    assert states == ["done", "waiting_credits"]


def test_ten_waiting_and_credits_for_five(crew):
    owner, _ = turn_on(crew.company_id, start=0)
    member = crew.hire()
    ids = [crew.task(member) for _ in range(10)]
    db.session.commit()
    for task_id in ids:
        execute_task(task_id)
    assert {reload(i).status for i in ids} == {"waiting_credits"}
    credits.add(owner, 5 * PRICE, note="x", request_id="five", by_id=owner)
    results = [execute_task(i) for i in ids]
    assert results.count("done") == 5
    assert balance_of(owner) == 0
    assert sum(1 for i in ids if reload(i).status == "waiting_credits") == 5


def test_the_balance_is_the_sum_and_the_book_only_grows(crew):
    owner, wallet = turn_on(crew.company_id)
    task_id = crew.task(crew.hire())
    db.session.commit()
    execute_task(task_id)
    total = db.session.scalar(
        select(func.sum(CreditEntry.credits)).where(CreditEntry.wallet_id == wallet.id)
    )
    assert credits.balance(wallet.id) == total == 100 - PRICE
    run_tick()
    assert credits.balance(wallet.id) == total
    assert uuid.UUID(str(wallet.id)) and Membership


def test_work_that_reached_the_owner_is_not_given_back_when_he_says_no(crew):
    from app.models.control import Approval

    owner, _ = turn_on(crew.company_id)
    member = crew.hire()
    task_id = crew.task(member)
    db.session.commit()
    execute_task(task_id)
    task = reload(task_id)
    db.session.add(
        Approval(
            company_id=crew.company_id,
            task_id=task_id,
            requested_by_id=member.id,
            summary="x",
            expires_at=now_utc() + timedelta(days=1),
            round=1,
            status="rejected",
            action={},
            data_origin="system",
        )
    )
    task.status = "cancelled"
    db.session.commit()
    credits.give_back_ended()
    assert balance_of(owner) == 100 - PRICE


def test_only_what_the_credits_pay_for_wakes_up(crew):
    owner, _ = turn_on(crew.company_id, start=0)
    member = crew.hire()
    ids = [crew.task(member) for _ in range(3)]
    db.session.commit()
    for task_id in ids:
        execute_task(task_id)
    credits.add(owner, PRICE + 3, note="x", request_id="partial-1", by_id=owner)
    states = sorted(reload(i).status for i in ids)
    assert states == ["ready", "waiting_credits", "waiting_credits"]


def test_a_strong_employee_costs_three_times_booked_once_and_given_back_once(crew):
    owner, _ = turn_on(crew.company_id)
    member = crew.hire()
    member.model_level = "strong"
    crew.work = broken
    task_id = crew.task(member)
    db.session.commit()

    assert execute_task(task_id) == "needs help"
    assert balance_of(owner) == 100 - 3 * PRICE
    assert [e.credits for e in entries(task_id)] == [-3 * PRICE]

    credits.give_back_ended()
    credits.give_back_ended()
    assert balance_of(owner) == 100
    assert sorted(e.kind for e in entries(task_id)) == ["booked", "given_back"]


def test_a_strong_employee_whose_work_reached_the_owner_keeps_the_price_booked(crew):
    from app.models.control import Approval

    owner, _ = turn_on(crew.company_id)
    member = crew.hire()
    member.model_level = "strong"
    task_id = crew.task(member)
    db.session.commit()
    execute_task(task_id)
    task = reload(task_id)
    db.session.add(
        Approval(
            company_id=crew.company_id,
            task_id=task_id,
            requested_by_id=member.id,
            summary="x",
            expires_at=now_utc() + timedelta(days=1),
            round=1,
            status="rejected",
            action={},
            data_origin="system",
        )
    )
    task.status = "cancelled"
    db.session.commit()

    credits.give_back_ended()

    assert balance_of(owner) == 100 - 3 * PRICE


class _NoKind:
    built_in = None


_no = _NoKind()


def test_every_kind_of_work_has_a_price_or_is_free_on_purpose(app, ctx):
    """The owner presses a button, or a role starts work by its own: each kind either has a price
    in ``catalog/credits/prices.json`` or is free on purpose. No price is for a kind that is
    gone."""
    import json

    kinds, buttons = set(), set()
    for file in (catalog_dir("agents")).glob("*.json"):
        for kind in json.loads(file.read_text("utf-8"))["task_types"]:
            kinds.add(kind["key"])
            if kind.get("button"):
                buttons.add(kind["key"])
    # Work that stands in no role file, because the owner asks the CEO for it (built in)
    from app.core.task_kinds import get_task_kind

    kinds |= {key for key in credits.prices() if (get_task_kind(key) or _no).built_in}
    free_on_purpose = {"org.morning_brief", "sm.morning_list"}
    # A price for an ability is for the part itself; the posts that use it come later (D174)

    priced = {key for key in credits.prices() if not key.startswith("ab.")}

    assert buttons - priced - free_on_purpose == set(), "a button kind without a price"
    assert priced - kinds == set(), "a price for a kind that no role has"
