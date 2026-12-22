"""A test employee whose work is a function the test provides."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy import delete, select

from app.core.history import Actor
from app.core.task_kinds import TaskKind, register_task_kinds
from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.extensions import db
from app.models.company import Company
from app.models.org import Member
from app.models.work import Run, Task, Trigger
from app.models.workforce import EmployeeSpec
from app.services.company.specs import install_spec
from app.services.work.tasks import create_task

KIND = "test.work"


class Crew:
    """``work`` is called for every run; ``sent`` lists the jobs that reached the queue."""

    def __init__(self, company_id: uuid.UUID, sent: list[tuple[uuid.UUID, str]]) -> None:
        self.company_id = company_id
        self.sent = sent
        self.runs: list[int] = []
        self.work: Callable[[Any], dict] = lambda context: {"answer": "done"}
        register_task_kinds(TaskKind(KIND, self._run))
        # Only the rules a test asks for, not the template's own
        db.session.execute(Trigger.__table__.delete())
        db.session.commit()

    def _run(self, context: Any) -> dict:
        self.runs.append(context.attempt)
        return self.work(context)

    def hire(self, role_key: str = "sales_manager", **spec: Any) -> Member:
        """Give one of the template's employees the test work."""
        company = db.session.get_one(Company, self.company_id)
        member = self.member(role_key)
        # Instead of the job the template gives them, if any
        member.current_spec_id = None
        db.session.flush()
        db.session.execute(delete(EmployeeSpec).where(EmployeeSpec.member_id == member.id))
        install_spec(company, member, make_spec(**spec), actor=Actor.system(), data_origin="system")
        return member

    def member(self, role_key: str) -> Member:
        query = select(Member).where(
            Member.company_id == self.company_id, Member.role_key == role_key
        )
        return db.session.scalars(query).one()

    def task(self, member: Member, **more: Any) -> uuid.UUID:
        options = {"type": KIND, "title": "Test work", "actor": Actor.system()} | more
        task, _ = create_task(self.company_id, member=member, **options)
        return task.id


def make_spec(**changes: Any) -> EmployeeSpecDoc:
    base = {
        "role": "tester",
        "version": 1,
        "mission": "Help the tests.",
        "responsibilities": ["Do the test work."],
        "task_types": [{"key": KIND, "title": "Test work", "tier": "standard"}],
    }
    return EmployeeSpecDoc.model_validate(base | changes)


def reload(task_id: uuid.UUID) -> Task:
    return db.session.get_one(Task, task_id, populate_existing=True)


def runs_of(task_id: uuid.UUID) -> list[tuple[int, str]]:
    rows = db.session.execute(
        select(Run.attempt, Run.status).where(Run.task_id == task_id).order_by(Run.attempt)
    )
    return [tuple(row) for row in rows]
