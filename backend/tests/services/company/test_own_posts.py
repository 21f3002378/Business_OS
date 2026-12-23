"""S47-06: your own post as a form, the strict check, the boss by code and the receiver
``own.result`` (D305). The stand-in model only; nothing is sent (D103)."""

from __future__ import annotations

import ast
import re
import uuid

import pytest
from own_posts_data import EXAMPLES, design, make_plan, stand_in
from sqlalchemy import func, select

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.engine.execution import execute_task
from app.extensions import db
from app.models.history import AuditEntry
from app.models.org import Member
from app.models.work import RunStep, Task
from app.models.workforce import EmployeeSpec
from app.services.company import definitions, own_posts, posts
from app.services.company.specs import check_names
from app.services.work import asking, tasks
from conftest import REPO_DIR, make_company

BACKEND = REPO_DIR / "backend"


@pytest.fixture
def owner(owner_id) -> Actor:
    return Actor(kind="user", id=str(owner_id))


@pytest.fixture
def plan(company_id, owner) -> str:
    return make_plan(company_id, owner)


def _saved(company_id, owner, plan, **changes):
    row = own_posts.save(company_id, None, design(plan) | changes, actor=owner)
    db.session.commit()
    return row


def test_a_design_becomes_a_job_description_that_loads_like_a_file(company_id, owner, plan):
    row = _saved(company_id, owner, plan)

    assert (row.key, row.version, row.state) == ("own_1", 1, "draft")
    doc = own_posts.design_of(row)
    # Code made the keys of the sorts and pinned the text plan's version
    keys = [each["key"] for each in doc.works[0].settings["sorts"]]
    assert keys == ["price_question", "order", "complaint", "other"]
    assert doc.works[1].settings == {"plan": plan, "plan_version": 1}
    assert [each.right[0]["sort"] for each in doc.examples] == [e[1] for e in EXAMPLES]

    job = own_posts.job_of(company_id, doc, "own_1", 1)
    again = EmployeeSpecDoc.model_validate(job.model_dump(mode="json"))
    check_names(again)
    assert again.role == "own_1" and again.tools == []
    assert [work.key for work in again.task_types] == ["ab.sort.own_1_1", "ab.write.own_1_2"]
    assert all(work.settings["to"] == own_posts.RECEIVER for work in again.task_types)
    assert again.task_types[0].settings["owner_always"] == ["complaint"]
    assert again.task_types[1].button == "Ask for: Write a reply"
    assert "Sending anything. The owner sends." in again.out_of_scope
    assert "Offering a discount." in again.out_of_scope


@pytest.mark.parametrize(
    ("what", "change", "words"),
    [
        (
            "an ability that does not exist",
            {"works": [{"ability": "ab.fly", "title": "Fly", "settings": {}}]},
            "is not one of the kinds of work",
        ),
        (
            "a pack ability",
            {"works": [{"ability": "ab.plan_steps", "title": "Plan", "settings": {}}]},
            "is not one of the kinds of work",
        ),
        ("a tool", {"tools": ["send_message"]}, "tools"),
        (
            "code in the settings",
            {"works": [{"ability": "ab.answer", "title": "Answer", "settings": {"code": "x"}}]},
            "code",
        ),
    ],
    ids=["unknown", "pack", "tool", "code"],
)
def test_an_unknown_ability_a_pack_ability_or_a_tool_is_refused(
    company_id, owner, plan, what, change, words
):
    asked = design(plan, examples=0, then=False) | change
    with pytest.raises(AppError) as refused:
        own_posts.save(company_id, None, asked, actor=owner)
    assert refused.value.status == 422
    assert words in refused.value.message
    assert definitions.newest(company_id, "post", "own_1") is None


def test_a_department_outside_the_fixed_list_is_refused(company_id, owner, plan):
    with pytest.raises(AppError) as refused:
        own_posts.save(company_id, None, design(plan) | {"department": "pirates"}, actor=owner)
    assert "is not one of the departments" in refused.value.message


def test_the_boss_is_chosen_by_code_and_the_post_is_never_a_contact(company_id, owner, plan):
    head = posts.head_of(company_id)
    assert own_posts.boss(company_id, "customer_support").id == head.id
    # A held lead of the department is the boss
    lead = posts.holder_of(company_id, "sales_manager") or posts.add_ai_post(
        company_id, "sales_manager", name=None, actor=owner
    )
    db.session.commit()
    assert own_posts.boss(company_id, "sales").id == lead.id
    # A boss in the design is refused: it is not a field of the form
    with pytest.raises(AppError):
        own_posts.save(company_id, None, design(plan) | {"reports_to": str(lead.id)}, actor=owner)
    row = _saved(company_id, owner, plan)
    card = own_posts.card(company_id, row.key)
    assert card["reports_to"]["member_id"] == head.id
    page = own_posts.form_of_the_page(company_id)
    sales = next(each for each in page["departments"] if each["key"] == "sales")
    assert sales["reports_to"]["member_id"] == lead.id


def test_a_secret_in_a_line_is_refused(company_id, owner, plan):
    asked = design(plan) | {"lines": ["The wifi password is hunter2"]}
    with pytest.raises(AppError) as refused:
        own_posts.save(company_id, None, asked, actor=owner)
    assert "secret" in refused.value.message


def test_a_schedule_only_for_a_writing_work_with_lines(company_id, owner, plan):
    only_sort = design(plan, examples=0, then=False)
    only_sort["works"] = only_sort["works"][:1]
    with pytest.raises(AppError) as refused:
        own_posts.save(company_id, None, only_sort | {"schedule": "every_monday"}, actor=owner)
    assert "Only a writing work" in refused.value.message
    with pytest.raises(AppError) as no_lines:
        own_posts.save(
            company_id, None, design(plan) | {"schedule": "every_monday", "lines": []}, actor=owner
        )
    assert "lines" in no_lines.value.message
    row = _saved(company_id, owner, plan, schedule="every_monday")
    job = own_posts.job_of(company_id, own_posts.design_of(row), row.key, row.version)
    assert [(s.cron, s.task_type) for s in job.schedules] == [("0 9 * * 1", "ab.write.own_1_2")]


def test_an_own_list_that_the_company_does_not_have_is_refused(company_id, owner, plan):
    asked = design(plan)
    asked["works"][1]["settings"] = {"plan": "own_nothing_here"}
    with pytest.raises(AppError) as refused:
        own_posts.save(company_id, None, asked, actor=owner)
    assert "There is no text plan" in refused.value.message


def _counts(company_id) -> dict[str, int]:
    found = {}
    for table in db.metadata.sorted_tables:
        if "company_id" in table.c:
            found[table.name] = db.session.scalar(
                select(func.count()).select_from(table).where(table.c.company_id == company_id)
            )
    return found


def test_saving_changes_no_member_and_no_job_description(company_id, owner, plan):
    before = _counts(company_id)
    row = _saved(company_id, owner, plan)
    second = own_posts.save(
        company_id, row.key, design(plan) | {"title": "Reply helper"}, actor=owner
    )
    db.session.commit()

    after = _counts(company_id)
    changed = {name for name in after if after[name] != before[name]}
    assert changed <= {"definitions", "audit_log", "events"}
    assert after["members"] == before["members"]
    assert after["employee_specs"] == before["employee_specs"]
    assert (second.version, second.state) == (2, "draft")
    assert definitions.version_of(company_id, "post", row.key, 1).state == "retired"


def _passed(company_id, row) -> None:
    """A version whose examples passed (the exam itself is tested in test_own_exam.py)."""
    row.exam = {"right": 5, "tried": 5, "dangerous": 0, "on": "2026-12-23", "passed": True}
    db.session.commit()


def _added(company_id, owner, plan, **changes) -> Member:
    row = _saved(company_id, owner, plan, **changes)
    _passed(company_id, row)
    member = own_posts.add(company_id, row.key, row.version, actor=owner)
    db.session.commit()
    return member


def test_a_sort_then_write_makes_the_reply_task_with_the_sort(company_id, owner, plan, monkeypatch):
    stand_in(monkeypatch)
    member = _added(company_id, owner, plan)
    head = posts.head_of(company_id)
    text = EXAMPLES[0][0]

    task, is_new = asking.ask(company_id, head.id, "ab.sort.own_1_1", actor=owner, text=text)
    db.session.commit()
    assert is_new and task.assignee_id == member.id and task.input == {"text": text}
    assert execute_task(task.id) == "done"
    db.session.expire_all()
    sorted_task = tasks.get_task(company_id, task.id)
    assert sorted_task.result["sort"] == "price_question"
    reply = db.session.get(Task, uuid.UUID(sorted_task.result["then_task_id"]))
    assert reply.type == "ab.write.own_1_2"
    assert reply.input == {"text": text, "sorted_as": "Price question"}
    assert execute_task(reply.id) == "done"
    db.session.expire_all()
    written = tasks.get_task(company_id, reply.id).result
    assert written["text"] == EXAMPLES[0][4]
    assert written["used"] == {"text": f"{plan}@1"}
    # A second message makes a second task, never the first one again
    again, is_new = asking.ask(company_id, head.id, "ab.sort.own_1_1", actor=owner, text="Hi")
    assert is_new and again.id != task.id


def test_a_message_is_only_for_the_work_of_an_own_post(company_id, owner, plan):
    _added(company_id, owner, plan)
    head = posts.head_of(company_id)
    with pytest.raises(AppError) as refused:
        asking.ask(company_id, head.id, "org.talk", actor=owner, text="Hello")
    assert refused.value.status in (409, 422)


def test_a_pasted_message_is_sent_only_with_the_ai_agreement(app, ctx, owner_id, monkeypatch):
    """A real company (not a sample): the message reaches no model before the owner's yes."""
    company_id = make_company(app, owner_id, name="Real Shop", is_sample=False)
    owner = Actor(kind="user", id=str(owner_id))
    asked = stand_in(monkeypatch)
    plan = make_plan(company_id, owner)
    member = _added(company_id, owner, plan)

    task, _ = asking.ask_member(
        company_id, member.id, "ab.sort.own_1_1", actor=owner, text=EXAMPLES[0][0]
    )
    db.session.commit()
    assert execute_task(task.id) == "needs help"
    db.session.expire_all()
    assert (
        "The AI may not read this company yet" in tasks.get_task(company_id, task.id).status_reason
    )
    assert asked == []
    model_steps = (
        select(func.count())
        .select_from(RunStep)
        .where(RunStep.company_id == company_id, RunStep.kind == "model")
    )
    assert db.session.scalar(model_steps) == 0
    # And the exam is refused before any task is made
    row = definitions.newest(company_id, "post", "own_1")
    with pytest.raises(AppError) as refused:
        own_posts.test(company_id, "own_1", row.version, actor=owner)
    assert refused.value.code in ("ai_not_allowed", "not_a_draft")


def test_the_result_stays_on_the_card_and_nothing_is_sent(company_id, owner, plan, monkeypatch):
    stand_in(monkeypatch)
    member = _added(company_id, owner, plan)
    before = _counts(company_id)
    task, _ = asking.ask_member(company_id, member.id, "ab.write.own_1_2", actor=owner, text="Hi")
    db.session.commit()
    assert execute_task(task.id) == "done"
    after = _counts(company_id)
    changed = {name for name in after if after[name] != before[name]}
    assert changed <= {"tasks", "runs", "run_steps", "audit_log", "events", "credit_entries"}
    kept = db.session.scalar(
        select(AuditEntry).where(
            AuditEntry.company_id == company_id, AuditEntry.action == "own.result_kept"
        )
    )
    assert kept is not None
    # The receiver's code imports no way to send anything
    source = (BACKEND / "app" / "services" / "company" / "own_posts.py").read_text("utf-8")
    imported = {
        name.name.split(".")[0]
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Import | ast.ImportFrom)
        for name in (node.names if isinstance(node, ast.Import) else [ast.alias(node.module or "")])
    }
    assert not imported & {"requests", "httpx", "urllib", "smtplib", "aiohttp"}
    assert (
        db.session.scalar(
            select(func.count())
            .select_from(EmployeeSpec)
            .where(EmployeeSpec.member_id == member.id)
        )
        == 1
    )


def test_no_trade_word_in_the_own_post_code():
    words = re.compile(
        r"candle|wax|wick|fragrance|kumudini|\breels?\b|footage|\bshorts\b|podcasts?|\bstor(y|ies)\b",
        re.IGNORECASE,
    )
    found = [
        f"{path}:{number}"
        for path in (
            "app/services/company/own_posts.py",
            "app/workforce/own_exam.py",
            "catalog/abilities/own_posts.json",
        )
        for number, line in enumerate((BACKEND / path).read_text("utf-8").splitlines(), 1)
        if words.search(line)
    ]
    assert found == []
