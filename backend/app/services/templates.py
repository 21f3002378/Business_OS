"""Company templates: JSON files in backend/catalog/templates (decision D9).

A template is configuration, never code. It is validated here and copied into a
company when the company is created, so later template changes never alter
existing companies (design-v3 section 3).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import current_app
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.core.errors import ValidationFailedError
from app.core.extra_fields import FIELD_TYPES

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=64)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class TemplateError(ValueError):
    """A template file is broken. Raised at load time; CI loads every template."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TemplateDefaults(_Strict):
    timezone: str
    currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(f"unknown time zone {value!r}") from error
        return value


class TemplatePack(_Strict):
    key: Key
    version: int = Field(default=1, ge=1)


class TemplateDepartment(_Strict):
    key: Key
    name: Name
    parent: Key | None = None


class TemplateMember(_Strict):
    key: Key
    kind: Literal["ai", "human"]
    display_name: Name
    title: Name
    department: Key | None = None
    reports_to: Key | None = None
    # The role file with this employee's job description. Without one it cannot work yet
    role: Key | None = None
    # More role files whose work belongs to the same job
    also: list[Key] = Field(default_factory=list)
    # The owner may ask this employee for work too. The head always is a contact (D43)
    owner_contact: bool = False


class TemplateOverview(_Strict):
    key_numbers: list[Key] = Field(default_factory=list)
    # The numbers that fit this kind of business, on Home (core/insights.py)
    insights: list[Key] = Field(default_factory=list)


class TemplateField(_Strict):
    """An extra field on one record type, for example a credit limit on contacts."""

    key: Key
    label: Name
    type: Literal[FIELD_TYPES]


class TemplateSample(_Strict):
    company_name: Name


class CompanyTemplate(_Strict):
    key: Key
    version: int = Field(ge=1)
    name: Name
    description: str
    keywords: list[str] = Field(default_factory=list)
    defaults: TemplateDefaults
    packs: list[TemplatePack] = Field(default_factory=list)
    departments: list[TemplateDepartment] = Field(min_length=1)
    members: list[TemplateMember] = Field(min_length=1)
    vocabulary: dict[str, str] = Field(default_factory=dict)
    overview: TemplateOverview = Field(default_factory=TemplateOverview)
    # Extra fields per record type ("contact", or a pack's record type)
    fields: dict[Key, list[TemplateField]] = Field(default_factory=dict)
    # Playbook files: processes that several of the members do together
    playbooks: list[Key] = Field(default_factory=list)
    # The ready questions that fit this kind of business, in the order they are shown
    ready_questions: list[Key] = Field(default_factory=list)
    sample: TemplateSample
    # What is drawn on the counters of the office: a look, nothing else (D138)
    office_goods: str = "boxes"

    @model_validator(mode="after")
    def check_references(self) -> Self:
        department_keys = _unique_keys("department", [d.key for d in self.departments])
        member_keys = _unique_keys("member", [m.key for m in self.members])
        _unique_keys("pack", [p.key for p in self.packs])
        for record_type, fields in self.fields.items():
            _unique_keys(f"{record_type} field", [f.key for f in fields])

        parents = {}
        for department in self.departments:
            if department.parent is not None and department.parent not in department_keys:
                raise ValueError(
                    f"department {department.key!r} has unknown parent {department.parent!r}"
                )
            parents[department.key] = department.parent
        _check_no_cycles("department parents", parents)

        managers = {}
        for member in self.members:
            if member.role and member.kind != "ai":
                raise ValueError(f"member {member.key!r} is a person and cannot have a role file")
            if member.also and not member.role:
                raise ValueError(f"member {member.key!r} needs a role before it can have more")
            if member.department is not None and member.department not in department_keys:
                raise ValueError(
                    f"member {member.key!r} is in unknown department {member.department!r}"
                )
            if member.reports_to is not None and member.reports_to not in member_keys:
                raise ValueError(
                    f"member {member.key!r} reports to unknown member {member.reports_to!r}"
                )
            managers[member.key] = member.reports_to
        heads = [key for key, manager in managers.items() if manager is None]
        if len(heads) != 1:
            raise ValueError(
                f"the org must have exactly one head (a member with no manager), found {len(heads)}"
            )
        _check_no_cycles("reporting lines", managers)
        return self

    def departments_parents_first(self) -> list[TemplateDepartment]:
        """Departments ordered so every parent comes before its children."""
        by_key = {d.key: d for d in self.departments}
        return sorted(self.departments, key=lambda d: _depth(d.key, lambda k: by_key[k].parent))

    def members_managers_first(self) -> list[TemplateMember]:
        """Members ordered so every manager comes before the people reporting to them."""
        by_key = {m.key: m for m in self.members}
        return sorted(self.members, key=lambda m: _depth(m.key, lambda k: by_key[k].reports_to))

    def head(self) -> TemplateMember:
        return next(m for m in self.members if m.reports_to is None)


def _unique_keys(kind: str, keys: list[str]) -> set[str]:
    seen: set[str] = set()
    for key in keys:
        if key in seen:
            raise ValueError(f"{kind} key {key!r} is used twice")
        seen.add(key)
    return seen


def _check_no_cycles(what: str, parent_of: dict[str, str | None]) -> None:
    for start in parent_of:
        visited = {start}
        current = parent_of[start]
        while current is not None:
            if current in visited:
                raise ValueError(f"{what} contain a cycle through {current!r}")
            visited.add(current)
            current = parent_of[current]


def _depth(key: str, parent_of) -> int:
    depth = 0
    current = parent_of(key)
    while current is not None:
        depth += 1
        current = parent_of(current)
    return depth


def load_templates(directory: str | Path) -> dict[str, CompanyTemplate]:
    """Read and validate every ``*.json`` template in ``directory``."""
    templates: dict[str, CompanyTemplate] = {}
    for path in sorted(Path(directory).glob("*.json")):
        try:
            template = CompanyTemplate.model_validate_json(path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise TemplateError(f"{path.name} is not a valid company template: {error}") from error
        if template.key != path.stem:
            raise TemplateError(f"{path.name}: the key {template.key!r} must match the file name")
        templates[template.key] = template
    if not templates:
        raise TemplateError(f"no company templates found in {directory}")
    return templates


@lru_cache(maxsize=4)
def _cached_templates(directory: str) -> dict[str, CompanyTemplate]:
    return load_templates(directory)


def _templates() -> dict[str, CompanyTemplate]:
    return _cached_templates(current_app.config["TEMPLATES_DATA_DIR"])


def list_templates() -> list[CompanyTemplate]:
    return list(_templates().values())


def get_template(key: str) -> CompanyTemplate:
    template = _templates().get(key)
    if template is None:
        raise ValidationFailedError(
            f"There is no company template called {key!r}.",
            code="unknown_template",
            fields=[{"field": "template_key", "message": "Choose one of the listed templates."}],
        )
    return template
