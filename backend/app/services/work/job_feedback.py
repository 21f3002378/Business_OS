"""\"This was wrong\": the owner says what was wrong with finished work, and the CEO proposes
a better job card (S18-10).

The proposal is made of at most three changes from a closed list. Code checks every change
against the rules of the job card and drops one that breaks them. Nothing changes until the
owner presses yes; a sentence never approves (D81). Without the AI's agreement no model is
asked and the owner changes the job card by hand.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit
from app.core.names import Names
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.data_rule import ai_may_read
from app.extensions import db
from app.models.forms import WrongResult
from app.models.org import Member
from app.models.work import Task
from app.services.company.specs import job_for_member
from app.services.talk import talk
from app.services.work import job_card, tasks

JOB_FEEDBACK = "org.job_feedback"
LONGEST_WORDS = 500
MOST_CHANGES = 3
OPS = ("add_duty", "change_duty", "add_limit", "remove_own_limit")
TIER = "standard"


@dataclass(frozen=True)
class Started:
    # "ai": the CEO is asked; "by_hand": no model may read, so the job card editor opens
    mode: str
    task_id: uuid.UUID | None
    member_id: uuid.UUID
    words: str


def propose(company_id: uuid.UUID, task_id: uuid.UUID, words: str, *, actor: Actor) -> Started:
    words = " ".join(words.split())
    if not words or len(words) > LONGEST_WORDS:
        raise ValidationFailedError(
            f"Say in at most {LONGEST_WORDS} letters what was wrong.",
            fields=[{"field": "words", "message": "1 to 500 letters"}],
        )
    with transaction():
        done = tasks.get_task(company_id, task_id)
        who = db.session.get(Member, done.assignee_id) if done.assignee_id else None
        if who is None or who.kind != "ai" or done.status != "done":
            raise AppError(
                "Only finished work of an AI employee can be marked as wrong.",
                code="not_markable",
                status=409,
            )
        _keep_the_case(company_id, done, who, words)
        if not ai_may_read(company_id, TIER):
            return Started("by_hand", None, who.id, words)
        head = talk.head_of(company_id)
        task, _ = tasks.create_task(
            company_id,
            type=JOB_FEEDBACK,
            title=f"A better job card for {who.display_name}",
            member=head,
            actor=actor,
            input={"task_id": str(task_id), "member_id": str(who.id), "words": words},
            idempotency_key=f"feedback:{task_id}:{_hash(words)}",
        )
    return Started("ai", task.id, who.id, words)


def _hidden(value: Any, names: Names) -> Any:
    """The same structure with every name and contact detail in the words hidden."""
    if isinstance(value, str):
        return names.hide(value)
    if isinstance(value, list):
        return [_hidden(each, names) for each in value]
    if isinstance(value, dict):
        return {key: _hidden(each, names) for key, each in value.items()}
    return value


def _keep_the_case(company_id: uuid.UUID, done: Task, who: Member, words: str) -> None:
    """Work of an ability that was wrong becomes a case for the exam (S31-07). Names are hidden,
    and only the rows of sample companies ever leave for the repository."""
    if not done.type.startswith("ab."):
        return
    from app.services.company.companies import get_company, origin_for

    company = get_company(company_id)
    names = Names(company_id)
    db.session.add(
        WrongResult(
            id=uuid.uuid4(),
            company_id=company_id,
            task_id=done.id,
            role=who.role_key or "",
            work=done.type,
            given=_hidden(dict(done.input or {}), names),
            result=_hidden(dict(done.result or {}), names),
            words=names.hide(words),
            is_sample=company.is_sample,
            data_origin=origin_for(company, Actor.system()),
        )
    )


def _hash(words: str) -> str:
    return hashlib.sha1(words.encode()).hexdigest()[:16]


# --- The changes: code ---------------------------------------------------------------------


@dataclass(frozen=True)
class Plan:
    mission: str
    duties: list[str]
    own_limits: list[str]
    kept: list[dict[str, Any]]
    dropped: int


def apply_to_card(card: job_card.JobCard, tools: list[str], changes: list[dict[str, Any]]) -> Plan:
    """The new lines, and which changes were kept. A change that breaks a rule is dropped."""
    duties, own = list(card.duties), list(card.own_limits)
    kept: list[dict[str, Any]] = []
    for change in changes[:MOST_CHANGES]:
        op, number = change.get("op"), change.get("number")
        text = " ".join(str(change.get("text", "")).split())
        if op not in OPS:
            continue
        if op in ("add_duty", "change_duty", "add_limit") and (
            not text or len(text) > job_card.LONGEST_LINE or _names_a_tool(text, tools)
        ):
            continue
        if op == "add_duty" and len(duties) < job_card.MOST_DUTIES:
            before, duties = None, [*duties, text]
        elif op == "change_duty" and isinstance(number, int) and 1 <= number <= len(duties):
            before, duties[number - 1] = duties[number - 1], text
        elif (
            op == "add_limit"
            and text not in card.locked_limits
            and len(own) < job_card.MOST_OWN_LIMITS
        ):
            before, own = None, [*own, text]
        elif op == "remove_own_limit" and isinstance(number, int) and 1 <= number <= len(own):
            before, text = own[number - 1], ""
            own = [line for index, line in enumerate(own, 1) if index != number]
        else:
            continue
        kept.append(
            {
                "op": op,
                "number": number if isinstance(number, int) else None,
                "text": text,
                "before": before,
                "reason": " ".join(str(change.get("reason", "")).split())[:200],
            }
        )
    return Plan(card.mission, duties, own, kept, len(changes[:MOST_CHANGES]) - len(kept))


def _names_a_tool(text: str, tools: list[str]) -> bool:
    lowered = text.casefold()
    return any(
        tool.casefold().replace("_", " ") in lowered or tool.casefold() in lowered for tool in tools
    )


# --- The owner's yes -----------------------------------------------------------------------


def _proposal(company_id: uuid.UUID, task_id: uuid.UUID) -> Task:
    task = db.session.scalar(
        scoped(Task, company_id)
        .where(Task.id == task_id, Task.type == JOB_FEEDBACK)
        .with_for_update()
    )
    if task is None or task.status != "done" or not (task.result or {}).get("changes"):
        raise NotFoundError("There is no proposal to answer.", code="proposal_not_found")
    return task


def proposal_of(company_id: uuid.UUID, task_id: uuid.UUID) -> dict[str, Any]:
    """What the CEO proposed, as it was saved."""
    return dict(_proposal(company_id, task_id).result)


def apply(company_id: uuid.UUID, task_id: uuid.UUID, *, actor: Actor) -> job_card.JobCard:
    """Yes: the kept changes become a new version of the job card, by the rules of the card."""
    with transaction():
        task = _proposal(company_id, task_id)
        result = dict(task.result)
        if result.get("answer"):
            raise AppError("This was answered already.", code="already_answered", status=409)
        member_id = uuid.UUID(result["member_id"])
        card = job_card.card_of(company_id, member_id)
        member = db.session.get_one(Member, member_id)
        spec_tools = list(job_for_member(member).tools) if member.role_key else []
        plan = apply_to_card(card, spec_tools, result["changes"])
        if not plan.kept:
            raise AppError(
                "Nothing of this can be applied now.", code="nothing_to_apply", status=409
            )
        new = job_card.change_card(
            company_id,
            member_id,
            mission=plan.mission,
            duties=plan.duties,
            own_limits=plan.own_limits,
            actor=actor,
        )
        task.result = result | {"answer": "yes"}
        audit(
            company_id,
            "employee.job_feedback_applied",
            actor=actor,
            target_type="task",
            target_id=task.id,
            details={"member_id": member_id, "from_task": result.get("from_task")},
        )
    return new


def dismiss(company_id: uuid.UUID, task_id: uuid.UUID, *, actor: Actor) -> None:
    """No: nothing changes."""
    with transaction():
        task = _proposal(company_id, task_id)
        if (task.result or {}).get("answer"):
            raise AppError("This was answered already.", code="already_answered", status=409)
        task.result = dict(task.result) | {"answer": "no"}
        audit(
            company_id,
            "employee.job_feedback_declined",
            actor=actor,
            target_type="task",
            target_id=task.id,
        )


def wrong_across_companies(role: str | None = None, *, most: int = 200) -> list[dict[str, Any]]:
    """For the control room (S34-04): what owners marked as wrong, newest first, with the post,
    the kind of work, the day, sample or real, and the owner's words as they were kept (names
    hidden). No company names."""
    query = select(WrongResult).order_by(WrongResult.created_at.desc()).limit(most)
    if role:
        query = query.where(WrongResult.role == role)
    return [
        {
            "role": row.role,
            "work": row.work,
            "on": row.created_at.date().isoformat(),
            "is_sample": row.is_sample,
            "words": row.words,
            "task": str(row.task_id),
        }
        for row in db.session.scalars(query)
    ]


def roles_marked_wrong() -> list[str]:
    """The posts that have a wrong result, for the filter."""
    return list(db.session.scalars(select(WrongResult.role).distinct().order_by(WrongResult.role)))
