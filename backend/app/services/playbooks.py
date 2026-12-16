"""Running a playbook (decision D42).

The leader's task is the parent; the colleagues' tasks are its parts. Starting a playbook
while it is still open gives the open one back. A playbook with ``one_for_each`` can be open
several times, but only once for each thing it is about (decision D74).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.live import announce
from app.core.playbook import PlaybookDoc
from app.core.scope import scoped
from app.core.task_kinds import Part, TaskContext
from app.core.transaction import transaction
from app.extensions import db
from app.models.org import Member
from app.models.work import Playbook, PlaybookRun, Task
from app.services import tasks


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
    for playbook in db.session.scalars(
        scoped(Playbook, company_id).where(Playbook.enabled).order_by(Playbook.key)
    ):
        doc = PlaybookDoc.model_validate(playbook.definition)
        numbers: dict[str, int] = {}
        left = list(doc.steps)
        while left:
            # The file was checked: every step waits only for steps that exist, without a circle
            ready = [step for step in left if all(key in numbers for key in step.after)]
            for step in ready:
                numbers[step.key] = 1 + max((numbers[key] for key in step.after), default=0)
            left = [step for step in left if step.key not in numbers]
        jobs = [(numbers[step.key], step.role, step.task_type) for step in doc.steps]
        jobs.append((1 + max(numbers.values(), default=0), doc.lead.role, doc.lead.task_type))
        found.append(
            ProcessPlan(
                key=playbook.key,
                name=doc.title,
                starts_when=[start.label for start in doc.starts_when],
                steps=[
                    ProcessStep(number, members[role].id, _title(members[role], task_type))
                    for number, role, task_type in sorted(jobs, key=lambda job: job[0])
                ],
            )
        )
    return found


# The settings of a process an owner may change, with the smallest and largest value
SETTINGS = {("quote", "follow_up_after_days"): (1, 60)}


def set_setting(
    company_id: uuid.UUID, playbook_key: str, name: str, value: int, *, actor: Actor
) -> None:
    bounds = SETTINGS.get((playbook_key, name))
    if bounds is None:
        raise NotFoundError("We could not find that.", code="setting_not_found")
    lowest, highest = bounds
    if not lowest <= value <= highest:
        raise ValidationFailedError(f"Choose a number from {lowest} to {highest}.")
    with transaction():
        row = db.session.scalar(
            scoped(Playbook, company_id).where(Playbook.key == playbook_key).with_for_update()
        )
        if row is None:
            raise NotFoundError("We could not find that.", code="setting_not_found")
        settings = dict(row.definition.get("settings") or {})
        before = settings.get(name)
        row.definition = row.definition | {"settings": settings | {name: value}}
        details = {"setting": f"{playbook_key}.{name}", "before": before, "after": value}
        audit(
            company_id,
            "playbook.setting_changed",
            actor=actor,
            target_type="playbook",
            target_id=row.id,
            details=details,
        )
        emit_event(company_id, "playbook.setting_changed", details)
        announce(company_id, "playbook.setting_changed")


def playbook_led_by(
    member: Member, task_type: str, *, enabled: bool | None = True
) -> Playbook | None:
    """The process that this member leads with this kind of work, if there is one. With
    ``enabled=None`` also one that waits for a post."""
    query = scoped(Playbook, member.company_id)
    if enabled is not None:
        query = query.where(Playbook.enabled == enabled)
    return next(
        (
            playbook
            for playbook in db.session.scalars(query)
            if playbook.definition["lead"] == {"role": member.role_key, "task_type": task_type}
        ),
        None,
    )


def start_playbook(
    company_id: uuid.UUID,
    key: str,
    *,
    actor: Actor,
    because: str | None = None,
    event: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
    about: uuid.UUID | None = None,
    title: str | None = None,
    more: dict[str, Any] | None = None,
) -> tuple[Task, bool]:
    """The leader's task, and whether it is new. Only one may be open at a time, or one for
    each ``about``. ``more`` is what the parts need to know besides."""
    with transaction():
        # Two starts at the same moment: the second one waits here and finds the first
        playbook = db.session.scalar(
            scoped(Playbook, company_id).where(Playbook.key == key).with_for_update()
        )
        if playbook is None:
            raise NotFoundError("We could not find that process.", code="playbook_not_found")
        doc = PlaybookDoc.model_validate(playbook.definition)
        missing = missing_roles(doc, members_by_role(company_id))
        if missing or not playbook.enabled:
            from app.services import posts

            raise posts.missing_error(company_id, doc, missing)
        if bool(doc.one_for_each) != bool(about):
            raise AppError(
                "This has to be started from what it is about, for example an enquiry.",
                code="cannot_run",
                status=409,
            )
        subject = {doc.one_for_each: str(about)} if doc.one_for_each else {}
        found = _open_task(playbook, subject)
        if found is None and idempotency_key:
            same = Task.idempotency_key == idempotency_key
            found = db.session.scalar(scoped(Task, company_id).where(same))
        if found:
            return found, False
        run = PlaybookRun(
            id=uuid.uuid4(),
            company_id=company_id,
            playbook_id=playbook.id,
            because=because,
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
            playbook_run_id=run.id,
        )


def ask_again(company_id: uuid.UUID, task: Task, *, actor: Actor) -> Task:
    """The owner starts a process that is still open: try again whatever needs help."""
    with transaction():
        stuck = db.session.scalars(
            scoped(Task, company_id)
            .where(Task.playbook_run_id == task.playbook_run_id, Task.status == "needs_help")
            .order_by(Task.created_at)
        ).all()
        for each in stuck:
            tasks.try_again(company_id, each.id, actor=actor)
    return tasks.get_task(company_id, task.id)


def next_parts(context: TaskContext) -> list[Part]:
    """What the leader hands out in this round, in the company's own playbook."""
    definition = db.session.scalars(
        select(Playbook.definition)
        .join(PlaybookRun, PlaybookRun.playbook_id == Playbook.id)
        .where(
            PlaybookRun.company_id == context.company_id,
            PlaybookRun.id == context.playbook_run_id,
        )
    ).one()
    doc = PlaybookDoc.model_validate(definition)
    members = members_by_role(context.company_id)
    missing = missing_roles(doc, members)
    if missing:
        from app.services import posts

        raise posts.missing_error(context.company_id, doc, missing)
    steps = [step for step in doc.steps if context.round == 1 or not step.only_once]
    keys = {step.key for step in steps}
    return [
        Part(
            key=step.key,
            member_id=members[step.role].id,
            type=step.task_type,
            title=_title(members[step.role], step.task_type),
            input=doc.settings | context.input.get("for_parts", {}),
            after=tuple(key for key in step.after if key in keys),
        )
        for step in steps
    ]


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
        for part in context.parts.values()
    ]


def open_run(company_id: uuid.UUID, key: str, about: uuid.UUID) -> Task | None:
    """The leader's task about this one thing, while it is not finished."""
    playbook = db.session.scalar(scoped(Playbook, company_id).where(Playbook.key == key))
    if playbook is None:
        return None
    return _open_task(playbook, {playbook.definition["one_for_each"]: str(about)})


def _open_task(playbook: Playbook, subject: dict[str, str]) -> Task | None:
    return db.session.scalar(
        scoped(Task, playbook.company_id)
        .join(PlaybookRun, PlaybookRun.id == Task.playbook_run_id)
        .where(
            PlaybookRun.playbook_id == playbook.id,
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


def missing_roles(doc: PlaybookDoc, members: dict[str, Member]) -> list[str]:
    """The posts of this process that no AI employee holds."""
    roles = [doc.lead.role, *(step.role for step in doc.steps)]
    return list(dict.fromkeys(role for role in roles if role not in members))


def _title(member: Member, task_type: str) -> str:
    spec = tasks.current_spec(member)
    known = spec.spec["task_types"] if spec else []
    return next((t["title"] for t in known if t["key"] == task_type), task_type)
