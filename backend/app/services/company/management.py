"""The weekly look at the company: the list of possible proposals, made by code (S45-04, D273).

Each candidate comes from a rule of ``catalog/company/management.json``: a kind (add a team, add a
post, switch a rule on or off, change a setting), its target, the conditions on the week's signals
(``workflow_doc.When``, the one condition language of workflows and proposals) and its words. The
model only chooses from this list (``ab.propose``); every word and number of a card is code's.
Before the model sees anything, code leaves out what cannot or should not be proposed: a team whose
needs are missing or that is set up, a post that is held, a target with an open card, a target the
owner answered "Not now" lately, and more than ``most_candidates``.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import update

from app.core.errors import AppError, NotFoundError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.engine.catalog.workflow_doc import When
from app.engine.tools.receivers import Receiver
from app.engine.workflows import may_change_of, settings_of
from app.extensions import db
from app.models.history import AuditEntry
from app.models.management import ManagementProposal
from app.models.org import Department
from app.models.work import Task, Trigger
from app.services.company import team_health, team_plan, teams
from app.services.company.building_blocks import building_blocks
from app.services.work.tasks import now_utc

# What the owner's "Not now" writes into the log, with the target in its details (S45-06)
NOT_NOW = "management.not_now"
KINDS = ("add_team", "add_post", "switch_on", "switch_off", "change_setting")
# Facts that are not signals: about the team or the post of the rule itself
OWN_FACTS = {"has_department", "has_post"}


class RulesError(ValueError):
    """The rules of the weekly look are broken. Raised when they are read; the tests read them."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ProposalRule(_Strict):
    kind: Literal["add_team", "add_post", "switch_on", "switch_off", "change_setting"]
    team: str | None = None
    post: str | None = None
    setting: str | None = None
    title: dict[str, str]
    about: dict[str, str] = Field(default_factory=dict)
    when: list[When] = Field(min_length=1)
    # Facts that are shown as a reason too, but that the rule does not need to hold
    also: list[str] = Field(default_factory=list)
    # switch_on: off for longer than this, and its event came more often than this in ``days``
    off_weeks: int | None = None
    events_above: int | None = None
    days: int | None = None
    # switch_off: this many of its last runs needed help
    tasks: int | None = None
    # change_setting: the value the process uses while the owner never set one
    default: int | None = None

    @model_validator(mode="after")
    def check_target(self) -> Self:
        needed = {"add_team": "team", "add_post": "post", "change_setting": "setting"}
        name = needed.get(self.kind)
        if name and not getattr(self, name):
            raise ValueError(f"a rule {self.kind!r} needs its {name}")
        if "en" not in self.title:
            raise ValueError(f"the rule {self.kind!r} needs a title in English")
        return self


def known_facts() -> set[str]:
    """The facts a condition may name: each signal, its number of last week, its percent, and
    the facts about the rule's own team or post."""
    names = set(team_health.words()["signals"])
    return names | {f"{n}_before" for n in names} | {f"{n}_percent" for n in names} | OWN_FACTS


def check_rules(data: dict[str, Any]) -> list[ProposalRule]:
    """Every rule, or a sentence that says what is wrong with one."""
    facts = known_facts()
    found = []
    for number, raw in enumerate(data.get("rules") or [], 1):
        kind = raw.get("kind") if isinstance(raw, dict) else None
        if kind not in KINDS:
            raise RulesError(f"rule {number}: there is no kind {kind!r}; there are {KINDS}")
        try:
            rule = ProposalRule.model_validate(raw)
        except ValueError as error:
            raise RulesError(f"rule {number}: {error}") from error
        for condition in rule.when:
            if condition.fact not in facts:
                raise RulesError(f"rule {number}: there is no fact {condition.fact!r}")
        for name in rule.also:
            if name not in facts:
                raise RulesError(f"rule {number}: there is no fact {name!r} in 'also'")
        if rule.team and rule.team not in teams.all_teams():
            raise RulesError(f"rule {number}: there is no team {rule.team!r}")
        if rule.post and rule.post not in {block.key for block in building_blocks().members}:
            raise RulesError(f"rule {number}: there is no post {rule.post!r}")
        if rule.setting and not _may_change(rule.setting):
            raise RulesError(f"rule {number}: the setting {rule.setting!r} cannot be changed")
        found.append(rule)
    return found


def _may_change(setting: str) -> bool:
    """The rule's setting ("quote.follow_up_after_days") is one its workflow file lets the owner
    change (``may_change``, S47-04): the bounds are data, not code."""
    from app.engine.catalog.workflow_files import files

    workflow_key, _, name = setting.partition(".")
    doc = files().get(workflow_key)
    return doc is not None and any(each.key == name for each in may_change_of(doc))


def rules() -> list[ProposalRule]:
    return check_rules(team_health.words())


@dataclass(frozen=True)
class Candidate:
    id: str
    kind: str
    target: str
    title: str
    about: str
    # The ids of the facts its rule used: at least one
    facts: list[str]
    credits_a_month: int | None
    # The order of its rule in the data file, for code's own choice
    rank: int
    # For a setting: {"before", "after"}
    value: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


# --- Reading the week's signals -------------------------------------------------------------


class _Week:
    """The signals of the week, read by the name of a fact and the department it is about."""

    def __init__(self, company_id: uuid.UUID, signals: list[dict[str, Any]]) -> None:
        self.company_id = company_id
        defaults = {
            key: said.get("department") for key, said in team_health.words()["signals"].items()
        }
        self.entries = [
            each | {"department": each.get("department_key") or defaults.get(each["key"])}
            for each in signals
        ]
        self.departments = set(
            db.session.scalars(scoped(Department, company_id).with_only_columns(Department.key))
        )

    def matching(self, name: str, department: str | None, target: str | None = None) -> list:
        return [
            each
            for each in self.entries
            if each["key"] == name
            and (target is None or each.get("target") == target)
            # A signal of the whole company counts for every team
            and (department is None or each["department"] in (None, department))
        ]

    def value(
        self, fact: str, department: str | None, target: str | None, post: str | None, scope=...
    ):
        """``scope``: the department whose signals count, the rule's own by default."""
        if fact == "has_department":
            return department in self.departments
        department = department if scope is ... else scope
        if fact == "has_post":
            from app.services.company import posts

            return posts.holder_of(self.company_id, post) is not None
        for suffix in ("_before", "_percent"):
            if fact.endswith(suffix) and fact.removesuffix(suffix) in self._names():
                found = self.matching(fact.removesuffix(suffix), department, target)
                if suffix == "_before":
                    return sum(each.get("before") or 0 for each in found)
                count = sum(each["count"] for each in found)
                of = sum(each.get("of") or 0 for each in found)
                return count * 100 // of if of else 0
        return sum(each["count"] for each in self.matching(fact, department, target))

    @staticmethod
    def _names() -> set[str]:
        return set(team_health.words()["signals"])


def _holds(condition: When, value: Any) -> bool:
    if condition.equals is not None:
        return value == condition.equals
    if condition.in_ is not None:
        return value in condition.in_
    if condition.above is not None:
        return isinstance(value, int | float) and value > condition.above
    return bool(value) is bool(condition.is_set)


def _signal_of(fact: str) -> str:
    for suffix in ("_before", "_percent"):
        fact = fact.removesuffix(suffix)
    return fact


def _cited(
    rule: ProposalRule,
    facts: list[dict[str, Any]],
    department: str | None,
    target: str | None,
    scope=...,
) -> list[str]:
    """The facts of the list that the rule's conditions are about; ``scope`` as in ``_Week``."""
    scope = department if scope is ... else scope
    wanted = set()
    for name in [_signal_of(condition.fact) for condition in rule.when] + [
        _signal_of(each) for each in rule.also
    ]:
        if name == "has_department":
            wanted.add(f"has_department:{department}")
        elif name not in OWN_FACTS:
            wanted.add(name)
    found = []
    for fact in facts:
        if fact["signal"] not in wanted:
            continue
        if target is not None and fact.get("target") not in (None, target):
            continue
        # A fact of the whole company is a reason for any team; one of a team only for it
        if (
            scope
            and fact["team"] not in (scope, team_health.COMPANY)
            and not fact["signal"].startswith("has_department:")
        ):
            continue
        found.append(fact["id"])
    return found


def _said(words: dict[str, str], language: str, **values: Any) -> str:
    return (words.get(language) or words.get("en") or "").format(**values)


# --- The candidates ---------------------------------------------------------------------------


def candidates(
    company_id: uuid.UUID,
    facts: list[dict[str, Any]],
    signals: list[dict[str, Any]],
    *,
    open_targets: frozenset[str] | set[str] = frozenset(),
    language: str = "en",
) -> list[Candidate]:
    """What may be proposed this week, best rule first, at most ``most_candidates``.

    ``facts`` are the numbered facts the model will see, ``signals`` the week's signals they were
    written from; ``open_targets`` the targets that have an open card already."""
    data = team_health.words()
    held_back = set(open_targets) | not_now_targets(company_id, int(data["not_now_weeks"]))
    week = _Week(company_id, signals)
    found: list[dict[str, Any]] = []
    for rank, rule in enumerate(rules()):
        for made in _from_rule(company_id, rule, week, facts, language):
            if made["target"] in held_back or not made["facts"]:
                continue
            # Two rules may point to one team (S46-01): one card for each target, the first rule's
            if any(each["target"] == made["target"] for each in found):
                continue
            found.append(made | {"kind": rule.kind, "rank": rank})
    found = found[: int(data["most_candidates"])]
    return [Candidate(id=f"C{number}", **each) for number, each in enumerate(found, 1)]


def _from_rule(
    company_id: uuid.UUID,
    rule: ProposalRule,
    week: _Week,
    facts: list[dict[str, Any]],
    language: str,
) -> list[dict[str, Any]]:
    about = _said(rule.about, language)
    if rule.kind == "add_team":
        return _add_team(company_id, rule, week, facts, language, about)
    if rule.kind == "add_post":
        return _add_post(company_id, rule, week, facts, language, about)
    if rule.kind in ("switch_on", "switch_off"):
        return _switches(company_id, rule, week, facts, language, about)
    return _setting(company_id, rule, week, facts, language, about)


def _all_hold(
    rule: ProposalRule, week: _Week, department, target=None, post=None, scope=...
) -> bool:
    return all(
        _holds(condition, week.value(condition.fact, department, target, post, scope))
        for condition in rule.when
    )


def _add_team(company_id, rule, week, facts, language, about) -> list[dict[str, Any]]:
    state = teams.team_state(company_id, rule.team)
    if state.set_up or not state.needs_met:
        return []
    # A team that is not there yet is pointed to by the signals of the other teams
    if not _all_hold(rule, week, state.department, scope=None):
        return []
    return [
        {
            "target": rule.team,
            "title": _said(rule.title, language),
            "about": about,
            "facts": _cited(rule, facts, state.department, None, scope=None),
            "credits_a_month": state.credits_a_month,
            "value": None,
        }
    ]


def _add_post(company_id, rule, week, facts, language, about) -> list[dict[str, Any]]:
    post = next((each for each in team_plan.open_posts(company_id) if each.key == rule.post), None)
    if post is None:
        return []
    if not _all_hold(rule, week, post.department, post=post.key):
        return []
    return [
        {
            "target": post.key,
            "title": _said(rule.title, language),
            "about": about,
            "facts": _cited(rule, facts, post.department, None),
            "credits_a_month": post.credits_a_month,
            "value": None,
        }
    ]


def _switches(company_id, rule, week, facts, language, about) -> list[dict[str, Any]]:
    signal = "switched_off" if rule.kind == "switch_on" else "help_streak"
    found = []
    for entry in week.matching(signal, None):
        key = entry.get("target")
        trigger = db.session.scalar(scoped(Trigger, company_id).where(Trigger.key == key))
        if trigger is None:
            continue
        # What is on already cannot be switched on, nor what is off switched off
        if trigger.enabled == (rule.kind == "switch_on"):
            continue
        if not _all_hold(rule, week, None, target=key):
            continue
        found.append(
            {
                "target": key,
                "title": _said(rule.title, language, label=entry.get("label") or key),
                "about": about,
                "facts": _cited(rule, facts, None, key),
                "credits_a_month": None,
                "value": None,
            }
        )
    return found


def _setting(company_id, rule, week, facts, language, about) -> list[dict[str, Any]]:
    workflow_key, name = rule.setting.split(".", 1)
    # The bounds and the value of the workflow in use (S47-04): data, not code
    found = settings_of(company_id, workflow_key).get(name)
    if found is None:
        return []
    changeable, before = found
    lowest, highest = changeable.lowest, changeable.highest
    entries = week.matching("quotes_late_answer", None, target=rule.setting)
    if not isinstance(before, int) or not entries or entries[0].get("value") is None:
        return []
    if not _all_hold(rule, week, None, target=rule.setting):
        return []
    after = min(max(int(entries[0]["value"]), lowest), highest)
    if after == before:
        return []
    return [
        {
            "target": rule.setting,
            "title": _said(rule.title, language, before=before, after=after),
            "about": about,
            "facts": _cited(rule, facts, None, rule.setting),
            "credits_a_month": None,
            "value": {"before": before, "after": after},
        }
    ]


def not_now_targets(company_id: uuid.UUID, weeks: int) -> set[str]:
    """The targets the owner answered "Not now" within the last ``weeks`` weeks."""
    since = now_utc() - timedelta(weeks=weeks)
    return {
        str(details.get("target"))
        for details in db.session.scalars(
            scoped(AuditEntry, company_id)
            .with_only_columns(AuditEntry.details)
            .where(AuditEntry.action == NOT_NOW, AuditEntry.created_at >= since)
        )
        if details and details.get("target")
    }


# --- The cards: kept by the receiver, answered by the owner (S45-05, S45-06, D274) -----------

KEY = "management.proposals"
PROPOSED = "management.proposed"
DONE = "management.done"
LATER = "management.later"
ANSWERED = "This was answered already."
# What the press of each kind of card does: opens a card, or does it at once
OPENS = {"add_team": "team", "add_post": "post"}


def _part(context: TaskContext, key: str) -> dict[str, Any]:
    part = context.parts.get(key)
    return dict(part.result or {}) if part is not None else {}


def _monday(company_id: uuid.UUID, health: dict[str, Any]) -> date:
    said = health.get("week_of")
    return date.fromisoformat(said) if said else team_health.week_of(company_id).monday


def open_targets(company_id: uuid.UUID, week: date) -> set[str]:
    """The targets with an open card of this week: the same week's look does not propose them
    again. An open card of an earlier week is proposed afresh, and the old one is outdated."""
    return set(
        db.session.scalars(
            scoped(ManagementProposal, company_id)
            .with_only_columns(ManagementProposal.target)
            .where(ManagementProposal.state == "open", ManagementProposal.week_of == week)
        )
    )


def _week_of_parts(
    context: TaskContext,
) -> tuple[date, list[dict[str, Any]], list[Candidate]]:
    """The facts and the candidates of the week, from the results of the two machine steps."""
    numbers, health = _part(context, "numbers"), _part(context, "health")
    week = _monday(context.company_id, health)
    facts = team_health.facts_of_week(numbers.get("facts") or [], health.get("facts") or [])
    found = candidates(
        context.company_id,
        facts,
        health.get("signals") or [],
        open_targets=open_targets(context.company_id, week),
    )
    return week, facts, found


def gather(context: TaskContext, settings: Any) -> dict[str, Any]:
    """What the CEO's ``ab.propose`` reads: code's numbered facts and code's candidates. Counts,
    days, credits and names of teams, posts and rules only: no client, no person, no amount."""
    _, facts, found = _week_of_parts(context)
    return {
        "facts": [{"id": each["id"], "text": each["text"]} for each in facts],
        "candidates": [
            {
                "id": each.id,
                "title": each.title,
                "about": each.about,
                "facts": list(each.facts),
                "credits_a_month": each.credits_a_month,
            }
            for each in found
        ],
        "language": "en",
    }


def _by_code(found: list[Candidate], most: int) -> list[dict[str, Any]]:
    """Code's own choice when the model's answer stayed wrong: the best rules first."""
    ranked = sorted(found, key=lambda each: (each.rank, int(each.id[1:])))
    return [{"candidate": each.id, "because": list(each.facts)} for each in ranked[:most]]


def keep(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    """One open card for each pick, with code's title and the cited facts' sentences. Older open
    cards of the same target become ``outdated``. Nothing else in the company changes."""
    task = db.session.scalar(scoped(Task, context.company_id).where(Task.id == context.task_id))
    lead_id = task.parent_id if task is not None else None
    if lead_id is not None:
        made = list(
            db.session.scalars(
                scoped(ManagementProposal, context.company_id)
                .where(ManagementProposal.task_id == lead_id)
                .order_by(ManagementProposal.seq)
            )
        )
        if made:
            # The same step done again (a retry): the cards of the first time stay
            return {
                "proposal_ids": [str(each.id) for each in made],
                "by_code": any(each.by_code for each in made),
            }
    week, facts, found = _week_of_parts(context)
    by_id = {each.id: each for each in found}
    texts = {each["id"]: each["text"] for each in facts}
    picks = [each for each in result.get("picks") or [] if each.get("candidate") in by_id]
    by_code = bool(result.get("problems")) and bool(found)
    if by_code:
        picks = _by_code(found, int(getattr(settings, "most", 3)))
    from app.services.company.companies import get_company, origin_for

    actor = Actor(kind="member", id=str(context.member_id))
    with transaction():
        origin = origin_for(get_company(context.company_id), actor)
        rows = []
        for pick in picks:
            candidate = by_id[pick["candidate"]]
            db.session.execute(
                update(ManagementProposal)
                .where(
                    ManagementProposal.company_id == context.company_id,
                    ManagementProposal.target == candidate.target,
                    ManagementProposal.state == "open",
                )
                .values(state="outdated")
            )
            row = ManagementProposal(
                id=uuid.uuid4(),
                company_id=context.company_id,
                task_id=lead_id,
                week_of=week,
                kind=candidate.kind,
                target=candidate.target,
                value=candidate.value,
                title=candidate.title[:200],
                reasons=[texts[each] for each in pick["because"] if each in texts],
                credits_a_month=candidate.credits_a_month,
                by_code=by_code,
                state="open",
                data_origin=origin,
            )
            db.session.add(row)
            rows.append(row)
        db.session.flush()
        if rows:
            details = {
                "proposal_ids": [str(each.id) for each in rows],
                "targets": [each.target for each in rows],
                "by_code": by_code,
                "week_of": week.isoformat(),
            }
            audit(
                context.company_id,
                PROPOSED,
                actor=actor,
                target_type="task",
                target_id=lead_id or context.task_id,
                details=details,
            )
            emit_event(context.company_id, PROPOSED, details)
    return {"proposal_ids": [str(each.id) for each in rows], "by_code": by_code}


def stopped(context: TaskContext, settings: Any, reason: str) -> None:
    """The CEO could not choose (for example the AI may not read this company yet): no card is
    kept, and the leader says so with the week's health."""
    return None


RECEIVER = Receiver(KEY, gather, keep, stopped)


# --- The owner's answers --------------------------------------------------------------------


def _user_of(actor: Actor) -> int | None:
    return int(actor.id) if actor.kind == "user" and actor.id and actor.id.isdigit() else None


def _locked(company_id: uuid.UUID, proposal_id: uuid.UUID) -> ManagementProposal:
    row = db.session.scalar(
        scoped(ManagementProposal, company_id)
        .where(ManagementProposal.id == proposal_id)
        .with_for_update()
    )
    if row is None:
        raise NotFoundError("We could not find that card.", code="proposal_not_found")
    if row.state != "open":
        raise AppError(ANSWERED, code="proposal_answered", status=409)
    return row


def _close(row: ManagementProposal, state: str, actor: Actor, outcome: dict[str, Any]) -> None:
    row.state = state
    row.decided_by = _user_of(actor)
    row.decided_at = now_utc()
    row.outcome = outcome


def button_of(row: ManagementProposal, language: str = "en") -> str:
    """The words of the card's one main button, from data."""
    words = team_health.words()["buttons"][row.kind]
    value = row.value or {}
    return _said(words, language, title=row.title, after=value.get("after", ""))


def as_card(row: ManagementProposal) -> dict[str, Any]:
    """A card as the owner sees it: code's title, reasons and credits. No amount of money."""
    return {
        "id": row.id,
        "kind": row.kind,
        "target": row.target,
        "title": row.title,
        "reasons": list(row.reasons or []),
        "credits_a_month": row.credits_a_month,
        "value": row.value,
        "by_code": row.by_code,
        "week_of": row.week_of,
        "state": row.state,
        "later": bool((row.attributes or {}).get("later_on")),
        "button": button_of(row),
        "opens": OPENS.get(row.kind),
        "created_at": row.created_at,
    }


def open_cards(company_id: uuid.UUID, state: str = "open") -> list[dict[str, Any]]:
    """The cards in this state, newest first; those put aside for later come last."""
    rows = db.session.scalars(
        scoped(ManagementProposal, company_id)
        .where(ManagementProposal.state == state)
        .order_by(ManagementProposal.seq.desc())
    )
    cards = [as_card(row) for row in rows]
    return sorted(cards, key=lambda card: card["later"])


def _answered(company_id: uuid.UUID, action: str, row: ManagementProposal, actor: Actor) -> None:
    details = {"proposal_id": str(row.id), "kind": row.kind, "target": row.target}
    audit(
        company_id,
        action,
        actor=actor,
        target_type="management_proposal",
        target_id=row.id,
        details=details | {"outcome": row.outcome},
    )
    emit_event(company_id, action, details)


def do(company_id: uuid.UUID, proposal_id: uuid.UUID, *, actor: Actor) -> dict[str, Any]:
    """The owner's press of the card's main button. A switch or a setting is done at once by its
    own service; a team or a post only opens its card, and the card is done when that card's
    **Add** succeeds (``finish``). Nothing is approved by a sentence (D81)."""
    from app.engine import recipes, workflows

    with transaction():
        row = _locked(company_id, proposal_id)
        opens = OPENS.get(row.kind)
        if opens:
            return {"card": as_card(row), "opens": opens, "target": row.target, "done": False}
        if row.kind in ("switch_on", "switch_off"):
            enabled = row.kind == "switch_on"
            recipes.switch(company_id, row.target, enabled, actor=actor)
            outcome = {"rule": row.target, "enabled": enabled}
        else:
            workflow_key, name = row.target.split(".", 1)
            after = int((row.value or {})["after"])
            workflows.set_setting(company_id, workflow_key, name, after, actor=actor)
            outcome = {"setting": row.target, "before": (row.value or {}).get("before")}
            outcome["after"] = after
        _close(row, "done", actor, outcome)
        _answered(company_id, DONE, row, actor)
        return {"card": as_card(row), "opens": None, "target": row.target, "done": True}


def finish(
    company_id: uuid.UUID,
    proposal_id: uuid.UUID,
    *,
    kind: str,
    target: str,
    outcome: dict[str, Any],
    actor: Actor,
) -> None:
    """A team's or a post's card was added from this proposal: in the add's own transaction."""
    with transaction():
        row = _locked(company_id, proposal_id)
        if row.kind != kind or row.target != target:
            raise AppError(
                "This card is about something else.", code="proposal_mismatch", status=409
            )
        _close(row, "done", actor, outcome)
        _answered(company_id, DONE, row, actor)


def not_now(company_id: uuid.UUID, proposal_id: uuid.UUID, *, actor: Actor) -> dict[str, Any]:
    """ "Not now": the card is put away and its target stays out for ``not_now_weeks`` weeks."""
    with transaction():
        row = _locked(company_id, proposal_id)
        _close(row, "not_now", actor, {"weeks": int(team_health.words()["not_now_weeks"])})
        details = {"proposal_id": str(row.id), "kind": row.kind, "target": row.target}
        audit(
            company_id,
            NOT_NOW,
            actor=actor,
            target_type="management_proposal",
            target_id=row.id,
            details=details,
        )
        emit_event(company_id, NOT_NOW, details)
        return as_card(row)


def later(company_id: uuid.UUID, proposal_id: uuid.UUID, *, actor: Actor) -> dict[str, Any]:
    """ "Later": the card stays open, put aside under the others. Nothing is kept out: the next
    week's look may propose the same again, and then this card is outdated."""
    from app.services.company.companies import get_company, today_in

    with transaction():
        row = _locked(company_id, proposal_id)
        day = today_in(get_company(company_id)).isoformat()
        row.attributes = dict(row.attributes or {}) | {"later_on": day}
        details = {"proposal_id": str(row.id), "kind": row.kind, "target": row.target}
        audit(
            company_id,
            LATER,
            actor=actor,
            target_type="management_proposal",
            target_id=row.id,
            details=details,
        )
        return as_card(row)


def add_post(
    company_id: uuid.UUID,
    key: str,
    *,
    kind: str,
    name: str | None,
    proposal_id: uuid.UUID,
    actor: Actor,
):
    """The post card's **Add** from a proposal: the post is added and the card is done, all or
    nothing."""
    from app.services.company import posts

    with transaction():
        if kind == "ai":
            member = posts.add_ai_post(company_id, key, name=name, actor=actor)
        else:
            member = posts.mark_person(company_id, key, name=name or "", actor=actor)
        finish(
            company_id,
            proposal_id,
            kind="add_post",
            target=key,
            outcome={"member_id": str(member.id), "post": key},
            actor=actor,
        )
    return member
