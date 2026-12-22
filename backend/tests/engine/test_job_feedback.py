"""S18-10: "This was wrong": the CEO proposes a better job card; nothing changes without a yes."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from test_admin import room  # noqa: F401  (the fixture is used by name)

from app.core.errors import AppError, ValidationFailedError
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.extensions import db
from app.models.org import Member
from app.models.work import Task
from app.services.work import job_card, job_feedback, tasks
from shop import USER


def stock_manager(company_id) -> Member:
    return db.session.scalar(
        select(Member).where(
            Member.company_id == company_id, Member.role_key == "inventory_manager"
        )
    )


def finished_work(company_id, who: Member) -> Task:
    task, _ = tasks.create_task(
        company_id, type="inv.stock_report", title="Stock report", member=who, actor=USER
    )
    task.status, task.result = "done", {"headline": "Candles are low."}
    db.session.commit()
    return task


def script(monkeypatch, changes):
    asked = []

    def answer(request, route):
        asked.append(request)
        if "changes" in request.output_schema["properties"]:
            return {"changes": changes}
        return fill(request.output_schema)

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(answer))
    return asked


def run_proposal(started) -> Task:
    execute_task(started.task_id)
    return db.session.get_one(Task, started.task_id)


def test_two_changes_then_yes_makes_a_new_version_and_names_the_task(money, monkeypatch):
    who = stock_manager(money.company_id)
    done = finished_work(money.company_id, who)
    script(
        monkeypatch,
        [
            {
                "op": "add_duty",
                "number": 0,
                "text": "Say how many days of stock are left",
                "reason": "Too vague",
            },
            {
                "op": "add_limit",
                "number": 0,
                "text": "Never guess a number",
                "reason": "It guessed",
            },
        ],
    )
    before = job_card.card_of(money.company_id, who.id)

    started = job_feedback.propose(
        money.company_id, done.id, "The report was too vague.", actor=USER
    )
    assert started.mode == "ai"
    task = run_proposal(started)
    assert task.status == "done", task.status_reason
    # Nothing has changed before the yes
    assert job_card.card_of(money.company_id, who.id).duties == before.duties

    job_feedback.apply(money.company_id, task.id, actor=USER)

    after = job_card.card_of(money.company_id, who.id)
    assert after.duties == [*before.duties, "Say how many days of stock are left"]
    assert after.own_limits == [*before.own_limits, "Never guess a number"]
    with pytest.raises(AppError) as again:
        job_feedback.apply(money.company_id, task.id, actor=USER)
    assert again.value.code == "already_answered"


def test_a_change_that_breaks_a_rule_is_dropped(money):
    who = stock_manager(money.company_id)
    card = job_card.card_of(money.company_id, who.id)
    tools = ["inv_stock_report"]

    plan = job_feedback.apply_to_card(
        card,
        tools,
        [
            {"op": "add_limit", "number": 0, "text": card.locked_limits[0], "reason": "x"},
            {
                "op": "add_duty",
                "number": 0,
                "text": "Use the inv_stock_report tool daily",
                "reason": "x",
            },
            {"op": "add_duty", "number": 0, "text": "A fine new duty", "reason": "ok"},
            {"op": "change_duty", "number": 99, "text": "Never looked at", "reason": "x"},
        ],
    )

    # At most three are looked at; of those, only the fine duty is kept
    assert [each["text"] for each in plan.kept] == ["A fine new duty"]
    assert plan.dropped == 2


def test_no_leaves_the_card_as_it_was(money, monkeypatch):
    who = stock_manager(money.company_id)
    done = finished_work(money.company_id, who)
    script(monkeypatch, [{"op": "add_duty", "number": 0, "text": "Be brief", "reason": "Long"}])
    before = job_card.card_of(money.company_id, who.id)
    task = run_proposal(job_feedback.propose(money.company_id, done.id, "Too long.", actor=USER))

    job_feedback.dismiss(money.company_id, task.id, actor=USER)

    assert job_card.card_of(money.company_id, who.id).duties == before.duties
    with pytest.raises(AppError):
        job_feedback.apply(money.company_id, task.id, actor=USER)


def test_without_the_agreement_no_model_is_asked(money, monkeypatch):
    who = stock_manager(money.company_id)
    done = finished_work(money.company_id, who)
    asked = script(monkeypatch, [])
    monkeypatch.setattr(job_feedback, "ai_may_read", lambda company_id, tier: False)

    started = job_feedback.propose(money.company_id, done.id, "Wrong.", actor=USER)

    assert (started.mode, started.task_id, started.member_id) == ("by_hand", None, who.id)
    assert asked == []


def test_only_finished_work_of_an_ai_employee_can_be_marked(money):
    who = stock_manager(money.company_id)
    task, _ = tasks.create_task(
        money.company_id, type="inv.stock_report", title="Open", member=who, actor=USER
    )
    with pytest.raises(AppError) as error:
        job_feedback.propose(money.company_id, task.id, "Wrong", actor=USER)
    assert error.value.code == "not_markable"
    with pytest.raises(ValidationFailedError):
        job_feedback.propose(money.company_id, task.id, "  ", actor=USER)


def test_staff_cannot_press_it(app, money):
    from talking import Browser

    from conftest import make_staff

    make_staff(app, money.company_id)
    staff = Browser(app, "staff@example.com")
    url = f"/api/v1/companies/{money.company_id}/tasks/{money.company_id}/wrong"
    assert staff.post(url, {"words": "no"}).status_code == 403


def test_wrong_ability_work_is_kept_as_a_case_with_names_hidden(money):
    from app.models.forms import WrongResult
    from app.services.records.contacts import create_contact

    create_contact(money.company_id, kind="customer", name="Asha Verma", actor=USER)
    who = stock_manager(money.company_id)
    task, _ = tasks.create_task(
        money.company_id,
        type="ab.fill_form.order",
        title="Order",
        member=who,
        actor=USER,
        input={"given": {"texts": [{"by": "client", "text": "I am Asha Verma, call 9876543210"}]}},
    )
    task.status, task.result = "done", {"values": {"what": {"words": "Asha Verma wants a reel"}}}
    db.session.commit()

    job_feedback.propose(money.company_id, task.id, "It mixed up Asha Verma", actor=USER)

    kept = db.session.scalars(select(WrongResult)).one()
    shown = str(kept.given) + str(kept.result) + kept.words
    assert "Asha" not in shown and "9876543210" not in shown
    assert kept.work == "ab.fill_form.order" and kept.role == "inventory_manager"
    assert kept.is_sample is True  # the company of the tests is a sample one


def test_other_work_keeps_no_case(money):
    from app.models.forms import WrongResult

    job_feedback.propose(
        money.company_id,
        finished_work(money.company_id, stock_manager(money.company_id)).id,
        "Too vague",
        actor=USER,
    )
    assert db.session.scalars(select(WrongResult)).all() == []


def test_the_export_takes_sample_companies_only(app, money, tmp_path, monkeypatch):
    import json

    from app.cli import posts as cli_posts
    from app.models.forms import WrongResult

    monkeypatch.setattr(cli_posts, "EVALS", tmp_path)
    (tmp_path / "posts").mkdir()
    for sample in (True, False):
        task = finished_work(money.company_id, stock_manager(money.company_id))
        db.session.add(
            WrongResult(
                company_id=money.company_id,
                task_id=task.id,
                role="inventory_manager",
                work="ab.x",
                given={},
                result={},
                words="wrong",
                is_sample=sample,
                data_origin="entered",
            )
        )
    db.session.commit()

    out = app.test_cli_runner().invoke(cli_posts.export_wrong_command, ["inventory_manager"])
    cases = json.loads((tmp_path / "posts" / "inventory_manager.wrong.json").read_text("utf-8"))
    assert len(cases["cases"]) == 1 and "1 of real companies not exported" in out.output


def test_the_control_room_lists_wrong_results_by_post_without_company_names(money):
    """S34-04: the admin's list, newest first, filtered by post; samples and real."""
    from app.models.company import Company
    from app.models.forms import WrongResult

    for role, sample in (("receptionist", True), ("inventory_manager", False)):
        task = finished_work(money.company_id, stock_manager(money.company_id))
        db.session.add(
            WrongResult(
                company_id=money.company_id,
                task_id=task.id,
                role=role,
                work="ab.fill_form.order",
                given={},
                result={},
                words=f"wrong for {role}",
                is_sample=sample,
                data_origin="entered",
            )
        )
    db.session.commit()

    rows = job_feedback.wrong_across_companies()
    assert [row["role"] for row in rows] == ["inventory_manager", "receptionist"]
    assert {"role", "work", "on", "is_sample", "words", "task"} == set(rows[0])
    name = db.session.get(Company, money.company_id).name
    assert name not in str(rows)
    only = job_feedback.wrong_across_companies("receptionist")
    assert [(row["is_sample"], row["words"]) for row in only] == [(True, "wrong for receptionist")]
    assert job_feedback.roles_marked_wrong() == ["inventory_manager", "receptionist"]


def test_only_an_admin_sees_the_wrong_results(app, room):  # noqa: F811
    from test_admin import BASE, client_of, open_room

    client, _ = open_room(app, room)
    answer = client.get(f"{BASE}/admin/wrong-results?role=receptionist")
    assert answer.status_code == 200 and set(answer.get_json()) == {"rows", "roles"}
    assert client_of(app, "owner@example.com").get(f"{BASE}/admin/wrong-results").status_code == 404
