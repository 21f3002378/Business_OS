"""A company that is only a description yet, until the owner creates it (decisions D58 to D61).

It exists from the first sentence, with only its head in it: reading the description is the
head's first task. So the limits, the data rule and the record of every call hold for it as for
any other company. What is proposed is worked out again at every look, from the text, what was
read in it, and the answers.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import select, update

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import COMPANY_NOT_FOUND, scoped
from app.core.transaction import transaction
from app.engine.data_rule import ai_may_read, terms_to_agree_with
from app.extensions import db
from app.models.auth import User
from app.models.company import Company, CompanyPlan, Membership
from app.models.org import Member
from app.models.work import Task
from app.services.accounts import agreement
from app.services.company import first_steps
from app.services.company.builder import (
    Answers,
    Chosen,
    Proposal,
    Question,
    Reading,
    all_questions,
    build_template,
    check_answers,
    limits_of,
    open_questions,
    propose,
)
from app.services.company.building_blocks import building_blocks
from app.services.company.companies import fill_company, new_company, set_archived
from app.services.company.specs import get_role, install_spec
from app.services.company.templates import get_template
from app.services.work import tasks

PLAN_COMPANY = "org.plan_company"
DRAFT_NAME = "New company"
SHORTEST_TEXT = 20
# Nothing has run yet, or it can still run later
OPEN = ("pending", "ready", "retry_scheduled", "needs_help")
REPLACED = "You went on without it."


@dataclass(frozen=True)
class PlanView:
    """How far the plan is, and what the owner can do now."""

    company: Company
    plan: CompanyPlan
    # reading, waiting, unclear, questions, proposal or created
    state: str
    # Why the AI cannot read the text now
    problem: str | None
    ai_may_read: bool
    questions: list[Question]
    proposal: Proposal | None


@dataclass(frozen=True)
class Draft:
    company_id: uuid.UUID
    description: str
    is_sample: bool
    started_at: datetime


# --- Starting -----------------------------------------------------------------------------


def start_draft(
    user_id: int,
    description: str,
    *,
    is_sample: bool,
    by_hand: bool,
    actor: Actor,
    ai_reads: bool | None = None,
    terms_version: int | None = None,
) -> tuple[Company, bool]:
    """The owner describes a business. The same text again, while it is open, gives the draft
    that is already there. Returns whether it is new.

    ``ai_reads`` is the owner's answer to the first question of a real company (S30-02): a yes is
    recorded at once, so the AI may read the description. ``terms_version`` is the text they read.
    """
    description = description.strip() if by_hand else _long_enough(description)
    with transaction():
        # Two quick clicks: the second one waits here and finds the draft of the first
        db.session.scalar(select(User.id).where(User.id == user_id).with_for_update())
        same = db.session.scalar(
            _open_drafts(user_id).where(
                CompanyPlan.description == description, Company.is_sample == is_sample
            )
        )
        if same:
            return same, False

        blocks = building_blocks()
        company = new_company(
            owner_id=user_id,
            name=DRAFT_NAME,
            template=get_template(blocks.templates[-1].template),
            is_sample=is_sample,
            draft=True,
        )
        origin = "generated" if is_sample else "system"
        head = Member(
            id=uuid.uuid4(),
            company_id=company.id,
            kind="ai",
            role_key=blocks.head.key,
            display_name=blocks.head.name,
            title=blocks.head.title,
            owner_contact=True,
            data_origin=origin,
        )
        plan = CompanyPlan(
            company_id=company.id,
            description=description,
            by_hand=by_hand or not _ai_may_read(company),
            data_origin=origin if is_sample else "entered",
        )
        db.session.add_all([head, plan])
        db.session.flush()
        install_spec(company, head, get_role(blocks.builder_role), actor=actor, data_origin=origin)
        _history(company, "company.draft_started", actor)
        if ai_reads and not is_sample:
            _record_yes(company, terms_version, actor)
            plan.by_hand = by_hand or not _ai_may_read(company)
        if not plan.by_hand:
            _let_read(company, plan, actor)
    return company, True


def _open_drafts(user_id: int):
    return (
        select(Company)
        .join(CompanyPlan, CompanyPlan.company_id == Company.id)
        .join(Membership, Membership.company_id == Company.id)
        .where(Membership.user_id == user_id, Company.draft, Company.archived_at.is_(None))
        .order_by(Company.created_at.desc())
    )


def list_drafts(user_id: int) -> list[Draft]:
    """Companies that this user described and did not create yet, the newest first."""
    rows = db.session.execute(_open_drafts(user_id).add_columns(CompanyPlan.description)).all()
    return [
        Draft(company.id, description, company.is_sample, company.created_at)
        for company, description in rows
    ]


def _long_enough(text: str) -> str:
    text = text.strip()
    if len(text) < SHORTEST_TEXT:
        raise ValidationFailedError(
            "Please write two or three sentences about your business.",
            code="too_short",
            fields=[{"field": "text", "message": "What do you sell, make or do?"}],
        )
    return text


def _record_yes(company: Company, version: int | None, actor: Actor) -> None:
    terms = terms_to_agree_with()
    if terms is None:
        return
    if version != terms.version:
        raise AppError(
            "This text has changed in the meantime. Please read it again.",
            code="text_changed",
            status=409,
        )
    agreement.record(company, terms, actor)


def _ai_may_read(company: Company) -> bool:
    tier = get_role(building_blocks().builder_role).task_type(PLAN_COMPANY).tier
    return ai_may_read(company.id, tier)


def _let_read(company: Company, plan: CompanyPlan, actor: Actor) -> None:
    head = _head(company.id)
    title = tasks.spec_doc(head).task_type(PLAN_COMPANY).title
    task, _ = tasks.create_task(
        company.id, type=PLAN_COMPANY, title=title, member=head, actor=actor
    )
    plan.task_id = task.id


def _head(company_id: uuid.UUID) -> Member:
    return db.session.scalars(
        scoped(Member, company_id).where(Member.reports_to_id.is_(None))
    ).one()


def _history(company: Company, action: str, actor: Actor) -> None:
    audit(company.id, action, actor=actor, target_type="company", target_id=company.id)
    emit_event(company.id, action, {"company_id": company.id})


# --- How far it is ------------------------------------------------------------------------


def get_plan(company_id: uuid.UUID) -> CompanyPlan:
    plan = db.session.scalar(scoped(CompanyPlan, company_id))
    if plan is None:
        raise NotFoundError("This company was not made from a description.", code="no_plan")
    return plan


def look_at(company_id: uuid.UUID) -> PlanView:
    """The plan as it is now."""
    company = db.session.get_one(Company, company_id, populate_existing=True)
    plan = get_plan(company_id)
    may_read = _ai_may_read(company)

    def view(state: str, **more: Any) -> PlanView:
        known = {"problem": None, "questions": [], "proposal": None} | more
        return PlanView(company=company, plan=plan, state=state, ai_may_read=may_read, **known)

    if not company.draft:
        return view("created")
    if plan.by_hand:
        reading, questions = Reading(), all_questions()
    else:
        task = tasks.get_task(company_id, plan.task_id)
        if task.status != "done":
            stuck = task.status in ("retry_scheduled", "needs_help")
            return view("waiting" if stuck else "reading", problem=task.status_reason)
        if task.result["reading"] is None:
            return view("unclear")
        reading = Reading.model_validate(task.result["reading"])
        questions = open_questions(reading, plan.description)
    if questions and plan.answers is None:
        return view("questions", questions=questions)
    proposal = propose(reading, plan.answers or {}, plan.description)
    return view("proposal", questions=questions, proposal=proposal)


# --- What the owner does with it ----------------------------------------------------------


def describe_again(company_id: uuid.UUID, description: str, *, actor: Actor) -> None:
    """Another text: everything that followed from the first one starts again."""
    description = _long_enough(description)
    with transaction():
        company, plan = _lock(company_id)
        if description == plan.description and not plan.by_hand:
            task = tasks.get_task(company_id, plan.task_id)
            if task.status == "needs_help":
                tasks.try_again(company_id, task.id, actor=actor)
                return
        _stop_reading(plan, actor)
        plan.description = description
        plan.answers = None
        plan.by_hand = not _ai_may_read(company)
        if not plan.by_hand:
            _let_read(company, plan, actor)


def go_on_by_hand(company_id: uuid.UUID, *, actor: Actor) -> None:
    """The owner ticks the questions, and no AI is needed."""
    with transaction():
        _, plan = _lock(company_id)
        if not plan.by_hand:
            _stop_reading(plan, actor)
            plan.by_hand = True
            plan.answers = None


def answer(company_id: uuid.UUID, answers: Answers) -> None:
    with transaction():
        _, plan = _lock(company_id)
        seen = look_at(company_id)
        if seen.state not in ("questions", "proposal"):
            raise _not_ready()
        plan.answers = check_answers(answers, seen.questions, by_hand=plan.by_hand)


def create_from_draft(company_id: uuid.UUID, chosen: Chosen, *, actor: Actor) -> Company:
    """The company as the owner sees it on the screen, all of it or nothing.

    The second of two clicks waits for the first one and gets the same company.
    """
    with transaction():
        company = _locked_company(company_id)
        if not company.draft:
            return company
        seen = look_at(company_id)
        if seen.proposal is None:
            raise _not_ready()
        template = build_template(seen.proposal, chosen)
        reading = _reading_of(seen)
        company.name = chosen.company_name.strip()
        company.draft = False
        seen.plan.chosen = chosen.model_dump(mode="json")
        fill_company(
            company,
            template,
            actor=actor,
            head=_head(company_id),
            head_also_does=building_blocks().only_in_samples if company.is_sample else None,
            settings={
                "limits": limits_of(seen.proposal, chosen),
                "business": {
                    "lines": [
                        {"key": line.key, "label": line.label} for line in seen.proposal.lines
                    ],
                    "goods": reading.goods,
                    "materials": reading.materials,
                },
            },
        )
        if not company.is_sample:
            # The one question at the start (D127): a yes is kept like the one on This company
            terms = terms_to_agree_with()
            if (
                chosen.ai_reads
                and terms is not None
                and not agreement.agreement_of(company.id).agreed
            ):
                agreement.agree(company.id, terms.version, actor=actor)
            first_steps.begin(company)
    return company


def throw_away(company_id: uuid.UUID, *, actor: Actor) -> None:
    """It disappears for the owner. As everywhere, nothing is deleted (decision D52)."""
    with transaction():
        _, plan = _lock(company_id)
        _stop_reading(plan, actor)
        set_archived(company_id, True, actor=actor)


def _reading_of(seen: PlanView) -> Reading:
    if seen.plan.by_hand:
        return Reading()
    task = tasks.get_task(seen.company.id, seen.plan.task_id)
    return Reading.model_validate(task.result["reading"])


def _locked_company(company_id: uuid.UUID) -> Company:
    company = db.session.scalar(
        select(Company)
        .where(Company.id == company_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if company is None:
        raise NotFoundError(COMPANY_NOT_FOUND, code="company_not_found")
    return company


def _lock(company_id: uuid.UUID) -> tuple[Company, CompanyPlan]:
    """Only one change at a time, and none after the company was created."""
    company = _locked_company(company_id)
    if not company.draft:
        raise AppError("This company is created already.", code="already_created", status=409)
    plan = get_plan(company_id)
    db.session.refresh(plan)
    return company, plan


def _not_ready() -> AppError:
    return AppError(
        "The description is not read yet, or a question is still open.",
        code="plan_not_ready",
        status=409,
    )


def _stop_reading(plan: CompanyPlan, actor: Actor) -> None:
    """What is not running yet would only cost a call."""
    stopped = db.session.scalar(
        update(Task)
        .where(Task.id == plan.task_id, Task.status.in_(OPEN))
        .values(status="cancelled", status_reason=REPLACED, next_attempt_at=None)
        .returning(Task.id)
        .execution_options(synchronize_session=False)
    )
    if stopped:
        tasks.history(plan.company_id, stopped, "task.cancelled", actor, {"reason": REPLACED})
