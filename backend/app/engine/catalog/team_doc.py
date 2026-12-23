"""A team: the posts of one department, its workflows, the rules it switches on and what it needs
(S45-01, D270).

Like a workflow it is configuration. Anything unknown in a file is refused here; whether the posts,
workflows and rules it names exist is checked by the loader (``app/services/company/teams.py``),
which knows the company's building blocks.
"""

from __future__ import annotations

import re
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.engine.catalog.employee_spec import Key, Sentence

# "{marketing_lead}": a post of the team, filled in with its name by code
PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
Alias = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
# A rule as ``install_triggers`` names it, "<job>.<key>", or a workflow's "<workflow>.<key>"
RuleKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TeamPost(_Strict):
    # The key of a member block of ``company.json``
    post: Key
    # Without it the team does nothing
    required: bool = False


class TeamNeeds(_Strict):
    packs: list[Key] = Field(default_factory=list)
    # Lines of business of ``company.json``: the team is for a business with one of them
    lines: list[Key] = Field(default_factory=list)
    # What a media machine must be able to do, from ``machines.ABILITIES``
    machine: list[str] = Field(default_factory=list)


class TeamDoc(_Strict):
    key: Key
    version: int = Field(ge=1)
    title: Sentence
    about: Sentence
    # One team is one department (D60): a key of the building blocks, or "leadership"
    department: Key
    aliases: list[Alias] = Field(default_factory=list)
    posts: list[TeamPost] = Field(min_length=1)
    workflows: list[Key] = Field(default_factory=list)
    rules: list[RuleKey] = Field(default_factory=list)
    needs: TeamNeeds = Field(default_factory=TeamNeeds)
    # The runs a month that the estimate of credits counts, by workflow
    runs_a_month: dict[Key, Annotated[int, Field(ge=1, le=200)]] = Field(default_factory=dict)
    first_week: list[Sentence] = Field(min_length=2, max_length=8)

    @model_validator(mode="after")
    def check_references(self) -> Self:
        keys = [each.post for each in self.posts]
        for what, values in (
            ("post", keys),
            ("workflow", self.workflows),
            ("rule", self.rules),
            ("alias", [alias.casefold() for alias in self.aliases]),
        ):
            twice = sorted({value for value in values if values.count(value) > 1})
            if twice:
                raise ValueError(f"the {what} {twice[0]!r} is named twice")
        if not any(each.required for each in self.posts):
            raise ValueError("at least one post must be required")
        unknown = sorted(set(self.runs_a_month) - set(self.workflows))
        if unknown:
            raise ValueError(f"runs_a_month names {unknown[0]!r}, which is not a workflow of it")
        for line in self.first_week:
            for name in PLACEHOLDER.findall(line):
                if name not in keys:
                    raise ValueError(
                        f"the first week names {{{name}}}, which is not a post of this team"
                    )
        return self

    @property
    def post_keys(self) -> list[str]:
        return [each.post for each in self.posts]

    @property
    def required(self) -> list[str]:
        return [each.post for each in self.posts if each.required]


def fill_names(line: str, names: dict[str, str]) -> str:
    """A line of the first week with each ``{post}`` written as the name of whoever holds it."""
    return PLACEHOLDER.sub(lambda found: names.get(found.group(1), found.group(1)), line)
