"""What a company can be built from: the parts of a business and its hard limits (D58 to D64).

Configuration in ``catalog/company``. The Company Builder only combines these parts, so a weak
answer of a model can leave a part out, which the owner sees, but never invent one.
"""

from __future__ import annotations

import itertools
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from flask import current_app
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.errors import AppError
from app.core.task_kinds import get_task_kind
from app.engine.catalog.employee_spec import Key, Sentence, TaskType
from app.engine.packs import registered_packs
from app.engine.tools.registry import get_action, get_tool
from app.services.company.specs import RoleError, get_job, get_role
from app.services.company.templates import Name, TemplateDepartment, TemplateError, get_template


class BuildingBlocksError(ValueError):
    """The file in ``catalog/company`` is broken. Raised when it is loaded; the tests load it."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Line(_Strict):
    """A way to earn money. One company can have several of them."""

    key: Key
    for_model: Sentence
    # What the owner reads, and the start of the line when we know what is sold
    label: Name
    with_what: Name
    question: Sentence
    departments: list[Key] = Field(min_length=1)


class Ask(_Strict):
    """Asked when the owner's text does not say it. The smallest rank comes first."""

    rank: int = Field(ge=1)
    # Only for these lines of business; empty means always
    lines: list[Key] = Field(default_factory=list)


class DepartmentBlock(_Strict):
    key: Key
    name: Name
    # What the owner calls it, by line of business: "Classes" instead of "Service"
    names: dict[Key, Name] = Field(default_factory=dict)
    for_model: Sentence
    question: Sentence
    reason: Sentence
    # "usual": there unless the owner says no
    presence: Literal["always", "usual", "if_needed"] = "if_needed"
    pack: Key | None = None
    # Departments that hardly any business with this one does without
    brings: list[Key] = Field(default_factory=list)
    ask: Ask | None = None
    # What is missing when the owner leaves it out
    without: Sentence | None = None
    # Comes only with a line of business that brings it: never in the model's list (D58) and
    # never asked about
    template_only: bool = False


class Job(_Strict):
    """A role file, and the departments it needs to be useful."""

    role: Key
    needs: list[Key] = Field(default_factory=list)
    # More role files that belong to the same job, from ``MoreWork``
    also: list[Key] = Field(default_factory=list)


class MoreWork(_Strict):
    """Work that an employee does besides, in a business of one of these lines."""

    role: Key
    lines: list[Key] = Field(min_length=1)
    needs: list[Key] = Field(default_factory=list)


class MemberBlock(_Strict):
    key: Key
    name: Name
    title: Name
    department: Key
    # The first one whose needs are met. None fits: this employee is not created
    jobs: list[Job] = Field(default_factory=list)
    also: list[MoreWork] = Field(default_factory=list)
    # Only in a business with one of these lines; empty means in every one
    lines: list[Key] = Field(default_factory=list)
    # A post that only a person holds, with no AI job (S18-03); ``does`` says what it is for
    person_only: bool = False
    does: Sentence | None = None
    # The owner may ask this employee for work too (D43, D114)
    owner_contact: bool = False
    # Heads their department: the others of it report to this post, not to the CEO (S29-06)
    leads: bool = False
    # Never part of a proposed company: the owner adds it from the catalog
    catalog_only: bool = False

    @model_validator(mode="after")
    def check_kind(self) -> Self:
        if self.person_only and (self.jobs or self.also or not self.does):
            raise ValueError(f"{self.key}: a post for a person has no job, and says what it does")
        if not self.person_only and not self.jobs:
            raise ValueError(f"{self.key}: an AI post needs a job")
        return self

    def applies(self, lines: set[str]) -> bool:
        """Whether a business with these lines can have this post at all."""
        return not self.lines or bool(lines & set(self.lines))

    def jobs_in(self, lines: set[str]) -> list[Job]:
        """The jobs to choose from in this business, those with more work first."""
        if not self.applies(lines):
            return []
        more = [each for each in self.also if lines & set(each.lines)]
        mixtures = [
            mixture
            for count in range(len(more), -1, -1)
            for mixture in itertools.combinations(more, count)
        ]
        return [
            Job(
                role=job.role,
                needs=list(dict.fromkeys([*job.needs, *(n for m in mixture for n in m.needs)])),
                also=[each.role for each in mixture],
            )
            for job in self.jobs
            for mixture in mixtures
        ]


class TemplateChoice(_Strict):
    template: Key
    needs: list[Key] = Field(default_factory=list)
    lines: list[Key] = Field(default_factory=list)


class PlaybookChoice(_Strict):
    playbook: Key
    needs: list[Key] = Field(default_factory=list)
    lines: list[Key] = Field(default_factory=list)
    # A pack that comes with it, if no department brings it
    pack: Key | None = None


class Limit(_Strict):
    """A hard limit that the owner sees and cannot remove."""

    key: Key
    title: Name
    for_model: Sentence
    text: Sentence
    # Goes into "not your job" of everybody in this company
    for_jobs: list[Sentence] = Field(min_length=1)
    question: Sentence
    ask_for_lines: list[Key] = Field(default_factory=list)
    brings: list[Key] = Field(default_factory=list)
    from_departments: list[Key] = Field(default_factory=list)
    # One of these in the owner's text is enough, whatever a model says
    words: list[Sentence] = Field(min_length=1)


class BuildingBlocks(_Strict):
    lines: list[Line] = Field(min_length=1)
    departments: list[DepartmentBlock] = Field(min_length=1)
    leadership: TemplateDepartment
    members: list[MemberBlock] = Field(min_length=1)
    # The job of the head while the company is only a description
    builder_role: Key
    # Work of the head that a real company never has
    only_in_samples: TaskType
    templates: list[TemplateChoice] = Field(min_length=1)
    playbooks: list[PlaybookChoice] = Field(default_factory=list)
    limits: list[Limit] = Field(min_length=1)
    most_questions: int = Field(ge=1, le=6)

    @model_validator(mode="after")
    def check_references(self) -> Self:
        lines = _keys("line", self.lines)
        departments = _keys("department", self.departments) | {self.leadership.key}
        _keys("limit", self.limits)
        _keys("member", self.members)

        def known(what: str, used: list[str], there: set[str]) -> None:
            unknown = sorted(set(used) - there)
            if unknown:
                raise ValueError(f"{what}: there is no {unknown[0]!r}")

        for line in self.lines:
            known(f"line {line.key}", line.departments, departments)
        for block in self.departments:
            known(f"department {block.key}", block.brings, departments)
            known(f"names of {block.key}", list(block.names), lines)
            known(f"question of {block.key}", block.ask.lines if block.ask else [], lines)
        for limit in self.limits:
            known(f"limit {limit.key}", limit.brings + limit.from_departments, departments)
            known(f"question of {limit.key}", limit.ask_for_lines, lines)
        for member in self.members:
            needs = [key for job in (*member.jobs, *member.also) for key in job.needs]
            known(f"member {member.key}", [member.department, *needs], departments)
            only_in = [*member.lines, *(key for more in member.also for key in more.lines)]
            known(f"lines of {member.key}", only_in, lines)
        for choice in (*self.templates, *self.playbooks):
            known("needs", choice.needs, departments)
            known("lines", choice.lines, lines)
        if (
            self.members[0].lines
            or self.members[0].department != self.leadership.key
            or self.members[0].jobs[-1].needs
        ):
            raise ValueError("the first member leads every company")
        if self.templates[-1].needs or self.templates[-1].lines:
            raise ValueError("the last template has to fit every company")
        return self

    @property
    def head(self) -> MemberBlock:
        return self.members[0]

    def line(self, key: str) -> Line:
        return next(line for line in self.lines if line.key == key)

    def department(self, key: str) -> DepartmentBlock:
        return next(block for block in self.departments if block.key == key)

    def limit(self, key: str) -> Limit:
        return next(limit for limit in self.limits if limit.key == key)


def _keys(what: str, blocks: list) -> set[str]:
    keys = [block.key for block in blocks]
    twice = sorted({key for key in keys if keys.count(key) > 1})
    if twice:
        raise ValueError(f"{what} {twice[0]!r} is there twice")
    return set(keys)


def load_building_blocks(directory: str | Path) -> BuildingBlocks:
    """Read the file, and check that the roles, packs and templates it names exist."""
    path = Path(directory) / "company.json"
    try:
        blocks = BuildingBlocks.model_validate_json(path.read_text(encoding="utf-8"))
        for choice in blocks.templates:
            get_template(choice.template)
        get_role(blocks.builder_role)
        if get_task_kind(blocks.only_in_samples.key) is None:
            raise ValueError(f"there is no work {blocks.only_in_samples.key!r}")
        packs = {block.key: block.pack for block in blocks.departments if block.pack}
        with_playbooks = {choice.pack for choice in blocks.playbooks if choice.pack}
        unknown = (set(packs.values()) | with_playbooks) - set(registered_packs())
        if unknown:
            raise ValueError(f"there is no pack {sorted(unknown)[0]!r}")
        for member in blocks.members:
            for lines in [set(), *({line.key} for line in blocks.lines)]:
                for job in member.jobs_in(lines):
                    there = {member.department, *job.needs}
                    _check_job(
                        job,
                        {packs[key] for key in job.needs if key in packs}
                        | {
                            choice.pack
                            for choice in blocks.playbooks
                            if choice.pack and fits(choice, there, lines)
                        },
                    )
    except (OSError, ValueError, RoleError, TemplateError, AppError) as error:
        raise BuildingBlocksError(f"{path.name} is not valid: {error}") from error
    return blocks


def fits(choice: TemplateChoice | PlaybookChoice, departments: set[str], lines: set[str]) -> bool:
    """Whether a business with these departments and lines can use this."""
    return set(choice.needs) <= departments and (not choice.lines or bool(lines & {*choice.lines}))


def _check_job(job: Job, packs: set[str]) -> None:
    """A job whose tools need a pack is only for companies that have it."""
    for name in get_job(job.role, job.also).tools:
        tool = get_tool(name) or get_action(name)
        if tool.pack and tool.pack not in packs:
            raise ValueError(f"{job.role}: {name!r} needs the pack {tool.pack!r}")


_cached = lru_cache(maxsize=4)(load_building_blocks)


def building_blocks() -> BuildingBlocks:
    return _cached(current_app.config["BUILDER_DATA_DIR"])


def department_name(block: DepartmentBlock, lines: list[str]) -> str:
    """ "Classes and Projects", or the usual name."""
    names = list(dict.fromkeys(block.names[line] for line in lines if line in block.names))
    if not names:
        return block.name
    return " and ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else names[0]
