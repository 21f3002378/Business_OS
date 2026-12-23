"""The life of a task: created, claimed, finished, tried again or escalated.

PostgreSQL holds all of it. A queue message is only a hint that a task may be ready, so
losing one or getting it twice changes nothing (design-v3 sections 6 and 8).
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic_core import to_jsonable_python
from sqlalchemy import and_, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import aliased

from app.core.errors import AppError, NotFoundError
from app.core.history import Actor, audit, emit_event
from app.core.jobs import send_task_after_commit
from app.core.scope import scoped
from app.core.task_kinds import get_task_kind, private_kinds, work_of
from app.core.transaction import transaction
from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.extensions import db
from app.models.org import AT_WORK, Member
from app.models.work import Run, RunStep, Task, TaskDependency
from app.models.workforce import EmployeeSpec
from app.services.company.companies import get_company, is_open, origin_for, tick_may_touch

logger = logging.getLogger(__name__)

# Longer than any run may take; afterwards the worker counts as lost
LEASE = timedelta(minutes=7)
# The first try, and then up to three more
RETRY_DELAYS = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=15))
# A ready task whose job may have been lost is sent again after this long
STALE_READY = timedelta(minutes=2)

# Nothing will happen to these any more
FINISHED = ("done", "failed", "cancelled", "skipped")
# What a part that others wait for must be, for them to go on
GONE_ON = ("done", "skipped")

REPLACED = "Replaced by a newer one."
WORKER_LOST = "The work was interrupted several times before it could finish."


def now_utc() -> datetime:
    return datetime.now(UTC)


# --- Creating -----------------------------------------------------------------------------


def create_task(
    company_id: uuid.UUID,
    *,
    type: str,
    title: str,
    member: Member | None,
    actor: Actor,
    input: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
    priority: int = 0,
    due_at: datetime | None = None,
    parent_id: uuid.UUID | None = None,
    workflow_run_id: uuid.UUID | None = None,
    depends_on: Sequence[uuid.UUID] = (),
    part_kind: str = "work",
    skip: bool = False,
) -> tuple[Task, bool]:
    """A task for one member of the company, and whether it is new.

    The same ``idempotency_key`` gives the task that already exists. Work that nobody in
    the app can do yet is still recorded, and asks for a person straight away. A task that
    depends on others starts when all of them are done.
    """
    with transaction():
        company = get_company(company_id)
        # A job, a wait or a call has no member: nobody has to be able to do it
        spec = current_spec(member) if member else None
        problem = _why_not(member, spec, type) if member else None
        waits = bool(depends_on) and bool(
            db.session.scalar(
                select(func.count()).where(Task.id.in_(depends_on), Task.status.not_in(GONE_ON))
            )
        )
        status = "skipped" if skip else "needs_help" if problem else "pending" if waits else "ready"
        task_id = db.session.scalar(
            insert(Task)
            .values(
                id=uuid.uuid4(),
                company_id=company_id,
                type=type,
                title=title[:200],
                assignee_id=member.id if member else None,
                part_kind=part_kind,
                created_by_kind=actor.kind,
                created_by_id=actor.id,
                status=status,
                status_reason=problem,
                input=to_jsonable_python(input or {}),
                idempotency_key=idempotency_key,
                spec_version=spec.version if spec else None,
                priority=priority,
                due_at=due_at,
                parent_id=parent_id,
                workflow_run_id=workflow_run_id,
                data_origin=origin_for(company, actor),
                # Parts are made in one transaction, whose now() would be the same for all
                created_at=func.clock_timestamp(),
            )
            .on_conflict_do_nothing(index_elements=["company_id", "idempotency_key"])
            .returning(Task.id)
        )
        if task_id is None:
            same_key = Task.idempotency_key == idempotency_key
            return db.session.scalars(scoped(Task, company_id).where(same_key)).one(), False
        task = db.session.get_one(Task, task_id)
        db.session.add_all(
            TaskDependency(
                company_id=company_id, task_id=task_id, depends_on_id=other, data_origin="system"
            )
            for other in depends_on
        )
        details = {"type": type, "title": task.title, "member_id": member.id if member else None}
        history(company_id, task.id, "task.created", actor, {"status": task.status, **details})
        if status == "ready":
            send_task_after_commit(task.id, interactive=actor.kind == "user")
    return task, True


def ask_for_work(
    company_id: uuid.UUID,
    member_id: uuid.UUID,
    type: str,
    *,
    actor: Actor,
    input: dict[str, Any] | None = None,
) -> tuple[Task, bool]:
    """The owner asks an employee for a piece of work now. Returns whether it is new.

    While the employee is already at it, the owner gets that task. One that waits for help
    is tried again, so old problems do not pile up next to the new answer. With an ``input``
    (a message the owner gives an own post, S47-06) a new task is made every time.
    """
    with transaction():
        # Two quick clicks arrive together: the second one waits here and finds the task
        member = db.session.scalar(
            scoped(Member, company_id).where(Member.id == member_id).with_for_update()
        )
        if member is None:
            raise NotFoundError("We could not find that employee.", code="member_not_found")
        spec = current_spec(member)
        problem = _why_not(member, spec, type)
        if problem:
            raise AppError(problem, code="cannot_run", status=409)
        if input:
            title = work_of(EmployeeSpecDoc.model_validate(spec.spec), type).title
            return create_task(
                company_id, type=type, title=title, member=member, actor=actor, input=input
            )
        unfinished = db.session.scalars(
            scoped(Task, company_id)
            .where(Task.assignee_id == member.id, Task.type == type)
            .where(Task.status.not_in(FINISHED))
            .order_by(Task.status == "needs_help", Task.created_at.desc())
        ).first()
        if unfinished is None:
            title = work_of(EmployeeSpecDoc.model_validate(spec.spec), type).title
            return create_task(company_id, type=type, title=title, member=member, actor=actor)
        if unfinished.status == "needs_help":
            return try_again(company_id, unfinished.id, actor=actor), False
        return unfinished, False


def current_spec(member: Member) -> EmployeeSpec | None:
    if member.current_spec_id is None:
        return None
    query = scoped(EmployeeSpec, member.company_id).where(EmployeeSpec.id == member.current_spec_id)
    return db.session.scalar(query)


def spec_doc(member: Member) -> EmployeeSpecDoc | None:
    """The member's present job description, or None for someone without one."""
    row = current_spec(member)
    return EmployeeSpecDoc.model_validate(row.spec) if row else None


def why_not(member: Member, type: str) -> str | None:
    """Why this member cannot be given this work now, in plain words. None: they can."""
    return _why_not(member, current_spec(member), type)


def _why_not(member: Member, spec: EmployeeSpec | None, type: str) -> str | None:
    """Why this member cannot do this work in the app, in plain words. None: they can."""
    if member.kind == "human":
        return f"This is for {member.display_name} to do."
    if member.status == "paused":
        return f"{member.display_name} is paused. Let them go on first."
    if member.status not in AT_WORK:
        return f"{member.display_name} does not work here any more."
    if spec is None or get_task_kind(type) is None:
        return f"{member.display_name} cannot do this kind of work yet."
    doc = EmployeeSpecDoc.model_validate(spec.spec)
    # What stands in no job description is only for who the owner may ask
    if doc.task_type(type) is None and not (work_of(doc, type) and member.owner_contact):
        return f"This is not part of {member.display_name}'s job."
    return None


def get_task(company_id: uuid.UUID, task_id: uuid.UUID) -> Task:
    task = db.session.scalar(scoped(Task, company_id).where(Task.id == task_id))
    if task is None:
        raise NotFoundError("We could not find that task.", code="task_not_found")
    return task


def visible_task(company_id: uuid.UUID, task_id: uuid.UUID) -> Task:
    """A task that may be opened: a private one is as if it did not exist."""
    task = get_task(company_id, task_id)
    if task.type in private_kinds():
        raise NotFoundError("We could not find that task.", code="task_not_found")
    return task


def try_again(company_id: uuid.UUID, task_id: uuid.UUID, *, actor: Actor) -> Task:
    """A person looked at a task that needed help and wants it to run once more."""
    with transaction():
        task = get_task(company_id, task_id)
        member = db.session.get(Member, task.assignee_id) if task.assignee_id else None
        spec = current_spec(member) if member else None
        problem = _why_not(member, spec, task.type) if member else None
        if problem:
            raise AppError(problem, code="cannot_run", status=409)
        waits = db.session.scalar(select(_waits_for_another(task.id)))
        changed = db.session.scalar(
            update(Task)
            .where(Task.id == task.id, Task.status.in_(("needs_help", "failed")))
            .values(
                status="pending" if waits else "ready",
                failures=0,
                status_reason=None,
                next_attempt_at=None,
                # A fresh start, so it uses the employee's present job description
                spec_version=spec.version if spec else None,
            )
            .returning(Task.status)
        )
        if changed is None:
            raise AppError(
                "This task is already being worked on, or finished.",
                code="task_not_waiting",
                status=409,
            )
        history(company_id, task.id, "task.retried", actor, {})
        if changed == "ready":
            send_task_after_commit(task.id, interactive=True)
    db.session.refresh(task)
    return task


# --- Running ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Claim:
    """One worker's right to run and finish one attempt at a task."""

    task_id: uuid.UUID
    company_id: uuid.UUID
    run_id: uuid.UUID
    member_id: uuid.UUID | None
    attempt: int
    type: str
    input: dict[str, Any]
    spec_version: int | None
    parent_id: uuid.UUID | None
    workflow_run_id: uuid.UUID | None
    checkpoint: dict[str, Any] | None
    part_kind: str = "work"


def claim_task(task_id: uuid.UUID, *, now: datetime | None = None) -> Claim | None:
    """Take a ready task, in one statement.

    None: someone else has it, it is done, or its company is archived.
    """
    now = now or now_utc()
    with transaction():
        row = db.session.execute(
            update(Task)
            .where(Task.id == task_id, Task.status == "ready", is_open(Task.company_id))
            .values(
                status="running",
                lease_until=now + LEASE,
                attempts=Task.attempts + 1,
                status_reason=None,
                next_attempt_at=None,
            )
            .returning(
                Task.company_id,
                Task.assignee_id,
                Task.attempts,
                Task.type,
                Task.input,
                Task.spec_version,
                Task.parent_id,
                Task.workflow_run_id,
                Task.checkpoint,
                Task.part_kind,
            )
            .execution_options(synchronize_session=False)
        ).one_or_none()
        if row is None:
            return None
        from app.services.work import credits

        level = db.session.scalar(select(Member.model_level).where(Member.id == row.assignee_id))
        if not credits.hold(task_id, row.company_id, row.type, row.parent_id, level):
            return None
        run = Run(
            id=uuid.uuid4(),
            company_id=row.company_id,
            task_id=task_id,
            member_id=row.assignee_id,
            attempt=row.attempts,
            status="running",
            started_at=now,
            data_origin="system",
        )
        db.session.add(run)
        emit_event(row.company_id, "task.started", {"task_id": task_id, "attempt": row.attempts})
        return Claim(
            task_id=task_id,
            company_id=row.company_id,
            run_id=run.id,
            member_id=row.assignee_id,
            attempt=row.attempts,
            type=row.type,
            input=row.input,
            spec_version=row.spec_version,
            parent_id=row.parent_id,
            workflow_run_id=row.workflow_run_id,
            checkpoint=row.checkpoint,
            part_kind=row.part_kind,
        )


def finish(claim: Claim, result: dict[str, Any]) -> bool:
    return conclude(claim, "done", run_status="done", result=result, failures=0)


def escalate(claim: Claim, reason: str) -> bool:
    """Trying again cannot help: a person has to look."""
    return conclude(claim, "needs_help", run_status="failed", reason=reason)


def wait_until(claim: Claim, until: datetime, reason: str) -> bool:
    """Nothing failed, it just may not go on yet. Does not use up a retry."""
    return conclude(
        claim, "retry_scheduled", run_status="waiting", reason=reason, next_attempt_at=until
    )


def fail_for_now(claim: Claim, reason: str, *, now: datetime | None = None) -> bool:
    """A temporary failure: wait 1, 5, then 15 minutes, then ask for help."""
    now = now or now_utc()
    failures = db.session.scalar(select(Task.failures).where(Task.id == claim.task_id)) + 1
    if failures > len(RETRY_DELAYS):
        return conclude(claim, "needs_help", run_status="failed", reason=reason, failures=failures)
    return conclude(
        claim,
        "retry_scheduled",
        run_status="failed",
        reason=reason,
        failures=failures,
        next_attempt_at=now + RETRY_DELAYS[failures - 1],
    )


def conclude(
    claim: Claim, status: str, *, run_status: str, reason: str | None = None, **changes: Any
) -> bool:
    """Store how an attempt ended. False: this worker lost its claim, so nothing changed."""
    reason = reason[:500] if reason else None
    with transaction():
        # Parents first, always: two parts that end together must wait for each other here
        lock_task(claim.parent_id)
        mine = db.session.scalar(
            update(Task)
            .where(
                Task.id == claim.task_id,
                Task.status == "running",
                # A later claim has a higher number, and only its result counts
                Task.attempts == claim.attempt,
            )
            .values(status=status, status_reason=reason, lease_until=None, **changes)
            .returning(Task.id)
            .execution_options(synchronize_session=False)
        )
        if mine is None:
            close_run(claim.run_id, "abandoned", "It finished too late; another attempt took over.")
        else:
            close_run(claim.run_id, run_status, reason)
            details = {"status": status, "attempt": claim.attempt, "reason": reason}
            actor = (
                Actor(kind="member", id=str(claim.member_id)) if claim.member_id else Actor.system()
            )
            history(claim.company_id, claim.task_id, f"task.{status}", actor, details)
            if status == "done":
                after_done(claim.company_id, claim.task_id)
            elif status in ("needs_help", "failed"):
                _child_run_needs_help(claim.task_id, reason)
    if mine is None:
        logger.warning("task %s: attempt %d came too late", claim.task_id, claim.attempt)
    return mine is not None


def lock_task(task_id: uuid.UUID | None) -> Task | None:
    """Nobody else can change this task until the transaction ends."""
    if task_id is None:
        return None
    return db.session.scalar(
        select(Task)
        .where(Task.id == task_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def after_done(company_id: uuid.UUID, task_id: uuid.UUID) -> None:
    """A task is done: start what waited for it, and close older tries at the same work.

    The caller holds the parent's lock, so of two parts that end together the second one
    sees both done.
    """
    done = db.session.get_one(Task, task_id, populate_existing=True)
    _child_run_is_done(done)
    followers = select(TaskDependency.task_id).where(TaskDependency.depends_on_id == task_id)
    _start_if_free(Task.id.in_(followers))
    if done.parent_id:
        _start_if_free(Task.id == done.parent_id)

    kind = get_task_kind(done.type)
    if kind and not kind.replaces_older:
        return
    replaced = db.session.scalars(
        update(Task)
        .where(
            Task.company_id == company_id,
            Task.assignee_id == done.assignee_id,
            Task.type == done.type,
            Task.status == "needs_help",
            Task.created_at < done.created_at,
            # A part belongs to its bigger task, which still waits for it
            Task.parent_id.is_(None),
        )
        .values(status="cancelled", status_reason=REPLACED)
        .returning(Task.id)
        .execution_options(synchronize_session=False)
    ).all()
    for old in replaced:
        details = {"reason": REPLACED, "replaced_by": task_id}
        history(company_id, old, "task.cancelled", Actor.system(), details)


def _start_if_free(which: Any) -> int:
    """Tasks that wait for others become ready once all of those are done."""
    part = aliased(Task)
    rows = db.session.execute(
        update(Task)
        .where(
            which,
            or_(
                and_(Task.status == "pending", ~_waits_for_another(Task.id)),
                and_(
                    Task.status == "waiting_children",
                    exists().where(part.parent_id == Task.id),
                    ~exists().where(part.parent_id == Task.id, part.status.not_in(GONE_ON)),
                ),
            ),
        )
        .values(status="ready", status_reason=None)
        .returning(Task.id, Task.company_id, Task.created_by_kind)
        .execution_options(synchronize_session=False)
    ).all()
    for row in rows:
        emit_event(row.company_id, "task.resumed", {"task_id": row.id})
    _send_all(rows)
    return len(rows)


def _waits_for_another(task_id: Any) -> Any:
    first = aliased(Task)
    return exists().where(
        TaskDependency.task_id == task_id,
        TaskDependency.depends_on_id == first.id,
        first.status.not_in(GONE_ON),
    )


def close_run(run_id: uuid.UUID, status: str, error: str | None) -> None:
    """End a run and add up what its steps used."""
    tokens_in, tokens_out, cost_micros = db.session.execute(
        select(
            func.coalesce(func.sum(RunStep.tokens_in), 0),
            func.coalesce(func.sum(RunStep.tokens_out), 0),
            func.coalesce(func.sum(RunStep.cost_micros), 0),
        ).where(RunStep.run_id == run_id)
    ).one()
    db.session.execute(
        update(Run)
        .where(Run.id == run_id)
        .values(
            status=status,
            error=error,
            finished_at=now_utc(),
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_micros=cost_micros,
        )
        .execution_options(synchronize_session=False)
    )


def history(
    company_id: uuid.UUID, task_id: uuid.UUID, action: str, actor: Actor, details: dict[str, Any]
) -> None:
    audit(company_id, action, actor=actor, target_type="task", target_id=task_id, details=details)
    emit_event(company_id, action, {"task_id": task_id, **details})


# --- Keeping things moving (called by the tick) -------------------------------------------


def wake_due_retries(now: datetime) -> int:
    """Tasks whose waiting time is over become ready again."""
    with transaction():
        rows = db.session.execute(
            update(Task)
            .where(Task.status == "retry_scheduled", Task.next_attempt_at <= now)
            .where(tick_may_touch(Task.company_id))
            .values(status="ready", updated_at=now)
            .returning(Task.id, Task.created_by_kind)
            .execution_options(synchronize_session=False)
        ).all()
        _send_all(rows)
    return len(rows)


def recover_lost_tasks(now: datetime) -> int:
    """Tasks whose worker disappeared go back to ready, or ask for help if it repeats."""
    with transaction():
        lost = db.session.scalars(
            select(Task)
            .where(Task.status == "running", Task.lease_until < now)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        ).all()
        for task in lost:
            task.failures += 1
            task.lease_until = None
            give_up = task.failures > len(RETRY_DELAYS)
            task.status = "needs_help" if give_up else "ready"
            task.status_reason = WORKER_LOST if give_up else None
            open_runs = select(Run.id).where(Run.task_id == task.id, Run.status == "running")
            for run_id in db.session.scalars(open_runs).all():
                close_run(run_id, "abandoned", "The worker stopped before it could finish.")
            details = {"status": task.status, "attempt": task.attempts, "reason": "worker lost"}
            history(task.company_id, task.id, "task.recovered", Actor.system(), details)
        _send_all([task for task in lost if task.status == "ready"])
    return len(lost)


def resume_waiting_tasks(now: datetime) -> int:
    """The safety net: tasks whose colleagues are done but that nobody started."""
    with transaction():
        return _start_if_free(
            and_(
                Task.status.in_(("pending", "waiting_children")),
                tick_may_touch(Task.company_id),
            )
        )


def resend_stale_tasks(now: datetime) -> int:
    """Ready tasks nobody picked up: their job was probably lost, so send it again."""
    with transaction():
        rows = db.session.execute(
            update(Task)
            .where(Task.status == "ready", Task.updated_at <= now - STALE_READY)
            .where(tick_may_touch(Task.company_id))
            # Counts as sent now, so the next tick does not send it again
            .values(updated_at=now)
            .returning(Task.id, Task.created_by_kind)
            .execution_options(synchronize_session=False)
        ).all()
        _send_all(rows)
    return len(rows)


def _send_all(rows: Any) -> None:
    for row in rows:
        send_task_after_commit(row.id, interactive=row.created_by_kind == "user")


# --- Waits, and runs that do a part of another run (S36-03) -------------------------------


def end_wait(
    company_id: uuid.UUID,
    task_id: uuid.UUID,
    result: dict[str, Any],
    *,
    actor: Actor,
    defaulted: bool = False,
) -> bool:
    """The thing a part waits for happened (or its time ran out): the part is done.

    The parent is locked first, as everywhere, and the part must still be waiting: two events
    at the same moment, or an event and the default, end a wait only once.
    """
    with transaction():
        parent_id = db.session.scalar(select(Task.parent_id).where(Task.id == task_id))
        lock_task(parent_id)
        ended = db.session.scalar(
            update(Task)
            .where(Task.id == task_id, Task.status == "waiting")
            .values(
                status="done",
                result=to_jsonable_python(result),
                status_reason=None,
                remind_on=None,
                default_on=None,
            )
            .returning(Task.id)
            .execution_options(synchronize_session=False)
        )
        if ended is None:
            return False
        history(company_id, task_id, "task.done", actor, {"status": "done", "defaulted": defaulted})
        if defaulted:
            emit_event(company_id, "workflow.defaulted", {"task_id": task_id})
        after_done(company_id, task_id)
    return True


def remind_waits(now: datetime) -> int:
    """A wait that has gone on long enough sends its reminder, once."""
    with transaction():
        rows = db.session.execute(
            update(Task)
            .where(Task.status == "waiting", Task.remind_on <= now)
            .where(tick_may_touch(Task.company_id))
            .values(remind_on=None)
            .returning(Task.id, Task.company_id, Task.wait_event, Task.title)
            .execution_options(synchronize_session=False)
        ).all()
        for row in rows:
            payload = {"task_id": row.id, "wait_event": row.wait_event, "title": row.title}
            emit_event(row.company_id, "workflow.reminder", payload)
    return len(rows)


def default_waits(now: datetime) -> int:
    """A wait whose time ran out ends with its default."""
    with transaction():
        due = db.session.execute(
            select(Task.id, Task.company_id, Task.input)
            .where(Task.status == "waiting", Task.default_on <= now)
            .where(tick_may_touch(Task.company_id))
        ).all()
    ended = 0
    for row in due:
        default = (row.input.get("wait") or {}).get("default") or {}
        if end_wait(
            row.company_id,
            row.id,
            default | {"defaulted": True},
            actor=Actor.system(),
            defaulted=True,
        ):
            ended += 1
    return ended


def _run_of_part(task_id: uuid.UUID) -> tuple[uuid.UUID | None, uuid.UUID | None]:
    """The part of a parent run that this task is the leader of, if it is one."""
    from app.models.work import WorkflowRun

    row = db.session.execute(
        select(Task.parent_id, WorkflowRun.part_id)
        .join(WorkflowRun, WorkflowRun.id == Task.workflow_run_id)
        .where(Task.id == task_id)
    ).one_or_none()
    if row is None or row.parent_id is not None:
        return None, None
    return row.part_id, task_id


def _child_run_is_done(done: Task) -> None:
    """A child run's leader is done: the part of the parent run that called it is done."""
    part_id, _ = _run_of_part(done.id)
    if part_id:
        end_wait(done.company_id, part_id, done.result or {}, actor=Actor.system())


def _child_run_needs_help(task_id: uuid.UUID, reason: str | None) -> None:
    """Something in a child run needs help: the part that called the run needs help too."""
    from app.models.work import WorkflowRun

    part_id = db.session.scalar(
        select(WorkflowRun.part_id)
        .join(Task, Task.workflow_run_id == WorkflowRun.id)
        .where(Task.id == task_id)
    )
    if part_id:
        db.session.execute(
            update(Task)
            .where(Task.id == part_id, Task.status == "waiting")
            .values(
                status="needs_help",
                status_reason=f"The work it asked for needs help: {reason}"[:500],
            )
            .execution_options(synchronize_session=False)
        )
