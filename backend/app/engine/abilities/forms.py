"""Forms: what a client or a supplier must tell, written as data (the ``forms`` catalog, D174).

The kinds of a field are a closed list. There is no kind for money: a price is never read from
a message into a form as an amount, and never made up (a "budget" is a text, copied)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import lru_cache
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.engine.catalog.paths import catalog_dir

FORMS = catalog_dir("forms")
MOST_FIELDS = 40
MOST_OPTIONS = 12

Kind = Literal[
    "text",
    "long_text",
    "number",
    "count",
    "date",
    "duration",
    "yes_no",
    "choice",
    "choices",  # several of the options (the value is a list)
    "web_link",
]
Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)]
Sentence = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class Condition(BaseModel):
    """When a field or a section shows (S38-03): another field has one of the values, or is set."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    field: Key
    one_of: tuple[str, ...] | None = Field(default=None, alias="in")
    is_set: bool | None = None

    @model_validator(mode="after")
    def _one_test(self) -> Self:
        if (self.one_of is None) == (self.is_set is None):
            raise ValueError(f"{self.field}: a condition has `in` or `is_set`, and only one")
        return self

    def holds(self, values: Mapping[str, Any]) -> bool:
        """The value of the other field (a list for several choices); nothing if it is not set."""
        value = values.get(self.field)
        if self.is_set is not None:
            return (value not in (None, "", [])) == self.is_set
        wanted = self.one_of or ()
        if isinstance(value, list):
            return any(str(each) in wanted for each in value)
        return value is not None and str(value) in wanted


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: Key
    title: Sentence
    show_when: Condition | None = None


class FormField(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: Key
    label: Sentence
    kind: Kind
    required: bool = False
    options: tuple[Key, ...] = ()
    hint: Sentence | None = None
    section: Key | None = None
    show_when: Condition | None = None
    # Only for a field that shows: it is a must when this holds, even if `required` is not set
    required_when: Condition | None = None

    @model_validator(mode="after")
    def _options_only_for_a_choice(self) -> Self:
        several = self.kind in ("choice", "choices")
        if several and not 2 <= len(self.options) <= MOST_OPTIONS:
            raise ValueError(f"{self.key}: a choice has 2 to {MOST_OPTIONS} options")
        if not several and self.options:
            raise ValueError(f"{self.key}: only a choice has options")
        return self


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: Key
    title: Sentence
    about: Sentence
    # Counts up when a company changes its own copy (S31-01)
    version: int = 1
    # Words that tell which form a company needs (S31)
    words: str
    fields: tuple[FormField, ...] = Field(min_length=1, max_length=MOST_FIELDS)
    sections: tuple[Section, ...] = ()

    @model_validator(mode="after")
    def _keys_are_one_each(self) -> Self:
        keys = [each.key for each in self.fields]
        if len(set(keys)) != len(keys):
            raise ValueError(f"{self.key}: a field is there twice")
        names = [each.key for each in self.sections]
        if len(set(names)) != len(names):
            raise ValueError(f"{self.key}: a section is there twice")
        return self

    @model_validator(mode="after")
    def _rules_point_at_real_fields_without_a_circle(self) -> Self:
        known = {each.key for each in self.fields}
        for field in self.fields:
            if field.section is not None and field.section not in {s.key for s in self.sections}:
                raise ValueError(f"{field.key}: there is no section {field.section!r}")
        depends: dict[str, set[str]] = {key: set() for key in known}
        for field in self.fields:
            for rule in (field.show_when, field.required_when, self._section_rule(field)):
                if rule is None:
                    continue
                if rule.field not in known:
                    raise ValueError(
                        f"{field.key}: the rule names the unknown field {rule.field!r}"
                    )
                depends[field.key].add(rule.field)
        for each in self.sections:
            if each.show_when is not None and each.show_when.field not in known:
                raise ValueError(f"{each.key}: the rule names the unknown field")
        for key in known:
            self._no_circle(key, depends, [])
        return self

    def _no_circle(self, key: str, depends: dict[str, set[str]], path: list[str]) -> None:
        if key in path:
            raise ValueError(f"{self.key}: the rules go in a circle: {' -> '.join([*path, key])}")
        for next_key in sorted(depends[key]):
            self._no_circle(next_key, depends, [*path, key])

    def _section_rule(self, field: FormField) -> Condition | None:
        section = next((each for each in self.sections if each.key == field.section), None)
        return section.show_when if section else None

    def field(self, key: str) -> FormField | None:
        return next((each for each in self.fields if each.key == key), None)

    def shown_keys(self, values: Mapping[str, Any]) -> set[str]:
        """The fields that show, given the values so far. The value of a hidden field counts for
        nothing, so a stale answer cannot show another field. The rules have no circle (checked
        when the form loads), so a few passes settle it."""
        ruled = {each.key for each in self.fields if each.show_when or self._section_rule(each)}
        shown: set[str] = set()
        for _ in range(len(self.fields) + 1):
            seen = {key: value for key, value in values.items() if key in shown or key not in ruled}
            now = {
                each.key
                for each in self.fields
                if all(
                    rule is None or rule.holds(seen)
                    for rule in (each.show_when, self._section_rule(each))
                )
            }
            if now == shown:
                break
            shown = now
        return shown

    def missing_keys(self, values: Mapping[str, Any]) -> list[str]:
        """The fields that show, are a must, and have no value."""
        shown = self.shown_keys(values)
        return [
            each.key
            for each in self.fields
            if each.key in shown
            and each.key not in values
            and (each.required or (each.required_when and each.required_when.holds(values)))
        ]


@lru_cache(maxsize=1)
def all_forms() -> dict[str, Form]:
    forms = [
        Form.model_validate(json.loads(file.read_text(encoding="utf-8")))
        for file in sorted(FORMS.glob("*.json"))
    ]
    return {form.key: form for form in forms}


def get_form(key: str) -> Form | None:
    return all_forms().get(key)
