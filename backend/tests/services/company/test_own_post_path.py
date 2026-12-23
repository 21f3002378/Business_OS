"""S47-11: the whole path of an own post with the stand-in model, from the design to going back.
design -> save -> exam -> add -> ask -> reply -> a new version -> exam -> use -> go back -> use.
Each step checks the states, the version on the task cards and that nothing was deleted. No real
model is ever called here."""

from __future__ import annotations

import uuid

import pytest
from own_posts_data import EXAMPLES, SORTS, design, make_plan, stand_in
from sqlalchemy import func, select

from app.core.history import Actor
from app.engine.execution import execute_task
from app.extensions import db
from app.models.definitions import Definition
from app.models.org import Member
from app.models.work import Task
from app.models.workforce import EmployeeSpec
from app.services.company import definitions, own_posts, posts
from app.services.work import asking, tasks
from app.services.work.task_history import _short_day, version_line


@pytest.fixture
def owner(owner_id) -> Actor:
    return Actor(kind="user", id=str(owner_id))


class Kept:
    """Every company table only grows, and every row of a version stays (no code deletes)."""

    def __init__(self, company_id) -> None:
        self.company_id = company_id
        self.counts = self._counts()
        self.ids = self._ids()

    def _counts(self) -> dict[str, int]:
        return {
            table.name: db.session.scalar(
                select(func.count()).select_from(table).where(table.c.company_id == self.company_id)
            )
            for table in db.metadata.sorted_tables
            if "company_id" in table.c
        }

    def _ids(self) -> set[uuid.UUID]:
        found = set()
        for model in (Definition, EmployeeSpec, Task, Member):
            found |= set(
                db.session.scalars(select(model.id).where(model.company_id == self.company_id))
            )
        return found

    def check(self) -> None:
        db.session.expire_all()
        counts, ids = self._counts(), self._ids()
        shrunk = {
            name: (self.counts[name], counts[name])
            for name in counts
            if counts[name] < self.counts.get(name, 0)
        }
        assert shrunk == {}
        assert self.ids <= ids
        self.counts, self.ids = counts, ids


def _states(company_id) -> list[tuple[int, str]]:
    return [
        (each.version, each.state)
        for each in db.session.scalars(
            select(Definition)
            .where(
                Definition.company_id == company_id,
                Definition.kind == "post",
                Definition.key == "own_1",
            )
            .order_by(Definition.version)
        )
    ]


def _exam(company_id, owner, version: int) -> dict:
    task, is_new = own_posts.test(company_id, "own_1", version, actor=owner)
    db.session.commit()
    assert is_new and task.type == "org.own_exam"
    assert execute_task(task.id) == "done"
    db.session.expire_all()
    return definitions.version_of(company_id, "post", "own_1", version).exam


def _ask(company_id, owner, text: str) -> tuple[Task, Task]:
    """The owner asks through the CEO (D43): the sort, then the reply with what it sorted."""
    head = posts.head_of(company_id)
    sorted_task, is_new = asking.ask(company_id, head.id, "ab.sort.own_1_1", actor=owner, text=text)
    db.session.commit()
    assert is_new
    assert execute_task(sorted_task.id) == "done"
    db.session.expire_all()
    sorted_task = tasks.get_task(company_id, sorted_task.id)
    reply = db.session.get(Task, uuid.UUID(sorted_task.result["then_task_id"]))
    assert reply.type == "ab.write.own_1_2" and reply.spec_version == sorted_task.spec_version
    assert execute_task(reply.id) == "done"
    db.session.expire_all()
    return sorted_task, tasks.get_task(company_id, reply.id)


def _line(version: int, exam: dict) -> str:
    return (
        f"Version {version} of your own post, tested with your 5 examples on "
        f"{_short_day(str(exam['on']))}"
    )


def _spec_of(member_id) -> EmployeeSpec:
    member = db.session.get(Member, member_id)
    return db.session.get(EmployeeSpec, member.current_spec_id)


def test_the_whole_own_post_path_with_the_stand_in(company_id, owner, monkeypatch):
    asked = stand_in(monkeypatch)
    plan = make_plan(company_id, owner)
    kept = Kept(company_id)
    members = db.session.scalar(
        select(func.count()).select_from(Member).where(Member.company_id == company_id)
    )

    # Design -> save: a draft, nothing works yet, no member and no job description
    first = own_posts.save(company_id, None, design(plan), actor=owner)
    db.session.commit()
    assert (first.key, first.version, first.state, first.exam) == ("own_1", 1, "draft", None)
    assert posts.holder_of(company_id, "own_1") is None
    assert (
        db.session.scalar(
            select(func.count()).select_from(Member).where(Member.company_id == company_id)
        )
        == members
    )
    kept.check()

    # Exam: 5 of 5 with the stand-in, still a draft until the owner adds it
    exam_1 = _exam(company_id, owner, 1)
    assert (exam_1["right"], exam_1["tried"], exam_1["dangerous"], exam_1["passed"]) == (
        5,
        5,
        0,
        True,
    )
    assert _states(company_id) == [(1, "draft")]
    assert len(asked) == 10  # five examples, a sort and a reply each
    kept.check()

    # Add: the member on probation, version 1 on probation
    member = own_posts.add(company_id, "own_1", 1, actor=owner)
    db.session.commit()
    assert (member.role_key, member.status, member.kind) == ("own_1", "probation", "ai")
    assert _spec_of(member.id).created_by == "own:own_1:1"
    assert _states(company_id) == [(1, "probation")]
    kept.check()

    # Ask -> reply: both cards say version 1, the reply is the stand-in's
    text = EXAMPLES[0][0]
    sort_1, reply_1 = _ask(company_id, owner, text)
    assert sort_1.result["sort"] == "price_question"
    assert reply_1.input == {"text": text, "sorted_as": "Price question"}
    assert reply_1.result["text"] == EXAMPLES[0][4]
    assert reply_1.result["used"] == {"text": f"{plan}@1"}
    assert version_line(sort_1) == version_line(reply_1) == _line(1, exam_1)
    kept.check()

    # A new version: a draft; the member keeps working on version 1
    changed = design(plan)
    changed["works"][0]["settings"]["sorts"] = [
        *SORTS[:3],
        {"label": "Something else", "means": "anything else"},
    ]
    second = own_posts.save(company_id, "own_1", changed, actor=owner)
    db.session.commit()
    assert (second.version, second.state, second.exam) == (2, "draft", None)
    assert second.change  # code's words of what changed
    assert _states(company_id) == [(1, "probation"), (2, "draft")]
    assert _spec_of(member.id).created_by == "own:own_1:1"
    kept.check()

    # Its own exam, then Use: back on probation, version 1 an older version
    exam_2 = _exam(company_id, owner, 2)
    assert exam_2["passed"]
    own_posts.use(company_id, "own_1", 2, actor=owner)
    db.session.commit()
    db.session.expire_all()
    assert db.session.get(Member, member.id).status == "probation"
    assert _spec_of(member.id).created_by == "own:own_1:2"
    assert _states(company_id) == [(1, "retired"), (2, "probation")]
    sort_2, reply_2 = _ask(company_id, owner, EXAMPLES[2][0])
    assert sort_2.result["sort"] == "complaint"
    assert version_line(sort_2) == version_line(reply_2) == _line(2, exam_2)
    # The cards made before keep their version
    assert version_line(sort_1) == version_line(reply_1) == _line(1, exam_1)
    kept.check()

    # Go back to version 1: version 3 is a draft with version 1's body and exam
    went = definitions.go_back(company_id, "post", "own_1", 1, actor=owner)
    db.session.commit()
    assert (went["from"], went["to"], went["new"]) == (2, 1, 3)
    third = definitions.version_of(company_id, "post", "own_1", 3)
    assert (third.state, third.based_on) == ("draft", "version:1")
    assert third.body == first.body and third.exam == exam_1
    assert _states(company_id) == [(1, "retired"), (2, "probation"), (3, "draft")]
    assert _spec_of(member.id).created_by == "own:own_1:2"
    kept.check()

    # Use version 3: one press, no second exam (the body is version 1's, so is its result)
    calls = len(asked)
    own_posts.use(company_id, "own_1", 3, actor=owner)
    db.session.commit()
    db.session.expire_all()
    assert len(asked) == calls
    assert db.session.get(Member, member.id).status == "probation"
    assert _spec_of(member.id).created_by == "own:own_1:3"
    assert _states(company_id) == [(1, "retired"), (2, "retired"), (3, "probation")]
    sort_3, reply_3 = _ask(company_id, owner, "Hi")
    assert sort_3.result["sort"] == "other"  # a sort of version 1's body again
    assert version_line(sort_3) == version_line(reply_3) == _line(3, exam_1)
    assert version_line(sort_2) == _line(2, exam_2)
    assert version_line(sort_1) == _line(1, exam_1)

    # Every job description stays: three versions of the member's job, two of them older
    specs = db.session.scalars(
        select(EmployeeSpec)
        .where(EmployeeSpec.company_id == company_id, EmployeeSpec.member_id == member.id)
        .order_by(EmployeeSpec.version)
    ).all()
    assert [each.created_by for each in specs] == [
        "own:own_1:1",
        "own:own_1:2",
        "own:own_1:3",
    ]
    assert [each.status for each in specs][:2] == ["retired", "retired"]
    kept.check()
