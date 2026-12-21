"""Run one task, from the claim to its stored outcome. Called by the worker."""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from flask import current_app

from app.core.errors import AppError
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
from app.engine import delegation
from app.engine.catalog.employee_spec import EmployeeSpecDoc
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
