"""Company workspaces: create one from a template, read it, list a user's memberships."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.core.errors import NotFoundError
from app.core.history import Actor, audit, emit_event
from app.core.scope import COMPANY_NOT_FOUND
from app.core.transaction import transaction
from app.engine.catalog.employee_spec import TaskType
from app.engine.packs import enabled_packs
from app.extensions import db
from app.models.company import (
    AI_AGREEMENT,
    SPEECH_AGREEMENT,
    SPEECH_VERSION,
    Company,
    CompanyPack,
    Membership,
)
from app.models.org import Department, Member
from app.services.company.templates import CompanyTemplate, TemplateMember, get_template


def create_company(
    *,
    owner_id: int,
    name: str,
    template_key: str,
    is_sample: bool,
    actor: Actor,
) -> Company:
    """Create a company from a template, with its owner, packs, departments and members.

    The template's content is copied in. In a sample company every copied row is
    ``generated`` (sample data, design-v3 section 12); in a real company the copied
    org is ``system`` data and the company itself was ``entered`` by the owner.
    The company, its audit entry and its ``company.created`` event commit together.
    """
    template = get_template(template_key)
    with transaction():
        company = new_company(owner_id=owner_id, name=name, template=template, is_sample=is_sample)
        fill_company(company, template, actor=actor)
    return company


def new_company(
    *, owner_id: int, name: str, template: CompanyTemplate, is_sample: bool, draft: bool = False
) -> Company:
    """The company itself and its owner, with nobody in it yet."""
    company = Company(
        id=uuid.uuid4(),
        name=name.strip(),
        template_key=template.key,
        template_version=template.version,
        is_sample=is_sample,
        timezone=template.defaults.timezone,
        currency=template.defaults.currency,
        draft=draft,
        data_origin="generated" if is_sample else "entered",
    )
    db.session.add(company)
    db.session.flush()
    db.session.add(
        Membership(company_id=company.id, user_id=owner_id, role="owner", data_origin="system")
    )
    return company


def fill_company(
    company: Company,
    template: CompanyTemplate,
    *,
    actor: Actor,
    head: Member | None = None,
    settings: dict[str, Any] | None = None,
    head_also_does: TaskType | None = None,
) -> None:
    """Copy a template's content into a company that has none yet.

    ``head`` is already there when the company was a draft: it keeps its place and its work.
    """
    # These services need this module themselves
    from app.engine.catalog.workflow_files import install_workflow, workflows_of
    from app.services.company.specs import get_job, install_spec

    copied_origin = "generated" if company.is_sample else "system"
    with transaction():
        company.template_key = template.key
        company.template_version = template.version
        # What the owner already agreed to (S30-02) is not part of the template
        agreed = {
            key: value
            for key, value in (company.settings or {}).items()
            if key in (AI_AGREEMENT, SPEECH_AGREEMENT)
        }
        company.settings = (
            agreed
            | {
                "vocabulary": dict(template.vocabulary),
                "overview": template.overview.model_dump(),
                "ready_questions": list(template.ready_questions),
                "fields": {
                    record_type: [field.model_dump() for field in fields]
                    for record_type, fields in template.fields.items()
                },
            }
            | (settings or {})
        )
        for pack in template.packs:
            db.session.add(
                CompanyPack(
                    company_id=company.id,
                    pack_key=pack.key,
                    version=pack.version,
                    data_origin=copied_origin,
                )
            )

        # Parents and managers are inserted before the rows that point at them.
        template_order = {d.key: index for index, d in enumerate(template.departments)}
        department_ids: dict[str, uuid.UUID] = {}
        for department in template.departments_parents_first():
            department_ids[department.key] = uuid.uuid4()
            db.session.add(
                Department(
                    id=department_ids[department.key],
                    company_id=company.id,
                    key=department.key,
                    name=department.name,
                    parent_id=department_ids[department.parent] if department.parent else None,
                    sort_order=template_order[department.key],
                    data_origin=copied_origin,
                )
            )
        db.session.flush()

        member_order = {m.key: index for index, m in enumerate(template.members)}
        member_ids: dict[str, uuid.UUID] = {}
        with_role: list[tuple[Member, TemplateMember]] = []
        for member in template.members_managers_first():
            row = head if head and member.reports_to is None else None
            if row is None:
                row = Member(id=uuid.uuid4(), company_id=company.id, data_origin=copied_origin)
                db.session.add(row)
            row.kind = member.kind
            row.role_key = member.key
            row.display_name = member.display_name
            row.title = member.title
            row.department_id = department_ids[member.department] if member.department else None
            row.reports_to_id = member_ids[member.reports_to] if member.reports_to else None
            row.status = "active"
            row.owner_contact = member.owner_contact or member.reports_to is None
            row.sort_order = member_order[member.key]
            member_ids[member.key] = row.id
            if member.role:
                with_role.append((row, member))
        db.session.flush()

        summary = {
            "template_key": template.key,
            "template_version": template.version,
            "is_sample": company.is_sample,
            "departments": len(department_ids),
            "members": len(member_ids),
        }
        audit(
            company.id,
            "company.created",
            actor=actor,
            target_type="company",
            target_id=company.id,
            details={"name": company.name, **summary},
        )
        emit_event(company.id, "company.created", {"company_id": company.id, **summary})
        for row, member in with_role:
            spec = get_job(member.role, member.also)
            if head_also_does and row.reports_to_id is None:
                spec = spec.model_copy(update={"task_types": [*spec.task_types, head_also_does]})
            install_spec(company, row, spec, actor=actor, data_origin=copied_origin)
        for workflow in workflows_of(template, need_all=False):
            install_workflow(company, workflow, actor=actor, data_origin=copied_origin)


def get_company(company_id: uuid.UUID) -> Company:
    company = db.session.get(Company, company_id)
    if company is None:
        raise NotFoundError(COMPANY_NOT_FOUND, code="company_not_found")
    return company


def set_archived(company_id: uuid.UUID, archived: bool, *, actor: Actor) -> Company:
    """Put a company away, or bring it back. Nothing is deleted (decision D52).

    While it is archived its schedules and events start nothing, and its tasks wait.
    """
    from app.engine.dispatcher import restart_schedules

    with transaction():
        company = db.session.scalar(
            select(Company)
            .where(Company.id == company_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if company is None:
            raise NotFoundError(COMPANY_NOT_FOUND, code="company_not_found")
        if (company.archived_at is not None) == archived:
            return company
        company.archived_at = datetime.now(UTC) if archived else None
        if not archived:
            restart_schedules(company)
        action = "company.archived" if archived else "company.restored"
        audit(company.id, action, actor=actor, target_type="company", target_id=company.id)
        emit_event(company.id, action, {"company_id": company.id})
    return company


# A sample company that a command is still filling: the tick leaves it alone until it is done
BEING_MADE = "being_made"


def being_made() -> Any:
    """The ids of the sample companies that are still being made."""
    return select(Company.id).where(Company.settings.has_key(BEING_MADE))


def is_open(company_id: Any) -> Any:
    """A condition for queries over all companies: this one is not archived."""
    return company_id.in_(select(Company.id).where(Company.archived_at.is_(None)))


def tick_may_touch(company_id: Any) -> Any:
    """For the tick: the company is open, and not a sample that is still being made."""
    return company_id.in_(
        select(Company.id).where(
            Company.archived_at.is_(None), ~Company.settings.has_key(BEING_MADE)
        )
    )


def today_in(company: Company) -> date:
    """Today's date where the business is, not where the server is."""
    return datetime.now(ZoneInfo(company.timezone)).date()


def moment_on(company: Company, day: date) -> datetime:
    """When something dated ``day`` happened: now for today, else midday there."""
    if day == today_in(company):
        return datetime.now(UTC)
    return datetime.combine(day, time(12), tzinfo=ZoneInfo(company.timezone))


def origin_for(company: Company, actor: Actor) -> str:
    """Where a new business record comes from. Sample companies hold only generated data."""
    if company.is_sample:
        return "generated"
    return "entered" if actor.kind == "user" else "system"


@dataclass(frozen=True)
class UserMembership:
    company_id: uuid.UUID
    company_name: str
    role: str
    is_sample: bool
    # Keys of the packs it uses, so the app knows which pages to show
    packs: list[str]
    archived: bool
    # The owner agreed that sound may go to the browser's maker (S15-08)
    speech_agreed: bool = False


def list_memberships(user_id: int) -> list[UserMembership]:
    """The companies a user belongs to, oldest first, with the archived ones.

    Drafts are not companies yet; ``drafts.list_drafts`` has them."""
    rows = db.session.execute(
        select(
            Membership.role,
            Company.id,
            Company.name,
            Company.is_sample,
            Company.archived_at,
            Company.settings,
        )
        .join(Company, Company.id == Membership.company_id)
        .where(Membership.user_id == user_id, ~Company.draft)
        .order_by(Company.created_at, Company.name)
    ).all()
    return [
        UserMembership(
            company_id=row.id,
            company_name=row.name,
            role=row.role,
            is_sample=row.is_sample,
            packs=enabled_packs(row.id),
            archived=row.archived_at is not None,
            speech_agreed=(row.settings.get(SPEECH_AGREEMENT) or {}).get("version")
            == SPEECH_VERSION
            and not row.is_sample,
        )
        for row in rows
    ]
