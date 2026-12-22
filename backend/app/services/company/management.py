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
from datetime import timedelta
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.scope import scoped
from app.engine.catalog.workflow_doc import When
from app.engine.workflows import SETTINGS
from app.extensions import db
from app.models.history import AuditEntry
from app.models.org import Department
from app.models.work import Trigger, Workflow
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
        if rule.team and rule.team not in teams.all_teams():
            raise RulesError(f"rule {number}: there is no team {rule.team!r}")
        if rule.post and rule.post not in {block.key for block in building_blocks().members}:
            raise RulesError(f"rule {number}: there is no post {rule.post!r}")
        if rule.setting and tuple(rule.setting.split(".", 1)) not in SETTINGS:
            raise RulesError(f"rule {number}: the setting {rule.setting!r} cannot be changed")
        found.append(rule)
    return found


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
    for condition in rule.when:
        name = _signal_of(condition.fact)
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
    lowest, highest = SETTINGS[(workflow_key, name)]
    row = db.session.scalar(scoped(Workflow, company_id).where(Workflow.key == workflow_key))
    if row is None:
        return []
    before = (row.definition.get("settings") or {}).get(name, rule.default)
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
