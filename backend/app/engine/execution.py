"""Run one task, from the claim to its stored outcome. Called by the worker."""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timedelta
from typing import Any

from flask import current_app

from app.core.errors import AppError
from app.core.history import Actor
from app.core.scope import scoped
from app.core.task_kinds import (
    AskOwner,
    HandOut,
    NeedsHelp,
    TaskContext,
    TryAgainLater,
    WaitUntil,
    get_task_kind,
)
from app.core.transaction import transaction
from app.engine import delegation
from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.engine.tools.jobs import JobFailed, get_job, may_run, subject_maker
from app.engine.workflows import ask_again, start_workflow
from app.extensions import db
from app.models.workforce import EmployeeSpec
from app.services.work import approvals, tasks
from app.services.work.tasks import Claim

logger = logging.getLogger(__name__)

UNEXPECTED = "Something went wrong on our side while working on this."


def execute_task(task_id: uuid.UUID) -> str:
    """Returns how it ended, for the log. A second delivery of a job ends as "skipped"."""
    claim = tasks.claim_task(task_id)
    if claim is None:
        return "skipped"
    if claim.part_kind != "work":
        return _machine_part(claim)
    try:
        result = _work(claim)
    except HandOut as stop:
        db.session.rollback()
        return _hand_out(claim, stop)
    except AskOwner as stop:
        db.session.rollback()
        return _ask_owner(claim, stop)
    except WaitUntil as stop:
        db.session.rollback()
        tasks.wait_until(claim, stop.until, stop.reason)
        return "waiting"
    except NeedsHelp as stop:
        db.session.rollback()
        tasks.escalate(claim, stop.reason)
        return "needs help"
    except TryAgainLater as stop:
        db.session.rollback()
        tasks.fail_for_now(claim, stop.reason)
        return "failed for now"
    except AppError as error:
        # A rule of the business said no; asking again gives the same answer
        db.session.rollback()
        tasks.escalate(claim, error.message)
        return "needs help"
    except Exception:
        logger.exception("task %s failed unexpectedly", task_id)
        db.session.rollback()
        tasks.fail_for_now(claim, UNEXPECTED)
        return "failed for now"
    return "done" if tasks.finish(claim, result) else "too late"


def _machine_part(claim: Claim) -> str:
    """A part that no member does: a job runs, a wait begins, another workflow starts (S36-03)."""
    try:
        if claim.part_kind == "job":
            return _job(claim)
        if claim.part_kind == "wait":
            return _wait(claim)
        return _call(claim)
    except (NeedsHelp, AppError) as stop:
        db.session.rollback()
        tasks.escalate(claim, getattr(stop, "reason", None) or stop.message)
        return "needs help"
    except Exception:
        logger.exception("task %s failed unexpectedly", claim.task_id)
        db.session.rollback()
        tasks.fail_for_now(claim, UNEXPECTED)
        return "failed for now"


def _job(claim: Claim) -> str:
    job = get_job(claim.type.removeprefix("job."))
    if job is None or not may_run(job, claim.company_id):
        raise NeedsHelp("This machine work is not available for this company.")
    try:
        # What the run is about (for example a file) comes with the settings of the step
        settings = (claim.input.get("about") or {}) | (claim.input.get("settings") or {})
        result = job.run(claim.company_id, claim.task_id, settings)
    except JobFailed as failed:
        db.session.rollback()
        tasks.escalate(claim, str(failed))
        return "needs help"
    return "done" if tasks.finish(claim, result) else "too late"


def _wait(claim: Claim) -> str:
    wait = claim.input["wait"]
    now = tasks.now_utc()

    def at(hours: int | None) -> datetime | None:
        return now + timedelta(hours=hours) if hours else None

    ok = tasks.conclude(
        claim,
        "waiting",
        run_status="waiting",
        reason=f"Waiting for {wait['event_type']}.",
        wait_event=wait["event_type"],
        wait_subject=wait["subject"],
        remind_on=at(wait.get("remind_after_hours")),
        default_on=at(wait.get("default_after_hours")),
    )
    return "waiting" if ok else "too late"


def _call(claim: Claim) -> str:
    call = claim.input["call"]
    with transaction():
        # The part waits first, in the same transaction that starts the child, so the child can
        # not finish before the part is ready to hear of it
        if not tasks.conclude(
            claim, "waiting", run_status="waiting", reason="Waiting for the work."
        ):
            return "too late"
        about = call.get("about")
        if call["subject"] != "same":
            maker = subject_maker(call["subject"])
            if maker is None:
                raise NeedsHelp("The way to make what the other workflow is about is missing.")
            made = maker(claim.company_id, call.get("settings") or {}, call.get("parent") or {})
            about = made.get(call["about_key"])
        task, created = start_workflow(
            claim.company_id,
            call["workflow"],
            actor=Actor.system(),
            because="Asked for by another workflow.",
            about=about,
            idempotency_key=f"call:{claim.task_id}:{claim.attempt}",
            part_id=claim.task_id,
        )
        if not created:
            ask_again(claim.company_id, task, actor=Actor.system())
    return "waiting"


def _hand_out(claim: Claim, stop: HandOut) -> str:
    try:
        handed_out = delegation.hand_out(claim, stop.parts, stop.checkpoint)
    except Exception:
        # A mistake in a workflow or in our code: asking again gives the same answer
        logger.exception("task %s could not be handed out", claim.task_id)
        db.session.rollback()
        tasks.escalate(claim, UNEXPECTED)
        return "needs help"
    return "waiting for colleagues" if handed_out else "too late"


def _ask_owner(claim: Claim, stop: AskOwner) -> str:
    try:
        return approvals.propose(claim, stop, may_use=spec_of(claim).tools)
    except AppError as error:
        db.session.rollback()
        tasks.escalate(claim, error.message)
        return "needs help"
    except Exception:
        logger.exception("task %s could not ask the owner", claim.task_id)
        db.session.rollback()
        tasks.fail_for_now(claim, UNEXPECTED)
        return "failed for now"


def _work(claim: Claim) -> dict[str, Any]:
    kind = get_task_kind(claim.type)
    spec = spec_of(claim)
    if kind is None or spec is None:
        raise NeedsHelp("Nobody in the app can do this kind of work yet.")
    seconds = current_app.config["TASK_MAX_SECONDS"]
    if spec.limits.max_seconds:
        seconds = min(seconds, spec.limits.max_seconds)
    return kind.run(
        TaskContext(
            company_id=claim.company_id,
            task_id=claim.task_id,
            run_id=claim.run_id,
            member_id=claim.member_id,
            type=claim.type,
            input=claim.input,
            attempt=claim.attempt,
            spec=spec,
            deadline=time.monotonic() + seconds,
            workflow_run_id=claim.workflow_run_id,
            checkpoint=claim.checkpoint or {},
            parts=delegation.results_for(claim),
        )
    )


def spec_of(claim: Claim) -> EmployeeSpecDoc | None:
    """The version the task was created with, also when a newer one is active by now."""
    row = db.session.scalar(
        scoped(EmployeeSpec, claim.company_id).where(
            EmployeeSpec.member_id == claim.member_id, EmployeeSpec.version == claim.spec_version
        )
    )
    return EmployeeSpecDoc.model_validate(row.spec) if row else None
