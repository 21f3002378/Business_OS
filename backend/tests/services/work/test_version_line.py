"""S47-02: a task card says which version did the work (D301)."""

from __future__ import annotations

import uuid

from studio import USER
from talking import Browser

from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.extensions import db
from app.models.definitions import Definition
from app.models.work import Task
from app.services.company.companies import get_company
from app.services.company.specs import install_spec
from app.services.work import tasks
from app.services.work.task_history import version_line


def _task(member, version: int) -> Task:
    return Task(
        company_id=member.company_id,
        assignee_id=member.id,
        spec_version=version,
        type="cw.read_enquiry",
    )


def _new_spec(studio, member, created_by: str) -> int:
    doc = EmployeeSpecDoc.model_validate(tasks.current_spec(member).spec)
    row = install_spec(
        get_company(studio.company_id),
        member,
        doc,
        actor=USER,
        data_origin="entered",
        created_by=created_by,
        keep_triggers=True,
    )
    db.session.commit()
    return row.version


def test_the_version_line_of_a_built_in_an_edited_and_an_own_post(studio):
    member = studio.member("sales_manager")
    first = tasks.current_spec(member)
    assert first.created_by.startswith("role:sales_manager:")
    assert version_line(_task(member, first.version)) == "Version 1, as it came"

    edited = _new_spec(studio, member, "owner:1")
    assert version_line(_task(member, edited)) == (
        f"Version {edited} of the job card, changed by you"
    )

    db.session.add(
        Definition(
            id=uuid.uuid4(),
            company_id=studio.company_id,
            kind="post",
            key="own_1",
            version=1,
            body={"title": "Reply helper"},
            state="probation",
            exam={"right": 5, "tried": 5, "dangerous": 0, "on": "2026-12-23", "lines": []},
            data_origin="entered",
        )
    )
    own = _new_spec(studio, member, "own:own_1:1")
    assert version_line(_task(member, own)) == (
        "Version 1 of your own post, tested with your 5 examples on 23 Dec"
    )
    assert version_line(_task(member, own), "hi").startswith("आपके अपने पद का वर्ज़न 1")
    # A task made before keeps the line of its own version
    assert version_line(_task(member, first.version)) == "Version 1, as it came"


def test_the_leaders_task_names_the_workflow_and_its_version(app, studio):
    task = studio.prepare(studio.enquiry())
    db.session.commit()

    assert version_line(task) == "Quote, version 1"
    answer = Browser(app).get(f"/api/v1/companies/{studio.company_id}/tasks/{task.id}")
    assert answer.status_code == 200
    assert answer.get_json()["version_line"] == "Quote, version 1"
