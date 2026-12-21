"""Requests that wait for the owner, and what happens when the owner decides.

A request holds one exact action and is never edited. Approving it checks the records
again and then carries out precisely that action, in the same transaction as the decision
(decision D41): both are saved or neither is, so approving twice acts once.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any, Literal

from sqlalchemy import Select, select

from app.core.errors import AppError, ForbiddenError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.jobs import send_task_after_commit
from app.core.money import format_money
from app.core.pagination import Page, paginate
from app.core.scope import scoped
from app.core.task_kinds import AskOwner, get_task_kind
from app.core.transaction import transaction
from app.engine.tools.registry import Action, Impact, get_action
from app.extensions import db
from app.models.control import Approval
from app.models.org import Member
from app.models.work import Task
from app.services.company.companies import get_company
from app.services.records.finance import cash_after
from app.services.talk import notices
from app.services.work import tasks
from app.services.work.policies import judge
from app.services.work.tasks import Claim, now_utc

ANSWER_WITHIN = timedelta(days=7)
MAX_ROUNDS = 3
# More than this is not read in one go; the next ones follow once these are seen
MOST_TOLD = 20

Decision = Literal["approve", "reject", "change"]
STATUS_AFTER: dict[str, str] = {"approve": "approved", "reject": "rejected", "change": "changed"}
CLOSED = {
    "approved": "You already approved this.",
    "rejected": "You already said no to this.",
    "changed": "You already asked for a change here.",
    "outdated": "The records changed, so this request was closed.",
    "expired": "This request was closed because nobody answered in time.",
    "withdrawn": "This request was closed.",
    "by_rule": "This was done already, as your rule allows.",
}
NOBODY_ANSWERED = f"Nobody answered within {ANSWER_WITHIN.days} days, so nothing was done."
NOT_ALLOWED = "Your rules do not allow this, so nothing was done."


class _ClaimLost(Exception):
    """Another worker has the task by now, so nothing of this one may be saved."""


# --- Asking -------------------------------------------------------------------------------


def propose(claim: Claim, ask: AskOwner, *, may_use: list[str]) -> str:
    """An employee wants to change something: ask the owner, or follow the owner's rule.

    Raises ``AppError`` when the action makes no sense with today's records.
    """
    action = get_action(ask.action)
    if action is None or ask.action not in may_use:
        raise AppError("This employee may not do that.", code="not_allowed", status=403)
    try:
        with transaction():
            company = get_company(claim.company_id)
            member = db.session.get_one(Member, claim.member_id)
            arguments = action.arguments.model_validate(ask.arguments)
            impact = action.impact(claim.company_id, arguments)
            verdict = judge(member, action, impact)
            if verdict.rule == "refuse":
                raise AppError(NOT_ALLOWED, code="refused_by_rule", status=409)
            card = ask.card | {"over_limit": verdict.over_limit, "currency": company.currency}
            if impact.amount_minor is not None:
                card["money"] = cash_after(company, impact.amount_minor).as_dict()
            number = (claim.checkpoint or {}).get("round", 1)
            approval = Approval(
                id=uuid.uuid4(),
                company_id=claim.company_id,
                task_id=claim.task_id,
                requested_by_id=claim.member_id,
                round=number,
                action={"tool": action.name, "arguments": arguments.model_dump(mode="json")},
                summary=ask.summary[:500],
                amount_minor=impact.amount_minor,
                card=card,
                status="pending",
                expires_at=now_utc() + ANSWER_WITHIN,
                data_origin="system",
            )
            db.session.add(approval)
            actor = Actor(kind="member", id=str(claim.member_id))
            if verdict.rule == "ask":
                _history(approval, "approval.requested", actor)
                notices.notify_waiting(claim.company_id)
                saved = tasks.conclude(
                    claim, "waiting_approval", run_status="done", result=ask.result, failures=0
                )
            else:
                outcome = action.carry_out(claim.company_id, arguments, actor)
                approval.status, approval.outcome = "by_rule", outcome
                approval.rule = verdict.rule
                approval.decided_at = now_utc()
                _history(approval, "approval.done_by_rule", actor, rule=verdict.rule)
                result = ask.result | {"headline": outcome["headline"], "rule": verdict.rule}
                saved = tasks.conclude(claim, "done", run_status="done", result=result, failures=0)
            if not saved:
                raise _ClaimLost
    except _ClaimLost:
        return "too late"
    return "waiting for the owner" if verdict.rule == "ask" else "done"


# --- Deciding -----------------------------------------------------------------------------


def decide(
    company_id: uuid.UUID,
    approval_id: uuid.UUID,
    decision: Decision,
    *,
    actor: Actor,
    reason: str | None = None,
) -> Approval:
    """The owner's decision. The same decision twice changes nothing the second time."""
    if actor.kind != "user":
        raise ForbiddenError("Only the owner can decide this.")
    reason = (reason or "").strip()[:500] or None
    if decision == "change" and not reason:
        raise ValidationFailedError("Say what should be different.")
    with transaction():
        approval, task = _lock(get_approval(company_id, approval_id))
        if approval.status == STATUS_AFTER[decision]:
            return approval
        if approval.status != "pending":
            raise AppError(CLOSED[approval.status], code="already_decided", status=409)
        if approval.expires_at <= now_utc():
            raise AppError(CLOSED["expired"], code="already_decided", status=409)

        approval.decided_by, approval.decided_at = actor.id, now_utc()
        if decision == "approve":
            _approve(approval, task, actor)
        elif decision == "reject":
            _close(approval, "rejected", reason, actor)
            told = f"You said no: {_quote(reason)}" if reason else "You said no."
            _cancel(task, f"{told} Nothing was done.", actor)
        else:
            _close(approval, "changed", reason, actor)
            kind = get_task_kind(task.type)
            if kind and kind.takes_changes:
                _next_round(task, approval, actor, note=reason)
            else:
                _cancel(task, f"You asked for a change: {_quote(reason)} Nothing was done.", actor)
    return approval


def _approve(approval: Approval, task: Task, actor: Actor) -> None:
    action = get_action(approval.action["tool"])
    arguments = action.arguments.model_validate(approval.action["arguments"])
    changed = None
    try:
        impact = action.impact(approval.company_id, arguments)
    except AppError as error:
        changed = error.message
    else:
        if _refused(approval, action, impact):
            _close(approval, "withdrawn", NOT_ALLOWED, actor)
            _cancel(task, NOT_ALLOWED, actor)
            return
        changed = _what_changed(approval, impact)
    if changed:
        _close(approval, "outdated", changed, actor)
        kind = get_task_kind(task.type)
        if kind and kind.plans_again:
            _next_round(task, approval, actor)
        else:
            _set(task, "needs_help", f"{changed} Nothing was done.", actor)
        return

    outcome = action.carry_out(approval.company_id, arguments, actor)
    approval.status, approval.outcome = "approved", outcome
    _history(approval, "approval.approved", actor)
    task.result = (task.result or {}) | {"headline": outcome["headline"]}
    _set(task, "done", None, actor)
    db.session.flush()
    tasks.after_done(approval.company_id, task.id)


def _what_changed(approval: Approval, impact: Impact) -> str | None:
    """Why the card the owner saw is no longer true, or None."""
    company = get_company(approval.company_id)
    if impact.amount_minor != approval.amount_minor:
        return "The amount is different by now."
    if impact.amount_minor is None:
        return None
    now = cash_after(company, impact.amount_minor)
    if now.left_minor < 0 <= approval.card["money"]["left_minor"]:
        missing = format_money(-now.left_minor, company.currency)
        return f"There is less money than when this was written: {missing} is missing now."
    return None


def _refused(approval: Approval, action: Action, impact: Impact) -> bool:
    member = db.session.get_one(Member, approval.requested_by_id)
    return judge(member, action, impact).rule == "refuse"


def _next_round(task: Task, approval: Approval, actor: Actor, *, note: str | None = None) -> None:
    """The employee makes a new request; the old one stays closed."""
    if approval.round >= MAX_ROUNDS:
        _cancel(
            task, f"This was tried {MAX_ROUNDS} times. Nothing was done. Start it again.", actor
        )
        return
    about = {"round": approval.round + 1, "note": note, "why": approval.reason}
    # What earlier rounds settled stays true, for example quantities the owner asked for
    task.checkpoint = (task.checkpoint or {}) | about
    _set(task, "ready", None, actor)
    send_task_after_commit(task.id, interactive=True)


# --- Closing without the owner ------------------------------------------------------------


def close_unanswered(now: datetime) -> int:
    """Called by the tick: a request nobody answered does nothing."""
    late = db.session.scalars(
        select(Approval.id).where(Approval.status == "pending", Approval.expires_at <= now)
    ).all()
    closed = 0
    for approval_id in late:
        with transaction():
            approval, task = _lock(db.session.get_one(Approval, approval_id))
            if approval.status == "pending":
                approval.decided_at = now
                _close(approval, "expired", NOBODY_ANSWERED, Actor.system())
                _cancel(task, NOBODY_ANSWERED, Actor.system())
                closed += 1
    return closed


def check_waiting_requests(company_id: uuid.UUID, tool_key: str) -> int:
    """A rule changed: close the waiting requests it forbids. Done work stays done."""
    waiting = db.session.scalars(
        scoped(Approval, company_id).where(
            Approval.status == "pending", Approval.action["tool"].astext == tool_key
        )
    ).all()
    closed = 0
    for found in waiting:
        with transaction():
            approval, task = _lock(found)
            if approval.status != "pending":
                continue
            action = get_action(tool_key)
            arguments = action.arguments.model_validate(approval.action["arguments"])
            try:
                impact = action.impact(company_id, arguments)
            except AppError:
                # Not true any more; the owner hears why when trying to approve it
                continue
            if _refused(approval, action, impact):
                approval.decided_at = now_utc()
                _close(approval, "withdrawn", NOT_ALLOWED, Actor.system())
                _cancel(task, NOT_ALLOWED, Actor.system())
                closed += 1
    return closed


# --- Reading ------------------------------------------------------------------------------


def get_approval(company_id: uuid.UUID, approval_id: uuid.UUID) -> Approval:
    approval = db.session.scalar(scoped(Approval, company_id).where(Approval.id == approval_id))
    if approval is None:
        raise NotFoundError("We could not find that request.", code="approval_not_found")
    return approval


def list_approvals(company_id: uuid.UUID, *, status: str | None = None) -> list[Approval]:
    """Newest first. More than fifty waiting requests would be a fault of their own."""
    query = scoped(Approval, company_id)
    if status:
        query = query.where(Approval.status == status)
    return list(db.session.scalars(query.order_by(Approval.created_at.desc()).limit(50)))


def past_decisions(
    company_id: uuid.UUID, *, cursor: str | None = None, limit: int | None = None
) -> Page:
    """What became of every request that does not wait any more, the latest answer first."""
    query = scoped(Approval, company_id).where(
        Approval.status != "pending", Approval.decided_at.is_not(None)
    )
    columns = [Approval.decided_at, Approval.id]
    return paginate(query, columns, cursor=cursor, limit=limit, newest_first=True)


def _not_seen(company_id: uuid.UUID) -> Select:
    """Done without asking, by a rule that says "do it and tell me", and not seen yet."""
    return scoped(Approval, company_id).where(
        Approval.status == "by_rule", Approval.rule == "report", Approval.seen_at.is_(None)
    )


def done_and_told(company_id: uuid.UUID) -> list[Approval]:
    """What the owner still has to be told, the newest first."""
    query = _not_seen(company_id).order_by(Approval.decided_at.desc(), Approval.id)
    return list(db.session.scalars(query.limit(MOST_TOLD)))


def mark_seen(company_id: uuid.UUID, approval_ids: list[uuid.UUID], *, actor: Actor) -> int:
    """The owner read these. Only what was shown is marked: more may be done by now."""
    with transaction():
        found = db.session.scalars(
            _not_seen(company_id).where(Approval.id.in_(approval_ids)).with_for_update()
        ).all()
        for approval in found:
            approval.seen_at = now_utc()
            details = {"approval_id": approval.id, "task_id": approval.task_id}
            audit(
                company_id,
                "approval.seen",
                actor=actor,
                target_type="approval",
                target_id=approval.id,
                details=details,
            )
            emit_event(company_id, "approval.seen", details)
    return len(found)


def latest_for(task: Task) -> Approval | None:
    query = scoped(Approval, task.company_id).where(Approval.task_id == task.id)
    return db.session.scalars(query.order_by(Approval.round.desc()).limit(1)).first()


# --- Helpers ------------------------------------------------------------------------------


def _lock(approval: Approval) -> tuple[Approval, Task]:
    """The task first (after its parent), then the request: the same order everywhere."""
    parent_id = db.session.scalar(select(Task.parent_id).where(Task.id == approval.task_id))
    tasks.lock_task(parent_id)
    task = tasks.lock_task(approval.task_id)
    locked = db.session.scalar(
        select(Approval)
        .where(Approval.id == approval.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return locked, task


def _quote(words: str) -> str:
    """The owner's words as the end of a sentence, with one full stop."""
    return f'"{words}"' if words[-1] in ".!?" else f'"{words}".'


def _close(approval: Approval, status: str, reason: str | None, actor: Actor) -> None:
    approval.status, approval.reason = status, reason
    _history(approval, f"approval.{status}", actor)


def _cancel(task: Task, reason: str, actor: Actor) -> None:
    _set(task, "cancelled", reason, actor)


def _set(task: Task, status: str, reason: str | None, actor: Actor) -> None:
    if task.status != "waiting_approval":
        raise RuntimeError(f"task {task.id} does not wait for a decision")
    task.status, task.status_reason = status, reason[:500] if reason else None
    details = {"status": status, "reason": reason}
    tasks.history(task.company_id, task.id, f"task.{status}", actor, details)


def _history(approval: Approval, action: str, actor: Actor, **more: Any) -> None:
    """The audit row names the exact action, its amount and what came of it."""
    details = {
        "task_id": approval.task_id,
        "round": approval.round,
        "action": approval.action,
        "amount_minor": approval.amount_minor,
        "reason": approval.reason,
        "outcome": approval.outcome,
        **more,
    }
    audit(
        approval.company_id,
        action,
        actor=actor,
        target_type="approval",
        target_id=approval.id,
        details=details,
    )
    # Events reach screens that staff may see later, so they carry no amounts
    emit_event(
        approval.company_id, action, {"approval_id": approval.id, "task_id": approval.task_id}
    )
