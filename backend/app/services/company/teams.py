"""Teams in the catalog (S45-01, D270): a department with its posts, workflows, rules and needs.

The files are ``catalog/teams/<key>.json``. The loader is strict: a post of another department, a
workflow whose posts are outside the team, a rule or a machine ability that does not exist, a
placeholder that is not a post of the team: each is refused with a sentence. What a team needs and
what it costs a month is worked out here by code; the words a team is called by live in its file.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from flask import current_app

from app.core.errors import NotFoundError
from app.core.scope import scoped
from app.engine.catalog.paths import catalog_dir
from app.engine.catalog.team_doc import TeamDoc
from app.engine.catalog.workflow_doc import WorkflowDoc
from app.engine.packs import enabled_packs, registered_packs
from app.engine.workflows import members_by_role, missing_roles
from app.extensions import db
from app.models.org import Department
from app.models.work import Trigger, Workflow
from app.services.company import posts
from app.services.company.building_blocks import (
    BuildingBlocks,
    MemberBlock,
    building_blocks,
    department_name,
)
from app.services.company.companies import get_company
from app.services.company.specs import get_role
from app.services.work import credits

NEEDS_PACK = "This team needs the {pack} pack: it comes with the {department} department."
NEEDS_PACK_ALONE = "This team needs the {pack} pack."
NEEDS_LINE = "This team is for a business that {lines}."
NEEDS_MACHINE = "No machine has been seen that can {what}. See Control, Machines."


class TeamError(ValueError):
    """A team file is broken. Raised when it is loaded; the tests load every one."""


# --- Loading --------------------------------------------------------------------------------


def load_teams(directory: str | Path) -> dict[str, TeamDoc]:
    """Read every ``*.json`` team and check everything it names against the catalog."""
    from app.engine.catalog.workflow_files import _cached_workflows
    from app.engine.tools.media.machines import ABILITIES

    blocks = building_blocks()
    workflows = _cached_workflows(current_app.config["WORKFLOWS_DATA_DIR"])
    members = {member.key: member for member in blocks.members}
    departments = {block.key for block in blocks.departments} | {blocks.leadership.key}
    lines = {line.key for line in blocks.lines}
    found: dict[str, TeamDoc] = {}
    for path in sorted(Path(directory).glob("*.json")):
        try:
            doc = TeamDoc.model_validate_json(path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise TeamError(f"{path.name} is not a valid team: {error}") from error

        def refuse(why: str, name: str = path.name) -> TeamError:
            return TeamError(f"{name}: {why}")

        if doc.key != path.stem:
            raise refuse(f"the key {doc.key!r} must match the file name")
        if doc.department not in departments:
            raise refuse(f"there is no department {doc.department!r}")
        for key in doc.post_keys:
            block = members.get(key)
            if block is None:
                raise refuse(f"there is no post {key!r}")
            if block.department != doc.department:
                raise refuse(
                    f"the post {key!r} works in {block.department!r}, not in {doc.department!r}:"
                    " one team is one department"
                )
        unknown_packs = sorted(set(doc.needs.packs) - set(registered_packs()))
        if unknown_packs:
            raise refuse(f"there is no pack {unknown_packs[0]!r}")
        unknown_lines = sorted(set(doc.needs.lines) - lines)
        if unknown_lines:
            raise refuse(f"there is no line of business {unknown_lines[0]!r}")
        unknown_machine = sorted(set(doc.needs.machine) - set(ABILITIES))
        if unknown_machine:
            raise refuse(f"no machine can do {unknown_machine[0]!r}: there is no such ability")
        for key in doc.workflows:
            if key not in workflows:
                raise refuse(f"there is no workflow {key!r}")
        found[doc.key] = doc
    _check_across(found, workflows, blocks, members)
    return found


def _check_across(
    found: dict[str, TeamDoc],
    workflows: dict[str, WorkflowDoc],
    blocks: BuildingBlocks,
    members: dict[str, MemberBlock],
) -> None:
    """The posts of a team's workflows, and its rules: what needs every team to be read first."""
    team_of = {post: key for key, doc in found.items() for post in doc.post_keys}
    head = blocks.head.key
    for doc in found.values():
        name = f"{doc.key}.json"
        for key in doc.workflows:
            for role, optional in roles_of(workflows[key]):
                if role in doc.post_keys or role == head or optional or role in team_of:
                    continue
                raise TeamError(
                    f"{name}: the workflow {key!r} needs {role!r}, which is not a post of this "
                    "team, of the CEO or of another team"
                )
        known = rules_of(doc, workflows, members)
        for rule in doc.rules:
            if rule not in known:
                raise TeamError(
                    f"{name}: there is no rule {rule!r} in the jobs or the workflows of this team"
                )


def roles_of(doc: WorkflowDoc) -> list[tuple[str, bool]]:
    """Each post a workflow names, and whether its step may be left out."""
    found = [(doc.lead.role, False)] + [(step.role, step.optional) for step in doc.work_steps]
    return list(dict.fromkeys(found))


def rules_of(
    doc: TeamDoc, workflows: dict[str, WorkflowDoc], members: dict[str, MemberBlock]
) -> set[str]:
    """The keys of every rule the team's posts and workflows can bring, as they are installed."""
    known: set[str] = set()
    for key in doc.post_keys:
        block = members[key]
        roles = [job.role for job in block.jobs] + [more.role for more in block.also]
        for role in roles:
            spec = get_role(role)
            known |= {f"{role}.{rule.key}" for rule in (*spec.schedules, *spec.event_subscriptions)}
    for key in doc.workflows:
        workflow = workflows[key]
        known |= {f"{key}.{rule.key}" for rule in (*workflow.starts_when, *workflow.schedules)}
    return known


_cached = lru_cache(maxsize=4)(load_teams)


def all_teams() -> dict[str, TeamDoc]:
    return _cached(str(catalog_dir("teams")))


def get_team(key: str) -> TeamDoc:
    found = all_teams().get(key)
    if found is None:
        raise NotFoundError("There is no such team.", code="team_not_found")
    return found


def team_of_post(key: str) -> TeamDoc | None:
    """The team a post belongs to, if any."""
    return next((doc for doc in all_teams().values() if key in doc.post_keys), None)


# --- The state of a team in one company ---------------------------------------------------


@dataclass(frozen=True)
class TeamPostState:
    key: str
    title: str
    required: bool
    # None: this business cannot have the post (another line of business, or switched off)
    post: posts.Post | None

    @property
    def held(self) -> bool:
        return bool(self.post and self.post.holder)


@dataclass(frozen=True)
class TeamWorkflowState:
    key: str
    title: str
    installed: bool
    enabled: bool
    # The posts it waits for now (posts nobody holds), by key
    missing_for: list[str]
    # Posts it needs that belong to another team or to the CEO: {"post", "team"}; team None: CEO
    comes_from: list[dict[str, str | None]]


@dataclass(frozen=True)
class TeamRuleState:
    key: str
    present: bool
    enabled: bool
    # The owner switched it off under "What runs by itself"
    off_by_owner: bool
    label: str | None = None


@dataclass(frozen=True)
class TeamNeed:
    kind: str  # "pack", "line" or "machine"
    key: str
    met: bool
    reason: str | None = None


@dataclass(frozen=True)
class TeamState:
    key: str
    version: int
    title: str
    about: str
    department: str
    # The department is there already (its room exists)
    department_there: bool
    posts: list[TeamPostState]
    workflows: list[TeamWorkflowState]
    rules: list[TeamRuleState]
    needs: list[TeamNeed] = field(default_factory=list)
    credits_a_month: int = 0

    @property
    def needs_met(self) -> bool:
        return all(need.met for need in self.needs)

    @property
    def missing_need(self) -> str | None:
        """The first reason why the team cannot be set up, if any."""
        return next((need.reason for need in self.needs if not need.met), None)

    @property
    def set_up(self) -> bool:
        """Every required post is held."""
        return all(each.held for each in self.posts if each.required)


def team_state(company_id: uuid.UUID, key: str) -> TeamState:
    """Who holds each post of the team, which of its workflows and rules are there and on, and
    whether what it needs is there. Code only."""
    doc = get_team(key)
    catalogue = {post.key: post for post in posts.catalogue(company_id)}
    blocks = building_blocks()
    titles = {block.key: block.title for block in blocks.members}
    there = set(
        db.session.scalars(scoped(Department, company_id).with_only_columns(Department.key))
    )
    return TeamState(
        key=doc.key,
        version=doc.version,
        title=doc.title,
        about=doc.about,
        department=doc.department,
        department_there=doc.department == blocks.leadership.key or doc.department in there,
        posts=[
            TeamPostState(each.post, titles[each.post], each.required, catalogue.get(each.post))
            for each in doc.posts
        ],
        workflows=_workflow_states(company_id, doc),
        rules=_rule_states(company_id, doc),
        needs=needs_of(company_id, doc),
        credits_a_month=_credits(company_id, doc, catalogue),
    )


def _workflow_files() -> dict[str, WorkflowDoc]:
    from app.engine.catalog.workflow_files import _cached_workflows

    return _cached_workflows(current_app.config["WORKFLOWS_DATA_DIR"])


def _workflow_states(company_id: uuid.UUID, doc: TeamDoc) -> list[TeamWorkflowState]:
    files = _workflow_files()
    rows = {
        row.key: row
        for row in db.session.scalars(
            scoped(Workflow, company_id).where(Workflow.key.in_(doc.workflows or [""]))
        )
    }
    members = members_by_role(company_id)
    head = building_blocks().head.key
    found = []
    for key in doc.workflows:
        row = rows.get(key)
        workflow = WorkflowDoc.model_validate(row.definition) if row else files[key]
        comes_from = []
        for role, _ in roles_of(workflow):
            if role in doc.post_keys:
                continue
            other = team_of_post(role)
            if role == head or other is not None:
                comes_from.append({"post": role, "team": other.key if other else None})
        found.append(
            TeamWorkflowState(
                key=key,
                title=workflow.title,
                installed=row is not None,
                enabled=bool(row and row.enabled),
                missing_for=missing_roles(workflow, members),
                comes_from=comes_from,
            )
        )
    return found


def _rule_states(company_id: uuid.UUID, doc: TeamDoc) -> list[TeamRuleState]:
    rows = {
        row.key: row
        for row in db.session.scalars(
            scoped(Trigger, company_id).where(Trigger.key.in_(doc.rules or [""]))
        )
    }
    return [
        TeamRuleState(
            key=key,
            present=key in rows,
            enabled=bool(key in rows and rows[key].enabled),
            off_by_owner=bool(key in rows and rows[key].target.get("off_by_owner")),
            label=rows[key].target.get("label") if key in rows else None,
        )
        for key in doc.rules
    ]


def needs_of(company_id: uuid.UUID, doc: TeamDoc) -> list[TeamNeed]:
    """Each need of the team, met or not, and the reason in plain words when it is not."""
    from app.engine.tools.media import machines

    blocks = building_blocks()
    company = get_company(company_id)
    lines = sorted(posts._lines_of(company))
    packs = set(enabled_packs(company_id))
    found = []
    for pack in doc.needs.packs:
        found.append(
            TeamNeed("pack", pack, pack in packs, None if pack in packs else _pack_reason(pack))
        )
    if doc.needs.lines:
        # A company without lines (a sample, an older one) can have every team
        met = not lines or bool(set(lines) & set(doc.needs.lines))
        words = [blocks.line(key).label for key in doc.needs.lines]
        said = words[0] if len(words) == 1 else f"{', '.join(words[:-1])} or {words[-1]}"
        reason = NEEDS_LINE.format(lines=said[:1].lower() + said[1:])
        found.append(TeamNeed("line", ",".join(doc.needs.lines), met, None if met else reason))
    if doc.needs.machine:
        can = {ability for machine in machines.machines() for ability in machine.can}
        labels = machines.words()["abilities"]
        for ability in doc.needs.machine:
            met = ability in can
            label = labels.get(ability, {}).get("label", ability)
            reason = NEEDS_MACHINE.format(what=label[:1].lower() + label[1:])
            found.append(TeamNeed("machine", ability, met, None if met else reason))
    return found


def _pack_reason(pack: str) -> str:
    """Which department brings the pack, in the words the owner sees (D60)."""
    blocks = building_blocks()
    words = pack.replace("_", " ")
    keys = [block.key for block in blocks.departments if block.pack == pack]
    keys += [key for choice in blocks.workflows if choice.pack == pack for key in choice.needs]
    if not keys:
        return NEEDS_PACK_ALONE.format(pack=words)
    block = blocks.department(keys[0])
    lines = sorted(
        {line for choice in blocks.workflows if choice.pack == pack for line in choice.lines}
    )
    return NEEDS_PACK.format(pack=words, department=department_name(block, lines))


# --- Credits a month ----------------------------------------------------------------------


def credits_a_month(company_id: uuid.UUID, key: str) -> int:
    """About how many credits the team uses in a month: what its AI posts do by themselves, and
    each workflow's expected runs times the prices of its leader and its work steps. Code only."""
    doc = get_team(key)
    return _credits(company_id, doc, {post.key: post for post in posts.catalogue(company_id)})


def _credits(company_id: uuid.UUID, doc: TeamDoc, catalogue: dict[str, posts.Post]) -> int:
    total = sum(
        catalogue[key].credits_a_month
        for key in doc.post_keys
        # A person who holds a post costs no credits
        if key in catalogue and catalogue[key].holder != "person"
    )
    files = _workflow_files()
    for key, runs in doc.runs_a_month.items():
        workflow = files[key]
        price = credits.price_for(workflow.lead.task_type, "normal")
        price += sum(credits.price_for(step.task_type, "normal") for step in workflow.work_steps)
        total += runs * price
    return total


def as_dict(state: TeamState) -> dict[str, Any]:
    """The state as plain values, for the API."""
    return {
        "key": state.key,
        "version": state.version,
        "title": state.title,
        "about": state.about,
        "department": state.department,
        "department_there": state.department_there,
        "set_up": state.set_up,
        "needs_met": state.needs_met,
        "missing_need": state.missing_need,
        "credits_a_month": state.credits_a_month,
        "posts": [
            {
                "key": each.key,
                "title": each.title,
                "required": each.required,
                "offered": each.post is not None,
                "held": each.held,
                "holder": each.post.holder if each.post else None,
                "holder_name": each.post.holder_name if each.post else None,
                "person_only": bool(each.post and each.post.person_only),
                "offered_as_ai": bool(each.post and each.post.offered_as_ai),
                "tested": list(each.post.tested) if each.post else [],
                "credits_a_month": each.post.credits_a_month if each.post else 0,
            }
            for each in state.posts
        ],
        "workflows": [
            {
                "key": each.key,
                "title": each.title,
                "installed": each.installed,
                "enabled": each.enabled,
                "missing_for": each.missing_for,
                "comes_from": each.comes_from,
            }
            for each in state.workflows
        ],
        "rules": [
            {
                "key": each.key,
                "present": each.present,
                "enabled": each.enabled,
                "off_by_owner": each.off_by_owner,
                "label": each.label,
            }
            for each in state.rules
        ],
        "needs": [
            {"kind": each.kind, "key": each.key, "met": each.met, "reason": each.reason}
            for each in state.needs
        ],
    }
