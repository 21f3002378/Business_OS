"""The weekly look at the company (S45-02, D272): the leader ``org.manage``, the two machine steps,
and the owner's press that gives an existing company the weekly look (D281).

The leader hands out the steps of the workflow ``management`` and then says where things stand. No
AI: the week's numbers and the health of each team are counted by code, and the CEO's work
``ab.propose.management`` only chooses from code's list. Nothing here changes the company by
itself: the weekly look writes only cards, and the owner's press does the rest (D81, D82).
"""

from __future__ import annotations

import uuid
from typing import Any

from flask import current_app

from app.core.errors import AppError
from app.core.history import Actor, audit, emit_event
from app.core.jobs import BACKGROUND
from app.core.scope import scoped
from app.core.task_kinds import HandOut, TaskContext, TaskKind
from app.core.transaction import transaction
from app.engine.catalog.employee_spec import EmployeeSpecDoc, TaskType
from app.engine.tools.jobs import register_job
from app.engine.workflows import next_parts
from app.extensions import db
from app.models.org import Member
from app.models.work import Workflow
from app.services.company import team_health

KEY = "org.manage"
WORKFLOW = "management"
# The CEO's work in the weekly look (S45-05): in the head's job files
WORK = "ab.propose.management"
NUMBERS = "management.numbers"
HEALTH = "management.health"
COULD_NOT = "{name} could not choose this week; nothing was proposed."


# --- The two machine steps (S45-03) -------------------------------------------------------


def numbers_job(company_id: uuid.UUID, task_id: uuid.UUID, settings: Any) -> dict[str, Any]:
    """The week's numbers as numbered facts: no model, no amount of money."""
    return team_health.numbers_of_week(company_id)


def health_job(company_id: uuid.UUID, task_id: uuid.UUID, settings: Any) -> dict[str, Any]:
    """The health of each team as numbered facts, with last week's number beside each."""
    return team_health.health_of_week(company_id)


def register_jobs() -> None:
    register_job(NUMBERS, queue=BACKGROUND, run=numbers_job)
    register_job(HEALTH, queue=BACKGROUND, run=health_job)


# --- The leader ---------------------------------------------------------------------------


def _result(context: TaskContext, key: str) -> dict[str, Any] | None:
    part = context.parts.get(key)
    return part.result if part is not None else None


def run_manage(context: TaskContext) -> dict[str, Any]:
    if not context.parts:
        raise HandOut(next_parts(context))
    numbers = _result(context, "numbers") or {}
    health = _result(context, "health") or {}
    propose = _result(context, "propose")
    names = team_health.team_names(context.company_id)
    company = team_health.words()["company"]["en"]
    by_team: dict[str, list[str]] = {}
    for fact in health.get("facts") or []:
        team = names.get(fact["team"], company) if fact["team"] != team_health.COMPANY else company
        by_team.setdefault(team, []).append(fact["text"])
    found = {
        "week_of": health.get("week_of"),
        "health": [{"team": team, "lines": lines} for team, lines in by_team.items()],
        "numbers": [fact["text"] for fact in numbers.get("facts") or []],
    }
    if propose is None or propose.get("stopped"):
        # The CEO's step needed help: no card was kept (S45-05)
        head = db.session.get(Member, context.member_id)
        headline = COULD_NOT.format(name=head.display_name if head else "The CEO")
        return {"headline": headline, "proposal_ids": [], "by_code": False} | found
    kept = [str(each) for each in propose.get("proposal_ids") or []]
    count = len(kept) if "proposal_ids" in propose else len(propose.get("picks") or [])
    if not count:
        headline = "Nothing to propose this week."
    else:
        headline = "1 proposal this week." if count == 1 else f"{count} proposals this week."
    return {
        "headline": headline,
        "proposal_ids": kept,
        "by_code": bool(propose.get("by_code")),
    } | found


MANAGE_KIND = TaskKind(
    KEY,
    run_manage,
    owner_only=True,
    built_in=TaskType(key=KEY, title="The weekly look at the company", tier="fast"),
    asks="Please look at the week.",
)


# --- An existing company gets the weekly look (D281) --------------------------------------


def head_work(role: str) -> TaskType:
    """The head's work of the weekly look, as the head's job file has it."""
    from app.services.company.specs import get_role

    work = get_role(role).task_type(WORK)
    if work is None:
        raise AppError(
            "The weekly look is not part of the CEO's job yet.", code="no_weekly_look", status=409
        )
    return work


def has_weekly_look(company_id: uuid.UUID) -> bool:
    return (
        db.session.scalar(scoped(Workflow, company_id).where(Workflow.key == WORKFLOW)) is not None
    )


LOOK_FIRST = "Start the weekly look first."


def start_now(company_id: uuid.UUID, *, actor: Actor) -> tuple[Any, bool]:
    """The owner's press "Look now": the weekly look starts at once, at most once a day (by the
    company's day). Returns the leader's task and whether it is new."""
    from app.engine.workflows import start_workflow
    from app.services.company.companies import get_company, today_in

    if not has_weekly_look(company_id):
        raise AppError(LOOK_FIRST, code="no_weekly_look", status=409)
    day = today_in(get_company(company_id)).isoformat()
    return start_workflow(
        company_id, WORKFLOW, actor=actor, idempotency_key=f"{WORKFLOW}:owner:{day}"
    )


def start_for(company_id: uuid.UUID, *, actor: Actor) -> dict[str, bool]:
    """The owner's press "Start the weekly look": the head's job description gets the one new
    work (the owner's own edits of the job card stay, D125), and the workflow is installed. A
    second press finds both and does nothing."""
    from app.engine.catalog.workflow_files import _cached_workflows, install_workflow
    from app.services.company import posts
    from app.services.company.companies import origin_for
    from app.services.company.specs import install_spec
    from app.services.work import tasks

    with transaction():
        company = posts._locked(company_id)
        head = posts._head(company_id)
        row = tasks.current_spec(head)
        if row is None:
            raise AppError("The CEO has no job description.", code="no_head", status=409)
        spec = EmployeeSpecDoc.model_validate(row.spec)
        origin = origin_for(company, actor)
        added = spec.task_type(WORK) is None
        if added:
            work = head_work(spec.role)
            more = spec.model_copy(update={"task_types": [*spec.task_types, work]})
            made = install_spec(
                company,
                head,
                EmployeeSpecDoc.model_validate(more.model_dump()),
                actor=actor,
                data_origin=origin,
                created_by=f"weekly_look:{spec.role}",
                keep_triggers=True,
            )
            details = {"member_id": head.id, "work": WORK, "version": made.version}
            audit(
                company_id,
                "job.work_added",
                actor=actor,
                target_type="member",
                target_id=head.id,
                details=details,
            )
            emit_event(company_id, "job.work_added", details)
        installed = not has_weekly_look(company_id)
        if installed:
            doc = _cached_workflows(current_app.config["WORKFLOWS_DATA_DIR"])[WORKFLOW]
            install_workflow(company, doc, actor=actor, data_origin=origin)
            posts.refresh_workflows(company_id, actor=actor)
    return {"work_added": added, "installed": installed}
