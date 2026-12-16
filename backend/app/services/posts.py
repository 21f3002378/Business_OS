"""The posts of a company: only the CEO is a must, every other post is a plug-in (D124).

A post is a place in the team that the catalogue of ``builder_data/company.json`` knows (Sales
manager, Finance manager, ...). Each one is held by an AI employee, by a person, or by nobody.
The processes that need a post wait while nobody holds it, and say which post is missing; the
company never breaks because a post is not there.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from flask import current_app
from sqlalchemy import func, select

from app.core.errors import AppError, NotFoundError, PostMissingError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.live import announce
from app.core.packs import registered_packs
from app.core.playbook import PlaybookDoc
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.company import Company, CompanyPack
from app.models.org import AT_WORK, Department, Member
from app.models.work import Playbook, Trigger
from app.services import employees, people
from app.services.building_blocks import MemberBlock, building_blocks
from app.services.companies import get_company, origin_for
from app.services.playbooks import members_by_role, missing_roles
from app.services.specs import get_job, get_role, install_spec

LONGEST_NAME = 120


@dataclass(frozen=True)
class Post:
    key: str
    title: str
    name: str
    department: str
    does: str
    # The processes that wait while nobody holds this post
    stops_without: list[str]
    must: bool
    # "ai", "person" or None
    holder: str | None = None
    member_id: uuid.UUID | None = None
    holder_name: str | None = None
    # Only a person can hold it (S18-03)
    person_only: bool = False


def _lines_of(company: Company) -> set[str]:
    return {line["key"] for line in (company.settings.get("business") or {}).get("lines", [])}


def _blocks_for(lines: set[str]) -> list[MemberBlock]:
    """The posts that this kind of business can have. A company that has no lines (a sample, an
    older one) can have all of them."""
    return [block for block in building_blocks().members if not lines or block.applies(lines)]


def processes_needing(key: str, playbook_keys: list[str]) -> list[str]:
    """Titles of the processes (among these) that cannot run without this post."""
    from app.services.playbook_files import _cached_playbooks

    known = _cached_playbooks(current_app.config["PLAYBOOKS_DATA_DIR"])
    found = []
    for each in playbook_keys:
        doc = known.get(each)
        if doc and key in (doc.lead.role, *(step.role for step in doc.steps)):
            found.append(doc.title)
    return found


def _playbooks_of(company_id: uuid.UUID) -> list[str]:
    return list(db.session.scalars(scoped(Playbook, company_id).with_only_columns(Playbook.key)))


def _holder(company_id: uuid.UUID, key: str) -> Member | None:
    return db.session.scalars(
        scoped(Member, company_id)
        .where(Member.role_key == key, Member.status != "retired")
        .order_by(Member.kind)
    ).first()


def holder_of(company_id: uuid.UUID, key: str) -> Member | None:
    """Who holds this post now, an AI employee first."""
    return _holder(company_id, key)


def catalogue(company_id: uuid.UUID) -> list[Post]:
    """Every post this business can have, and who holds it, the CEO first."""
    company = get_company(company_id)
    playbooks = _playbooks_of(company_id)
    head = building_blocks().head.key
    found = []
    for block in _blocks_for(_lines_of(company)):
        held = _holder(company_id, block.key)
        found.append(
            Post(
                key=block.key,
                title=block.title,
                name=block.name,
                department=block.department,
                does=_does(block),
                stops_without=processes_needing(block.key, playbooks),
                must=block.key == head,
                holder=held.kind if held else None,
                member_id=held.id if held else None,
                holder_name=held.display_name if held else None,
                person_only=block.person_only,
            )
        )
    return found


def _does(block: MemberBlock) -> str:
    if block.person_only:
        return block.does or ""
    return get_role(block.jobs[-1].role).mission


def get_post(company_id: uuid.UUID, key: str) -> Post:
    found = next((post for post in catalogue(company_id) if post.key == key), None)
    if found is None:
        raise NotFoundError("There is no such post here.", code="post_not_found")
    return found


def who_does(company_id: uuid.UUID, task_type: str) -> Post | None:
    """The empty post whose job does this kind of work, if there is one (S18-11)."""
    for post in catalogue(company_id):
        if post.holder:
            continue
        block = next(each for each in building_blocks().members if each.key == post.key)
        for job in block.jobs:
            if any(each.key == task_type for each in get_job(job.role, job.also).task_types):
                return post
    return None


def title_of(key: str) -> str:
    block = next((each for each in building_blocks().members if each.key == key), None)
    return block.title if block else key


def missing_error(company_id: uuid.UUID, doc: PlaybookDoc, missing: list[str]) -> PostMissingError:
    """ "Nobody prepares quotes yet: there is no Sales Manager." in the words of the process."""
    names = " and ".join(title_of(key) for key in missing) or "an employee"
    return PostMissingError(
        f"Nobody does “{doc.title}” yet: there is no {names}. Add one under Control, Team.",
        fields=[{"field": key, "message": title_of(key)} for key in missing],
    )


def missing_for(company_id: uuid.UUID, playbook_key: str) -> list[str]:
    """The posts that a process waits for now: empty when it runs or is not there."""
    row = db.session.scalar(
        scoped(Playbook, company_id).where(
            Playbook.key == playbook_key, Playbook.enabled.is_(False)
        )
    )
    if row is None:
        return []
    return missing_roles(PlaybookDoc.model_validate(row.definition), members_by_role(company_id))


def refresh_playbooks(company_id: uuid.UUID, *, actor: Actor) -> None:
    """A process runs only while an AI employee holds each of its posts; its rules follow."""
    with transaction():
        members = members_by_role(company_id)
        for row in db.session.scalars(scoped(Playbook, company_id).order_by(Playbook.key)):
            doc = PlaybookDoc.model_validate(row.definition)
            ready = not missing_roles(doc, members)
            lead = members.get(doc.lead.role)
            mine = Trigger.target["playbook"].astext == row.key
            for rule in db.session.scalars(scoped(Trigger, company_id).where(mine)):
                rule.enabled = ready and not rule.target.get("off_by_owner")
                if lead:
                    rule.target = rule.target | {"member_id": str(lead.id)}
            if row.enabled != ready:
                row.enabled = ready
                action = "playbook.resumed" if ready else "playbook.paused_no_post"
                audit(
                    company_id,
                    action,
                    actor=actor,
                    target_type="playbook",
                    target_id=row.id,
                    details={"playbook": row.key},
                )


def add_ai_post(company_id: uuid.UUID, key: str, *, name: str | None, actor: Actor) -> Member:
    """An AI employee takes the post, at work at once: it is a ready job of the app (D131)."""
    with transaction():
        company = _locked(company_id)
        post = get_post(company_id, key)
        if post.must:
            raise AppError("The CEO is always there.", code="post_taken", status=409)
        if post.holder:
            raise AppError(f"{post.title} is held already.", code="post_taken", status=409)
        block = next(each for each in building_blocks().members if each.key == key)
        if block.person_only:
            raise AppError(
                f"{post.title} is for a person: an AI employee cannot take it.",
                code="post_person_only",
                status=422,
            )
        job, needs = _job_for(company, block)
        for department in needs:
            _ensure_department(company, department)
        name = _free_name(company_id, name or block.name)
        head = _head(company_id)
        spec = get_job(job.role, job.also)
        origin = origin_for(company, actor)
        member = Member(
            id=uuid.uuid4(),
            company_id=company_id,
            kind="ai",
            role_key=key,
            display_name=name,
            title=block.title,
            department_id=_department_id(company_id, block.department),
            reports_to_id=head.id,
            status="active",
            owner_contact=block.owner_contact,
            sort_order=_next_order(company_id),
            data_origin=origin,
        )
        db.session.add(member)
        db.session.flush()
        install_spec(company, member, spec, actor=actor, data_origin=origin)
        _note(company_id, "post.added", member, actor, {"post": key})
        refresh_playbooks(company_id, actor=actor)
    announce(company_id, "post.added")
    return member


def mark_person(company_id: uuid.UUID, key: str, *, name: str, actor: Actor) -> Member:
    """A person already does this post: the business has them, so no AI takes it."""
    with transaction():
        company = _locked(company_id)
        post = get_post(company_id, key)
        if post.must:
            raise AppError("The CEO is always there.", code="post_taken", status=409)
        if post.holder:
            raise AppError(f"{post.title} is held already.", code="post_taken", status=409)
        block = next(each for each in building_blocks().members if each.key == key)
        job, needs = _job_for(company, block)
        for department in needs:
            _ensure_department(company, department)
        member = people.add_person(
            company_id,
            name=name or block.title,
            title=block.title,
            department_id=_department_id(company_id, block.department),
            reports_to_id=_head(company_id).id,
            skills=[],
            actor=actor,
            role_key=key,
        )
        _note(company_id, "post.person", member, actor, {"post": key})
        refresh_playbooks(company_id, actor=actor)
    announce(company_id, "post.added")
    return member


def remove_post(company_id: uuid.UUID, key: str, *, actor: Actor) -> Post:
    """Take the post away. What waits for it stops, and its open work is cancelled."""
    with transaction():
        _locked(company_id)
        post = get_post(company_id, key)
        if post.must:
            raise AppError("The CEO is always there.", code="post_must", status=409)
        if post.member_id is None:
            raise AppError(f"Nobody holds {post.title}.", code="post_empty", status=409)
        if post.holder == "ai":
            employees.take_step(company_id, post.member_id, "let_go", actor=actor)
        else:
            people.let_go(company_id, post.member_id, actor=actor)
        member = db.session.get_one(Member, post.member_id)
        _note(company_id, "post.removed", member, actor, {"post": key})
        refresh_playbooks(company_id, actor=actor)
    announce(company_id, "post.removed")
    return get_post(company_id, key)


# --- Details -------------------------------------------------------------------------------


def _locked(company_id: uuid.UUID) -> Company:
    """One change of the team at a time."""
    return db.session.scalars(
        select(Company)
        .where(Company.id == company_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()


def _head(company_id: uuid.UUID) -> Member:
    head = db.session.scalars(
        scoped(Member, company_id)
        .where(Member.reports_to_id.is_(None), Member.kind == "ai", Member.status.in_(AT_WORK))
        .order_by(Member.sort_order)
    ).first()
    if head is None:
        raise AppError("The company has no head.", code="no_head", status=409)
    return head


def _next_order(company_id: uuid.UUID) -> int:
    last = db.session.scalar(
        select(func.max(Member.sort_order)).where(Member.company_id == company_id)
    )
    return (last or 0) + 1


def _free_name(company_id: uuid.UUID, wanted: str) -> str:
    wanted = " ".join(wanted.split())
    if not wanted or len(wanted) > LONGEST_NAME:
        raise ValidationFailedError("Write a name of at most 120 letters.")
    taken = {
        name.casefold()
        for name in db.session.scalars(
            scoped(Member, company_id)
            .where(Member.status != "retired")
            .with_only_columns(Member.display_name)
        )
    }
    if wanted.casefold() in taken:
        raise ValidationFailedError(
            f"There is a {wanted} in the team. Choose another name.",
            fields=[{"field": "name", "message": "Every AI employee needs its own name."}],
        )
    return wanted


def _department_id(company_id: uuid.UUID, key: str) -> uuid.UUID | None:
    return db.session.scalar(
        scoped(Department, company_id).with_only_columns(Department.id).where(Department.key == key)
    )


def _job_for(company: Company, block: MemberBlock):
    """The first job whose departments are there; else the one that needs the least, and its
    departments are added (D60: with their fixed names)."""
    if block.person_only:
        there = set(
            db.session.scalars(
                scoped(Department, company.id).with_only_columns(Department.key)
            ).all()
        )
        return None, [block.department] if block.department not in there else []
    lines = _lines_of(company)
    jobs = (
        block.jobs_in(lines)
        if lines
        else block.jobs_in({line.key for line in building_blocks().lines})
    )
    there = set(
        db.session.scalars(scoped(Department, company.id).with_only_columns(Department.key)).all()
    )
    fitting = next((job for job in jobs if set(job.needs) <= there), None)
    job = fitting or min(jobs or block.jobs[-1:], key=lambda each: len(each.needs))
    return job, [key for key in [block.department, *job.needs] if key not in there]


def _ensure_department(company: Company, key: str) -> None:
    if key == building_blocks().leadership.key:
        return
    if _department_id(company.id, key):
        return
    block = next(each for each in building_blocks().departments if each.key == key)
    db.session.add(
        Department(
            id=uuid.uuid4(),
            company_id=company.id,
            key=key,
            name=block.name,
            sort_order=db.session.scalar(
                select(func.coalesce(func.max(Department.sort_order), 0) + 1).where(
                    Department.company_id == company.id
                )
            ),
            data_origin="generated" if company.is_sample else "system",
        )
    )
    if block.pack and not db.session.scalar(
        scoped(CompanyPack, company.id).where(CompanyPack.pack_key == block.pack)
    ):
        db.session.add(
            CompanyPack(
                company_id=company.id,
                pack_key=block.pack,
                version=registered_packs()[block.pack].version,
                data_origin="generated" if company.is_sample else "system",
            )
        )
    db.session.flush()


def _note(
    company_id: uuid.UUID, action: str, member: Member, actor: Actor, more: dict[str, Any]
) -> None:
    details = {"member_id": member.id, "name": member.display_name, "title": member.title} | more
    audit(
        company_id, action, actor=actor, target_type="member", target_id=member.id, details=details
    )
    emit_event(company_id, action, details)
