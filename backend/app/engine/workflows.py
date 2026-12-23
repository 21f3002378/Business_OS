"""Running a workflow (decision D42).

The leader's task is the parent; the colleagues' tasks are its parts. Starting a workflow
while it is still open gives the open one back. A workflow with ``about`` can be open
several times, but only once for each thing it is about (decision D74).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, update

from app.core.errors import AppError, NotFoundError
from app.core.history import Actor
from app.core.scope import scoped
from app.core.task_kinds import NeedsHelp, Part, TaskContext, ability_key
from app.core.transaction import transaction
from app.engine.catalog.workflow_doc import (
    Changeable,
    JobStep,
    WaitStep,
    When,
    WorkflowDoc,
    WorkStep,
)
from app.engine.tools.jobs import facts_reader
from app.extensions import db
from app.models.definitions import Definition
from app.models.org import Member
from app.models.work import Task, Workflow, WorkflowRun
from app.services.work import tasks


@dataclass(frozen=True)
class ProcessStep:
    # Steps with the same number happen at the same time
    number: int
    member_id: uuid.UUID
    title: str


@dataclass(frozen=True)
class ProcessPlan:
    """How a process goes, also when it is not running now."""

    key: str
    name: str
    # When it starts by itself, in plain words. Empty if somebody has to start it
    starts_when: list[str]
    steps: list[ProcessStep]


def process_plans(company_id: uuid.UUID) -> list[ProcessPlan]:
    """Who takes part in each process, in which order. The leader comes last, with the result."""
    members = members_by_role(company_id)
    found = []
    for workflow in db.session.scalars(
        scoped(Workflow, company_id).where(Workflow.enabled).order_by(Workflow.key)
    ):
        doc = WorkflowDoc.model_validate(workflow.definition)
        numbers: dict[str, int] = {}
        left = list(doc.work_steps)
        work = {step.key for step in left}
        while left:
            # The file was checked: every step waits only for steps that exist, without a circle.
            # A machine step, a wait or a call is nobody's: only the work steps are counted
            ready = [
                step for step in left if all(key in numbers for key in step.after if key in work)
            ]
            for step in ready:
                numbers[step.key] = 1 + max(
                    (numbers[key] for key in step.after if key in work), default=0
                )
            left = [step for step in left if step.key not in numbers]
        jobs = [(numbers[step.key], step.role, step.task_type) for step in doc.work_steps]
        jobs.append((1 + max(numbers.values(), default=0), doc.lead.role, doc.lead.task_type))
        found.append(
            ProcessPlan(
                key=workflow.key,
                name=doc.title,
                starts_when=[start.label for start in doc.starts_when],
                steps=[
                    ProcessStep(number, members[role].id, _title(members[role], task_type))
                    for number, role, task_type in sorted(jobs, key=lambda job: job[0])
                ],
            )
        )
    return found


def may_change_of(doc: WorkflowDoc) -> list[Changeable]:
    """The settings an owner may change (S47-04, D302): from the workflow in use, else from its
    file (a workflow installed before sprint 47 has no ``may_change`` in its row)."""
    if doc.may_change:
        return list(doc.may_change)
    from app.engine.catalog.workflow_files import files

    file = files().get(doc.key)
    return list(file.may_change) if file else []


def settings_of(company_id: uuid.UUID, key: str) -> dict[str, tuple[Changeable, int]]:
    """Each setting of the workflow in use that the owner may change, with its value now."""
    row = db.session.scalar(scoped(Workflow, company_id).where(Workflow.key == key))
    if row is None:
        return {}
    doc = WorkflowDoc.model_validate(row.definition)
    return {
        each.key: (each, int(doc.settings.get(each.key, each.default)))
        for each in may_change_of(doc)
    }


def set_setting(
    company_id: uuid.UUID, workflow_key: str, name: str, value: int, *, actor: Actor
) -> None:
    """One setting changed: a new version of the workflow (S47-02, D301), with the old event
    ``workflow.setting_changed`` so the CEO's card and the follow-up page keep working."""
    from app.services.company import own_workflows

    own_workflows.set_one(company_id, workflow_key, name, value, actor=actor)


def workflow_led_by(
    member: Member, task_type: str, *, enabled: bool | None = True
) -> Workflow | None:
    """The process that this member leads with this kind of work, if there is one. With
    ``enabled=None`` also one that waits for a post."""
    query = scoped(Workflow, member.company_id)
    if enabled is not None:
        query = query.where(Workflow.enabled == enabled)
    return next(
        (
            workflow
            for workflow in db.session.scalars(query)
            if workflow.definition["lead"] == {"role": member.role_key, "task_type": task_type}
        ),
        None,
    )


def workflow_of(target: dict) -> str | None:
    """The key of the workflow a rule starts. Rules written before sprint 36 say "playbook"."""
    return target.get("workflow") or target.get("playbook")


def about_from_event(
    company_id: uuid.UUID, key: str, rule_key: str, payload: dict[str, Any]
) -> str | None:
    """What a run started by an event is about: the payload field its rule names
    (``about_from``). Read from the workflow, so rules installed earlier find it too."""
    workflow = db.session.scalar(scoped(Workflow, company_id).where(Workflow.key == key))
    if workflow is None:
        return None
    doc = WorkflowDoc.model_validate(workflow.definition)
    rule = next((rule for rule in doc.starts_when if f"{doc.key}.{rule.key}" == rule_key), None)
    if rule is None or not rule.about_from:
        return None
    value = payload.get(rule.about_from)
    return str(value) if value else None


def start_workflow(
    company_id: uuid.UUID,
    key: str,
    *,
    actor: Actor,
    because: str | None = None,
    event: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
    about: uuid.UUID | str | None = None,
    title: str | None = None,
    more: dict[str, Any] | None = None,
    part_id: uuid.UUID | None = None,
) -> tuple[Task, bool]:
    """The leader's task, and whether it is new. Only one may be open at a time, or one for
    each ``about``. ``more`` is what the parts need to know besides."""
    with transaction():
        # Two starts at the same moment: the second one waits here and finds the first
        workflow = db.session.scalar(
            scoped(Workflow, company_id).where(Workflow.key == key).with_for_update()
        )
        if workflow is None:
            raise NotFoundError("We could not find that workflow.", code="workflow_not_found")
        doc = WorkflowDoc.model_validate(workflow.definition)
        missing = missing_roles(doc, members_by_role(company_id))
        if missing or not workflow.enabled:
            from app.services.company import posts

            raise posts.missing_error(company_id, doc, missing)
        if bool(doc.about) != bool(about):
            raise AppError(
                "This has to be started from what it is about, for example an enquiry.",
                code="cannot_run",
                status=409,
            )
        subject = {doc.about: str(about)} if doc.about else {}
        found = _open_task(workflow, subject)
        if found is None and idempotency_key:
            same = Task.idempotency_key == idempotency_key
            found = db.session.scalar(scoped(Task, company_id).where(same))
        if found:
            if part_id:
                # A run that is open already does this part too
                db.session.execute(
                    update(WorkflowRun)
                    .where(WorkflowRun.id == found.workflow_run_id, WorkflowRun.part_id.is_(None))
                    .values(part_id=part_id)
                )
            return found, False
        run = WorkflowRun(
            id=uuid.uuid4(),
            company_id=company_id,
            workflow_id=workflow.id,
            because=because,
            version=workflow.version,
            part_id=part_id,
            data_origin="system",
        )
        db.session.add(run)
        db.session.flush()
        known = {"because": because, "event": event, "for_parts": subject | (more or {})}
        return tasks.create_task(
            company_id,
            type=doc.lead.task_type,
            title=title or doc.title,
            member=members_by_role(company_id)[doc.lead.role],
            actor=actor,
            input=subject | {name: value for name, value in known.items() if value},
            idempotency_key=idempotency_key,
            workflow_run_id=run.id,
        )


def ask_again(company_id: uuid.UUID, task: Task, *, actor: Actor) -> Task:
    """The owner starts a process that is still open: try again whatever needs help."""
    with transaction():
        stuck = db.session.scalars(
            scoped(Task, company_id)
            .where(Task.workflow_run_id == task.workflow_run_id, Task.status == "needs_help")
            .order_by(Task.created_at)
        ).all()
        for each in stuck:
            tasks.try_again(company_id, each.id, actor=actor)
    return tasks.get_task(company_id, task.id)


def run_doc(company_id: uuid.UUID, run_id: uuid.UUID) -> WorkflowDoc:
    """The workflow a run started with, to its end (S47-02, D301): the body of its version, else
    the company's workflow row (runs from before sprint 47, and workflows never changed, whose row
    is the version the run recorded)."""
    run, row = db.session.execute(
        select(WorkflowRun, Workflow)
        .join(Workflow, Workflow.id == WorkflowRun.workflow_id)
        .where(WorkflowRun.company_id == company_id, WorkflowRun.id == run_id)
    ).one()
    body = db.session.scalar(
        select(Definition.body).where(
            Definition.company_id == company_id,
            Definition.kind == "workflow",
            Definition.key == row.key,
            Definition.version == run.version,
        )
    )
    return WorkflowDoc.model_validate(body if body is not None else row.definition)


def next_parts(context: TaskContext) -> list[Part]:
    """What the leader hands out in this round, in the version of the workflow its run started
    with."""
    doc = run_doc(context.company_id, context.workflow_run_id)
    members = members_by_role(context.company_id)
    missing = missing_roles(doc, members)
    if missing:
        from app.services.company import posts

        raise posts.missing_error(context.company_id, doc, missing)
    steps = [step for step in doc.steps if context.round == 1 or not step.only_once]
    keys = {step.key for step in steps}
    facts = _facts_of(doc, context)
    subject = {doc.about: str(context.input[doc.about])} if doc.about else {}
    common = doc.settings | context.input.get("for_parts", {})
    parts = []
    for step in steps:
        skip = bool(step.when) and not _holds(step.when, facts, step.key)
        after = tuple(key for key in step.after if key in keys)
        if isinstance(step, WorkStep):
            member = members.get(step.role)
            if member is None or step.off:
                # Only an optional step's post may be missing, and only an optional step may be
                # switched off (S47-04): the step is skipped
                title = step.task_type
                parts.append(Part(step.key, None, step.task_type, title, common, after, skip=True))
                continue
            title = _title(member, step.task_type)
            parts.append(Part(step.key, member.id, step.task_type, title, common, after, skip=skip))
        elif isinstance(step, JobStep):
            work = common | {"settings": step.settings, "about": subject}
            parts.append(
                Part(
                    step.key,
                    None,
                    f"job.{step.job}",
                    step.job.replace("_", " ").replace(".", " ").capitalize(),
                    work,
                    after,
                    "job",
                    skip,
                )
            )
        elif isinstance(step, WaitStep):
            wait = {
                "event_type": step.event_type,
                "subject": f"{doc.about}={subject[doc.about]}",
                "remind_after_hours": step.remind_after_hours,
                "default_after_hours": step.default_after_hours,
                "default": step.default,
            }
            title = "Waiting for " + step.event_type.split(".")[-1].replace("_", " ")
            parts.append(
                Part(
                    step.key,
                    None,
                    f"wait.{step.key}",
                    title,
                    common | {"wait": wait},
                    after,
                    "wait",
                    skip,
                )
            )
        else:
            call = {
                "workflow": step.workflow,
                "subject": step.subject,
                "about": next(iter(subject.values()), None),
                "settings": step.settings,
                "parent": subject,
                "about_key": _about_key_of(context.company_id, step.workflow),
            }
            parts.append(
                Part(
                    step.key,
                    None,
                    f"workflow.{step.workflow}",
                    step.workflow.replace("_", " ").capitalize(),
                    common | {"call": call},
                    after,
                    "workflow",
                    skip,
                )
            )
    return parts


def _about_key_of(company_id: uuid.UUID, key: str) -> str | None:
    definition = db.session.scalar(
        select(Workflow.definition).where(Workflow.company_id == company_id, Workflow.key == key)
    )
    return WorkflowDoc.model_validate(definition).about if definition else None


def _facts_of(doc: WorkflowDoc, context: TaskContext) -> dict[str, Any]:
    if not doc.facts_from or not any(step.when for step in doc.steps):
        return {}
    reader = facts_reader(doc.facts_from)
    if reader is None:
        raise NeedsHelp("The facts this workflow needs cannot be read yet.")
    subject = {doc.about: str(context.input[doc.about])} if doc.about else {}
    return reader(context.company_id, subject)


def _holds(when: When, facts: dict[str, Any], step_key: str) -> bool:
    """Whether the condition of a step is true. A fact that is missing is an error, not a no."""
    if when.fact not in facts:
        raise NeedsHelp(
            f"We could not tell whether to do {step_key!r}: {when.fact!r} is not known."
        )
    value = facts[when.fact]
    if when.equals is not None:
        return value == when.equals
    if when.in_ is not None:
        return value in when.in_
    if when.above is not None:
        return isinstance(value, int | float) and value > when.above
    return (value is not None and value != "" and value is not False) is bool(when.is_set)


def what_colleagues_say(context: TaskContext) -> list[dict[str, Any]]:
    """Who found what, for "Why?" on the card of a request."""
    members = {
        member.id: member for member in db.session.scalars(scoped(Member, context.company_id))
    }
    return [
        {
            "task_id": str(part.task_id),
            "member_id": str(part.member_id),
            "name": members[part.member_id].display_name,
            "title": members[part.member_id].title,
            "says": part.result.get("headline"),
        }
        # A machine, a wait or another workflow has no colleague to name
        for part in context.parts.values()
        if part.member_id in members
    ]


def _open_task(workflow: Workflow, subject: dict[str, str]) -> Task | None:
    return db.session.scalar(
        scoped(Task, workflow.company_id)
        .join(WorkflowRun, WorkflowRun.id == Task.workflow_run_id)
        .where(
            WorkflowRun.workflow_id == workflow.id,
            Task.parent_id.is_(None),
            Task.status.not_in(tasks.FINISHED),
            Task.input.contains(subject),
        )
    )


def members_by_role(company_id: uuid.UUID) -> dict[str, Member]:
    """The AI employees by their post. A person in a post, or one who left, does no AI step."""
    return {
        member.role_key: member
        for member in db.session.scalars(
            scoped(Member, company_id).where(Member.kind == "ai", Member.status != "retired")
        )
        if member.role_key
    }


def holds_ability(company_id: uuid.UUID, ability: str) -> bool:
    """Whether an AI employee of the company does work of this ability (``ab.pick_picture``),
    whatever their post is called. For the facts of a workflow (S41-09)."""
    for member in members_by_role(company_id).values():
        spec = tasks.spec_doc(member)
        if spec and any(ability_key(each.key) == ability for each in spec.task_types):
            return True
    return False


def missing_roles(doc: WorkflowDoc, members: dict[str, Member]) -> list[str]:
    """The posts of this process that no AI employee holds. An optional step's post does not
    count: without it that step is skipped."""
    roles = [doc.lead.role, *(step.role for step in doc.needed_work_steps)]
    return list(dict.fromkeys(role for role in roles if role not in members))


def _title(member: Member, task_type: str) -> str:
    spec = tasks.current_spec(member)
    known = spec.spec["task_types"] if spec else []
    return next((t["title"] for t in known if t["key"] == task_type), task_type)
