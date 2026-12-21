"""People in the company: add them, give them a boss and skills, let them go (sprint 12).

A person is a member of kind "human". The owner adds them; an invitation (see
``invitations.py``) later gives them a login. Nobody is deleted: a person who leaves is
retired and loses the login, and the work they did keeps their name.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, func, select, update

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.core.words import shortened
from app.extensions import db
from app.models.company import Company, Membership
from app.models.history import AuditEntry
from app.models.invitation import Invitation
from app.models.org import Department, Member
from app.models.work import Task
from app.services.company.companies import get_company, origin_for

MOST_SKILLS = 8
# Posts made by one card from a sentence to the CEO (S14-04)
MOST_AT_ONCE = 10
LONGEST_SKILL = 40
LONGEST_NAME = 120
# Work that was given to a person and is not finished
OPEN_FOR_PEOPLE = ("given", "started", "handed_in", "sent_back")


def get_person(company_id: uuid.UUID, member_id: uuid.UUID, *, lock: bool = False) -> Member:
    query = scoped(Member, company_id).where(Member.id == member_id, Member.kind == "human")
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    member = db.session.scalars(query).one_or_none()
    if member is None:
        raise NotFoundError("We could not find that person.", code="person_not_found")
    return member


def list_people(company_id: uuid.UUID) -> list[Member]:
    return list(
        db.session.scalars(
            scoped(Member, company_id)
            .where(Member.kind == "human", Member.status != "retired")
            .order_by(Member.sort_order, Member.display_name)
        )
    )


def clean_skills(skills: list[str] | None) -> list[str]:
    found: list[str] = []
    for skill in skills or []:
        words = shortened(str(skill).replace("\x00", ""), LONGEST_SKILL)
        if words and words.lower() not in (each.lower() for each in found):
            found.append(words)
    if len(found) > MOST_SKILLS:
        raise ValidationFailedError(
            f"At most {MOST_SKILLS} skills for one person.",
            fields=[{"field": "skills", "message": "Too many skills."}],
        )
    return found


def _check_places(
    company_id: uuid.UUID, department_id: uuid.UUID | None, boss_id: uuid.UUID | None
) -> None:
    if department_id is not None and (
        db.session.scalars(
            scoped(Department, company_id).where(Department.id == department_id)
        ).one_or_none()
        is None
    ):
        raise ValidationFailedError(
            "That department is not in this company.",
            fields=[{"field": "department_id", "message": "Not found."}],
        )
    if boss_id is not None:
        boss = db.session.scalars(
            scoped(Member, company_id).where(Member.id == boss_id)
        ).one_or_none()
        if boss is None or boss.status == "retired":
            raise ValidationFailedError(
                "That boss is not in this company.",
                fields=[{"field": "reports_to_id", "message": "Not found."}],
            )


def _no_circle(company_id: uuid.UUID, member_id: uuid.UUID, boss_id: uuid.UUID | None) -> None:
    """Going up from the new boss must never meet the person again."""
    seen: set[uuid.UUID] = set()
    here = boss_id
    while here is not None and here not in seen:
        if here == member_id:
            raise AppError(
                "That would make a circle: the boss would report to this person.",
                code="reports_in_circle",
                status=409,
            )
        seen.add(here)
        here = db.session.scalar(select(Member.reports_to_id).where(Member.id == here))


def default_boss(company_id: uuid.UUID, department_id: uuid.UUID | None) -> uuid.UUID | None:
    """Who a new person reports to when nobody was chosen: the post at the top of their
    department, else the head of the company. A person who was added without a post is not
    made the boss of the next one."""
    from app.services.talk.talk import head_of

    members = db.session.scalars(
        scoped(Member, company_id)
        .where(Member.status != "retired")
        .order_by(Member.sort_order, Member.display_name)
    ).all()
    by_id = {each.id: each for each in members}
    if department_id is not None:
        for member in members:
            boss = by_id.get(member.reports_to_id)
            if (
                member.department_id == department_id
                and (member.kind == "ai" or member.role_key)
                and (boss is None or boss.department_id != department_id)
            ):
                return member.id
    head = head_of(company_id)
    return head.id if head else None


def add_person(
    company_id: uuid.UUID,
    *,
    name: str,
    title: str,
    department_id: uuid.UUID | None,
    reports_to_id: uuid.UUID | None,
    skills: list[str] | None,
    actor: Actor,
    role_key: str | None = None,
) -> Member:
    name = " ".join(name.replace("\x00", "").split())
    title = " ".join(title.replace("\x00", "").split())
    if not name or not title:
        raise ValidationFailedError(
            "A person needs a name and a job title.",
            fields=[{"field": "name", "message": "Name and title are needed."}],
        )
    if len(name) > LONGEST_NAME or len(title) > LONGEST_NAME:
        raise ValidationFailedError("That name or title is too long.")
    with transaction():
        company = get_company(company_id)
        _check_places(company_id, department_id, reports_to_id)
        if reports_to_id is None:
            reports_to_id = default_boss(company_id, department_id)
        last = db.session.scalar(
            select(func.max(Member.sort_order)).where(Member.company_id == company_id)
        )
        member = Member(
            id=uuid.uuid4(),
            company_id=company_id,
            kind="human",
            role_key=role_key,
            display_name=name,
            title=title,
            department_id=department_id,
            reports_to_id=reports_to_id,
            status="invited",
            sort_order=(last or 0) + 1,
            skills=clean_skills(skills),
            data_origin=origin_for(company, actor),
        )
        db.session.add(member)
        db.session.flush()
        details = {"member_id": member.id, "name": name, "title": title}
        audit(
            company_id,
            "person.added",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details=details,
        )
        emit_event(company_id, "person.added", details)
    return member


def department_for(company_id: uuid.UUID, title: str) -> dict[str, Any] | None:
    """The department for a job title: one the company has, or one that may be added with its
    fixed name (D60, D167). None when the words of the title fit none."""
    from app.services.company.building_blocks import building_blocks, department_name
    from app.services.talk.person_words import department_key_for

    blocks = {block.key: block for block in building_blocks().departments}
    key = department_key_for(title, blocks)
    if key is None:
        return None
    there = db.session.scalar(
        scoped(Department, company_id).where(Department.key == key).with_only_columns(Department)
    )
    if there is not None:
        return {"id": str(there.id), "key": key, "name": there.name}
    company = get_company(company_id)
    lines = [line["key"] for line in (company.settings.get("business") or {}).get("lines", [])]
    return {"id": None, "key": key, "name": department_name(blocks[key], sorted(lines))}


def _words(text: Any) -> str:
    return " ".join(str(text or "").replace("\x00", "").split())


def look_many(company_id: uuid.UUID, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What a card of people would add, cleaned by the rules of ``add_person``. Nothing is saved.

    A name that is left empty takes the job title. Each row says what is wrong with it
    (``problems``) and what is only worth a look (``notes``)."""
    here = {
        (member.display_name.casefold(), member.title.casefold())
        for member in list_people(company_id)
    }
    found = []
    for row in rows[:MOST_AT_ONCE]:
        title, name = _words(row.get("title")), _words(row.get("name"))
        problems: list[str] = []
        notes: list[str] = []
        if not title:
            problems.append("A job title is needed.")
        if len(title) > LONGEST_NAME or len(name) > LONGEST_NAME:
            problems.append("That name or title is too long.")
        try:
            skills = clean_skills(list(row.get("skills") or []))
        except ValidationFailedError:
            skills = []
            problems.append(f"At most {MOST_SKILLS} skills for one person.")
        name = name or title
        if (name.casefold(), title.casefold()) in here:
            notes.append("Somebody with this name and job is here already.")
        found.append(
            {"title": title, "name": name, "skills": skills, "problems": problems, "notes": notes}
        )
    return found


def add_many(
    company_id: uuid.UUID,
    group_id: uuid.UUID,
    rows: list[dict[str, Any]],
    *,
    department_id: uuid.UUID | None,
    actor: Actor,
) -> tuple[list[Member], bool]:
    """Add all of a card, or nothing. The same ``group_id`` twice gives the same people: the
    second press finds the first one in the audit log. Returns the people and whether they
    were there already."""
    with transaction():
        # Two presses at once wait here, one after the other
        db.session.scalars(select(Company).where(Company.id == company_id).with_for_update()).one()
        before = db.session.scalars(
            scoped(AuditEntry, company_id).where(
                AuditEntry.action == "people.added_many",
                AuditEntry.details["group_id"].as_string() == str(group_id),
            )
        ).first()
        if before is not None:
            ids = [uuid.UUID(each) for each in before.details["member_ids"]]
            members = db.session.scalars(scoped(Member, company_id).where(Member.id.in_(ids)))
            return sorted(members, key=lambda each: ids.index(each.id)), True
        if not rows or len(rows) > MOST_AT_ONCE:
            raise ValidationFailedError(f"Add one to {MOST_AT_ONCE} people at once.")
        looked = look_many(company_id, rows)
        for number, each in enumerate(looked, 1):
            if each["problems"]:
                raise ValidationFailedError(
                    f"Person {number}: {each['problems'][0]}",
                    fields=[{"field": f"people.{number - 1}", "message": each["problems"][0]}],
                )
        members = [
            add_person(
                company_id,
                name=each["name"],
                title=each["title"],
                department_id=department_id,
                reports_to_id=None,
                skills=each["skills"],
                actor=actor,
            )
            for each in looked
        ]
        audit(
            company_id,
            "people.added_many",
            actor=actor,
            details={"group_id": group_id, "member_ids": [member.id for member in members]},
        )
    return members, False


def change_person(
    company_id: uuid.UUID, member_id: uuid.UUID, changes: dict[str, Any], *, actor: Actor
) -> Member:
    """Name, title, department, boss or skills. Only what is in ``changes`` is touched."""
    with transaction():
        # One change of the chart at a time, or two bosses could end in a circle
        db.session.scalars(select(Company).where(Company.id == company_id).with_for_update()).one()
        member = get_person(company_id, member_id)
        if member.status == "retired":
            raise AppError("This person has left.", code="person_left", status=409)
        if "department_id" in changes or "reports_to_id" in changes:
            department = changes.get("department_id", member.department_id)
            boss = changes.get("reports_to_id", member.reports_to_id)
            _check_places(company_id, department, boss)
            _no_circle(company_id, member.id, boss)
        for field in ("display_name", "title"):
            if field in changes:
                value = " ".join(str(changes[field]).replace("\x00", "").split())
                if not value or len(value) > LONGEST_NAME:
                    raise ValidationFailedError("That name or title is not valid.")
                setattr(member, field, value)
        for field in ("department_id", "reports_to_id"):
            if field in changes:
                setattr(member, field, changes[field])
        if "skills" in changes:
            member.skills = clean_skills(changes["skills"])
        audit(
            company_id,
            "person.changed",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details={"fields": sorted(changes)},
        )
    return member


def let_go(company_id: uuid.UUID, member_id: uuid.UUID, *, actor: Actor) -> Member:
    """The person leaves: no login any more, open work goes back to nobody, name stays."""
    with transaction():
        member = get_person(company_id, member_id)
        if member.status == "retired":
            return member
        take_login_away(company_id, member, actor=actor)
        member.status = "retired"
        for task in db.session.scalars(
            scoped(Task, company_id).where(
                Task.assignee_id == member.id, Task.status.in_(OPEN_FOR_PEOPLE)
            )
        ):
            task.status = "cancelled"
            task.status_reason = "The person left the company."
        audit(
            company_id,
            "person.left",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details={"name": member.display_name},
        )
        emit_event(company_id, "person.left", {"member_id": member.id})
    return member


def take_login_away(company_id: uuid.UUID, member: Member, *, actor: Actor) -> bool:
    """The person can no longer open this company. Their other companies stay."""
    with transaction():
        user_id = member.user_id
        if user_id is None:
            return False
        db.session.execute(
            delete(Membership).where(
                Membership.company_id == company_id,
                Membership.user_id == user_id,
                Membership.role == "staff",
            )
        )
        member.user_id = None
        db.session.execute(
            update(Invitation)
            .where(Invitation.member_id == member.id, Invitation.used_at.is_(None))
            .values(revoked_at=func.now())
        )
        if member.status in ("active", "probation"):
            member.status = "invited"
        audit(
            company_id,
            "person.login_removed",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details={"name": member.display_name},
        )
        emit_event(company_id, "person.login_removed", {"member_id": member.id})
    return True
