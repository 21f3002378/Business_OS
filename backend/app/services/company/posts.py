"""The posts of a company: only the CEO is a must, every other post is a plug-in (D124).

A post is a place in the team that ``company.json`` of the ``company`` catalog knows (Sales
manager, Finance manager, ...). Each one is held by an AI employee, by a person, or by nobody.
The processes that need a post wait while nobody holds it, and say which post is missing; the
company never breaks because a post is not there.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import cache
from typing import Any

from flask import current_app
from sqlalchemy import func, or_, select

from app.core.errors import AppError, NotFoundError, PostMissingError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.live import announce
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.engine.catalog.workflow_doc import WorkflowDoc
from app.engine.dispatcher import next_due
from app.engine.packs import registered_packs
from app.engine.workflows import members_by_role, missing_roles
from app.extensions import db
from app.models.company import Company, CompanyPack
from app.models.org import AT_WORK, Department, Member
from app.models.work import Trigger, Workflow
from app.services.accounts import app_settings
from app.services.company import employees, people
from app.services.company.building_blocks import MemberBlock, building_blocks, department_name
from app.services.company.companies import get_company, origin_for, today_in
from app.services.company.specs import get_job, get_role, install_spec
from app.services.work import credits, tasks

LONGEST_NAME = 120
_TOOL_WORDS = catalog_file("talk", "tool_words.json")
PRACTICE = "org.post_practice"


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
    # What an AI employee in this post may use, and when it works, in words
    may_use: tuple[str, ...] = ()
    works: tuple[str, ...] = ()
    # Credits for what runs by itself in a month. Work that is asked for is not guessed
    credits_a_month: int = 0
    # The exam of each work made of an ability: "Fill a form from a message: 19 of 20, 18 Dec"
    tested: tuple[str, ...] = ()
    # False while a work made of an ability has not passed its exam: for a person until then
    offered_as_ai: bool = True
    # The owner's own post (S47-08): its words come from ``definitions``, the version shown
    own: bool = False
    version: int | None = None


def _lines_of(company: Company) -> set[str]:
    return {line["key"] for line in (company.settings.get("business") or {}).get("lines", [])}


def _blocks_for(lines: set[str]) -> list[MemberBlock]:
    """The posts that this kind of business can have. A company that has no lines (a sample, an
    older one) can have all of them."""
    return [block for block in building_blocks().members if not lines or block.applies(lines)]


def processes_needing(key: str, workflow_keys: list[str]) -> list[str]:
    """Titles of the processes (among these) that cannot run without this post."""
    from app.engine.catalog.workflow_files import _cached_workflows

    known = _cached_workflows(current_app.config["WORKFLOWS_DATA_DIR"])
    found = []
    for each in workflow_keys:
        doc = known.get(each)
        if doc and key in (doc.lead.role, *(step.role for step in doc.needed_work_steps)):
            found.append(doc.title)
    return found


def _workflows_of(company_id: uuid.UUID) -> list[str]:
    return list(db.session.scalars(scoped(Workflow, company_id).with_only_columns(Workflow.key)))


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
    workflows = _workflows_of(company_id)
    head = building_blocks().head.key
    found = []
    off = set(app_settings.get("posts_off").split(",")) - {head}
    for block in _blocks_for(_lines_of(company)):
        held = _holder(company_id, block.key)
        # Switched off for the whole app: not offered, but whoever holds it stays
        if held is None and block.key in off:
            continue
        found.append(
            Post(
                key=block.key,
                title=block.title,
                name=block.name,
                department=block.department,
                does=_does(block),
                stops_without=processes_needing(block.key, workflows),
                must=block.key == head,
                holder=held.kind if held else None,
                member_id=held.id if held else None,
                holder_name=held.display_name if held else None,
                person_only=block.person_only,
                **_card(company, block, workflows),
            )
        )
    from app.services.company import own_posts

    return found + own_posts.catalogue_posts(company_id)


def is_own(key: str) -> bool:
    """A post the owner made himself (S47-06): a key of ``definitions``, not of a block."""
    from app.services.company.own_posts import OWN

    return key.startswith(OWN)


def _card(company: Company, block: MemberBlock, workflows: list[str]) -> dict[str, Any]:
    """What the catalog says about an AI post, read from the job it would get."""
    if block.person_only:
        return {}
    job, _ = _job_for(company, block)
    spec = get_job(job.role, job.also)
    words = _tool_words()
    works = [each.label for each in (*spec.schedules, *spec.event_subscriptions)]
    works += [f"In “{title}”" for title in processes_needing(block.key, workflows)]
    a_month = sum(
        _runs_a_month(each.cron) * credits.price_for(each.task_type, "normal")
        for each in spec.schedules
    )
    tested, offered = exam_results(job.role, spec.task_types)
    return {
        "may_use": tuple(dict.fromkeys(words.get(key, key) for key in spec.tools)),
        "works": tuple(dict.fromkeys(works)) or ("When you ask",),
        "credits_a_month": a_month,
        "tested": tested,
        "offered_as_ai": offered,
    }


def exam_results(role: str, task_types) -> tuple[tuple[str, ...], bool]:
    """What the exams say about the work of a job that is made of abilities (D174). A post
    without such work is offered as it always was."""
    from app.engine.abilities import ability_of
    from app.engine.abilities.scores import needed, read_scores

    scores = read_scores()
    lines, offered = [], True
    for work in task_types:
        ability = ability_of(work.key)
        if ability is None:
            continue
        score = scores["posts"].get(role, {}).get(work.key) or scores["abilities"].get(
            ability.key.removeprefix("ab."), {}
        ).get(ability.key)
        if score is None:
            lines.append(f"{work.title}: not tested yet")
            offered = False
            continue
        day = date.fromisoformat(score["on"])
        lines.append(f"{work.title}: {score['right']} of {score['tried']}, {day:%d} {day:%b}")
        offered &= score["right"] >= needed(score["tried"]) and not score["dangerous"]
    return tuple(lines), offered


@cache
def _tool_words() -> dict[str, str]:
    return json.loads(_TOOL_WORDS.read_text(encoding="utf-8"))


@cache
def _runs_a_month(cron: str) -> int:
    """How often a schedule comes in 30 days."""
    moment = datetime(2026, 1, 1, tzinfo=UTC)
    end = moment + timedelta(days=30)
    runs = 0
    while (moment := next_due(cron, "UTC", moment)) < end:
        runs += 1
    return runs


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
        if post.holder or post.own:
            continue
        block = next(each for each in building_blocks().members if each.key == post.key)
        for job in block.jobs:
            if any(each.key == task_type for each in get_job(job.role, job.also).task_types):
                return post
    return None


def title_of(key: str) -> str:
    block = next((each for each in building_blocks().members if each.key == key), None)
    return block.title if block else key


def missing_error(company_id: uuid.UUID, doc: WorkflowDoc, missing: list[str]) -> PostMissingError:
    """ "Nobody prepares quotes yet: there is no Sales Manager." in the words of the process."""
    names = " and ".join(title_of(key) for key in missing) or "an employee"
    return PostMissingError(
        f"Nobody does “{doc.title}” yet: there is no {names}. Add one under Control, Team.",
        fields=[{"field": key, "message": title_of(key)} for key in missing],
    )


def missing_for(company_id: uuid.UUID, workflow_key: str) -> list[str]:
    """The posts that a process waits for now: empty when it runs or is not there."""
    row = db.session.scalar(
        scoped(Workflow, company_id).where(
            Workflow.key == workflow_key, Workflow.enabled.is_(False)
        )
    )
    if row is None:
        return []
    return missing_roles(WorkflowDoc.model_validate(row.definition), members_by_role(company_id))


def refresh_workflows(company_id: uuid.UUID, *, actor: Actor) -> None:
    """A process runs only while an AI employee holds each of its posts; its rules follow."""
    with transaction():
        members = members_by_role(company_id)
        for row in db.session.scalars(scoped(Workflow, company_id).order_by(Workflow.key)):
            doc = WorkflowDoc.model_validate(row.definition)
            ready = not missing_roles(doc, members)
            lead = members.get(doc.lead.role)
            mine = or_(
                Trigger.target["workflow"].astext == row.key,
                Trigger.target["playbook"].astext == row.key,  # rules written before sprint 36
            )
            for rule in db.session.scalars(scoped(Trigger, company_id).where(mine)):
                rule.enabled = ready and not rule.target.get("off_by_owner")
                if lead:
                    rule.target = rule.target | {"member_id": str(lead.id)}
            if row.enabled != ready:
                row.enabled = ready
                action = "workflow.resumed" if ready else "workflow.paused_no_post"
                audit(
                    company_id,
                    action,
                    actor=actor,
                    target_type="workflow",
                    target_id=row.id,
                    details={"workflow": row.key},
                )


def add_ai_post(company_id: uuid.UUID, key: str, *, name: str | None, actor: Actor) -> Member:
    """An AI employee takes the post. It works at once, on probation: it asks before every
    change until the owner ends the probation (D48, sprint 25)."""
    if is_own(key):
        from app.services.company import own_posts

        return own_posts.add(company_id, key, name=name, actor=actor)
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
        if not post.offered_as_ai:
            raise AppError(
                f"{post.title} is for a person until its exam is passed.",
                code="post_not_tested",
                status=422,
            )
        job, needs = _job_for(company, block)
        for department in needs:
            _ensure_department(company, department)
        _ensure_pack(company, block.department)
        name = _free_name(company_id, name or block.name)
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
            reports_to_id=_boss_for(company_id, block).id,
            status="probation",
            owner_contact=block.owner_contact,
            sort_order=_next_order(company_id),
            data_origin=origin,
        )
        db.session.add(member)
        db.session.flush()
        report = {"started_on": today_in(company).isoformat(), "practice": []}
        install_spec(
            company, member, spec, actor=actor, data_origin=origin, probation_report=report
        )
        _take_over(company_id, member, block, actor)
        _note(company_id, "post.added", member, actor, {"post": key})
        refresh_workflows(company_id, actor=actor)
    announce(company_id, "post.added")
    return member


def practice(company_id: uuid.UUID, key: str, *, actor: Actor) -> uuid.UUID:
    """ "Try it first": the CEO does the post's work once on the records and saves nothing.
    The id of the piece of work in which it happens."""
    if is_own(key):
        from app.services.company.own_posts import said

        raise AppError(said("refusals", "own_practice"), code="post_own", status=422)
    with transaction():
        _locked(company_id)
        post = get_post(company_id, key)
        block = next(each for each in building_blocks().members if each.key == key)
        if block.person_only:
            raise AppError(
                f"{post.title} is for a person: an AI employee cannot take it.",
                code="post_person_only",
                status=422,
            )
        task, _ = tasks.create_task(
            company_id,
            type=PRACTICE,
            title=f"Try {_a(post.title)} {post.title}",
            member=_head(company_id),
            actor=actor,
            input={"post": key},
        )
    return task.id


def job_of(company_id: uuid.UUID, key: str):
    """The job an AI employee in this post would get, without changing anything."""
    if is_own(key):
        from app.services.company import own_posts

        return own_posts.job_in_use(company_id, key)
    block = next(each for each in building_blocks().members if each.key == key)
    job, _ = _job_for(get_company(company_id), block)
    return get_job(job.role, job.also)


def mark_person(company_id: uuid.UUID, key: str, *, name: str, actor: Actor) -> Member:
    """A person already does this post: the business has them, so no AI takes it."""
    if is_own(key):
        from app.services.company import own_posts

        return own_posts.mark_person(company_id, key, name=name, actor=actor)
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
        _ensure_pack(company, block.department)
        member = people.add_person(
            company_id,
            name=name or block.title,
            title=block.title,
            department_id=_department_id(company_id, block.department),
            reports_to_id=_boss_for(company_id, block).id,
            skills=[],
            actor=actor,
            role_key=key,
        )
        _take_over(company_id, member, block, actor)
        _note(company_id, "post.person", member, actor, {"post": key})
        refresh_workflows(company_id, actor=actor)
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
        refresh_workflows(company_id, actor=actor)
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


def _a(title: str) -> str:
    """ "a" or "an" before a title: "an Analyst", "a Tester"."""
    return "an" if title[:1].lower() in "aeiou" else "a"


def _boss_for(company_id: uuid.UUID, block: MemberBlock) -> Member:
    """The holder of the post that leads this department, if there is one at work; else the
    head of the company. A post that leads reports to the head itself."""
    if block.leads:
        return _head(company_id)
    return boss_of_department(company_id, block.department, but_not=block.key)


def boss_of_department(
    company_id: uuid.UUID, department: str, *, but_not: str | None = None
) -> Member:
    """The first held lead of a department, else the head of the company (D157). Never asked of
    the owner: code chooses it, also for an own post (S47-06)."""
    head = _head(company_id)
    lead_keys = [
        each.key
        for each in building_blocks().members
        if each.leads and each.department == department and each.key != but_not
    ]
    lead = db.session.scalars(
        scoped(Member, company_id)
        .where(Member.role_key.in_(lead_keys), Member.status != "retired")
        .order_by(Member.sort_order)
    ).first()
    return lead or head


def _take_over(company_id: uuid.UUID, lead: Member, block: MemberBlock, actor: Actor) -> None:
    """A head came after the others: those of its department who report to the CEO now report
    to it, each change in the log."""
    if not block.leads or lead.department_id is None:
        return
    head = _head(company_id)
    if lead.id == head.id:
        return
    # Two posts may lead one department (a marketing lead and the social media manager, S46-01):
    # the first one held stays the head, and nobody moves to the second
    lead_keys = [
        each.key
        for each in building_blocks().members
        if each.leads and each.department == block.department and each.key != block.key
    ]
    if db.session.scalar(
        scoped(Member, company_id)
        .with_only_columns(Member.id)
        .where(Member.role_key.in_(lead_keys), Member.status != "retired", Member.id != lead.id)
        .limit(1)
    ):
        return
    for member in db.session.scalars(
        scoped(Member, company_id).where(
            Member.department_id == lead.department_id,
            Member.reports_to_id == head.id,
            Member.id != lead.id,
            Member.status != "retired",
        )
    ):
        member.reports_to_id = lead.id
        audit(
            company_id,
            "member.boss_changed",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details={"from": str(head.id), "to": str(lead.id)},
        )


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
        # The department is there already, perhaps from before it brought a pack (D283)
        _ensure_pack(company, key)
        return
    block = next(each for each in building_blocks().departments if each.key == key)
    # "Studio" in a studio, "Projects" for projects: the name is fixed by code (D60, D167)
    name = department_name(block, sorted(_lines_of(company)))
    db.session.add(
        Department(
            id=uuid.uuid4(),
            company_id=company.id,
            key=key,
            name=name,
            sort_order=db.session.scalar(
                select(func.coalesce(func.max(Department.sort_order), 0) + 1).where(
                    Department.company_id == company.id
                )
            ),
            data_origin="generated" if company.is_sample else "system",
        )
    )
    db.session.flush()
    _ensure_pack(company, key)


PACK_ADDED = "pack.added"


def _ensure_pack(company: Company, department_key: str) -> None:
    """The pack the department brings, switched on once (D283): also for a department that was
    there before it brought one. Audited when it is new."""
    block = next(
        (each for each in building_blocks().departments if each.key == department_key), None
    )
    if block is None or not block.pack:
        return
    if db.session.scalar(scoped(CompanyPack, company.id).where(CompanyPack.pack_key == block.pack)):
        return
    row = CompanyPack(
        company_id=company.id,
        pack_key=block.pack,
        version=registered_packs()[block.pack].version,
        data_origin="generated" if company.is_sample else "system",
    )
    db.session.add(row)
    db.session.flush()
    details = {"pack": block.pack, "department": department_key}
    audit(
        company.id,
        PACK_ADDED,
        actor=Actor.system(),
        target_type="company_pack",
        target_id=row.id,
        details=details,
    )


def _note(
    company_id: uuid.UUID, action: str, member: Member, actor: Actor, more: dict[str, Any]
) -> None:
    details = {"member_id": member.id, "name": member.display_name, "title": member.title} | more
    audit(
        company_id, action, actor=actor, target_type="member", target_id=member.id, details=details
    )
    emit_event(company_id, action, details)


# What the owner's own posts use of the team's code (S47-08), under names that say so
head_of = _head
lock_company = _locked
ensure_department = _ensure_department
free_name = _free_name
department_id = _department_id
next_order = _next_order
note = _note
runs_a_month = _runs_a_month
