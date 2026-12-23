"""HR's team card and the setup of a team (S45-07, D275, D276).

The card is made by code from the team file and the company's state: the posts nobody holds (to
tick), the posts already there, the team's workflows and rules and what each will do, what the team
needs and about how many credits a month. Nothing exists before **Add these**. The setup is one
transaction: the posts (through ``team_plan.apply``), the team's missing workflows, the rules the
owner had switched off and the card named, the proposal it came from, and the audit row
``team.set_up``; the same press twice sets up once.

The first-week list: Pooja (HR) writes it with ``ab.write.first_week`` when she is an AI employee
of the company; otherwise, and whenever her text does not hold up, code's plain list is kept.
"""

from __future__ import annotations

import re
import uuid
from typing import Any

from flask import current_app

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.engine.abilities import write
from app.engine.abilities.lists import get_plan
from app.engine.tools.receivers import Receiver
from app.extensions import db
from app.models.history import AuditEntry
from app.models.org import Member
from app.models.work import Workflow
from app.services.company import posts, team_plan, teams
from app.services.company.building_blocks import building_blocks

KEY = "team.first_week"
SET_UP = "team.set_up"
FIRST_WEEK = "team.first_week"
HR_POST = "hr_manager"
WORK = "ab.write.first_week"
PLAN = "first_week"
# Words of the card and the list, written by code
ON_ALREADY = "Runs already."
ON_WHEN_ADDED = "On when the team is added."
WAITS_FOR = "Waits for {posts}."
COMES_FROM = "{post} comes from the {team}."
COMES_FROM_HEAD = "{post} is the CEO."
RULE_ON = "Runs by itself already."
RULE_WILL = "Will run by itself."
RULE_AGAIN = "You switched it off before: it will be switched on again."
WELCOME = "New in the {team}: {names}."
NOTHING_NEW = "Nothing new runs by itself yet."
NOW_ON = "Now on by themselves: {what}."
PROBATION = "Every result of a new AI employee waits for your OK until you end the probation."
NO_PROBATION = "No AI employee was added, so nothing new waits for your OK."
WRITING = "Pooja is writing the first-week list."
# A name that looks like a sentence is not used as a name: the title stands for it
_NAME_WORDS = 4
_NAME_CHARS = 40
_DIGIT = re.compile(r"\d")


def _and(words: list[str]) -> str:
    if len(words) < 2:
        return "".join(words)
    return f"{', '.join(words[:-1])} and {words[-1]}"


def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


# --- The card ---------------------------------------------------------------------------------


def _hr(company_id: uuid.UUID) -> Member | None:
    """Pooja, when an AI employee holds HR and may work."""
    member = posts.holder_of(company_id, HR_POST)
    if member is None or member.kind != "ai" or member.status not in ("active", "probation"):
        return None
    return member


def _workflow_line(each: teams.TeamWorkflowState, will_have: set[str]) -> str:
    if each.enabled:
        return ON_ALREADY
    titles = {block.key: block.title for block in building_blocks().members}
    waiting = [key for key in each.missing_for if key not in will_have]
    if not waiting:
        return ON_WHEN_ADDED
    line = WAITS_FOR.format(posts=_and([titles.get(key, key) for key in waiting]))
    for other in each.comes_from:
        if other["post"] not in waiting:
            continue
        title = titles.get(other["post"], other["post"])
        if other["team"] is None:
            line += " " + COMES_FROM_HEAD.format(post=title)
        else:
            team = teams.get_team(other["team"]).title
            line += " " + COMES_FROM.format(post=title, team=team)
    return line


def _rule_line(each: teams.TeamRuleState) -> str:
    if each.off_by_owner:
        return RULE_AGAIN
    return RULE_ON if each.enabled else RULE_WILL


def card_of(company_id: uuid.UUID, team_key: str) -> dict[str, Any]:
    """The team card, made by code. Its ``group_id`` makes **Add these** happen once."""
    state = teams.team_state(company_id, team_key)
    rows, held = [], []
    for each in state.posts:
        post = each.post
        if post is None:
            continue
        if each.held:
            held.append(
                {
                    "key": each.key,
                    "title": each.title,
                    "holder": post.holder,
                    "holder_name": post.holder_name,
                }
            )
            continue
        as_person = post.person_only or not post.offered_as_ai
        rows.append(
            {
                "key": each.key,
                "title": each.title,
                "name": post.name,
                "kind": "person" if as_person else "ai",
                "person_only": post.person_only,
                "offered_as_ai": post.offered_as_ai,
                "tested": list(post.tested),
                "credits_a_month": post.credits_a_month,
                "does": post.does,
                "required": each.required,
                "ticked": each.required,
            }
        )
    # The posts that will be held by an AI employee once the ticked rows are added
    will_have = {row["key"] for row in rows if row["kind"] == "ai"}
    hr = _hr(company_id)
    return {
        "group_id": str(uuid.uuid4()),
        "team": {
            "key": state.key,
            "version": state.version,
            "title": state.title,
            "about": state.about,
            "department": state.department,
            "department_there": state.department_there,
        },
        "set_up": state.set_up,
        "rows": rows,
        "held": held,
        "workflows": [
            {
                "key": each.key,
                "title": each.title,
                "installed": each.installed,
                "enabled": each.enabled,
                "says": _workflow_line(each, will_have),
            }
            for each in state.workflows
        ],
        "rules": [
            {
                "key": each.key,
                "label": each.label,
                "present": each.present,
                "enabled": each.enabled,
                "off_by_owner": each.off_by_owner,
                "says": _rule_line(each),
            }
            for each in state.rules
        ],
        "needs": [
            {"kind": each.kind, "key": each.key, "met": each.met, "reason": each.reason}
            for each in state.needs
        ],
        "needs_met": state.needs_met,
        "missing_need": state.missing_need,
        "credits_a_month": state.credits_a_month,
        "by": hr.display_name if hr else None,
    }


# --- The setup --------------------------------------------------------------------------------


def _set_up_before(company_id: uuid.UUID, group_id: uuid.UUID) -> AuditEntry | None:
    return db.session.scalars(
        scoped(AuditEntry, company_id).where(
            AuditEntry.action == SET_UP,
            AuditEntry.details["group_id"].as_string() == str(group_id),
        )
    ).first()


def _rows_of(state: teams.TeamState, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Only posts of this team that nobody holds; each once."""
    open_here = {each.key for each in state.posts if each.post is not None and not each.held}
    found, seen = [], set()
    for row in rows:
        key = row.get("key")
        if key not in open_here or key in seen:
            raise ValidationFailedError("Tick only posts of this team that nobody holds yet.")
        seen.add(key)
        found.append(
            {"key": key, "kind": row.get("kind") or "ai", "name": (row.get("name") or "").strip()}
        )
    return found


def apply(
    company_id: uuid.UUID,
    team_key: str,
    group_id: uuid.UUID,
    rows: list[dict[str, Any]],
    *,
    actor: Actor,
    proposal_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    """**Add these**: all or nothing, and only once for one ``group_id``."""
    from app.engine import recipes
    from app.engine.catalog.workflow_files import _cached_workflows, install_workflow
    from app.services.company import management
    from app.services.company.companies import origin_for

    doc = teams.get_team(team_key)
    with transaction():
        company = posts._locked(company_id)
        before = _set_up_before(company_id, group_id)
        if before is not None:
            return dict(before.details) | {"again": True}
        state = teams.team_state(company_id, team_key)
        on_before = {each.key for each in state.workflows if each.enabled}
        on_before |= {each.key for each in state.rules if each.enabled}
        if not state.needs_met:
            raise AppError(state.missing_need or "", code="team_needs", status=409)
        ticked = _rows_of(state, rows)
        if not ticked and not state.set_up:
            raise ValidationFailedError("Tick at least one post of this team.")
        members = team_plan.apply(company_id, group_id, ticked, actor=actor) if ticked else []
        files = _cached_workflows(current_app.config["WORKFLOWS_DATA_DIR"])
        there = set(
            db.session.scalars(scoped(Workflow, company_id).with_only_columns(Workflow.key))
        )
        installed = []
        origin = origin_for(company, actor)
        for key in doc.workflows:
            if key not in there:
                install_workflow(company, files[key], actor=actor, data_origin=origin)
                installed.append(key)
        posts.refresh_workflows(company_id, actor=actor)
        # Only the rules the card named as switched off by the owner are switched on again; a
        # new rule is on already, and one that waits for a post follows its workflow
        switched = []
        for rule in teams.team_state(company_id, team_key).rules:
            if rule.present and rule.off_by_owner and not rule.enabled:
                recipes.switch(company_id, rule.key, True, actor=actor)
                switched.append(rule.key)
        now = teams.team_state(company_id, team_key)
        workflows_on = [each.key for each in now.workflows if each.enabled]
        rules_on = [each.key for each in now.rules if each.enabled]
        details = {
            "team": doc.key,
            "version": doc.version,
            "group_id": str(group_id),
            "member_ids": [str(member.id) for member in members],
            "posts": [row["key"] for row in ticked],
            "workflows": installed,
            "rules": switched,
            # What runs by itself now that did not before: for the first-week list
            "workflows_on": [key for key in workflows_on if key not in on_before],
            "rules_on": [key for key in rules_on if key not in on_before],
        }
        if proposal_id is not None:
            management.finish(
                company_id,
                proposal_id,
                kind="add_team",
                target=doc.key,
                outcome={"team": doc.key, "group_id": str(group_id)},
                actor=actor,
            )
        audit(company_id, SET_UP, actor=actor, target_type="team", details=details)
        emit_event(company_id, SET_UP, details)
        hr = _hr(company_id)
        if hr is not None:
            from app.services.work import tasks

            tasks.create_task(
                company_id,
                type=WORK,
                title=f"First week of the {doc.title}",
                member=hr,
                actor=actor,
                input={"team": doc.key, "group_id": str(group_id)},
                idempotency_key=f"{FIRST_WEEK}:{group_id}",
            )
        else:
            # No AI employee holds HR: code's plain list at once, and no model is asked
            facts = first_week_facts(company_id, doc.key, details)
            _keep_list(company_id, doc.key, str(group_id), plain_list(facts), True, actor)
    return details | {"again": False, "first_week_by": hr.display_name if hr else None}


# --- The first-week list ----------------------------------------------------------------------


def clean_name(name: str | None, title: str) -> str:
    """A name as it may stand in the list: a name that looks like a sentence gives the title."""
    name = " ".join((name or "").split())
    if not name or len(name) > _NAME_CHARS or len(name.split()) > _NAME_WORDS:
        return title
    if _DIGIT.search(name):
        return title
    return name


def first_week_facts(
    company_id: uuid.UUID, team_key: str, details: dict[str, Any]
) -> dict[str, str]:
    """The facts of the list, by code: the team, the new people with their names (AI or
    person), what now runs by itself, the team file's lines filled with names, the probation."""
    doc = teams.get_team(team_key)
    titles = {block.key: block.title for block in building_blocks().members}
    new_ids = [uuid.UUID(each) for each in details.get("member_ids") or []]
    new = {
        member.role_key: member
        for member in db.session.scalars(scoped(Member, company_id).where(Member.id.in_(new_ids)))
    }
    names = {}
    for key in doc.post_keys:
        member = new.get(key) or posts.holder_of(company_id, key)
        names[key] = clean_name(member.display_name if member else None, titles[key])
    new_keys = [key for key in doc.post_keys if key in new]
    people = [
        f"{new[key].display_name}: {titles[key]}, "
        + ("an AI employee" if new[key].kind == "ai" else "a person")
        for key in new_keys
    ]
    workflows = len(details.get("workflows_on") or [])
    rules = len(details.get("rules_on") or [])
    on = []
    if workflows:
        on.append(_plural(workflows, "process", "processes"))
    if rules:
        on.append(_plural(rules, "rule", "rules"))
    any_ai = any(new[key].kind == "ai" for key in new_keys)
    shown = [names[key] for key in new_keys]
    return {
        "team": doc.title,
        "names": _and(shown),
        "new_people": "; ".join(people),
        "welcome": WELCOME.format(team=doc.title, names=_and(shown)) if shown else "",
        "first_days": " ".join(line.format(**names) for line in doc.first_week),
        "runs_by_itself": NOW_ON.format(what=_and(on)) if on else NOTHING_NEW,
        "probation": PROBATION if any_ai else NO_PROBATION,
    }


def plain_list(facts: dict[str, Any]) -> str:
    plan = get_plan(PLAN)
    assert plan is not None
    return " ".join(write.plain(plan, facts).split())


def _keep_list(
    company_id: uuid.UUID,
    team_key: str,
    group_id: str,
    text: str,
    plain: bool,
    actor: Actor,
    task_id: uuid.UUID | None = None,
) -> None:
    details = {"team": team_key, "group_id": group_id, "text": text, "plain": plain}
    with transaction():
        audit(
            company_id,
            FIRST_WEEK,
            actor=actor,
            target_type="task" if task_id else "team",
            target_id=task_id,
            details=details,
        )
        emit_event(company_id, FIRST_WEEK, {"team": team_key, "group_id": group_id})


def _set_up_details(context: TaskContext) -> dict[str, Any] | None:
    group = context.input.get("group_id")
    if not group:
        return None
    row = _set_up_before(context.company_id, uuid.UUID(str(group)))
    return dict(row.details) if row is not None else None


def gather(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    details = _set_up_details(context)
    if details is None:
        return None
    return {
        "facts": first_week_facts(context.company_id, details["team"], details),
        "language": "en",
    }


def keep(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    details = _set_up_details(context) or {}
    text = str(result.get("text") or "")
    plain = bool(result.get("plain")) or not text
    if plain and details:
        text = plain_list(first_week_facts(context.company_id, details["team"], details))
    actor = Actor(kind="member", id=str(context.member_id))
    _keep_list(
        context.company_id,
        str(details.get("team") or context.input.get("team")),
        str(details.get("group_id") or context.input.get("group_id")),
        text,
        plain,
        actor,
        context.task_id,
    )
    return {"first_week": text}


def stopped(context: TaskContext, settings: Any, reason: str) -> None:
    """Pooja could not write it (for example the AI may not read this company): code's list."""
    details = _set_up_details(context)
    if details is None:
        return
    text = plain_list(first_week_facts(context.company_id, details["team"], details))
    actor = Actor(kind="member", id=str(context.member_id))
    _keep_list(
        context.company_id,
        details["team"],
        details["group_id"],
        text,
        True,
        actor,
        context.task_id,
    )


RECEIVER = Receiver(KEY, gather, keep, stopped)


def first_week_of(company_id: uuid.UUID, team_key: str) -> dict[str, Any]:
    """The newest first-week list of the team, or whether Pooja is still writing it."""
    teams.get_team(team_key)
    row = db.session.scalars(
        scoped(AuditEntry, company_id)
        .where(
            AuditEntry.action == FIRST_WEEK,
            AuditEntry.details["team"].as_string() == team_key,
        )
        .order_by(AuditEntry.created_at.desc())
    ).first()
    set_up = db.session.scalars(
        scoped(AuditEntry, company_id)
        .where(AuditEntry.action == SET_UP, AuditEntry.details["team"].as_string() == team_key)
        .order_by(AuditEntry.created_at.desc())
    ).first()
    newer_set_up = set_up is not None and (
        row is None or str(set_up.details.get("group_id")) != str(row.details.get("group_id"))
    )
    if row is None or newer_set_up:
        return {
            "team": team_key,
            "state": "writing" if set_up is not None else "none",
            "text": None,
            "plain": None,
            "says": WRITING if set_up is not None else None,
        }
    return {
        "team": team_key,
        "state": "written",
        "text": row.details.get("text"),
        "plain": bool(row.details.get("plain")),
        "says": None,
    }
