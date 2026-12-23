"""The owner asks for work, and only the top of the company is asked (decision D43).

The owner talks to the CEO, or to another contact that the template marks. The contact passes
the work to the employee below who does it. The owner can still read everybody's work.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.core.errors import AppError, NotFoundError, PostMissingError, ValidationFailedError
from app.core.history import Actor
from app.core.scope import scoped
from app.engine.catalog.employee_spec import EmployeeSpecDoc, TaskType
from app.engine.workflows import (
    ask_again,
    members_by_role,
    missing_roles,
    start_workflow,
    workflow_led_by,
)
from app.extensions import db
from app.models.org import AT_WORK, Member
from app.models.work import Task
from app.models.workforce import EmployeeSpec
from app.services.work import tasks


@dataclass(frozen=True)
class Request:
    """Something the owner can ask a contact for, and who does it."""

    work: TaskType
    done_by: Member


def ask(
    company_id: uuid.UUID,
    member_id: uuid.UUID,
    type: str,
    *,
    actor: Actor,
    text: str | None = None,
) -> tuple[Task, bool]:
    """Give the work to whoever does it. Returns the task and whether it is new. A ``text`` is
    a message for the work of an own post (S47-06); other work takes none."""
    contact = db.session.scalar(scoped(Member, company_id).where(Member.id == member_id))
    if contact is None:
        raise NotFoundError("We could not find that employee.", code="member_not_found")
    if not contact.owner_contact:
        top = contacts(company_id)[contact.id]
        raise AppError(
            f"Please ask {top.display_name} ({top.title}). {contact.display_name} gets work "
            f"from {top.display_name}.",
            code="ask_the_contact",
            status=409,
        )
    workflow = workflow_led_by(contact, type)
    if workflow and text is None:
        task, is_new = start_workflow(company_id, workflow.key, actor=actor)
        return (task, True) if is_new else (ask_again(company_id, task, actor=actor), False)
    waiting = workflow_led_by(contact, type, enabled=None)
    if waiting is not None:
        from app.engine.catalog.workflow_doc import WorkflowDoc
        from app.services.company import posts

        doc = WorkflowDoc.model_validate(waiting.definition)
        raise posts.missing_error(company_id, doc, missing_roles(doc, members_by_role(company_id)))
    request = next((each for each in requests_to(contact) if each.work.key == type), None)
    if request is None:
        from app.services.company import posts

        empty = posts.who_does(company_id, type)
        if empty is not None:
            raise PostMissingError(
                f"Nobody does this yet: there is no {empty.title}. Add one under Control, Team.",
                fields=[{"field": empty.key, "message": empty.title}],
            )
        raise AppError(
            f"{contact.display_name} has nobody who can do this kind of work yet.",
            code="cannot_run",
            status=409,
        )
    return tasks.ask_for_work(
        company_id, request.done_by.id, type, actor=actor, input=_message(request.work, text)
    )


def _message(work: TaskType, text: str | None) -> dict[str, str] | None:
    """The owner's message as the task's input; only the work of an own post reads one."""
    if text is None:
        return None
    from app.services.company import own_posts

    if not own_posts.takes_text(work):
        raise ValidationFailedError(own_posts.said("refusals", "no_message"))
    text = text.strip()
    if not 1 <= len(text) <= own_posts.data()["bounds"]["message"]:
        raise ValidationFailedError("Write a message of 1 to 4,000 characters.")
    return {"text": text}


def ask_member(
    company_id: uuid.UUID,
    member_id: uuid.UUID,
    type: str,
    *,
    actor: Actor,
    text: str | None = None,
) -> tuple[Task, bool]:
    """Give an employee below the top one of its own kinds of work. It goes through that
    employee's contact, as if the contact had been asked (D43): nothing new can be asked."""
    member = db.session.scalar(scoped(Member, company_id).where(Member.id == member_id))
    if member is None:
        raise NotFoundError("We could not find that employee.", code="member_not_found")
    if member.owner_contact:
        return ask(company_id, member.id, type, actor=actor, text=text)
    contact = contacts(company_id).get(member.id)
    mine = [
        each
        for each in (requests_to(contact) if contact is not None else [])
        if each.done_by.id == member.id and each.work.key == type
    ]
    if member.kind != "ai" or not mine:
        raise AppError(
            f"{member.display_name} cannot do this kind of work now.",
            code="cannot_run",
            status=409,
        )
    if workflow_led_by(contact, type) and text is None:
        return ask(company_id, contact.id, type, actor=actor)
    return tasks.ask_for_work(
        company_id, member.id, type, actor=actor, input=_message(mine[0].work, text)
    )


def requests_to(contact: Member) -> list[Request]:
    """What the owner can ask this contact for: the contact's own work first, then the work
    of everyone below who has no nearer contact."""
    if not contact.owner_contact:
        return []
    nearest = contacts(contact.company_id)
    rows = db.session.execute(
        scoped(Member, contact.company_id)
        .join(EmployeeSpec, EmployeeSpec.id == Member.current_spec_id)
        .add_columns(EmployeeSpec.spec)
        .where(Member.status.in_(AT_WORK))
        .order_by(Member.id != contact.id, Member.sort_order, Member.display_name)
    ).all()
    return [
        Request(work, member)
        for member, spec in rows
        if nearest[member.id].id == contact.id
        for work in EmployeeSpecDoc.model_validate(spec).task_types
        if work.button and not _waits_for_a_post(member, work.key)
    ]


def _waits_for_a_post(member: Member, type: str) -> bool:
    """The kind of work that leads a process which cannot run now: it is not offered as a button
    (the head says which post is missing instead)."""
    return workflow_led_by(member, type, enabled=False) is not None


def contacts(company_id: uuid.UUID) -> dict[uuid.UUID, Member]:
    """For every member, who tells the owner about their work: the nearest contact upwards,
    which is the member itself for a contact."""
    members = {member.id: member for member in db.session.scalars(scoped(Member, company_id))}

    def up(member: Member) -> Member:
        while not member.owner_contact and member.reports_to_id:
            member = members[member.reports_to_id]
        return member

    return {member.id: up(member) for member in members.values()}
