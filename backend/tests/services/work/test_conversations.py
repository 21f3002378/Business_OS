"""S9-05: the talk about a piece of work, put together from the saved tasks and decisions."""

import json
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import event, select
from street import Street
from test_stock_report import TODAY

from app.core.history import Actor
from app.core.task_kinds import get_task_kind
from app.engine.catalog.paths import catalog_dir
from app.engine.tick import run_tick
from app.extensions import db
from app.models.control import Approval, Policy
from app.models.org import Member
from app.models.work import Task
from app.packs.inventory import position as position_module
from app.packs.inventory import restock as restock_module
from app.services.records import finance as finance_module
from app.services.talk import conversations
from app.services.work import approvals
from app.services.work.tasks import now_utc
from conftest import csrf_headers, login, make_company, make_staff, make_user

USER = Actor(kind="user", id="1")


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    for module in (position_module, restock_module, finance_module):
        monkeypatch.setattr(module, "today_in", lambda company: TODAY)


@pytest.fixture
def street(company_id, sent_jobs) -> Street:
    return Street(company_id, sent_jobs)


def names(street) -> dict[uuid.UUID, str]:
    members = db.session.scalars(select(Member).where(Member.company_id == street.company_id))
    return {member.id: member.display_name for member in members} | {None: "you"}


def waiting(street) -> Approval:
    """A sale, one minute of the clock and the worker: the request that results."""
    street.large_order()
    run_tick()
    street.work()
    return street.requests()[-1]


def talk(street, task_id, *, with_money=True):
    db.session.expire_all()
    return conversations.conversation(street.company_id, task_id, with_money=with_money)


def said(street, found) -> list[tuple]:
    who = names(street)
    return [(line.kind, who[line.from_id], who[line.to_id], line.text) for line in found.lines]


def results(street) -> dict[str, str]:
    """The headline of every finished part, by role."""
    return {
        role: tasks[-1].result["headline"]
        for role, tasks in street.tasks().items()
        if tasks[-1].parent_id and tasks[-1].status == "done"
    }


def test_a_whole_restock_reads_from_start_to_end(street):
    request = waiting(street)
    approvals.decide(street.company_id, request.id, "approve", actor=USER)

    found = talk(street, request.task_id)

    who = names(street)
    ceo, inventory, buying, money = (
        who[street.member(role).id]
        for role in ("ceo", "inventory_manager", "procurement_manager", "finance_manager")
    )
    answers = results(street)
    assert said(street, found) == [
        ("started", "you", ceo, "When a material drops to its reorder level, at most once a day"),
        (
            "asked",
            ceo,
            inventory,
            "Please look at the stock. What runs low, and what can we still make?",
        ),
        ("answered", inventory, ceo, answers["inventory_manager"]),
        ("asked", ceo, buying, "Please plan what to buy, from whom, and when it arrives."),
        ("answered", buying, ceo, answers["procurement_manager"]),
        ("asked", ceo, money, "Please check if there is enough money for this."),
        ("answered", money, ceo, answers["finance_manager"]),
        ("asked_owner", ceo, "you", request.summary),
        ("owner", "you", ceo, "Yes."),
        ("done", ceo, "you", "Ordered 2 items from 2 suppliers for ₹1,515."),
    ]
    assert [who[each] for each in found.member_ids] == [ceo, inventory, buying, money]
    assert len({line.key for line in found.lines}) == len(found.lines)


def test_a_part_leads_to_the_whole_talk(street):
    request = waiting(street)
    (part,) = street.tasks()["finance_manager"]

    assert talk(street, part.id).task.id == request.task_id


def test_a_no_and_its_reason_stand_in_the_talk(street):
    request = waiting(street)
    approvals.decide(street.company_id, request.id, "reject", actor=USER, reason="Too much")

    lines = said(street, talk(street, request.task_id))

    ceo = names(street)[street.member("ceo").id]
    assert lines[-2:] == [
        ("owner", "you", ceo, "No. Too much"),
        ("stopped", ceo, "you", 'You said no: "Too much". Nothing was done.'),
    ]


def test_a_change_brings_a_second_round(street):
    first = waiting(street)
    approvals.decide(street.company_id, first.id, "change", actor=USER, reason="Only the jars")
    street.work()

    found = talk(street, first.task_id)

    kinds = [line.kind for line in found.lines]
    assert kinds.count("asked_owner") == 2
    assert ("owner", "Please change it: Only the jars") in [(x.kind, x.text) for x in found.lines]
    changed = [line.kind for line in found.lines].index("owner")
    assert "asked_owner" in kinds[changed:]
    assert [line.at for line in found.lines] == sorted(line.at for line in found.lines)


def test_an_unanswered_request_is_a_note_not_a_word_of_the_owner(street):
    request = waiting(street)
    approvals.close_unanswered(now_utc() + timedelta(days=8))

    lines = talk(street, request.task_id).lines

    closed = next(line for line in lines if line.kind == "closed")
    assert closed.text == "Nobody answered within 7 days, so nothing was done."
    assert closed.from_id is None
    assert not [line for line in lines if line.kind == "owner"]


def test_done_by_a_rule_nobody_was_asked(street):
    db.session.add(
        Policy(
            company_id=street.company_id,
            tool_key="inv_order_supplies",
            applies_to="all",
            rule="allow",
            limit_amount_minor=1_000_000,
            data_origin="system",
        )
    )
    db.session.commit()
    request = waiting(street)

    lines = talk(street, request.task_id).lines

    assert request.status == "by_rule"
    assert [line.kind for line in lines][-2:] == ["closed", "done"]
    assert lines[-2].text == conversations.BY_RULE
    assert not [line for line in lines if line.kind == "asked_owner"]


def test_a_part_that_needs_help_says_why_and_the_next_one_is_not_asked_yet(
    street, app, monkeypatch
):
    monkeypatch.setitem(app.config, "LIMIT_CALLS_PER_DAY", 0)
    street.large_order()
    run_tick()
    street.work()
    top = street.tasks()["ceo"][0]

    lines = talk(street, top.id).lines

    assert [line.kind for line in lines] == ["started", "asked", "waits"]
    assert lines[-1].text.startswith("The limit of 0 AI calls per day is reached.")


def test_work_of_one_employee_alone(street):
    ceo = street.member("ceo")
    inventory = street.member("inventory_manager")
    task = Task(
        company_id=street.company_id,
        type="inv.stock_report",
        title="Stock report",
        assignee_id=inventory.id,
        created_by_kind="system",
        input={"because": "Every Monday at 8:00"},
        status="done",
        result={"headline": "Two materials run low."},
        data_origin="system",
    )
    db.session.add(task)
    db.session.commit()

    lines = said(street, talk(street, task.id))

    who = names(street)
    assert lines == [
        ("started", "you", who[inventory.id], "Every Monday at 8:00"),
        ("done", who[inventory.id], "you", "Two materials run low."),
    ]
    listed = conversations.list_conversations(street.company_id, with_money=True, member_id=ceo.id)
    assert task.id not in [each.task.id for each in listed.items]


def test_the_list_of_a_room_holds_the_work_in_which_somebody_of_it_helped(street):
    request = waiting(street)
    money = street.member("finance_manager")

    by_member = conversations.list_conversations(
        street.company_id, with_money=True, member_id=money.id
    )
    by_room = conversations.list_conversations(
        street.company_id, with_money=True, department_id=money.department_id
    )

    assert [each.task.id for each in by_member.items] == [request.task_id]
    assert [each.task.id for each in by_room.items] == [request.task_id]
    assert by_member.items[0].lines[-1].kind == "asked_owner"


def test_somebody_who_was_let_go_stays_in_the_talk(street):
    request = waiting(street)
    money = street.member("finance_manager")
    money.status = "retired"
    db.session.commit()

    assert money.id in talk(street, request.task_id).member_ids


def test_the_list_is_read_with_the_same_number_of_queries(street, app):
    def queries() -> int:
        count = []

        def counted(*args) -> None:
            count.append(1)

        event.listen(db.engine, "before_cursor_execute", counted)
        try:
            db.session.expire_all()
            conversations.list_conversations(street.company_id, with_money=True)
        finally:
            event.remove(db.engine, "before_cursor_execute", counted)
        return len(count)

    first = waiting(street)
    one = queries()
    approvals.decide(street.company_id, first.id, "reject", actor=USER)
    again = Task(
        company_id=street.company_id,
        type="inv.stock_report",
        title="Stock report",
        assignee_id=street.member("inventory_manager").id,
        created_by_kind="user",
        status="done",
        result={"headline": "Fine."},
        data_origin="system",
    )
    db.session.add(again)
    db.session.commit()

    assert queries() == one


# --- through the API ------------------------------------------------------------------------


def url(company_id, path: str) -> str:
    return f"/api/v1/companies/{company_id}{path}"


@pytest.fixture
def asked(app, owner_client, owner_id, sent_jobs):
    """A restock that waits for the owner, seen from the browser."""
    company_id = make_company(app, owner_id)
    with app.app_context():
        task_id = waiting(Street(company_id, sent_jobs)).task_id
        db.session.remove()
    return company_id, task_id


def test_the_owner_reads_the_talk(owner_client, asked):
    company_id, task_id = asked

    found = owner_client.get(url(company_id, f"/tasks/{task_id}/conversation")).get_json()
    listed = owner_client.get(url(company_id, "/conversations")).get_json()

    assert found["lines"][-1]["kind"] == "asked_owner"
    (request,) = owner_client.get(url(company_id, "/approvals?status=pending")).get_json()[
        "approvals"
    ]
    assert found["lines"][-1]["text"] == request["summary"]
    assert not [line for line in found["lines"] if line["hidden"]]
    assert [each["task_id"] for each in listed["conversations"]] == [str(task_id)]
    assert listed["conversations"][0]["last_line"]["kind"] == "asked_owner"
    assert listed["next_cursor"] is None


def test_staff_read_who_asked_whom_but_no_amount(app, client, asked):
    company_id, task_id = asked
    make_staff(app, company_id)
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    login(client, "staff@example.com")

    found = client.get(url(company_id, f"/tasks/{task_id}/conversation")).get_json()
    listed = client.get(url(company_id, "/conversations")).get_json()

    assert "₹" not in str(found) and "₹" not in str(listed)
    assert [line["kind"] for line in found["lines"]][:3] == ["started", "asked", "answered"]
    assert found["lines"][1]["text"].startswith("Please look at the stock.")
    hidden = [line for line in found["lines"] if line["hidden"]]
    assert {line["kind"] for line in hidden} == {"answered", "asked_owner"}
    assert {line["text"] for line in hidden} == {None}


def test_another_company_sees_nothing(app, client, asked):
    company_id, task_id = asked
    other = make_user(app, "bob@example.com")
    bobs = make_company(app, other, name="Bob's")
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    login(client, "bob@example.com")

    assert client.get(url(company_id, "/conversations")).status_code == 404
    assert client.get(url(company_id, f"/tasks/{task_id}/conversation")).status_code == 404
    assert client.get(url(bobs, f"/tasks/{task_id}/conversation")).status_code == 404
    assert client.get(url(bobs, "/conversations")).get_json()["conversations"] == []


def test_every_step_of_every_process_has_a_fixed_question():
    for file in sorted((catalog_dir("workflows")).glob("*.json")):
        for step in json.loads(file.read_text("utf-8"))["steps"]:
            if "task_type" not in step:  # a machine job, a wait or another workflow asks no one
                continue
            kind = get_task_kind(step["task_type"])
            assert kind and kind.asks, f"{file.name}: {step['task_type']}"
