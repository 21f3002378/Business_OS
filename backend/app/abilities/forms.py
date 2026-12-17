"""Forms: what a client or a supplier must tell, written as data (``forms_data/*.json``, D174).

The kinds of a field are a closed list. There is no kind for money: a price is never read from
a message into a form as an amount, and never made up (a "budget" is a text, copied)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

FORMS = Path(__file__).resolve().parents[2] / "forms_data"
MOST_FIELDS = 15
MOST_OPTIONS = 12

Kind = Literal[
    "text", "long_text", "number", "count", "date", "duration", "yes_no", "choice", "web_link"
]
Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)]
Sentence = Annotated[str, StringConstraints(min_length=1, max_length=200)]


class FormField(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: Key
    label: Sentence
    kind: Kind
    required: bool = False
    options: tuple[Key, ...] = ()
    hint: Sentence | None = None

    @model_validator(mode="after")
    def _options_only_for_a_choice(self) -> Self:
        if self.kind == "choice" and not 2 <= len(self.options) <= MOST_OPTIONS:
            raise ValueError(f"{self.key}: a choice has 2 to {MOST_OPTIONS} options")
        if self.kind != "choice" and self.options:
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

    @model_validator(mode="after")
    def _keys_are_one_each(self) -> Self:
        keys = [each.key for each in self.fields]
        if len(set(keys)) != len(keys):
            raise ValueError(f"{self.key}: a field is there twice")
        return self

    def field(self, key: str) -> FormField | None:
        return next((each for each in self.fields if each.key == key), None)


@lru_cache(maxsize=1)
def all_forms() -> dict[str, Form]:
    forms = [
        Form.model_validate(json.loads(file.read_text(encoding="utf-8")))
        for file in sorted(FORMS.glob("*.json"))
    ]
    return {form.key: form for form in forms}


def get_form(key: str) -> Form | None:
    return all_forms().get(key)
