"""S47-08: an own post in the company. Added only after its examples passed, on probation (D82);
a new version is used by the owner's press; every place that read a job file by its post key
works for a post that is not a file. The stand-in model only (D103)."""

from __future__ import annotations

import pytest
from own_posts_data import EXAMPLES, SORTS, design, make_plan, stand_in
from sqlalchemy import select

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.history import AuditEntry
from app.models.org import Member
from app.models.work import Task
from app.models.workforce import EmployeeSpec
from app.services.accounts import app_settings
from app.services.company import definitions, employees, own_posts, posts
from app.services.company.specs import job_for_member
from app.services.work import asking, credits, job_card, job_feedback, tasks
from app.services.work.task_history import version_line


@pytest.fixture
def owner(owner_id) -> Actor:
    return Actor(kind="user", id=str(owner_id))


@pytest.fixture
def plan(company_id, owner) -> str:
    return make_plan(company_id, owner)


def _saved(company_id, owner, asked):
    row = own_posts.save(company_id, None, asked, actor=owner)
    db.session.commit()
    return row


def _passed(row) -> None:
    """A version whose examples passed (the exam itself is tested in test_own_exam.py)."""
    row.exam = {"right": 5, "tried": 5, "dangerous": 0, "on": "2026-12-23", "passed": True}
    db.session.commit()


def _added(company_id, owner, asked) -> Member:
    row = _saved(company_id, owner, asked)
    _passed(row)
    member = own_posts.add(company_id, row.key, row.version, actor=owner)
    db.session.commit()
    return member


def _second_version(company_id, owner, plan, key: str):
    """Version 2: "Other" is now "Something else"."""
    changed = design(plan)
    changed["works"][0]["settings"]["sorts"] = [
        *SORTS[:3],
        {"label": "Something else", "means": "anything else"},
    ]
    row = own_posts.save(company_id, key, changed, actor=owner)
    db.session.commit()
    return row


def _audited(company_id, action: str) -> list[AuditEntry]:
    return list(
        db.session.scalars(
            select(AuditEntry).where(
                AuditEntry.company_id == company_id, AuditEntry.action == action
            )
        )
    )


def test_only_a_passed_version_can_be_added_and_it_starts_on_probation(company_id, owner, plan):
    row = _saved(company_id, owner, design(plan))
    with pytest.raises(AppError) as refused:
        own_posts.add(company_id, row.key, row.version, actor=owner)
    assert refused.value.status == 422
    assert "until all your examples are right" in refused.value.message
    assert posts.holder_of(company_id, row.key) is None

    _passed(row)
    member = own_posts.add(company_id, row.key, row.version, actor=owner)
    db.session.commit()
    head = posts.head_of(company_id)
    assert (member.kind, member.role_key, member.status) == ("ai", "own_1", "probation")
    assert member.title == "Instagram reply helper" and not member.owner_contact
    assert member.reports_to_id == head.id
    spec = db.session.get(EmployeeSpec, member.current_spec_id)
    assert spec.created_by == "own:own_1:1"
    assert definitions.version_of(company_id, "post", "own_1", 1).state == "probation"
    (added,) = [
        each for each in _audited(company_id, "post.added") if each.target_id == str(member.id)
    ]
    assert added.details["own"] is True and added.details["version"] == 1
    # The post is held now: a second add is refused
    with pytest.raises(AppError) as taken:
        own_posts.add(company_id, row.key, row.version, actor=owner)
    assert taken.value.status == 409
    # The owner ends the probation: the version is in use for good
    employees.take_step(company_id, member.id, "end_probation", actor=owner)
    db.session.commit()
    assert definitions.version_of(company_id, "post", "own_1", 1).state == "active"


def test_use_a_new_version_puts_the_post_back_on_probation_and_keeps_the_old_spec(
    company_id, owner, plan
):
    member = _added(company_id, owner, design(plan))
    employees.take_step(company_id, member.id, "end_probation", actor=owner)
    db.session.commit()
    first_spec = member.current_spec_id

    second = _second_version(company_id, owner, plan, member.role_key)
    # A version that did not pass cannot be used
    with pytest.raises(AppError):
        own_posts.use(company_id, "own_1", second.version, actor=owner)
    _passed(second)
    own_posts.use(company_id, "own_1", second.version, actor=owner)
    db.session.commit()
    db.session.expire_all()

    member = db.session.get(Member, member.id)
    assert member.status == "probation"
    assert member.current_spec_id != first_spec
    old = db.session.get(EmployeeSpec, first_spec)
    new = db.session.get(EmployeeSpec, member.current_spec_id)
    assert (old.status, old.created_by) == ("retired", "own:own_1:1")
    assert new.created_by == "own:own_1:2"
    sorts = EmployeeSpecDoc.model_validate(new.spec).task_types[0].settings["sorts"]
    assert [each["key"] for each in sorts][-1] == "something_else"
    assert definitions.version_of(company_id, "post", "own_1", 1).state == "retired"
    assert definitions.version_of(company_id, "post", "own_1", 2).state == "probation"
    assert len(_audited(company_id, "post.version_used")) == 1
    # The same version again is refused
    with pytest.raises(AppError) as again:
        own_posts.use(company_id, "own_1", second.version, actor=owner)
    assert again.value.status == 409


def test_a_task_made_before_use_runs_with_the_old_version(company_id, owner, plan, monkeypatch):
    stand_in(monkeypatch)
    member = _added(company_id, owner, design(plan, then=False))
    # "Hi" is sorted as "other", a sort only version 1 has
    before, _ = asking.ask_member(company_id, member.id, "ab.sort.own_1_1", actor=owner, text="Hi")
    db.session.commit()
    assert before.spec_version == 1

    second = _second_version(company_id, owner, plan, member.role_key)
    _passed(second)
    own_posts.use(company_id, "own_1", second.version, actor=owner)
    db.session.commit()

    assert execute_task(before.id) == "done"
    db.session.expire_all()
    done = tasks.get_task(company_id, before.id)
    assert done.result["sort"] == "other"
    assert version_line(done) == "Version 1 of your own post, tested with your 5 examples on 23 Dec"
    after, _ = asking.ask_member(
        company_id, member.id, "ab.sort.own_1_1", actor=owner, text=EXAMPLES[0][0]
    )
    assert after.spec_version == 2


def test_the_job_card_job_feedback_and_catalog_work_for_an_own_post(
    company_id, owner, plan, monkeypatch
):
    stand_in(monkeypatch)
    member = _added(company_id, owner, design(plan))

    # specs.job_for_member: the job description of the version in use
    job = job_for_member(member)
    assert (job.role, job.version, job.tools) == ("own_1", 1, [])

    # The job card: our fixed lines and the design's "never" are locked
    card = job_card.card_of(company_id, member.id)
    assert card.mission == design(plan)["does"]
    assert "Sending anything. The owner sends." in card.locked_limits
    assert "Offering a discount." in card.locked_limits
    assert card.may_use == ["Sort a message", "Write a reply"]
    changed = job_card.change_card(
        company_id,
        member.id,
        mission=card.mission,
        duties=[*card.duties, "Keep replies short."],
        own_limits=["Never write in capitals."],
        actor=owner,
    )
    db.session.commit()
    assert changed.own_limits == ["Never write in capitals."]
    default = job_card.back_to_default(company_id, member.id, actor=owner)
    db.session.commit()
    assert default.own_limits == [] and default.duties == card.duties

    # The job feedback: the CEO proposes, code applies with the tools of the current job
    done, _ = asking.ask_member(company_id, member.id, "ab.write.own_1_2", actor=owner, text="Hi")
    db.session.commit()
    assert execute_task(done.id) == "done"
    started = job_feedback.propose(company_id, done.id, "The reply was too long.", actor=owner)
    db.session.commit()
    assert started.task_id is not None

    def proposes(request, route):
        return {"changes": [{"op": "add_duty", "text": "Keep replies short.", "reason": "long"}]}

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(proposes))
    assert execute_task(started.task_id) == "done"
    db.session.expire_all()
    applied = job_feedback.apply(company_id, started.task_id, actor=owner)
    db.session.commit()
    assert "Keep replies short." in applied.duties

    # The catalogue: the own post is there, held, and never "who does" a file's work
    post = posts.get_post(company_id, "own_1")
    assert post.own and post.version == 1 and post.holder == "ai"
    assert post.title == "Instagram reply helper" and post.offered_as_ai
    assert post.tested == ("Passed: 5 of 5, 23 Dec",)
    assert posts.who_does(company_id, "ab.sort.own_1_1") is None
    assert posts.job_of(company_id, "own_1").role == "own_1"
    assert posts.processes_needing("own_1", ["quote"]) == []
    assert [each.key for each in posts.catalogue(company_id)].count("own_1") == 1


def test_mark_a_person_for_an_own_post_that_did_not_pass(company_id, owner, plan):
    row = _saved(company_id, owner, design(plan))
    assert not own_posts.passed(row.exam)

    person = posts.mark_person(company_id, row.key, name="Neha Verma", actor=owner)
    db.session.commit()
    assert (person.kind, person.role_key, person.display_name) == ("human", "own_1", "Neha Verma")
    assert person.reports_to_id == posts.head_of(company_id).id
    assert posts.get_post(company_id, "own_1").holder == "human"
    # Nothing in use: the design stays a draft, and the AI can not be added beside the person
    assert definitions.version_of(company_id, "post", "own_1", 1).state == "draft"
    _passed(row)
    with pytest.raises(AppError) as taken:
        own_posts.add(company_id, row.key, row.version, actor=owner)
    assert taken.value.status == 409


def _credits_on(company_id) -> int:
    owner = credits.owner_of(company_id)
    app_settings.put("credits_on", True, by_id=owner)
    app_settings.put("start_credits", 100, by_id=owner)
    db.session.commit()
    return owner


def test_the_credit_cap_stops_the_post_and_not_the_others(company_id, owner, plan, monkeypatch):
    stand_in(monkeypatch)
    capped = _added(company_id, owner, design(plan, then=False) | {"credits_a_month": 1})
    other = _added(company_id, owner, design(plan, then=False) | {"title": "Second reply helper"})
    assert other.role_key == "own_2"
    _credits_on(company_id)

    first, _ = asking.ask_member(
        company_id, capped.id, "ab.sort.own_1_1", actor=owner, text=EXAMPLES[0][0]
    )
    db.session.commit()
    assert execute_task(first.id) == "done"

    second, _ = asking.ask_member(
        company_id, capped.id, "ab.sort.own_1_1", actor=owner, text=EXAMPLES[1][0]
    )
    db.session.commit()
    assert execute_task(second.id) == "skipped"
    db.session.expire_all()
    waiting = tasks.get_task(company_id, second.id)
    assert waiting.status == credits.WAITING
    assert waiting.status_reason == "Instagram reply helper used its 1 credits of this month."

    # The other post, without a cap, works on
    theirs, _ = asking.ask_member(
        company_id, other.id, "ab.sort.own_2_1", actor=owner, text=EXAMPLES[0][0]
    )
    db.session.commit()
    assert execute_task(theirs.id) == "done"


def test_the_owner_asks_an_own_post_through_the_ceo(company_id, owner, plan, monkeypatch):
    stand_in(monkeypatch)
    member = _added(company_id, owner, design(plan, then=False))
    head = posts.head_of(company_id)
    assert member.reports_to_id == head.id

    # The CEO offers the post's work as a button (D43)
    offered = [
        (each.work.key, each.work.button)
        for each in asking.requests_to(head)
        if each.done_by.id == member.id
    ]
    assert offered == [
        ("ab.sort.own_1_1", "Ask for: Sort a message"),
        ("ab.write.own_1_2", "Ask for: Write a reply"),
    ]

    task, is_new = asking.ask_member(
        company_id, member.id, "ab.sort.own_1_1", actor=owner, text=EXAMPLES[2][0]
    )
    db.session.commit()
    assert is_new and task.assignee_id == member.id
    assert task.input == {"text": EXAMPLES[2][0]}
    assert execute_task(task.id) == "done"
    db.session.expire_all()
    assert tasks.get_task(company_id, task.id).result["sort"] == "complaint"
    # Too long a message is refused, and no task is made
    count = db.session.query(Task).filter(Task.company_id == company_id).count()
    with pytest.raises(AppError):
        asking.ask_member(company_id, member.id, "ab.sort.own_1_1", actor=owner, text="x" * 4001)
    assert db.session.query(Task).filter(Task.company_id == company_id).count() == count
